import zlib
import requests
from .base import Channel, SendResult
from .. import config


class WhatsApp(Channel):
    name = "whatsapp"

    def valid(self, loan):
        return bool(loan.mobile)

    def required_env(self):
        return ["AISENSY_API_KEY"]

    def render(self, message_id, v):
        t = self.templates[message_id]["whatsapp"]
        return {"campaignName": t["campaign"], "templateParams": [str(v[p]) for p in t["params"]],
                "destination": "91" + v["mobile"]}

    def mock_delivery(self, loan):   # deterministic fake report, follow-up testing ke liye
        return ["read", "delivered", "failed", "read", "replied", "delivered"][zlib.crc32(loan.loan_no.encode()) % 6]

    def send_live(self, loan, payload):
        body = {"apiKey": config.env("AISENSY_API_KEY"), "userName": config.env("AISENSY_USER_NAME"),
                "source": "udhaar-automation", **payload}
        try:
            r = requests.post(config.env("AISENSY_URL"), json=body, timeout=20)
            return SendResult(r.status_code < 300, f"{r.status_code} {r.text}", "submitted" if r.ok else "")
        except requests.RequestException as e:
            return SendResult(False, e)
