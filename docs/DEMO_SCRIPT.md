# Demo script (about four minutes, two devices)

## Before recording

- Run `python -m app.seed` the same day, so today's menu exists.
- Put the real menu for that meal in from `/admin`, using your own mess's dishes. Check that the thali draws them sensibly.
- Record during a meal. The colours and the plate follow the clock: breakfast until 11:00, lunch until 16:00, then dinner.
- Build the site and run everything from the backend (see "For a demo" in the README).
- **Phone A:** student page in Chrome, through an https link, volume up.
- **Phone B or laptop:** `/kitchen`, signed in, in Hindi. This is the cook.
- To show "others reported this", file the same complaint first from another phone or a private window. One device counts as one person.
- Do one full practice run on the same network. Wait a minute before recording, so you don't hit Groq's per-minute limit.
- The student should not be you, and a real cook or mess worker is better still. Tell them what it is for, not what to say.

## The demo

| Time | What happens | What it shows |
|---|---|---|
| 0:00 | One sentence: who it is for, and what gets lost today. | The problem |
| 0:15 | The thali: today's real dinner. On the laptop, change a dish in the menu, and the plate changes within 20 seconds. | It is the database, not a picture |
| 0:40 | Student taps the gulab jamun. "How was it?" "बहुत बढ़िया था!" Read-back, "हाँ", marigolds. | One tap, a conversation, and something other than complaining |
| 1:10 | Without touching the phone: "लेकिन डिनर की दाल में नमक बहुत ज़्यादा था." It reads the complaint back. Point out that nothing is saved yet. "हाँ." | Hands-free, and nothing is saved without a yes |
| 1:35 | The ticket prints. "1 other person has reported this too." | It is a shared problem, not a ticket number |
| 1:50 | Cut to the cook. Tap once. **शाबाश! comes first**, then who complained, which meal, what they said. | Why a cook would keep using it |
| 2:20 | The cook answers out loud: "कल से नमक कम डालेंगे." It reads it back. "हाँ." | Answering without touching a keyboard |
| 2:40 | **Back to the student's phone. Within about 12 seconds it speaks the cook's answer.** | The moment worth showing |
| 3:05 | Quick look at `/admin`: one issue, how many people, the same answer, dishes liked most. | Real data behind it |
| 3:20 | Student: "डिनर की दाल में कीड़ा था." It is marked high, and MessMate says nobody has been alerted. | Priority by rule, and honesty |
| 3:45 | Say what went wrong when people tried it. | |

## If something fails while recording

- **The mic mishears:** press "Fix it" during the pause, or just say it again. Nothing is saved until the yes.
- **The answer does not arrive on the student's phone:** it waits while a conversation is open. Press End and give it 12 seconds.
- **"Too many requests":** wait a minute, then press "Try again". It will not create a duplicate.
- **No Hindi voice:** the app says so. Use a phone or laptop with a Hindi voice installed.
