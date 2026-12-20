"""A fake Groq server for browser tests. It is NOT used by the application.

It speaks Groq's HTTP format but chooses replies with simple rules, so the browser
tests can run without a key and always take the same path. It says nothing about how
well the real model behaves: use backend/scripts/live_check.py for that.
"""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def decide(messages: list[dict]) -> tuple[str | None, dict | None]:
    """Return (text, None) or (None, {"name":..., "arguments":...})."""
    last = messages[-1]
    if last["role"] == "tool":
        result = json.loads(last["content"])
        if "meals" in result:
            if not result["meals"]:
                return "That menu has not been updated yet.", None
            meal, items = next(iter(result["meals"].items()))
            return f"For {meal}, there is {', '.join(items)}.", None
        if "ticket_code" in result:
            return f"{result['ticket_code']} is {result['status'].replace('_', ' ')}.", None
        return "Which meal was this: breakfast, lunch or dinner?", None

    student = [m["content"] for m in messages if m["role"] == "user"]
    text, earlier = student[-1].lower(), " ".join(student).lower()

    def complaint(**args):
        return None, {"name": "create_complaint", "arguments": args}

    if "कीड़ा" in text:
        return complaint(category="contamination", description="डिनर की दाल में कीड़ा था", meal_type="dinner")
    if "amazing" in text:
        dish = re.search(r"about the (.+?) at", earlier)
        return None, {
            "name": "send_praise",
            "arguments": {"words": "It was amazing", "dish": dish and dish[1], "meal_type": "dinner"},
        }
    if "insect" in text:
        return complaint(category="food_quality", description="There was an insect in the dal", meal_type="dinner")
    if "menu" in text or "what's for" in text:
        meal = re.search("breakfast|lunch|dinner", text)
        return None, {"name": "get_today_menu", "arguments": {"meal_type": meal and meal[0]}}
    if "fruit" in text:
        return None, {"name": "submit_suggestion", "arguments": {"suggestion": "Serve fruit at breakfast"}}
    if "status" in text:
        code = re.search(r"mm-\w+", " ".join(m["content"] or "" for m in messages).lower())
        return None, {"name": "get_complaint_status", "arguments": {"ticket_code": code[0].upper()}}
    if "salty" in earlier:
        meal = re.search("breakfast|lunch|dinner", earlier)
        return complaint(
            category="food_quality", description="The food was very salty", meal_type=meal and meal[0]
        )
    return "I can help with the menu, complaints and suggestions.", None


class Handler(BaseHTTPRequestHandler):
    failing_with: int | None = None  # set by POST /fail/<status>; 0 clears it

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.path.startswith("/fail/"):
            Handler.failing_with = int(self.path.rsplit("/", 1)[1]) or None
            return self._send(200, {})
        if Handler.failing_with:
            return self._send(Handler.failing_with, {"error": {"message": "stub", "code": "stub"}})

        content, call = decide(json.loads(body)["messages"])
        message = {"role": "assistant", "content": content}
        if call:
            function = {"name": call["name"], "arguments": json.dumps(call["arguments"])}
            message["tool_calls"] = [{"id": "call_1", "type": "function", "function": function}]
        self._send(
            200,
            {
                "id": "stub", "object": "chat.completion", "created": 0, "model": "stub",
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
            },
        )  # fmt: skip

    def _send(self, status: int, body: dict):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 9100), Handler).serve_forever()
