"""Drives the real site in a real browser, against the real backend and a temporary
database. Two things are replaced: Groq (stub_groq.py) and the browser's speech
engines, because an automated browser has no microphone or voices.

Setup:  pip install pytest playwright && playwright install chromium
        cd frontend && npm install && npm run build
Run:    pytest e2e
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "e2e" / "screenshots"
SITE = "http://localhost:8100"
TOKEN = "e2e-token"

# Stand-ins for the speech engines. Tests drive them through window.__speech.
FAKE_SPEECH = """
window.__speech = { spoken: [], mic: null, voices: [{lang:'hi-IN',name:'h'},{lang:'en-IN',name:'e'}] };
class FakeRecognition {
  start() { window.__speech.mic = this; }
  stop() { window.__speech.mic = null; this.onend?.(); }
  abort() { this.aborted = true; this.onerror?.({error:'aborted'}); this.onend?.(); window.__speech.mic = null; }
}
window.SpeechRecognition = window.webkitSpeechRecognition = FakeRecognition;
window.__hear = (text) => window.__speech.mic.onresult({results:[Object.assign([{transcript:text}],{isFinal:true})]});
window.__micFail = (error) => { const m = window.__speech.mic; window.__speech.mic = null; m.onerror({error}); m.onend(); };
window.SpeechSynthesisUtterance = class { constructor(t){ this.text = t; } };
Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: {
  getVoices: () => window.__speech.voices,
  cancel: () => { window.__speech.queue = []; },
  queue: [],
  speak: (u) => { window.__speech.spoken.push({text:u.text, lang:u.lang}); u.onstart?.();
                  if (window.__holdVoice) return void (window.__speech.saying = u);
                  setTimeout(() => u.onend?.(), 30); },
}});
"""


def wait_for(url):
    for _ in range(100):
        try:
            return urllib.request.urlopen(url, timeout=1).read()
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"{url} did not start")


@pytest.fixture(scope="session", autouse=True)
def servers(tmp_path_factory):
    assert (ROOT / "frontend/dist/index.html").exists(), "Run `npm run build` in frontend first"
    SHOTS.mkdir(exist_ok=True)
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{tmp_path_factory.mktemp('db') / 'e2e.db'}",
        "ADMIN_TOKEN": TOKEN,
        "GROQ_API_KEY": "stub",
        "GROQ_BASE_URL": "http://127.0.0.1:9100",
        "NO_PROXY": "127.0.0.1,localhost",
    }
    backend = ROOT / "backend"
    subprocess.run([sys.executable, "-m", "app.seed"], cwd=backend, env=env, check=True)
    stub = subprocess.Popen([sys.executable, str(ROOT / "e2e/stub_groq.py")])
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8100", "--log-level", "warning"],
        cwd=backend,
        env=env,
    )
    wait_for(f"{SITE}/api/health")
    yield
    api.terminate()
    stub.terminate()


def stub_fails_with(status: int):
    request = urllib.request.Request(f"http://127.0.0.1:9100/fail/{status}", method="POST", data=b"")
    urllib.request.urlopen(request)


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        # A fake mic that beeps, so the bowl has real sound to react to.
        browser = p.chromium.launch(
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
        )
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser):
    contexts = []

    def open_(path="/", width=390, height=844, speech=True, before=None, hands_free=False) -> Page:
        context = browser.new_context(viewport={"width": width, "height": height}, locale="en-IN")
        contexts.append(context)
        page = context.new_page()
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        # Most tests send one message at a time. The conversation has its own tests.
        page.add_init_script(f"localStorage.setItem('messmate.handsfree', '{str(hands_free).lower()}')")
        if speech:
            page.add_init_script(FAKE_SPEECH)
        if before:
            page.add_init_script(before)
        page.goto(SITE + path)
        return page

    yield open_
    stub_fails_with(0)
    for context in contexts:
        for page in context.pages:
            assert page.problems == []
        context.close()


def say(page: Page, text: str, language="en"):
    """Speak, check the words in the box, then press send."""
    start, stop, send = (
        ("Start speaking", "Stop listening", "Send")
        if language == "en"
        else ("बोलना शुरू करें", "सुनना बंद करें", "भेजें")
    )
    page.get_by_role("button", name=start).click()
    page.evaluate("text => window.__hear(text)", text)
    page.get_by_role("button", name=stop).click()
    expect(page.get_by_role("textbox")).to_have_value(text)
    page.get_by_role("button", name=send, exact=True).click()


def type_message(page: Page, text: str):
    if page.get_by_role("textbox").count() == 0:
        page.get_by_role("button", name="Type", exact=True).locator("visible=true").click()
    page.get_by_role("textbox").fill(text)
    page.get_by_role("textbox").press("Enter")


def log(page: Page):
    return page.get_by_role("log")


def login(page: Page):
    page.get_by_label("Admin token").fill(TOKEN)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("button", name="Sign out")).to_be_visible()


def open_tab(page: Page, name: str):
    page.get_by_role("navigation").get_by_role("button", name=name).click()


def ticket_code(page: Page) -> str:
    return page.get_by_label("Complaint ticket").last.locator("p").first.inner_text()


# --- The main story ---


def test_spoken_complaint_reaches_the_admin_and_back(open_page):
    student = open_page()
    student.screenshot(path=SHOTS / "student-start.png")
    say(student, "The food was very salty today")
    expect(log(student)).to_contain_text("Which meal was this")
    say(student, "Lunch")
    expect(log(student)).to_contain_text("Should I submit it?")
    expect(student.get_by_label("Complaint ticket")).to_have_count(0)
    expect(student.get_by_role("button", name="Submit", exact=True)).to_be_in_viewport(ratio=1)
    student.screenshot(path=SHOTS / "student-draft.png")
    say(student, "Yes")
    expect(student.get_by_role("button", name="Check status again")).to_be_in_viewport(ratio=1)
    student.screenshot(path=SHOTS / "student-ticket.png")
    code = ticket_code(student)

    spoken = " ".join(s["text"] for s in student.evaluate("window.__speech.spoken"))
    assert f"M M, {', '.join(code[3:])}" in spoken, "the code is read character by character"

    admin = open_page("/admin", width=1280, height=850)
    login(admin)
    open_tab(admin, "Complaints")
    admin.screenshot(path=SHOTS / "admin-complaints.png")
    admin.get_by_role("button", name=code).click()
    expect(admin.get_by_role("dialog")).to_contain_text("The food was very salty")
    admin.get_by_label("Status").select_option("in_progress")
    admin.get_by_label("Note the student can read").fill("Spoke to the cook about salt.")
    admin.screenshot(path=SHOTS / "admin-complaint.png")
    admin.get_by_role("button", name="Save changes").click()
    expect(admin.get_by_role("row").filter(has_text=code)).to_contain_text("In progress")

    student.get_by_role("button", name="Check status again").click()
    expect(student.get_by_label("Complaint ticket")).to_contain_text("In progress")
    expect(student.get_by_label("Complaint ticket").last).to_contain_text("Spoke to the cook")


def test_hindi_complaint_is_high_priority(open_page):
    page = open_page()
    page.get_by_role("button", name="हिन्दी").click()
    page.screenshot(path=SHOTS / "student-start-hindi.png")
    say(page, "डिनर की दाल में कीड़ा था", "hi")
    expect(log(page)).to_contain_text("क्या इसे जमा कर दूँ?")
    say(page, "हाँ", "hi")
    expect(page.get_by_label("शिकायत का टिकट")).to_contain_text("हाई")
    page.screenshot(path=SHOTS / "student-ticket-hindi.png")
    assert {s["lang"] for s in page.evaluate("window.__speech.spoken")} == {"hi-IN"}


def test_menu_change_reaches_the_student(open_page):
    student = open_page()
    student.get_by_role("button", name="Today’s menu").click()
    expect(student.get_by_role("region", name="Menu")).to_contain_text("Demo data")
    student.screenshot(path=SHOTS / "student-menu.png")

    admin = open_page("/admin", width=1280, height=850)
    login(admin)
    open_tab(admin, "Menus")
    admin.get_by_role("button", name="Dinner").click()
    while admin.get_by_role("button", name="Remove").count():
        admin.get_by_role("button", name="Remove").first.click()
    admin.get_by_label("Food item").fill("Veg biryani")
    admin.get_by_role("button", name="Add item").click()
    admin.get_by_role("button", name="Save dinner").click()
    expect(admin.get_by_role("status")).to_contain_text("Students see it now")
    admin.screenshot(path=SHOTS / "admin-menu.png")

    say(student, "What's for dinner?")
    expect(log(student)).to_contain_text("there is Veg biryani")
    admin.reload()
    open_tab(admin, "Menus")
    expect(admin.get_by_role("region", name="Menu", exact=True)).to_contain_text("Veg biryani")


def test_suggestion_and_review(open_page):
    student = open_page()
    type_message(student, "Can we have fruit at breakfast?")
    student.get_by_role("button", name="Submit", exact=True).click()
    expect(log(student)).to_contain_text("can't promise")

    admin = open_page("/admin", width=1280, height=850)
    login(admin)
    open_tab(admin, "Suggestions")
    row = admin.get_by_role("listitem").filter(has_text="Serve fruit at breakfast").first
    row.get_by_role("button", name="Mark as reviewed").click()
    expect(row).to_contain_text("Reviewed")
    admin.screenshot(path=SHOTS / "admin-suggestions.png")


def test_cancel_and_track(open_page):
    page = open_page()
    type_message(page, "lunch was salty")
    page.get_by_role("button", name="Don’t submit").click()
    expect(log(page)).to_contain_text("Nothing was saved")

    type_message(page, "There was an insect in the dal at dinner")
    page.get_by_role("button", name="Submit", exact=True).click()
    expect(page.get_by_label("Complaint ticket")).to_contain_text("High")
    code = ticket_code(page)

    page.get_by_role("button", name="Track a complaint").click()
    page.get_by_label("Ticket ID").fill("MM-222222")
    page.get_by_role("button", name="Find").click()
    expect(page.get_by_role("alert")).to_contain_text("No complaint has that ID")
    page.screenshot(path=SHOTS / "student-track.png")
    page.get_by_role("button", name=code).click()  # saved on this device
    expect(page.get_by_label("Complaint ticket")).to_have_count(2)


# --- Voice states and failures ---


def test_voice_states(open_page):
    page = open_page(before="window.__holdVoice = true")
    dock = page.locator("[data-phase]")
    expect(dock).to_have_attribute("data-phase", "idle")
    page.get_by_role("button", name="Start speaking").click()
    expect(dock).to_have_attribute("data-phase", "listening")
    page.evaluate("window.__hear('hello')")
    expect(page.get_by_test_id("live-words")).to_have_text("hello")
    page.screenshot(path=SHOTS / "student-listening.png")
    page.get_by_role("button", name="Stop listening").click()
    expect(page.get_by_text("Check the text")).to_be_visible()
    expect(log(page)).to_have_count(0)  # nothing was sent

    page.get_by_role("textbox").fill("what's for lunch")  # the transcript can be corrected
    page.get_by_role("button", name="Send", exact=True).click()
    expect(dock).to_have_attribute("data-phase", "speaking")
    page.get_by_role("button", name="Stop speaking").click()
    expect(dock).to_have_attribute("data-phase", "idle")


@pytest.mark.parametrize(
    "error,words",
    [
        ("not-allowed", "The mic is blocked"),
        ("no-speech", "Didn’t hear anything"),
        ("audio-capture", "No microphone"),
        ("network", "needs internet"),
        ("bad-grammar", "stopped unexpectedly"),
    ],
)
def test_mic_errors(open_page, error, words):
    page = open_page()
    page.get_by_role("button", name="Start speaking").click()
    page.evaluate("error => window.__micFail(error)", error)
    expect(page.get_by_role("alert")).to_contain_text(words)
    expect(page.locator("[data-phase]")).to_have_attribute("data-phase", "error")


def test_empty_recognition(open_page):
    page = open_page()
    page.get_by_role("button", name="Start speaking").click()
    page.get_by_role("button", name="Stop listening").click()
    expect(page.get_by_role("alert")).to_contain_text("Didn’t hear anything")


def test_mic_closes_when_the_page_is_hidden(open_page):
    page = open_page()
    page.get_by_role("button", name="Start speaking").click()
    page.evaluate(
        "Object.defineProperty(document,'hidden',{value:true});"
        "document.dispatchEvent(new Event('visibilitychange'))"
    )
    assert page.evaluate("window.__speech.mic") is None
    expect(page.locator("[data-phase]")).to_have_attribute("data-phase", "idle")


def test_typing_works_without_any_speech_support(open_page):
    page = open_page(
        before="delete window.SpeechRecognition; delete window.webkitSpeechRecognition;"
        "delete window.speechSynthesis; delete Window.prototype.speechSynthesis;"
    )
    page.get_by_role("button", name="Start speaking").click()
    expect(page.get_by_role("alert")).to_contain_text("This browser can’t listen")
    type_message(page, "hello")
    expect(log(page)).to_contain_text("I can help with the menu")


def test_missing_hindi_voice_is_explained(open_page):
    page = open_page(before="window.__speech.voices = [{lang:'en-US',name:'e'}]")
    page.get_by_role("button", name="हिन्दी").click()
    page.get_by_role("button", name="समस्या बताएँ").click()
    expect(page.get_by_role("alert")).to_contain_text("आवाज़ नहीं है")


@pytest.mark.parametrize("status,words", [(429, "Too many requests"), (503, "not available")])
def test_provider_failure_then_retry(open_page, status, words):
    page = open_page()
    stub_fails_with(status)
    type_message(page, "lunch was salty")
    expect(page.get_by_role("alert")).to_contain_text(words)
    page.screenshot(path=SHOTS / f"student-error-{status}.png")
    stub_fails_with(0)
    page.get_by_role("button", name="Try again").click()
    expect(log(page)).to_contain_text("Should I submit it?")
    expect(page.get_by_role("alert")).to_have_count(0)


def test_lost_response_to_yes_does_not_duplicate(open_page):
    """The server saves the complaint but its answer never reaches the phone."""
    page = open_page()
    type_message(page, "dinner was salty")
    expect(log(page)).to_contain_text("Should I submit it?")

    def lose_response(route):
        route.fetch()  # the request does reach the server
        route.abort()

    page.route("**/api/chat", lose_response)
    page.get_by_role("button", name="Submit", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Can’t reach MessMate")
    page.unroute("**/api/chat")

    admin = open_page("/admin")
    login(admin)
    open_tab(admin, "Complaints")
    count = admin.get_by_role("button", name="All complaints").inner_text()
    page.get_by_role("button", name="Try again").click()
    expect(page.get_by_label("Complaint ticket")).to_be_visible()
    admin.get_by_role("button", name="Refresh").click()
    expect(admin.get_by_role("button", name=ticket_code(page))).to_be_visible()
    assert admin.get_by_role("button", name="All complaints").inner_text() == count


def test_conversation_survives_a_reload(open_page):
    page = open_page()
    type_message(page, "breakfast was salty")
    expect(log(page)).to_contain_text("Should I submit it?")
    page.reload()
    page.get_by_role("button", name="Submit", exact=True).click()
    expect(page.get_by_label("Complaint ticket")).to_be_visible()


# --- Hands-free conversation ---


def talk(page: Page, text: str, start=False):
    """Say something in a conversation. Only the very first turn needs a press."""
    if start:
        page.get_by_role("button", name="Start speaking").click()
    page.wait_for_function("window.__speech.mic !== null")
    page.evaluate("text => window.__hear(text)", text)
    page.evaluate("window.__speech.mic.stop()")  # the browser noticing silence


def test_whole_complaint_with_one_press(open_page):
    page = open_page(hands_free=True)
    dock = page.locator("[data-phase]")
    talk(page, "The food was very salty today", start=True)
    expect(dock).to_have_attribute("data-phase", "sending")
    page.screenshot(path=SHOTS / "talk-sending.png")
    expect(log(page)).to_contain_text("Which meal was this")
    talk(page, "Lunch")
    expect(log(page)).to_contain_text("Should I submit it?")
    talk(page, "Yes")
    expect(page.get_by_label("Complaint ticket")).to_be_visible()

    # Two silences in a row end it, and the mic stays closed.
    for _ in range(2):
        page.wait_for_function("window.__speech.mic !== null")
        page.evaluate("window.__speech.mic.stop()")
    expect(page.get_by_role("alert")).to_contain_text("I stopped listening")
    page.wait_for_timeout(500)
    assert page.evaluate("window.__speech.mic") is None


def test_misheard_words_can_be_fixed_before_they_are_sent(open_page):
    page = open_page(hands_free=True)
    talk(page, "The fruit was very salty", start=True)
    page.get_by_role("button", name="Fix it").click()
    page.wait_for_timeout(2500)  # longer than the pause before sending
    expect(log(page)).to_have_count(0)
    page.get_by_role("textbox").fill("lunch was very salty")
    page.get_by_role("textbox").press("Enter")
    expect(log(page)).to_contain_text("Should I submit it?")
    talk(page, "no")  # the conversation carries on by voice
    expect(log(page)).to_contain_text("Nothing was saved")


def test_cutting_in_and_ending(open_page):
    page = open_page(hands_free=True, before="window.__holdVoice = true")
    dock = page.locator("[data-phase]")
    page.get_by_role("button", name="Report a problem").click()
    expect(dock).to_have_attribute("data-phase", "speaking")
    assert page.evaluate("window.__speech.mic") is None, "the mic is closed while MessMate talks"
    page.get_by_role("button", name="Start speaking").click()  # cut in
    expect(dock).to_have_attribute("data-phase", "listening")
    page.get_by_role("button", name="End", exact=True).locator("visible=true").click()
    expect(dock).to_have_attribute("data-talking", "false")
    assert page.evaluate("window.__speech.mic") is None


def test_pressing_submit_while_the_mic_is_open(open_page):
    page = open_page(hands_free=True)
    talk(page, "dinner was very salty", start=True)
    page.wait_for_function("window.__speech.mic !== null")
    page.get_by_role("button", name="Submit", exact=True).click()
    expect(page.get_by_label("Complaint ticket")).to_be_visible()


def test_failure_ends_the_conversation(open_page):
    page = open_page(hands_free=True)
    stub_fails_with(503)
    talk(page, "lunch was salty", start=True)
    expect(page.get_by_role("alert")).to_contain_text("not available")
    expect(page.locator("[data-phase]")).to_have_attribute("data-talking", "false")
    assert page.evaluate("window.__speech.mic") is None


def test_reply_lights_up_as_it_is_spoken(open_page):
    page = open_page(before="window.__holdVoice = true")
    type_message(page, "hello")
    expect(log(page)).to_contain_text("I can help with the menu")
    page.evaluate("window.__speech.saying.onboundary({name:'word', charIndex: 2})")
    expect(log(page).locator("span.opacity-70").first).to_have_text(
        "help with the menu, complaints and suggestions."
    )


# --- The kitchen ---


def kitchen_says(page: Page, text: str):
    page.wait_for_function("window.__speech.mic !== null")
    page.evaluate("text => window.__hear(text)", text)
    page.evaluate("window.__speech.mic.stop()")


def file_complaint(page: Page, text: str) -> str:
    type_message(page, text)
    page.get_by_role("button", name="Submit", exact=True).click()
    expect(page.get_by_label("Complaint ticket")).to_be_visible()
    return ticket_code(page)


def test_student_to_kitchen_and_back_by_voice(open_page):
    """Nobody types: two students speak, the cook hears and answers, the students hear."""
    students = [open_page(hands_free=True), open_page(hands_free=True)]
    for page in students:
        talk(page, "There was an insect in the dal at dinner", start=True)
        expect(log(page)).to_contain_text("Should I submit it?")
        talk(page, "Yes")
        expect(page.get_by_label("Complaint ticket")).to_be_visible()
        page.get_by_role("button", name="End", exact=True).locator("visible=true").click()
    expect(students[1].get_by_label("Complaint ticket")).to_contain_text("reported this")
    students[1].wait_for_timeout(800)  # the coupon finishes printing
    students[1].screenshot(path=SHOTS / "student-others.png")

    cook = open_page("/kitchen")
    cook.get_by_label("Admin token").fill(TOKEN)
    cook.get_by_role("button", name="Sign in").click()
    cook.wait_for_timeout(400)
    cook.screenshot(path=SHOTS / "kitchen-start.png")
    cook.get_by_role("button", name="सुनाना शुरू करें").click()
    expect(cook.get_by_role("article")).to_contain_text("There was an insect in the dal")
    cook.screenshot(path=SHOTS / "kitchen-issue.png")
    kitchen_says(cook, "दाल फेंक दी है, नई बना रहे हैं")
    expect(cook.get_by_role("article")).to_contain_text("आपका जवाब")
    for page in students:  # read back, but not sent yet
        assert "दाल फेंक दी है" not in page.content()
    cook.wait_for_timeout(300)
    expect(cook.get_by_text("दाल फेंक दी है, नई बना रहे हैं").last).to_be_in_viewport(ratio=1)
    cook.screenshot(path=SHOTS / "kitchen-answer.png")
    kitchen_says(cook, "हाँ भेज दो")
    expect(cook.get_by_role("article")).not_to_contain_text("दाल फेंक दी है")

    for page in students:
        expect(log(page)).to_contain_text("The mess says: “दाल फेंक दी है, नई बना रहे हैं”", timeout=20_000)
        spoken = " ".join(s["text"] for s in page.evaluate("window.__speech.spoken"))
        assert "दाल फेंक दी है" in spoken, "the answer is read aloud"
    students[0].screenshot(path=SHOTS / "student-news.png")


def test_kitchen_commands_and_typing(open_page):
    file_complaint(open_page(), "breakfast was salty")
    cook = open_page("/kitchen")
    cook.get_by_label("Admin token").fill(TOKEN)
    cook.get_by_role("button", name="Sign in").click()
    cook.get_by_role("button", name="English").click()
    cook.get_by_role("button", name="Start the briefing").click()
    issue = cook.get_by_role("article")
    expect(issue).to_contain_text("1 of")
    kitchen_says(cook, "next")
    expect(issue).to_contain_text("2 of")
    kitchen_says(cook, "yes")  # nothing to say yes to yet
    expect(issue).to_contain_text("Tell me what to say")
    cook.get_by_role("button", name="Type instead").click()
    cook.get_by_role("textbox").fill("We will fix it tomorrow")
    cook.get_by_role("textbox").press("Enter")
    expect(issue).to_contain_text("We will fix it tomorrow")
    cook.get_by_role("button", name="Say it again").click()
    expect(issue).not_to_contain_text("We will fix it tomorrow")
    cook.wait_for_function("window.__speech.mic !== null")
    cook.get_by_role("button", name="Stop", exact=True).click()
    expect(cook.get_by_role("main")).to_contain_text("No answers were sent")
    assert cook.evaluate("window.__speech.mic") is None


def test_safety_alert_after_three_people(open_page):
    for _ in range(3):
        file_complaint(open_page(), "There was an insect in the dal at dinner")
    admin = open_page("/admin", width=1280, height=850)
    login(admin)
    expect(admin.get_by_role("alert")).to_contain_text("people reported unsafe food at dinner")
    issues = admin.get_by_role("region", name="Open issues")
    row = issues.get_by_role("listitem").filter(has_text="insect").first
    row.get_by_label("Answer for").fill("Dal thrown away, checking the store")
    admin.screenshot(path=SHOTS / "admin-issues.png")
    row.get_by_role("button", name="Answer").click()
    row.get_by_role("button", name="Mark as resolved").click()
    expect(admin.get_by_role("alert")).to_have_count(0)


# --- The thali, shabash and meal colours ---


def set_menu(meal: str, items: list[str]):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    request = urllib.request.Request(
        f"{SITE}/api/admin/menu",
        method="PUT",
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
        data=json.dumps({"menu_date": str(today), "meal_type": meal, "items": items}).encode(),
    )
    urllib.request.urlopen(request)


def at_hour(hour: int) -> str:
    """Make the page believe it is this hour at the hostel."""
    return (
        "const real = Date.prototype.toLocaleString;"
        "Date.prototype.toLocaleString = function (locale, options) {"
        f"  return locale === 'en-GB' ? '{hour:02}' : real.call(this, locale, options) }};"
    )


DINNER = ["Paneer butter masala", "Dal fry", "Roti", "Steamed rice", "Gulab jamun"]


def test_tap_a_dish_praise_it_and_the_kitchen_hears_it_first(open_page):
    set_menu("dinner", DINNER)
    student = open_page(hands_free=True, before=at_hour(20))
    student.get_by_role("button", name="Talk about Gulab jamun").click()
    expect(log(student)).to_contain_text("About the Gulab jamun at dinner today")
    expect(log(student)).to_contain_text("How was it?")
    talk(student, "It was amazing")  # the mic opened by itself
    expect(log(student)).to_contain_text("I will tell the kitchen about the Gulab jamun")
    student.screenshot(path=SHOTS / "praise-draft.png")
    expect(student.get_by_test_id("marigolds")).to_have_count(0)
    talk(student, "Yes send it")
    expect(log(student)).to_contain_text("before the complaints")
    expect(student.get_by_test_id("marigolds")).to_have_count(1)
    student.wait_for_timeout(1300)
    student.screenshot(path=SHOTS / "praise-sent.png")

    cook = open_page("/kitchen", before="window.__holdVoice = true;" + at_hour(20))
    cook.get_by_label("Admin token").fill(TOKEN)
    cook.get_by_role("button", name="Sign in").click()
    cook.get_by_role("button", name="सुनाना शुरू करें").click()
    cook.wait_for_function("window.__speech.saying")
    cook.evaluate("window.__speech.saying.onend()")  # the greeting ends
    expect(cook.get_by_role("article")).to_contain_text("शाबाश!")
    expect(cook.get_by_role("article")).to_contain_text("It was amazing")
    expect(cook.get_by_test_id("marigolds")).to_have_count(1)
    cook.wait_for_timeout(1300)
    cook.screenshot(path=SHOTS / "kitchen-praise.png")
    cook.get_by_role("button", name="अगला").click()
    expect(cook.get_by_role("article")).to_contain_text("में से 1")  # now the complaints

    cook.reload()
    cook.get_by_role("button", name="सुनाना शुरू करें").click()
    cook.wait_for_function("window.__speech.saying")
    cook.evaluate("window.__speech.saying.onend()")
    expect(cook.get_by_role("article")).to_contain_text("में से 1")  # not read out twice


def test_plate_follows_the_menu(open_page):
    set_menu("dinner", DINNER)
    page = open_page(before=at_hour(20))
    expect(page.get_by_role("heading", level=2)).to_have_text("Paneer butter masala")
    expect(page.get_by_role("button", name="Talk about")).to_have_count(4)
    page.wait_for_timeout(1500)
    page.screenshot(path=SHOTS / "thali-dinner.png")
    set_menu("dinner", ["Palak paneer", "Roti"])
    expect(page.get_by_role("heading", level=2)).to_have_text("Palak paneer", timeout=25_000)
    expect(page.get_by_role("button", name="Talk about")).to_have_count(1)


@pytest.mark.parametrize(
    "hour,meal,menu",
    [
        (8, "breakfast", ["Idli", "Sambar", "Coconut chutney", "Banana", "Filter coffee"]),
        (13, "lunch", ["Rajma", "Jeera rice", "Roti", "Cucumber salad", "Curd"]),
        (2, "dinner", DINNER),
    ],
)
def test_colours_follow_the_meal(open_page, hour, meal, menu):
    set_menu(meal, menu)
    page = open_page(before=at_hour(hour))
    expect(page.locator("html")).to_have_attribute("data-meal", meal)
    expect(page.get_by_text(f"{meal.capitalize()} today")).to_be_visible()
    page.wait_for_timeout(1500)
    page.screenshot(path=SHOTS / f"thali-{meal}.png")


# --- Admin access and layout ---


def test_wrong_admin_token(open_page):
    page = open_page("/admin")
    page.get_by_label("Admin token").fill("wrong")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("not correct")
    expect(page.get_by_role("button", name="Sign out")).to_have_count(0)


@pytest.mark.parametrize("path", ["/", "/admin", "/kitchen"])
@pytest.mark.parametrize("width", [320, 390, 768, 1440])
def test_no_sideways_scrolling(open_page, path, width):
    page = open_page(path, width=width, height=800)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if path != "/":
        page.get_by_label("Admin token").fill(TOKEN)
        page.get_by_role("button", name="Sign in").click()
        page.get_by_role("button", name=re.compile("Sign out|साइन आउट")).wait_for()
        page.wait_for_timeout(300)
        page.screenshot(path=SHOTS / f"{path[1:]}-{width}.png")
    else:
        page.wait_for_timeout(900)
        page.screenshot(path=SHOTS / f"start-{width}.png")
        page.get_by_role("button", name="Today’s menu").click()
        expect(page.get_by_role("region", name="Menu")).to_be_visible()
        page.screenshot(path=SHOTS / f"student-{width}.png")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
