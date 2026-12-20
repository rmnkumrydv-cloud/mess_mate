# Test plan and results

Results below are from 19 and 20 December 2026 on Linux with Python 3.13, Node 22 and headless Chromium, run from a fresh copy of this repository set up by following the README.

| Suite | Command | Result |
|---|---|---|
| Backend | `pytest` in `backend/` | 184 passed |
| Browser | `pytest e2e` | 46 passed |
| Lint | `npm run lint` | No warnings |
| Types and build | `npm run build` | Succeeded |
| **Real Groq model** | `python -m scripts.live_check` | **Not run yet.** Needs an API key |
| **Real microphone and voices** | By hand, see below | **Not done yet** |

**What the automated suites do not prove.** They replace Groq with scripted replies and replace the browser's speech engines with stand-ins. They show that the application handles whatever the model says. They do not show that the real model understands students well, or that speech recognition copes with a noisy mess.

## Backend (`backend/tests/`)

Each test uses its own temporary database file. `messmate.db` is never opened.

| Required scenario | Test |
|---|---|
| Menu lookup, valid | `test_menu_lookup_returns_saved_menu`, `test_menu_question_uses_the_database` |
| Menu lookup, unavailable | `test_menu_lookup_for_unpublished_date`, `test_missing_menu_is_reported_as_missing` |
| Complaint creation | `test_full_complaint_conversation` |
| Invalid category, empty description | `test_invalid_complaint_arguments_are_refused` (8 cases) |
| Ticket status, unknown ticket | `test_ticket_status`, `test_unknown_ticket`, `test_tracking_in_chat`, `test_tracking_unknown_ticket` |
| Suggestion creation | `test_suggestion_needs_a_yes_too` |
| Admin authentication | `test_admin_requires_the_right_token` (6 routes × 4 bad headers), `test_admin_is_closed_when_no_token_is_configured` |
| Admin status update | `test_admin_status_update_and_note`, `test_admin_cannot_skip_or_invent_statuses` |
| Admin menu update | `test_admin_menu_update_replaces_and_student_sees_it` |
| Cancelling before submission | `test_cancelled_complaint_is_not_saved` (5 ways to say no) |
| Confirmation required | `test_tool_call_alone_never_creates_a_complaint`, `test_yes_but_is_a_correction_not_a_confirmation`, `test_old_draft_expires`, `test_one_session_cannot_confirm_anothers_draft` |
| Priority for hygiene | `test_priority_is_decided_by_rules` (8 cases), `test_model_cannot_set_priority_or_status` |

New in the second version (`test_issues.py`):

| Scenario | Test |
|---|---|
| A dish is stored only if it is on that menu | `test_dish_must_be_on_that_menu` |
| Same dish and meal become one issue, and one person counts once | `test_same_dish_same_meal_is_one_issue` |
| Unsafe reports are not buried in ordinary ones | `test_unsafe_reports_are_not_buried_in_ordinary_ones` |
| A safety alert needs three people, ignores demo data, and ends when resolved | `test_alert_needs_three_different_people` and two more |
| One answer reaches everyone who reported, and nobody who reported later | `test_one_answer_reaches_everyone_who_reported`, `test_late_reporter_does_not_get_an_answer_meant_for_others` |
| A group answer is all or nothing | `test_group_answer_is_all_or_nothing` |
| Kitchen commands are told apart from answers ("अगला" and "अगली बार नमक कम डालेंगे") | `test_kitchen_commands` (14 cases) |
| A yes after something else asks again instead of submitting | `test_yes_after_something_else_asks_again` |
| A first-version database is upgraded and keeps its rows | `test_old_database_is_upgraded_in_place` |

New in the third version (`test_praise.py`): praise needs a yes, a retry does not thank twice, an invented dish or guessed meal is dropped, a false "I told the kitchen" never reaches the student (in both languages), the kitchen hears praise once, and a second-version database is upgraded.

Also covered: repeated and simultaneous confirmations, false success claims and invented ticket IDs from the model, malformed and unknown tool calls, the tool round limit, timeout, rate limit, bad key, provider outage, missing key, database failure, request size, history length, and data surviving a restart.

**Do the tests notice when something breaks?** In the first version, eight safeguards were removed one at a time, and at least one test failed each time: the double-confirm check, yes/no strictness, the guessed-meal check, the false-success guard, the invented-ticket guard, the food-safety word check, draft expiry and retry protection. In the second version the same was done for four new ones: the "just asked" check, the three-person alert, keeping unsafe reports apart, and matching dishes to the menu.

## Browser (`e2e/`)

The real site, backend and database, at phone and desktop sizes.

| Scenario | Result |
|---|---|
| **Two students report by voice, the cook hears it and answers in Hindi by voice, both students' pages speak the answer** | Passed |
| Tap a dish, praise it by voice, marigolds, and the kitchen hears it first and only once | Passed |
| An admin menu change redraws the thali on an open page | Passed |
| Colours and plate follow the meal at 8:00, 13:00 and 2:00 | Passed |
| A whole complaint after one tap, ending by itself after two silences | Passed |
| "Fix it" stops a misheard sentence, and the conversation then carries on | Passed |
| Cutting in while MessMate speaks; the mic is closed until then | Passed |
| Pressing Submit while the mic is open | Passed |
| A server failure ends the conversation and closes the mic | Passed |
| Words light up as they are spoken | Passed |
| Kitchen: next, an early yes, typing, "say it again", stop | Passed |
| Safety alert after three people, answered and resolved from the admin page | Passed |
| Spoken complaint → follow-up → yes → ticket → admin updates it → student sees the update | Passed |
| Same in Hindi, marked high priority, spoken with a Hindi voice setting | Passed |
| Admin changes tonight's dinner and the student's next question gets the new menu | Passed |
| Suggestion saved, then marked as reviewed | Passed |
| Cancel, unknown ticket, finding a ticket saved on the device | Passed |
| Voice states: idle, listening, processing, speaking | Passed |
| Mic blocked, no mic, no speech, no internet, unexpected error, empty result | Passed |
| Mic closes when the page is hidden | Passed |
| No speech support at all: typing still works | Passed |
| No Hindi voice on the device: explained once, text still shown | Passed |
| Groq rate limit and outage, then "Try again" | Passed |
| Response to "yes" lost on the network, then "Try again": still one complaint | Passed |
| Reload in the middle of a complaint | Passed |
| Wrong admin token | Passed |
| No sideways scrolling at 320, 390, 768 and 1440 pixels, all three pages | Passed |

## Checked by hand during setup

| Check | Result |
|---|---|
| No `GROQ_API_KEY`: chat shows a setup message, menu and tracking still work | Passed |
| No `ADMIN_TOKEN`: admin page stays closed and says why | Passed |
| Backend stopped: page says it can't reach MessMate and offers a retry | Passed |
| Server restarted from a different folder: same database, data still there | Passed |
| Databases created by the real first and second versions, opened by the version after: rows kept, issues work | Passed |
| Text contrast in all three colour sets: at least 4.5, or 3 for large text | Passed |
| CORS: allowed site gets the header, an unknown site does not | Passed |

## Still to do by hand

Fill in the result column. Do not tick anything that was not tried.

| Check | Device and browser | Result |
|---|---|---|
| `live_check` against the real model | | |
| English complaint by voice | | |
| Hindi complaint by voice | | |
| Hindi and English mixed in one sentence | | |
| Your own mess's dishes look right on the thali | | |
| Full hands-free conversation: does the mic ever hear MessMate's own voice? | | |
| Is the pause before sending too short or too long? | | |
| A cook using the kitchen page while working | | |
| The mess's answer is spoken on the student's phone | | |
| In the mess at meal time, with noise | | |
| Ticket ID is understandable when read aloud | | |
| Mic permission refused, then allowed again | | |
| iPhone Safari | | |
| Someone who has never seen it, with no help | | |
