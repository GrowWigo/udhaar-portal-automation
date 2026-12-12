import requests
from .base import Channel, SendResult, fmt
from .. import config


class Sms(Channel):
    name = "sms"

    def valid(self, loan):
        return bool(loan.mobile)

    def required_env(self):
        return ["PRPSMS_URL", "PRPSMS_API_KEY", "PRPSMS_SENDER_ID"]

    def render(self, message_id, v):
        return {"mobile": v["mobile"], "text": fmt(self.templates[message_id]["sms"], v)}

    def send_live(self, loan, payload):
        # TODO: PRPSMS ke exact API docs milne par params/endpoint confirm karna.
        params = {"apikey": config.env("PRPSMS_API_KEY"), "senderid": config.env("PRPSMS_SENDER_ID"),
                  "entityid": config.env("PRPSMS_ENTITY_ID"), "number": payload["mobile"],
                  "message": payload["text"]}
        try:
            r = requests.get(config.env("PRPSMS_URL"), params=params, timeout=20)
            return SendResult(r.status_code < 300, f"{r.status_code} {r.text}")
        except requests.RequestException as e:
            return SendResult(False, e)
