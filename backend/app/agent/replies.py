"""Fixed sentences for the moments that must be exactly right.

The read-back, the "submitted" message and the "cancelled" message are written here
from stored data, not by the LLM. What the student agrees to is word for word what is
saved, and "submitted" can only be said by code that has just submitted something.
"""

from datetime import date, timedelta

from app.config import local_today
from app.models.enums import DraftKind, Priority
from app.models.tables import Complaint, Draft, Praise, Suggestion

CATEGORY = {
    "en": {
        "food_quality": "food quality",
        "contamination": "food contamination",
        "hygiene": "hygiene",
        "quantity": "quantity",
        "timing": "timing",
        "staff_behaviour": "staff behaviour",
        "other": "general",
    },
    "hi": {
        "food_quality": "खाने की क्वालिटी",
        "contamination": "खाने में गंदगी या मिलावट",
        "hygiene": "साफ़-सफ़ाई",
        "quantity": "खाने की मात्रा",
        "timing": "समय",
        "staff_behaviour": "स्टाफ़ के व्यवहार",
        "other": "सामान्य",
    },
}
MEAL = {
    "en": {"breakfast": "breakfast", "lunch": "lunch", "dinner": "dinner"},
    "hi": {"breakfast": "नाश्ता", "lunch": "लंच", "dinner": "डिनर"},
}
STATUS = {
    "en": {
        "new": "new",
        "acknowledged": "acknowledged",
        "in_progress": "in progress",
        "resolved": "resolved",
    },
    "hi": {
        "new": "नई है, अभी देखी नहीं गई",
        "acknowledged": "देख ली गई है",
        "in_progress": "पर काम चल रहा है",
        "resolved": "हल हो गई है",
    },
}


def day_name(value: date, lang: str) -> str:
    today = local_today()
    if value == today:
        return "today" if lang == "en" else "आज"
    if value == today - timedelta(days=1):
        return "yesterday" if lang == "en" else "कल"
    return f"{value.day}/{value.month}/{value.year}"


def confirm_draft(draft: Draft, lang: str, similar_ticket: str | None = None) -> str:
    """The question whose answer decides whether anything is saved."""
    if draft.kind == DraftKind.SUGGESTION:
        text = draft.payload["suggestion"]
        if lang == "hi":
            return f"आपका सुझाव है: “{text}”। क्या इसे जमा कर दूँ?"
        return f"Your suggestion is: “{text}”. Should I submit it?"

    if draft.kind == DraftKind.PRAISE:
        dish, words = draft.payload["dish"], draft.payload["words"]
        if lang == "hi":
            about = f"{dish} के लिए " if dish else ""
            return f"मैं रसोई को {about}आपकी यह तारीफ़ भेजूँगा: “{words}”। क्या भेज दूँ?"
        about = f" about the {dish}" if dish else ""
        return f"I will tell the kitchen{about}: “{words}”. Should I send it?"

    p = draft.payload
    day = day_name(date.fromisoformat(p["incident_date"]), lang)
    category = CATEGORY[lang][p["category"]]
    if lang == "hi":
        when = f"{day} का {MEAL['hi'][p['meal_type']]}" if p["meal_type"] else day
        about = f"{p['dish']}, {category}" if p.get("dish") else category
        text = f"मैंने यह शिकायत लिखी है: “{p['description']}”। कब: {when}। किस बारे में: {about}। "
        if similar_ticket:
            return text + f"आपकी शिकायत {similar_ticket} इसी बारे में पहले से खुली है। क्या एक और जमा कर दूँ?"
        return text + "क्या इसे जमा कर दूँ?"
    when = f"{MEAL['en'][p['meal_type']]} {day}" if p["meal_type"] else day
    about = f" about {p['dish']}" if p.get("dish") else ""
    text = f"I have a {category} complaint{about} for {when}: “{p['description']}”. "
    if similar_ticket:
        return text + f"You already have {similar_ticket} open about this. Should I submit another one?"
    return text + "Should I submit it?"


# Every way a reply can end when it is waiting for a yes. See Agent._was_just_asked.
QUESTIONS = (
    "Should I submit it?",
    "Should I submit another one?",
    "Should I send it?",
    "क्या भेज दूँ?",
    "क्या इसे जमा कर दूँ?",
    "क्या जमा कर दूँ?",
    "क्या एक और जमा कर दूँ?",
)


def draft_reminder(draft: Draft, lang: str) -> str:
    if draft.kind == DraftKind.PRAISE:
        if lang == "hi":
            return "आपकी तारीफ़ अभी रसोई तक नहीं गई है। क्या भेज दूँ?"
        return "Your thanks have not gone to the kitchen yet. Should I send it?"
    if lang == "hi":
        if draft.kind == DraftKind.COMPLAINT:
            return "आपकी शिकायत अभी जमा नहीं हुई है। क्या जमा कर दूँ?"
        return "आपका सुझाव अभी जमा नहीं हुआ है। क्या जमा कर दूँ?"
    return f"Your {draft.kind} is not submitted yet. Should I submit it?"


def committed(record: Complaint | Suggestion | Praise, lang: str, others: int = 0) -> str:
    if isinstance(record, Praise):
        if lang == "hi":
            return "शाबाश पहुँच गई। रसोई में शिकायतों से पहले यही सुनाया जाएगा।"
        return "Done. The kitchen will hear it in their next briefing, before the complaints."
    if isinstance(record, Suggestion):
        if lang == "hi":
            return "आपका सुझाव सेव हो गया है। मेस कमेटी इसे देख सकती है, पर इसे लागू करने का वादा मैं नहीं कर सकता।"
        return (
            "Your suggestion is saved. The mess committee can read it, "
            "but I can't promise it will happen."
        )
    high = record.priority == Priority.HIGH
    if lang == "hi":
        text = f"आपकी शिकायत जमा हो गई है। टिकट आईडी है {record.ticket_code}।"
        if others:
            text += f" {others} और {'व्यक्ति' if others == 1 else 'लोगों'} ने भी यही बताया है।"
        if high:
            text += " यह हाई प्रायोरिटी है। मैं किसी को अलर्ट नहीं भेजता, इसलिए मेस स्टाफ़ को अभी खुद भी बता दें।"
        return text
    text = f"Your complaint is submitted. Your ticket ID is {record.ticket_code}."
    if others:
        text += f" {others} other {'person has' if others == 1 else 'people have'} reported this too."
    if high:
        text += (
            " It is marked high priority. I can't alert anyone directly, "
            "so please tell the mess staff in person now too."
        )
    return text


def cancelled(kind: str, lang: str) -> str:
    if lang == "hi":
        return "ठीक है, कुछ भी जमा नहीं किया गया।"
    if kind == DraftKind.PRAISE:
        return "Okay, I did not send it. Nothing was saved."
    return f"Okay, I did not submit the {kind}. Nothing was saved."


def already_answered(lang: str) -> str:
    if lang == "hi":
        return "इसका जवाब पहले ही मिल चुका है। दोबारा कुछ जमा नहीं किया गया।"
    return "That was already answered. I did not submit anything twice."


def not_understood(lang: str) -> str:
    if lang == "hi":
        return "माफ़ कीजिए, मैं यह समझ नहीं पाया। कुछ भी जमा नहीं हुआ है। क्या आप दूसरे शब्दों में बता सकते हैं?"
    return "Sorry, I could not work that out, and nothing was submitted. Could you say it another way?"


def not_submitted(lang: str) -> str:
    """Replaces an LLM reply that claims a success which did not happen."""
    if lang == "hi":
        return "अभी कुछ भी जमा नहीं हुआ है। कृपया बताइए कि क्या समस्या थी और किस समय के खाने में थी।"
    return "Nothing has been submitted yet. Please tell me what was wrong and at which meal."


def from_tool_result(action: str, data: dict, lang: str) -> str:
    """Plain wording of a lookup, used if the LLM fails after the tool has succeeded."""
    if action == "menu_found":
        parts = []
        for meal in data["meals"]:
            items = ", ".join(meal["items"])
            name = MEAL[lang][meal["meal_type"]].capitalize()
            parts.append(f"{name}: {items}" + ("।" if lang == "hi" else "."))
        return " ".join(parts)
    if action == "menu_unavailable":
        return "यह मेन्यू अभी अपडेट नहीं हुआ है।" if lang == "hi" else "That menu has not been updated yet."
    if action == "complaint_status":
        status = STATUS[lang][data["status"]]
        if lang == "hi":
            text = f"शिकायत {data['ticket_code']} {status}।"
            return text + (f" मेस का नोट: {data['admin_note']}" if data["admin_note"] else "")
        text = f"Complaint {data['ticket_code']} is {status}."
        return text + (f" Note from the mess: {data['admin_note']}" if data["admin_note"] else "")
    if action == "complaint_not_found":
        return (
            "इस टिकट आईडी की कोई शिकायत नहीं मिली। कृपया आईडी जाँच लें।"
            if lang == "hi"
            else "I could not find a complaint with that ticket ID. Please check the code."
        )
    raise ValueError(f"No wording for {action}")
