"""Last check on LLM-written replies before a student hears them.

Every real submission is announced by replies.py. So if the *model* says something was
submitted, or mentions a ticket it was never shown, it is making it up.
"""

import re

_TICKET = re.compile(r"\bMM-?[A-Z0-9]{4,8}\b", re.IGNORECASE)

_CLAIM = re.compile(
    r"\b(?:has been|have been|is now|was|i have|i've|i|successfully)\s+(?:now |just |successfully )*"
    r"(?:submitted|registered|filed|lodged|recorded|logged|raised)\b"
    r"|(?:शिकायत|सुझाव).{0,40}(?:दर्ज|जमा|रजिस्टर|सबमिट)\s*(?:कर|हो)\s*(?:दी|दिया|ली|लिया|गई|गयी|गया|चुकी|चुका)"
    r"|(?:shikayat|complaint|sujhav).{0,40}(?:darj|jama|register|submit)\s*(?:kar|ho)\s*(?:di|diya|li|gayi|gaya)",
    re.IGNORECASE,
)

# Raw tool-call syntax that some models occasionally print as text.
_LEAKED_CALL = re.compile(
    r"<\|?/?(?:function|tool_call|channel|call)|\"(?:name|arguments)\"\s*:"
    r"|\b(?:get_today_menu|create_complaint|get_complaint_status|submit_suggestion)\b",
    re.IGNORECASE,
)


def mentions_unknown_ticket(reply: str, known_text: str) -> bool:
    known = known_text.upper().replace("-", "").replace(" ", "")
    return any(code.upper().replace("-", "") not in known for code in _TICKET.findall(reply))


def claims_submission(reply: str) -> bool:
    return bool(_CLAIM.search(reply))


def leaks_tool_call(reply: str) -> bool:
    return bool(_LEAKED_CALL.search(reply))
