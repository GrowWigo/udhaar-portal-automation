from .whatsapp import WhatsApp
from .sms import Sms
from .email import Email

CHANNELS = {"whatsapp": WhatsApp, "sms": Sms, "email": Email}
