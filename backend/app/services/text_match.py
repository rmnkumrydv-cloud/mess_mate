"""Deterministic reading of student text. No LLM here.

Three decisions are too important to leave to a model, so they are plain word
matching that can be read, tested and explained:
  1. Did the student clearly say yes or no to a pending draft?
  2. Does a complaint mention something unsafe (so it must be high priority)?
  3. Did the student actually name a meal, or did the model guess one?
"""

import re
import unicodedata
from typing import Literal

# Split on spaces and punctuation. Python's \w is not safe for Hindi: it treats
# vowel signs (the matras in "कीड़ा") as non-word characters and cuts words apart.
_SEPARATORS = re.compile(r"[\s,.!?।;:'’‘\"“”()\[\]{}/\\|\-–—_*]+")


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text).casefold()
    # "don't" and "that's" should stay one word.
    text = text.replace("'", "").replace("’", "")
    return [t for t in _SEPARATORS.split(text) if t]


def _words(text: str) -> frozenset[str]:
    return frozenset(tokenize(text))


# --- 1. Yes / no -----------------------------------------------------------

_YES = _words(
    "yes yeah yep yup ya sure ok okay correct right confirm confirmed "
    "haan han haa haanji hanji ji jee theek thik sahi bilkul "
    "हाँ हां हा जी ठीक सही बिल्कुल बिलकुल ओके यस कन्फर्म"
)
_NO = _words(
    "no nope nah not never cancel stop dont nahi nahin nai mat na "
    "नहीं नही मत ना न रद्द कैंसल कैंसिल छोड़ो"
)
# Words that carry no yes/no meaning of their own in this context.
_NEUTRAL = _words(
    "please it the my a an this that complaint suggestion do go ahead thats is i want "
    "to now file register submit send save record leave and thanks thank you bhai "
    "kar karo kardo kare karen kijiye dijiye de dedo den do darj jama bhej rehne "
    "rahne ise isko isse yeh ye hai hain main mein mai meri mera shikayat sujhav "
    "कर करो करें कीजिए कीजिये दीजिए दीजिये दे दो दें है हैं इसे इसको यह ये मैं मेरी मेरा "
    "शिकायत सुझाव दर्ज जमा भेज भेजो सबमिट सेव रहने भाई धन्यवाद शुक्रिया"
)
# Phrases that mean yes or no although every single word is neutral.
_YES_PHRASES = (
    "go ahead", "do it", "submit", "send it", "file it", "save it", "register it",
    "kar do", "kardo", "karo", "kar dijiye", "kar de", "bhej do",
    "कर दो", "करो", "कर दीजिए", "कर दीजिये", "कर दें", "सबमिट", "भेज दो", "भेजो",
)  # fmt: skip
_NO_PHRASES = ("leave it", "rehne do", "rahne do", "रहने दो")

Decision = Literal["yes", "no", "unclear"]


def classify_confirmation(message: str) -> Decision:
    """Yes or no only when the whole message says nothing else.

    "Yes" is a yes. "Yes but it was dinner" is not: it carries new information, so
    it is "unclear" and goes to the LLM, which can prepare a corrected draft.
    """
    tokens = tokenize(message)
    if not tokens or len(tokens) > 12:
        return "unclear"
    if any(t not in _YES | _NO | _NEUTRAL for t in tokens):
        return "unclear"

    joined = f" {' '.join(tokens)} "
    has_yes = any(t in _YES for t in tokens)
    has_no = any(t in _NO for t in tokens) or any(f" {p} " in joined for p in _NO_PHRASES)
    if has_no:
        return "unclear" if has_yes else "no"
    if has_yes or any(f" {p} " in joined for p in _YES_PHRASES):
        return "yes"
    return "unclear"


_SKIP = _words("skip next aage agla chhodo chodo अगला अगली आगे छोड़ो स्किप नेक्स्ट")
_REPEAT = _words("repeat again dobara dubara phir fir se suno sunao दोबारा दुबारा फिर से सुनाओ रिपीट")
_STOP = _words("stop bas band khatam finish बस बंद ख़त्म खत्म स्टॉप")

KitchenIntent = Literal["yes", "no", "skip", "repeat", "stop", "other"]


def classify_kitchen(message: str) -> KitchenIntent:
    """A command only if the whole message is one. "अगला" is a command. "अगली बार नमक कम
    डालेंगे" (less salt next time) is an answer for the students."""
    tokens = tokenize(message)
    if not tokens:
        return "other"
    commands: list[tuple[KitchenIntent, frozenset[str]]] = [
        ("skip", _SKIP),
        ("repeat", _REPEAT),
        ("stop", _STOP),
    ]
    for intent, words in commands:
        if any(t in words for t in tokens) and all(t in words | _NEUTRAL for t in tokens):
            return intent
    decision = classify_confirmation(message)
    return "other" if decision == "unclear" else decision


# --- 2. Food-safety words --------------------------------------------------

_UNSAFE = _words(
    "insect insects bug bugs worm worms maggot maggots cockroach cockroaches fly flies "
    "ant ants lizard rat rats mouse hair hairs fungus fungal mould mouldy mold moldy "
    "rotten stale spoiled spoilt expired contaminated contamination poisoning poisoned "
    "glass plastic metal nail stone stones blood vomit vomiting vomited diarrhoea "
    "diarrhea sick ill dirty filthy unhygienic undercooked raw "
    "keeda keede keeda kida kide makkhi cockroach tilchatta chipkali chhipkali chuha "
    "baal fafund phaphund sadi sada sade basi baasi ganda gandi gande kaanch kanch "
    "kankad patthar ulti dast beemar bimar kaccha kachha "
    "कीड़ा कीड़े कीड़ी मक्खी मक्खियाँ चींटी चींटियाँ कॉकरोच तिलचट्टा छिपकली चूहा चूहे बाल "
    "फफूंद फफूँद सड़ा सड़ी सड़े सड़ा बासी गंदा गंदी गंदे गन्दा गन्दी काँच कांच प्लास्टिक कंकड़ पत्थर "
    "उल्टी दस्त बीमार कच्चा कच्ची कच्चे खून"
)


def mentions_food_safety(text: str) -> bool:
    return any(t in _UNSAFE for t in tokenize(text))


# --- 3. Meal words ---------------------------------------------------------

_MEAL_WORDS = _words(
    "breakfast lunch dinner supper morning afternoon evening night tonight "
    "nashta naashta nashte subah dopahar dopaher raat shaam sham "
    "नाश्ता नाश्ते ब्रेकफास्ट ब्रेकफ़ास्ट लंच डिनर सुबह दोपहर रात शाम"
)


def mentions_meal(text: str) -> bool:
    return any(t in _MEAL_WORDS for t in tokenize(text))


# --- Language and ticket codes ---------------------------------------------


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


# What Hindi speech recognition writes when someone reads a code aloud.
_SPOKEN = {
    "ए": "A", "एफ": "F", "एच": "H", "के": "K", "आर": "R", "एक्स": "X", "वाई": "Y", "एम": "M",
    "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "nine": "9",
    "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "पाँच": "5", "छह": "6", "छः": "6",
    "सात": "7", "नौ": "9", "एमएम": "MM",
}  # fmt: skip
_HINDI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize_ticket_code(raw: str) -> str:
    """Turn 'mm 4 k 7 r 2 x', 'MM4K7R2X' or 'एमएम 4 के 7 आर 2 एक्स' into 'MM-4K7R2X'."""
    text = raw.translate(_HINDI_DIGITS)
    joined = "".join(_SPOKEN.get(t, t) for t in tokenize(text)).upper()
    joined = re.sub(r"[^A-Z0-9]", "", joined)
    return f"MM-{joined.removeprefix('MM')}"  # no code body contains an M
