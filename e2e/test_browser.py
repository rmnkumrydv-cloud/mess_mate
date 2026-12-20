"""Drives the real site in a real browser, against the real backend and a temporary
database. Two things are replaced: Groq (stub_groq.py) and the browser's speech
engines, because an automated browser has no microphone or voices.

Setup:  pip install pytest playwright && playwright install chromium
        cd frontend && npm install && npm run build
Run:    pytest e2e
"""

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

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
  stop() { this.onend?.(); window.__speech.mic = null; }
  abort() { this.aborted = true; this.onerror?.({error:'aborted'}); this.onend?.(); window.__speech.mic = null; }
}
window.SpeechRecognition = window.webkitSpeechRecognition = FakeRecognition;
window.__hear = (text) => window.__speech.mic.onresult({results:[Object.assign([{transcript:text}],{isFinal:true})]});
window.__micFail = (error) => { const m = window.__speech.mic; m.onerror({error}); m.onend(); };
window.SpeechSynthesisUtterance = class { constructor(t){ this.text = t; } };
Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: {
  getVoices: () => window.__speech.voices,
  cancel: () => { window.__speech.queue = []; },
  queue: [],
  speak: (u) => { window.__speech.spoken.push({text:u.text, lang:u.lang}); u.onstart?.();
                  if (!window.__holdVoice) setTimeout(() => u.onend?.(), 30); },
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
        browser = p.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser):
    contexts = []

    def open_(path="/", width=390, height=844, speech=True, before=None) -> Page:
        context = browser.new_context(viewport={"width": width, "height": height}, locale="en-IN")
        contexts.append(context)
        page = context.new_page()
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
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
    page.get_by_role("textbox").fill(text)
    page.get_by_role("textbox").press("Enter")


def log(page: Page):
    return page.get_by_role("log")


def login(page: Page):
    page.get_by_label("Admin token").fill(TOKEN)
    page.get_by_role("button", name="Open dashboard").click()
    expect(page.get_by_role("button", name="Sign out")).to_be_visible()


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
    expect(student.get_by_label("Complaint ticket")).to_contain_text("Spoke to the cook")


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
    admin.get_by_role("button", name="Menus").click()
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
    admin.get_by_role("button", name="Menus").click()
    expect(admin.get_by_role("region", name="Menu", exact=True)).to_contain_text("Veg biryani")


def test_suggestion_and_review(open_page):
    student = open_page()
    type_message(student, "Can we have fruit at breakfast?")
    student.get_by_role("button", name="Submit", exact=True).click()
    expect(log(student)).to_contain_text("can't promise")

    admin = open_page("/admin", width=1280, height=850)
    login(admin)
    admin.get_by_role("button", name="Suggestions").click()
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
    expect(page.get_by_role("textbox")).to_have_value("hello")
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
    expect(page.get_by_role("alert")).to_contain_text("can’t read replies aloud")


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


# --- Admin access and layout ---


def test_wrong_admin_token(open_page):
    page = open_page("/admin")
    page.get_by_label("Admin token").fill("wrong")
    page.get_by_role("button", name="Open dashboard").click()
    expect(page.get_by_role("alert")).to_contain_text("not correct")
    expect(page.get_by_role("button", name="Sign out")).to_have_count(0)


@pytest.mark.parametrize("path", ["/", "/admin"])
@pytest.mark.parametrize("width", [320, 390, 768, 1440])
def test_no_sideways_scrolling(open_page, path, width):
    page = open_page(path, width=width, height=800)
    if path == "/admin":
        login(page)
        page.screenshot(path=SHOTS / f"admin-{width}.png")
    else:
        page.get_by_role("button", name="Today’s menu").click()
        expect(page.get_by_role("region", name="Menu")).to_be_visible()
        page.screenshot(path=SHOTS / f"student-{width}.png")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
