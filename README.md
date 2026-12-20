# MessMate

A voice assistant for a hostel mess. A student taps the mic and speaks Hindi or English to hear the menu, report a problem, track a complaint or make a suggestion. The mess committee sees every complaint on an admin page and updates it, and the student can check what happened.

![A complaint being confirmed, then its ticket](docs/images/student.png)

## The problem

Mess complaints are usually said out loud at the counter, or posted in a chat group, and then lost. Nobody can say how many there were, which were about hygiene, or whether anything was done. Speaking is how students already complain, so MessMate keeps the speaking and adds the record: a ticket ID, a priority and a status.

## Features

**Student page (`/`)**
- Push-to-talk in Hindi (`hi-IN`) and English (`en-IN`), with typing as a fallback.
- The recognised text appears in an editable box. Nothing is sent until the student sends it.
- Replies are shown and read aloud. Ticket IDs are read one character at a time.
- Complaints and suggestions are read back and saved only after a clear "yes" or "हाँ".
- Ticket card with the real stored values. Ticket IDs are remembered on the device.
- Menu and ticket lookup also work without the LLM.

**Admin page (`/admin`)**
- Live counts that double as filters, a complaint table, status changes and a note the student can read.
- Menu editor with a preview of exactly what students see.
- Suggestions, which can be marked as reviewed.

## Architecture

```
Browser (speech in, speech out)
   │  POST /api/chat
   ▼
FastAPI ── clear yes / no to a waiting draft? ──► save or cancel it. No LLM involved.
   │ anything else
   ▼
Agent loop ◄──► Groq model ──► 4 registered tools ──► services ──► SQLite
```

The main idea: **the LLM can propose a write but never perform one.** `create_complaint` saves a draft. Only the student's own "yes", matched by plain code, turns a draft into a complaint. Details and a full diagram are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Technology

| Part | Choice |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Speech | The browser's own SpeechRecognition and speechSynthesis |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | SQLite |
| LLM | Groq API with native tool calling, `openai/gpt-oss-120b` by default |
| Tests | pytest, Playwright, oxlint, TypeScript |

## Folders

```
backend/app/api/        HTTP routes, admin check, error format, size limit
backend/app/agent/      orchestrator, Groq client, tools, reply templates, guards, prompt
backend/app/services/   business rules: drafts, complaints, menus, priority, text matching
backend/app/models/     tables and allowed values
backend/app/schemas/    request and response models
backend/app/database/   engine and sessions
backend/app/seed.py     demo data
backend/scripts/        live_check.py, which tests the real Groq model
backend/tests/          pytest suite
frontend/src/pages/     StudentPage, AdminPage
frontend/src/components/  student, admin, shared
frontend/src/hooks/     useChat, useSpeechRecognition, useSpeechSynthesis
frontend/src/services/  API client, Hindi and English text, browser storage
e2e/                    browser tests and a fake Groq server used only by them
docs/                   architecture, test plan, failure log, demo script
```

## Setup

You need Python 3.11 or newer, Node.js 20.19 or newer, and a free Groq key from https://console.groq.com/keys.

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Open `backend/.env` and fill in:

| Variable | What to put there |
|---|---|
| `GROQ_API_KEY` | Your Groq key. Without it, chat shows a setup error and everything else works. |
| `GROQ_MODEL` | Leave as it is, or any Groq chat model that supports tools. |
| `ADMIN_TOKEN` | Any long random string. This is the admin password. |
| `DATABASE_URL` | Leave as it is. The file is created in `backend/`. |
| `CORS_ORIGINS` | Leave as it is, unless the site is hosted on a different address from the API. |

### 2. Database

Tables are created when the server starts. Add demo data (menus for seven days, two complaints, three suggestions):

```bash
python -m app.seed
```

It is safe to run again, and it never overwrites a menu. To start from nothing, stop the server and delete `backend/messmate.db*`.

### 3. Frontend

```bash
cd frontend
npm install
```

## Run

**While developing**, use two terminals:

```bash
cd backend && uvicorn app.main:app --reload     # API on http://localhost:8000
cd frontend && npm run dev                      # site on http://localhost:5173
```

**For a demo**, build the site once and let the backend serve it, so there is one process and one address:

```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app           # everything on http://localhost:8000
```

### On someone's phone

Browsers only open the mic on `localhost` or on an `https` address, so `http://192.168.x.x` will not work. Run the demo setup above, then make a temporary https link with [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/):

```bash
cloudflared tunnel --url http://localhost:8000
```

Use Chrome on Android. The link is public while it runs, so close it when you finish.

## Admin access

Open `/admin` and enter the `ADMIN_TOKEN` value. It is checked by the backend on every request and kept in the browser tab until it closes. If `ADMIN_TOKEN` is empty, the admin page is disabled.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest                                  # fake LLM, temporary database
python -m scripts.live_check            # the real Groq model, about 2 minutes

cd ../frontend
npm run lint
npm run build                           # includes the TypeScript check

cd ..                                   # browser tests, using the built site
pip install playwright && playwright install chromium
pytest e2e
```

What was run and what happened is in [docs/TEST_PLAN.md](docs/TEST_PLAN.md).

## Known limitations

- **Voice depends on the browser.** Chrome is the one to use. Firefox has no speech recognition. Chrome sends the audio to Google to recognise it.
- **Mixed Hindi and English** in one sentence is recognised unevenly. That is why the text can be corrected before sending.
- **Some devices have no Hindi voice.** MessMate says so and shows text.
- **Two taps per turn.** The student taps to speak and taps to send. This is deliberate, so a misheard sentence is never sent, but it is slower than a phone call.
- **The admin token is one shared password.** There are no accounts, roles or login limits. Fine for a demo, not for a real deployment.
- **No rate limiting.** Anyone with a public link can use up your Groq quota.
- **No notifications.** Nobody is alerted about a high-priority complaint. The app tells the student to speak to staff too.
- **Ticket IDs act as the key.** Anyone who has one can see that complaint's status and note, but not its description.
- **Priority by word matching** can over-react: "no insects today" is marked high. That is the safer mistake.
- **SQLite on one machine.** Free hosts often wipe the disk on restart, which would delete the database.

## Demo

Follow [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). It takes under five minutes.

All seeded menus, complaints and suggestions are invented and marked "Demo data" on screen.
