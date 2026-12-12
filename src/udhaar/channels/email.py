import smtplib
from email.message import EmailMessage
from .base import Channel, SendResult, fmt
from .. import config


class Email(Channel):
    name = "email"

    def valid(self, loan):
        return bool(loan.email)

    def required_env(self):
        return ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "EMAIL_FROM"]

    def render(self, message_id, v):
        t = self.templates[message_id]["email"]
        return {"to": v["email"], "subject": fmt(t["subject"], v), "body": fmt(t["body"], v)}

    def send_live(self, loan, payload):
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = config.env("EMAIL_FROM"), payload["to"], payload["subject"]
        m.set_content(payload["body"])
        try:
            with smtplib.SMTP(config.env("SMTP_HOST"), int(config.env("SMTP_PORT", "587")), timeout=20) as s:
                s.starttls()
                s.login(config.env("SMTP_USER"), config.env("SMTP_PASSWORD"))
                s.send_message(m)
            return SendResult(True, "smtp ok")
        except Exception as e:
            return SendResult(False, e)
