# Architecture

```mermaid
flowchart TD
    subgraph Browser
        Mic[SpeechRecognition<br/>push-to-talk] --> Box[Editable text box]
        Box -->|student presses send| Chat[useChat]
        Reply[Reply and cards] --> TTS[speechSynthesis]
        Admin[Admin page]
    end

    subgraph FastAPI
        Orchestrator{Clear yes or no<br/>to a waiting draft?}
        Loop[Agent loop<br/>max 3 rounds]
        Registry[Tool registry<br/>validates every argument]
        Guards[Reply guards]
        Services[Services]
        AdminAPI[Admin routes<br/>token required]
    end

    Groq[(Groq model)]
    DB[(SQLite<br/>menus, complaints,<br/>suggestions, drafts)]

    Chat -->|POST /api/chat| Orchestrator
    Orchestrator -->|yes: save the draft<br/>no: cancel it| Services
    Orchestrator -->|anything else| Loop
    Loop <--> Groq
    Loop --> Registry
    Registry -->|reads, and drafts only| Services
    Loop --> Guards --> Reply
    Services --> Reply
    Services <--> DB
    Admin -->|Bearer token| AdminAPI --> Services
```

## One complaint, step by step

1. The student says "The food was very salty today". The words land in the text box. They press send.
2. `Agent.handle` finds no waiting draft, so it calls the model. The model calls `create_complaint` or asks which meal. If it *guessed* a meal the student never said, the tool refuses and tells it to ask.
3. "Lunch." The model calls `create_complaint(category, description, meal_type)`. Pydantic validates it. The tool saves a row in **`drafts`**, not in `complaints`.
4. The app, not the model, writes the question: *I have a food quality complaint for lunch today: "The food was very salty". Should I submit it?*
5. "Yes." `classify_confirmation` recognises it. `commit_draft` marks the draft as used and inserts the complaint in one transaction. **No LLM call happens on this turn.**
6. The reply is built from the row that was just saved.

## Decisions and why

**Confirmation is code, not a prompt.** A prompt that says "ask first" is a request. Here the model has no tool that can write a complaint, so it cannot skip the step however badly it behaves. "Yes" counts only when the whole message is a yes: "yes but it was dinner" goes back to the model as a correction.

**The important sentences are templates.** The read-back, "submitted" and "cancelled" come from `replies.py`. What the student agrees to is word for word what gets saved. It also saves one model call per complaint, which matters because Groq's published limit for this model is 10 requests a minute.

**While a draft waits, every reply ends with its question.** Otherwise: "lunch was salty" → "what's for dinner?" → "Paneer. Anything else?" → "yes" would submit a complaint by accident. Drafts also expire after 15 minutes.

**Priority is a rule.** High if the category is hygiene or contamination, or if the description contains a word from a fixed list (insect, कीड़ा, baal, mould and so on). The word list is there because the model picks the category and can pick wrong.

**The model is checked on the way out too.** `guards.py` blocks a reply that mentions a ticket ID the model was never shown, or that claims a submission that did not happen.

**A retry cannot create a duplicate.** Each message has an id, reused when the student presses "Try again". If the first "yes" was saved but its response was lost, the same id returns the same ticket. Two "yes" requests at the same instant are settled by `UPDATE ... WHERE state = 'pending'`: only one can change the row.

**No agent framework.** The loop is about 60 lines in `orchestrator.py`. A framework would hide the part that matters most.

## Components

| File | Job |
|---|---|
| `agent/orchestrator.py` | One turn from message to reply |
| `agent/llm_client.py` | Calls Groq and turns each failure into one of our errors |
| `agent/tool_schemas.py` | What the model is told about each tool, and the stricter check the backend applies |
| `agent/tools.py` | The four tools and the registry. A name not in `REGISTRY` cannot run |
| `agent/replies.py` | Fixed wording in both languages |
| `agent/guards.py` | Checks on the model's wording |
| `agent/prompts/messmate_system.txt` | The system prompt |
| `services/draft_service.py` | The confirmation gate: propose, commit, cancel |
| `services/text_match.py` | Yes/no, food-safety words, meal words, spoken ticket codes |
| `hooks/useSpeechRecognition.ts` | Mic control. Closes when the page is hidden |
| `hooks/useSpeechSynthesis.ts` | Reads replies sentence by sentence, spells out ticket IDs |
| `hooks/useChat.ts` | Conversation, history sent to the server, retry |

## Database

| Table | Notes |
|---|---|
| `menus` | Unique on date and meal. `is_demo` is cleared when an admin saves the menu |
| `complaints` | Unique `ticket_code`. CHECK constraints on category, meal, priority and status |
| `suggestions` | Status is only `new` or `reviewed` |
| `drafts` | Proposed writes waiting for an answer. One pending per session |

Ticket IDs use 14 characters that are hard to mishear or misread, so no 0/O, 1/I, 8/A, B/D/E, M/N or S/F pairs. They are chosen with `secrets`.

Status moves: `new` → `acknowledged` or `in_progress`; `acknowledged` → `in_progress` or `resolved`; `in_progress` → `resolved`; `resolved` → `in_progress` to reopen. The backend enforces this and tells the admin page which moves to offer.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Database, LLM and admin setup state |
| `GET /api/menu/today` | Today's menu in Asia/Kolkata |
| `GET /api/menu?date=YYYY-MM-DD` | Menu for a date |
| `POST /api/chat` | One conversation turn |
| `GET /api/complaints/{ticket_code}` | Public status. No description |
| `GET /api/admin/overview` | Counts |
| `GET /api/admin/complaints` | All complaints |
| `PATCH /api/admin/complaints/{id}` | Status and note |
| `PUT /api/admin/menu` | Save one meal |
| `GET /api/admin/suggestions` | All suggestions |
| `PATCH /api/admin/suggestions/{id}` | Mark as reviewed |

Every error has the same shape: `{"error": {"code": "...", "message": "..."}}`. The page uses `code` to choose a Hindi or English sentence. FastAPI's interactive docs are at `/docs`.

## Where it differs from the original specification

| Specification | Here | Why |
|---|---|---|
| Call `create_complaint` only after confirmation | The tool is called before, and saves only a draft | Puts the rule in code. Nothing is written until the student says yes |
| Three tables | A fourth, `drafts` | The backend confirmation mechanism needs somewhere to live |
| Ten endpoints | An eleventh, `/api/admin/overview` | So counts come from the database and not from the page |
| Chat request with four fields | An optional fifth, `message_id` | Safe retries |

## Common changes

| To do this | Edit |
|---|---|
| Change how MessMate talks | `prompts/messmate_system.txt` |
| Change the read-back or "submitted" wording | `agent/replies.py` |
| Accept another word for yes or no | `_YES`, `_NO` or `_NEUTRAL` in `services/text_match.py` |
| Make another word trigger high priority | `_UNSAFE` in the same file |
| Add a complaint category | `models/enums.py`, the labels in `replies.py` and `copy.ts`, `types/api.ts`, and a new database, since the CHECK constraint is created with the table |
| Add a tool | A definition and a Pydantic class in `tool_schemas.py`, a function and a `REGISTRY` entry in `tools.py`, then a new `ChatAction` type if it shows a card |
| Change allowed status moves | `ALLOWED_TRANSITIONS` in `services/complaint_service.py` |
| Change on-screen text | `frontend/src/services/copy.ts` |

## For 1,000 people instead of one

Roughly in the order things would break: the Groq request limit (paid tier, per-session limits), one shared admin password (real accounts per mess), one mess per installation (a `hostel_id` on every table), SQLite writes (PostgreSQL: change `DATABASE_URL`, add its driver and a migration tool), and browser speech quality (a server speech-to-text model with the same push-to-talk and review step).
