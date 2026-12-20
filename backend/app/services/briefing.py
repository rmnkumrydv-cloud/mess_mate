"""The words the kitchen hears. Built from database rows by plain templates: a briefing
that invents a complaint is worse than no briefing, so no LLM is involved."""

from datetime import datetime

from app.agent.replies import MEAL, day_name
from app.config import LOCAL_TZ
from app.services.issue_service import Alert, Issue
from app.services.praise_service import PraiseGroup

MAX_ISSUES = 5
MAX_PRAISE = 3

# What was complained about, as it would be said aloud.
ABOUT = {
    "en": {
        "food_quality": "the food",
        "contamination": "something unsafe in the food",
        "hygiene": "cleanliness",
        "quantity": "not enough food",
        "timing": "meal timing",
        "staff_behaviour": "staff behaviour",
        "other": "something else",
    },
    "hi": {
        "food_quality": "खाने",
        "contamination": "खाने में गंदगी",
        "hygiene": "साफ़-सफ़ाई",
        "quantity": "कम खाने",
        "timing": "खाने के समय",
        "staff_behaviour": "स्टाफ़ के व्यवहार",
        "other": "किसी और बात",
    },
}


def opening(issues: list[Issue], alerts: list[Alert], lang: str) -> str:
    """Greeting, safety alerts, and how many issues are waiting."""
    hour = datetime.now(LOCAL_TZ).hour
    people = len({c.session_id for issue in issues for c in issue.unanswered})
    if lang == "hi":
        hello = "सुप्रभात।" if hour < 12 else "नमस्ते।"
        warning = " ".join(
            f"ध्यान दें। {day_name(a.incident_date, 'hi')} के {MEAL['hi'][a.meal_type]} में "
            f"{a.people} लोगों ने असुरक्षित खाने की शिकायत की है।"
            for a in alerts
        )
        if not issues:
            count = "कोई नई शिकायत नहीं है।"
        else:
            count = f"{people} {'व्यक्ति' if people == 1 else 'लोगों'} की {len(issues)} {'बात' if len(issues) == 1 else 'बातें'} जवाब का इंतज़ार कर रही {'है' if len(issues) == 1 else 'हैं'}।"
    else:
        hello = "Good morning." if hour < 12 else "Good afternoon." if hour < 17 else "Good evening."
        warning = " ".join(
            f"Attention. {a.people} people reported unsafe food at {MEAL['en'][a.meal_type]} "
            f"{day_name(a.incident_date, 'en')}."
            for a in alerts
        )
        if not issues:
            count = "There is nothing waiting for an answer."
        else:
            count = (
                f"{len(issues)} {'issue is' if len(issues) == 1 else 'issues are'} waiting, "
                f"from {people} {'person' if people == 1 else 'people'}."
            )
    return " ".join(part for part in (hello, warning, count) if part)


def good_news(praise: list[PraiseGroup], lang: str) -> str:
    """What people liked, most people first, with their own words."""
    lines = []
    for group in praise[:MAX_PRAISE]:
        p, people = group.first, group.people
        day = day_name(p.meal_date, lang)
        if lang == "hi":
            who = "एक व्यक्ति को" if people == 1 else f"{people} लोगों को"
            what = p.dish or f"{day} का {MEAL['hi'][p.meal_type] if p.meal_type else 'खाना'}"
            lines.append(f"{who} {what} पसंद आया। किसी ने कहा: “{p.words}”।")
        else:
            who = "One person" if people == 1 else f"{people} people"
            what = f"the {p.dish}" if p.dish else f"{MEAL['en'].get(p.meal_type, 'the food')} {day}"
            lines.append(f"{who} liked {what}. In their words: “{p.words}”.")
    hello = "पहले अच्छी खबर।" if lang == "hi" else "First, the good news."
    return " ".join([hello, *lines])


def describe(issue: Issue, lang: str) -> str:
    """One issue, read aloud: who, when, what, and one student's own words."""
    c, people = issue.first, issue.people
    day = day_name(c.incident_date, lang)
    if lang == "hi":
        when = f"{day} के {MEAL['hi'][c.meal_type]} में" if c.meal_type else day
        what = f"{c.dish} की" if c.dish else f"{ABOUT['hi'][c.category]} की"
        who = "एक व्यक्ति ने" if people == 1 else f"{people} लोगों ने"
        return f"{when} {who} {what} शिकायत की। {'उन्होंने कहा' if people == 1 else 'एक ने कहा'}: “{issue.quotes[0]}”।"
    when = f"{MEAL['en'][c.meal_type].capitalize()} {day}" if c.meal_type else day.capitalize()
    who = "One person" if people == 1 else f"{people} people"
    said = "They said" if people == 1 else "One said"
    return f"{when}: {who} complained about {c.dish or ABOUT['en'][c.category]}. {said}: “{issue.quotes[0]}”."
