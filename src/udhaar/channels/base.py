import json
from datetime import datetime
from pathlib import Path
from .. import config


class SendResult:
    def __init__(self, ok, response="", delivery_status=""):
        self.ok, self.response, self.delivery_status = ok, str(response)[:300], delivery_status


class Channel:
    name = ""

    def __init__(self, mode, templates):
        self.mode, self.templates = mode, templates

    def valid(self, loan):            # kya is loan par ye channel use ho sakta hai
        raise NotImplementedError

    def render(self, message_id, v):  # -> payload
        raise NotImplementedError

    def send_live(self, loan, payload):
        raise NotImplementedError

    def required_env(self):
        return []

    def send(self, loan, message_id, v):
        payload = self.render(message_id, v)
        if self.mode != "live":       # MOCK: network nahi, outbox me likhta hai
            out = config.path("output/outbox.jsonl")
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                                    "channel": self.name, "message_id": message_id,
                                    "loan_no": loan.loan_no, "payload": payload},
                                   ensure_ascii=False) + "\n")
            return SendResult(True, "mock", self.mock_delivery(loan))
        return self.send_live(loan, payload)

    def mock_delivery(self, loan):
        return ""


def fmt(text, v):
    class D(dict):
        def __missing__(self, k):
            return "{" + k + "}"
    return text.format_map(D(v))
