# Architecture

```mermaid
flowchart TD
    subgraph Student["Student's browser"]
        Talk[useTalk<br/>listen, pause, send, speak, listen] --> Chat[useChat]
        News[useTicketNews<br/>speaks answers from the mess]
    end

    subgraph Cook["Cook's browser"]
        Brief[useBriefing<br/>hear, answer, confirm]
    end

    Admin[Admin page]

    subgraph FastAPI
        Orchestrator{Clear yes or no<br/>to a waiting draft?}
        Loop[Agent loop<br/>max 3 rounds]
        Registry[Tool registry<br/>validates every argument]
        Guards[Reply guards]
        Services[Services]
        Issues[Issues, alerts, briefing<br/>rules and templates, no LLM]
    end

    Groq[(Groq model)]
    DB[(SQLite<br/>menus, complaints, praises,<br/>suggestions, drafts)]

    Chat -->|POST /api/chat| Orchestrator
    Orchestrator -->|yes: save the draft<br/>no: cancel it| Services
    Orchestrator -->|anything else| Loop
    Loop <--> Groq
    Loop --> Registry
    Registry -->|reads, and drafts only| Services
    Loop --> Guards --> Chat
    Services <--> DB
    DB --> Issues
    Issues -->|what to read out| Brief
    Brief -->|confirmed answer| Services
    Services -->|status and note| News
    Admin <-->|token| Services
    Admin <-->|token| Issues
```

## One complaint, step by step

1. The student says "The food was very salty today". The words land in the text box. They press send.
2. `Agent.handle` finds no waiting draft, so it calls the model. The model calls `create_complaint` or asks which meal. If it *guessed* a meal the student never said, the tool refuses and tells it to ask.
3. "Lunch." The model calls `create_complaint(category, description, meal_type)`. Pydantic validates it. The tool saves a row in **`drafts`**, not in `complaints`.
4. The app, not the model, writes the question: *I have a food quality complaint for lunch today: "The food was very salty". Should I submit it?*
5. "Yes." `classify_confirmation` recognises it. `commit_draft` marks the draft as used and inserts the complaint in one transaction. **No LLM call happens on this turn.**
6. The reply is built from the row that was just saved, with the number of other people who reported the same thing.
7. In the kitchen, the briefing reads the issue out and asks what to say. The cook answers, hears the answer read back, and says "haan".
8. That answer is written to every complaint the cook was told about, in one transaction.
9. The student's page checks its own tickets every 12 seconds. It sees the change and reads the answer aloud.

## Decisions and why

**Confirmation is code, not a prompt.** A prompt that says "ask first" is a request. Here the model has no tool that can write a complaint, so it cannot skip the step however badly it behaves. "Yes" counts only when the whole message is a yes: "yes but it was dinner" goes back to the model as a correction.

**The important sentences are templates.** The read-back, "submitted" and "cancelled" come from `replies.py`. What the student agrees to is word for word what gets saved. It also saves one model call per complaint, which matters because Groq's published limit for this model is 10 requests a minute.

**A "yes" must answer our question.** Otherwise: "lunch was salty" → "what's for dinner?" → "Paneer. Anything else?" → "yes" would submit a complaint by accident. So while a draft waits, every reply ends with its question, and the backend checks that the question was the last thing said. If it was not, it asks again. Drafts expire after 15 minutes, and clearing the chat drops them.

**Hands-free keeps the same safety.** A conversation starts only with a tap, the mic is closed while MessMate speaks, and it stops after two silences, on an error, or when the page is hidden. Each sentence waits 1.6 to 4 seconds before it is sent, with a ring that empties and a "Fix it" button. Whatever gets through, nothing is saved without the read-back.

**The bowl shows real things.** `ripples.ts` is a small water simulation. Mic loudness pushes waves in from the rim and each spoken word drops in the middle. On phones only one thing can use the mic, so there the waves follow recognised words instead of loudness. With reduced motion switched on, it stays still.

**An issue is a question, not a table.** Complaints with the same date, meal, category, dish and priority are grouped when somebody looks (`issue_service.py`). Every student keeps their own ticket and their own words, and there is no second copy to fall out of step. Priority is part of the group so "insect in the dal" is never buried under "the dal is salty".

**The dish comes from the menu.** The model is shown the names on that day's menu and may pick one. The backend stores it only if it really is on that menu. That is what makes "दाल में नमक" and "the dal was salty" count as the same dish without any text clustering.

**The count is told after filing, never before.** If a student heard "six others reported this" first, they might agree instead of saying what they saw.

**An answer goes to a list of ids, not to an issue.** If somebody files the same complaint while the cook is speaking, they are not sent an answer the cook never meant for them. The issue simply shows one new person waiting.

**The kitchen uses no LLM.** A briefing that invents a complaint is worse than none, so it is templates over rows. The cook's words are passed on exactly as spoken. It also costs no Groq requests and answers quickly.

**Praise is not decoration.** An app that only scolds is one a cook stops opening. Praise uses the same gate as complaints (`send_praise` writes a draft, a yes saves it), is grouped by dish, and is read out before the complaints. `heard_at` stops the same thanks being read every day.

**The thali is the menu.** `food.ts` matches a dish name to a kind of food and draws it, so when an admin changes the menu the plate changes within 20 seconds. Tapping a dish adds "About the Dal fry at dinner today" as the student's own line. The meal and the dish are then already known, and MessMate has one question less to ask.

**Colours are six variables per meal.** `followMealColours` sets `data-meal` on the page, and `index.css` has one block for each. No component knows which meal it is.

**Three people make an alert.** `safety_alerts` counts devices with unresolved high-priority reports about one meal. It is a plain threshold that anyone can check. Demo data never triggers it.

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
| `agent/tools.py` | The five tools and the registry. A name not in `REGISTRY` cannot run |
| `agent/replies.py` | Fixed wording in both languages |
| `agent/guards.py` | Checks on the model's wording |
| `agent/prompts/messmate_system.txt` | The system prompt |
| `services/draft_service.py` | The confirmation gate: propose, commit, cancel |
| `services/text_match.py` | Yes/no, kitchen commands, food-safety words, meal words, spoken ticket codes |
| `services/issue_service.py` | Groups, safety alerts, top dishes, one answer for many complaints |
| `services/praise_service.py` | Thanks for the kitchen: grouped, read out once |
| `services/briefing.py` | The sentences the kitchen hears |
| `hooks/useTalk.ts` | Taking turns with the student |
| `hooks/useBriefing.ts` | The kitchen's conversation. Each `await turn(...)` is one exchange |
| `hooks/useTicketNews.ts` | Notices when the mess changes one of this device's tickets |
| `hooks/useSpeechRecognition.ts` | One turn of listening |
| `hooks/useSpeechSynthesis.ts` | Reads sentence by sentence, reports each word, spells out ticket IDs |
| `hooks/useChat.ts` | Conversation, history sent to the server, retry |
| `components/voice/ripples.ts`, `Bowl.tsx` | The bowl |
| `components/thali/food.ts`, `Thali.tsx` | Which food a name means, how it is drawn, and the plate |
| `services/meal.ts` | Which meal it is, and the colours that go with it |

## Database

| Table | Notes |
|---|---|
| `menus` | Unique on date and meal. `is_demo` is cleared when an admin saves the menu |
| `complaints` | Unique `ticket_code`. `dish` is a name from that day's menu, or empty. CHECK constraints on category, meal, priority and status |
| `suggestions` | Status is only `new` or `reviewed` |
| `praises` | What a student liked. `heard_at` is set once the kitchen has listened |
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
| `GET /api/admin/issues` | Grouped issues, safety alerts, dishes reported most |
| `POST /api/admin/issues/reply` | One answer or status for a list of complaints, all or nothing |
| `GET /api/admin/briefing?language=hi-IN` | What the kitchen page reads out |
| `POST /api/admin/praise/heard` | The kitchen has listened to these |
| `POST /api/admin/kitchen/heard` | Is this a command or an answer? |
| `PUT /api/admin/menu` | Save one meal |
| `GET /api/admin/suggestions` | All suggestions |
| `PATCH /api/admin/suggestions/{id}` | Mark as reviewed |

Every error has the same shape: `{"error": {"code": "...", "message": "..."}}`. The page uses `code` to choose a Hindi or English sentence. FastAPI's interactive docs are at `/docs`.

## Where it differs from the original specification

| Specification | Here | Why |
|---|---|---|
| Call `create_complaint` only after confirmation | The tool is called before, and saves only a draft | Puts the rule in code. Nothing is written until the student says yes |
| Three tables | Two more, `drafts` and `praises` | The confirmation mechanism needs somewhere to live, and praise is not a complaint |
| Four tools | A fifth, `send_praise` | Otherwise "the kheer was great" has nowhere to go |
| Ten endpoints | Six more: overview, issues, issue reply, briefing, kitchen heard, praise heard | Counts from the database, and the kitchen |
| Chat request with four fields | An optional fifth, `message_id` | Safe retries |
| `create_complaint` with four parameters | A fifth, `dish` | Grouping by dish |
| The student checks the text before sending | In hands-free, a visible pause with "Fix it". With hands-free off, exactly as specified | A conversation cannot stop for a button press on every sentence |

## Common changes

| To do this | Edit |
|---|---|
| Change how MessMate talks | `prompts/messmate_system.txt` |
| Change the read-back or "submitted" wording | `agent/replies.py` |
| Accept another word for yes or no | `_YES`, `_NO` or `_NEUTRAL` in `services/text_match.py` |
| Make another word trigger high priority | `_UNSAFE` in the same file |
| Add a complaint category | `models/enums.py`, the labels in `replies.py` and `copy.ts`, `types/api.ts`, and a new database, since the CHECK constraint is created with the table |
| Add a tool | A definition and a Pydantic class in `tool_schemas.py`, a function and a `REGISTRY` entry in `tools.py`, then a new `ChatAction` type if it shows a card |
| Change what the kitchen hears | `services/briefing.py`, and `components/kitchen/copy.ts` for its questions |
| Accept another kitchen command | `_SKIP`, `_REPEAT` or `_STOP` in `services/text_match.py` |
| Change when a safety alert appears | `ALERT_PEOPLE` in `services/issue_service.py` |
| Change the pause before sending | `pauseBeforeSending` in `hooks/useTalk.ts` |
| Change allowed status moves | `ALLOWED_TRANSITIONS` in `services/complaint_service.py` |
| Change the colours of a meal | Its block at the top of `frontend/src/index.css` |
| Teach the thali a new dish | One line in `FOODS` in `components/thali/food.ts` |
| Change when breakfast, lunch and dinner start | `currentMeal` in `services/meal.ts` |
| Change on-screen text | `frontend/src/services/copy.ts` |

## For 1,000 people instead of one

Roughly in the order things would break: the Groq request limit (paid tier, per-session limits), one shared admin password (real accounts per mess), one mess per installation (a `hostel_id` on every table), SQLite writes (PostgreSQL: change `DATABASE_URL`, add its driver and a migration tool), and browser speech quality (a server speech-to-text model with the same push-to-talk and review step).
