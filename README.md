# MessMate

A voice line between hostel students and the mess kitchen. A student says what was wrong with the food, in Hindi or English. The cook *hears* it, with how many others said the same, and answers out loud. The student's phone then speaks that answer. After the cook has signed in once, nobody on either side has to type or read.

![The opening screen at breakfast, lunch and dinner](docs/images/meals.png)

![Thanks sent, a sentence about to be sent, the read-back, and the ticket](docs/images/student.png)

![The kitchen hearing good news, the cook's answer being read back, and that answer on the student's phone](docs/images/kitchen.png)

## The problem

Mess complaints are said out loud at the counter or posted in a chat group, and then lost. Nobody can say how many people had the same problem, and nobody hears what was done about it. The person who could fix it has wet hands and no laptop.

Talking suits both ends. Students already complain out loud, and a cook can listen while working.

## Features

**Student page (`/`)**
- Opens on a steel thali with today's dishes drawn on it, read from the saved menu. Tap a dish to talk about it.
- The colours follow the meal: rani pink at breakfast, peacock at lunch, night violet at dinner.
- Shabash: students can praise a dish as well as complain. It goes through the same read-back, and marigolds fall when it is sent.
- One tap on the bowl starts a conversation that takes turns: it listens, sends, answers, and listens again.
- Words appear large as they are spoken. Before each sentence is sent there is a short pause with a "Fix it" button.
- Complaints and suggestions are read back and saved only after a clear "yes" or "हाँ".
- After filing, the student hears how many other people reported the same thing.
- When the mess answers, the student's page says so by itself.
- Hands-free can be switched off, and typing always works.

**Kitchen page (`/kitchen`)**
- Starts with the good news: what people liked, in their own words. Then what is waiting, unsafe food first, then whatever most people reported.
- The cook answers by voice. The answer is read back, and goes to everyone who reported that issue after a "haan".
- "अगला" (next), "फिर से" (repeat) and "बस" (stop) work at any point, and so do large buttons.

**Admin page (`/admin`)**
- Issues: complaints about the same dish at the same meal, as one item with a count.
- A safety alert when three or more people report unsafe food at one meal.
- Every complaint, the menu editor, suggestions, and the dishes reported and liked most.

## Architecture

```
Student's browser (speech in, speech out)
   │  POST /api/chat
   ▼
FastAPI ── clear yes / no to a waiting draft? ──► save or cancel it. No LLM involved.
   │ anything else
   ▼
Agent loop ◄──► Groq model ──► 5 registered tools ──► services ──► SQLite
                                                                     │
Cook's browser ◄── spoken briefing, built from rows, no LLM ◄────────┘
   └── spoken answer, read back, "haan" ──► every student who reported it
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
backend/app/services/   business rules: drafts, complaints, praise, issues, briefing, menus, priority, text matching
backend/app/models/     tables and allowed values
backend/app/schemas/    request and response models
backend/app/database/   engine and sessions
backend/app/seed.py     demo data
backend/scripts/        live_check.py, which tests the real Groq model
backend/tests/          pytest suite
frontend/src/pages/     StudentPage, KitchenPage, AdminPage
frontend/src/components/  student, kitchen, admin, thali (the food), voice (the bowl), shared
frontend/src/hooks/     useTalk (taking turns), useBriefing (the kitchen), useChat, speech and mic hooks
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

Tables are created when the server starts. Add demo data (menus from yesterday to six days ahead, four complaints, two thanks, three suggestions):

```bash
python -m app.seed
```

It is safe to run again, and it never overwrites a menu. A database made by an earlier version of MessMate is upgraded when the server starts, and nothing in it is lost. To start from nothing, stop the server and delete `backend/messmate.db*`.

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

## Admin and kitchen access

Open `/admin` or `/kitchen` and enter the `ADMIN_TOKEN` value. It is checked by the backend on every request and kept in the browser tab until it closes. If `ADMIN_TOKEN` is empty, both pages are disabled.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest                                  # fake LLM, temporary database
python -m scripts.live_check            # the real Groq model, about 3 minutes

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
- **It takes turns, it is not a phone call.** The mic is closed while MessMate talks, so it does not hear itself. To interrupt, tap the bowl.
- **In a conversation, a misheard sentence can be sent** if the student does not press "Fix it" in time. It cannot be *saved*: that still needs the read-back and a yes.
- **"People" means devices.** MessMate asks for no names, so someone with three phones counts as three people, and could raise a false safety alert.
- **Grouping is only as good as the dish name.** If the model does not match a dish to the menu, the complaint joins a general group for that meal.
- **The food is drawn by name.** About 25 kinds are known, in English and Hindi spelling. Anything else is shown as a plain curry. The plate holds seven dishes; the rest are under "Today's menu".
- **Students hear an answer only while MessMate is open.** There are no push notifications.
- **The admin token is one shared password.** There are no accounts, roles or login limits. Fine for a demo, not for a real deployment.
- **No rate limiting.** Anyone with a public link can use up your Groq quota.
- **Nobody is alerted.** A safety alert appears on the admin and kitchen pages and nowhere else. The app tells the student to speak to staff too.
- **Ticket IDs act as the key.** Anyone who has one can see that complaint's status and note, but not its description.
- **Priority by word matching** can over-react: "no insects today" is marked high. That is the safer mistake.
- **SQLite on one machine.** Free hosts often wipe the disk on restart, which would delete the database.

## Demo

Follow [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). It takes under five minutes and needs two devices.

All seeded menus, complaints and suggestions are invented and marked "Demo data" on screen.
