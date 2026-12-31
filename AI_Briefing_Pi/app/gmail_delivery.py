"""Send a personal Gmail briefing and record each delivery attempt durably."""

import base64
from datetime import datetime, timezone
from email.message import EmailMessage
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def request_json(url, token, data=None):
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, headers=headers, data=None if data is None else json.dumps(data).encode())
    with urlopen(req, timeout=30) as result:
        return json.load(result)


def verify_identity(profile, address):
    if profile.get("email_verified") is not True or profile.get("email", "").casefold() != address.casefold():
        raise ValueError("Gmail authorization does not match the configured personal sender")


class GmailSender:
    def __init__(self, address, serialized_credentials):
        if not address.lower().endswith("@gmail.com"):
            raise ValueError("Configure a personal Gmail address for this workflow")
        self.address = address
        self.serialized_credentials = serialized_credentials
        self.token = None

    @classmethod
    def from_env(cls):
        directory = os.environ.get("CREDENTIALS_DIRECTORY")
        if directory:
            credentials = (Path(directory) / "gmail.json").read_text(encoding="utf-8")
        else:
            credentials = os.environ["BRIEFING_GMAIL_AUTH"]
        return cls(os.environ["BRIEFING_GMAIL_ADDRESS"], credentials)

    def prepare(self):
        if self.token is not None:
            return
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2.credentials import Credentials
        config = json.loads(self.serialized_credentials)
        if SEND_SCOPE not in config.get("scopes", []):
            raise ValueError("Gmail credentials are missing the send-only scope")
        credentials = Credentials.from_authorized_user_info(config)
        credentials.refresh(GoogleRequest())
        if credentials.granted_scopes is not None and SEND_SCOPE not in credentials.granted_scopes:
            raise ValueError("Google did not grant Gmail send authorization")
        verify_identity(request_json(USERINFO_URL, credentials.token), self.address)
        self.token = credentials.token

    def send(self, subject, body):
        if self.token is None:
            raise RuntimeError("Gmail sender must be authorized before use")
        message = EmailMessage()
        message["From"] = self.address
        message["To"] = self.address
        message["Subject"] = subject
        message.set_content(body, charset="utf-8")
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        receipt = request_json(SEND_URL, self.token, {"raw":raw})
        if not receipt.get("id"):
            raise RuntimeError("Gmail response did not contain a delivery ID")
        return receipt["id"]


def deliver_once(archive, sender, key, subject, body):
    """Claim a message before dispatch. Ambiguous outcomes require reconciliation."""
    claim = f"deliveries/{key}/claim.json"
    receipt = f"deliveries/{key}/sent.json"
    saved = archive.read(receipt)
    if saved is not None:
        return json.loads(saved)["gmail_id"]
    if archive.read(claim) is not None:
        raise RuntimeError(f"Delivery {key} is unresolved. Check personal Gmail Sent before clearing its claim.")
    sender.prepare()
    now = datetime.now(timezone.utc).isoformat()
    if not archive.put_once(claim, json.dumps({"subject":subject, "claimed_at":now}).encode()):
        saved = archive.read(receipt)
        if saved is not None:
            return json.loads(saved)["gmail_id"]
        raise RuntimeError(f"Delivery {key} has an active claim")
    message_id = sender.send(subject, body)
    archive.put_once(receipt, json.dumps({"gmail_id":message_id, "recorded_at":now}).encode())
    return message_id
