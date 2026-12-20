# Failure log

Only things that really happened. Entries in part 1 were found by automated tests while building, not by a person using the app.

## 1. Found while building

### Chat crashed after every message

- **What failed:** The page threw `l is not a function` as soon as a second message appeared, and the reply never showed.
- **How it was detected:** 11 of the 28 browser tests failed on the first full run. Backend tests, lint and the TypeScript check had all passed.
- **Root cause:** `useEffect(() => element.scrollIntoView())` returns whatever `scrollIntoView` returns. Newer Chrome returns a Promise, and React treats a returned value as a cleanup function and calls it.
- **Fix attempted:** Added braces so the effect returns nothing, with a comment so nobody tidies it away.
- **Did it work:** Yes.
- **Remaining limitation:** None known. It is a reminder that a passing type check did not catch it.

### The Submit button was hidden

- **What failed:** On a phone-sized screen the read-back appeared, but the Submit button and half of the ticket were behind the mic panel.
- **How it was detected:** Looking at screenshots. The tests passed, because the test tool scrolls to a button before pressing it.
- **Root cause:** The mic panel was stuck over the bottom of a scrolling page, so "scroll to the end" stopped underneath it.
- **Fix attempted:** Only the conversation scrolls now, in its own area. Tests now check that Submit and the whole ticket are on screen.
- **Did it work:** Yes, at 390 × 844.
- **Remaining limitation:** On a very short screen, or with the keyboard open, the student still has to scroll.

### A quick reload could lose the last message

- **What failed:** Reloading the instant a reply appeared sometimes brought back a conversation without it.
- **How it was detected:** One browser test failed in one run and passed in the next.
- **Root cause:** The conversation was saved just after the screen updated, leaving a gap of a few milliseconds.
- **Fix attempted:** It is now saved just before the screen updates.
- **Did it work:** Yes. The full browser suite then passed three times in a row.
- **Remaining limitation:** If the tab is closed, the conversation is gone by design. Ticket IDs are kept.

### Admin page scrolled sideways on a small phone

- **What failed:** At 320 pixels wide the admin tabs were wider than the screen.
- **How it was detected:** The layout test.
- **Root cause:** The tabs could not wrap.
- **Fix attempted:** Let them wrap. Status and priority were also moved to the front of the table, so they show without scrolling it.
- **Did it work:** Yes.
- **Remaining limitation:** The complaint table itself still scrolls sideways on a phone.

### "Insect in the dal" was grouped with "the dal is salty"

- **What failed:** Both were filed as food quality for the same dinner, so they became one issue and the insect was one line among several.
- **How it was detected:** While looking into a different browser test failure: the admin page showed one issue where there should have been two.
- **Root cause:** Issues were grouped by date, meal, category and dish. The category is the model's choice, so it cannot be relied on to keep unsafe food apart.
- **Fix attempted:** Priority, which is decided by rule, is now part of the group.
- **Did it work:** Yes, and there is a test for it.
- **Remaining limitation:** A report with no food-safety word and the wrong category is still treated as ordinary.

### A "yes" could have answered the wrong question

- **What failed:** If a student opened today's menu while a complaint was waiting for a yes, a later "yes" would still have submitted it.
- **How it was detected:** Reading the code while adding announcements from the mess, which would have made it much more likely.
- **Root cause:** Only the server's own replies repeated the question. Lines added by the page did not.
- **Fix attempted:** The server now checks that its question was the last thing said, and asks again if not.
- **Did it work:** Yes, and there is a test for it.
- **Remaining limitation:** None known.

### The new screen cut things off

- **What failed:** In the first version of the new design, the side buttons hung off a phone screen, the last line of a new ticket was hidden, and the safety alert pushed the issue off the cook's screen.
- **How it was detected:** The layout tests and screenshots.
- **Root cause:** The area around the bowl changes size while the conversation scrolls, and the scroll position was not kept.
- **Fix attempted:** The conversation is now held to the bottom edge, the side buttons sit in the corners beside the bowl, and the alert shrinks to one line while an issue is read.
- **Did it work:** Yes at the four tested widths.
- **Remaining limitation:** Very short screens still need scrolling.

### A false "thanks sent" in Hindi slipped through

- **What failed:** If the model claimed in Hindi that the thanks had been sent, the check that should block false claims let it pass.
- **How it was detected:** A new backend test that makes the model lie.
- **Root cause:** Letters such as फ़ can be stored as one character or as two. The check was written with one form and the reply used the other. It also missed "भेज दी" without "कर".
- **Fix attempted:** Replies are converted to one form before checking, and the pattern was widened.
- **Did it work:** Yes.
- **Remaining limitation:** The check matches known ways of saying it. A claim worded in an unexpected way could still pass, but the card on screen only ever shows what was really saved.

## 2. Found with the real model and real people

Nothing yet. Copy this for each one.

### (short title)

- **Date, person, device:**
- **What they were trying to do:**
- **What failed:**
- **How it was detected:**
- **Root cause:**
- **Fix attempted:**
- **Did it work:**
- **Remaining limitation:**
- **What they said, in their words:**
