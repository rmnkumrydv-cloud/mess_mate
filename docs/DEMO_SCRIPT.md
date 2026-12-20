# Demo script (about four minutes)

## Before recording

- Run `python -m app.seed` the same day, so today's menu exists.
- Build the site and run everything from the backend (see "For a demo" in the README).
- Open the student page in Chrome on a phone through an https link, and `/admin` on a laptop, already signed in.
- Do one full practice run with the same network. Wait a minute before recording, so you don't hit Groq's per-minute limit.
- The person speaking should not be you. Tell them what it is for, not what to say.

## The demo

| Time | What happens | What it shows |
|---|---|---|
| 0:00 | One sentence: who it is for and what gets lost today. | The problem |
| 0:20 | Student asks in Hindi: "आज रात खाने में क्या है?" | Voice, Hindi, real menu |
| 0:45 | On the laptop, change tonight's dinner and save. Student asks again. | It reads the database |
| 1:20 | Student: "The food was very salty today." MessMate asks which meal. "Lunch." | It asks instead of guessing |
| 1:50 | MessMate reads the complaint back. Point at the admin page: **it is not there yet.** | Nothing is saved without a yes |
| 2:05 | Student: "Yes." The ticket appears on the phone and, within 15 seconds or on Refresh, on the laptop. | The real result |
| 2:30 | Admin sets it to "In progress" with a note. Student taps "Check status again". | The loop closes |
| 3:00 | Student: "दाल में कीड़ा था, डिनर में." Then "हाँ". It is marked high. | Priority by rule, and it says nobody was alerted |
| 3:30 | Start another complaint and say "नहीं". | Cancelling saves nothing |
| 3:50 | Say honestly what went wrong when people tried it. | |

## If something fails while recording

- **The mic mishears:** correct the text in the box. That is what it is for.
- **"Too many requests":** wait a minute, then press "Try again". It will not create a duplicate.
- **No Hindi voice:** the app says so. Use a phone or laptop with a Hindi voice installed.
