"""Gmail and Google Calendar for the owner. Every method blocks: call it in a thread."""
import base64
import html
import json
import threading
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import parseaddr

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from core import config
from core.errors import PaxaError
from core.timeutil import parse_time

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar",
]
RECONNECT = "PAXA can't sign in to Google. Run `python google_login.py` on your computer to reconnect it."


def _friendly(call):
    def wrapped(*args, **kwargs):
        try:
            return call(*args, **kwargs)
        except GoogleAuthError as error:
            print(f"Google sign-in failed: {type(error).__name__}")
            raise PaxaError(RECONNECT) from error
        except HttpError as error:
            print(f"Google API error: {error.status_code}")
            raise PaxaError(f"Google refused that request (error {error.status_code}). Try again in a minute.") from error
        except (OSError, TimeoutError) as error:
            print(f"Google unreachable: {type(error).__name__}")
            raise PaxaError("PAXA can't reach Google right now. Try again in a minute.") from error
    return wrapped


class GoogleProvider:
    def __init__(self):
        self._creds = None
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return bool(config.GOOGLE_TOKEN_CONTENT) or config.GOOGLE_TOKEN_FILE.exists()

    def _service(self, name: str, version: str):
        with self._lock:
            if self._creds is None:
                if not self.configured:
                    raise PaxaError(RECONNECT)
                try:
                    info = json.loads(config.GOOGLE_TOKEN_CONTENT or config.GOOGLE_TOKEN_FILE.read_text(encoding="utf-8"))
                    self._creds = Credentials.from_authorized_user_info(info, SCOPES)
                except ValueError as error:
                    raise PaxaError(RECONNECT) from error
            if not self._creds.valid:
                self._creds.refresh(Request())
        # A fresh client per call, because the HTTP client underneath is not thread-safe.
        return build(name, version, credentials=self._creds, cache_discovery=False)

    # --- Calendar ---

    @staticmethod
    def _event(item: dict) -> dict:
        all_day = "dateTime" not in item["start"]
        read = lambda side: parse_time(item[side].get("dateTime") or item[side]["date"]).isoformat()
        return {
            "id": item["id"], "title": item.get("summary") or "Untitled event",
            "start": read("start"), "end": read("end"), "all_day": all_day,
            "busy": item.get("transparency") != "transparent",
        }

    @_friendly
    def events(self, start: datetime, end: datetime, search: str = "") -> list[dict]:
        query = {"q": search} if search else {}
        result = self._service("calendar", "v3").events().list(
            calendarId="primary", timeMin=start.isoformat(), timeMax=end.isoformat(),
            singleEvents=True, orderBy="startTime", maxResults=50, **query,
        ).execute()
        return [self._event(item) for item in result.get("items", [])]

    @_friendly
    def create_event(self, title: str, start: datetime, minutes: int) -> dict:
        moment = lambda value: {"dateTime": value.isoformat(), "timeZone": str(config.TIMEZONE)}
        item = self._service("calendar", "v3").events().insert(calendarId="primary", body={
            "summary": title, "description": "Scheduled by PAXA",
            "start": moment(start), "end": moment(start + timedelta(minutes=minutes)),
        }).execute()
        return self._event(item)

    @_friendly
    def create_task_event(self, title: str, start: datetime, all_day: bool) -> dict:
        """Put a task on the calendar. It shows as free, so it never clashes with meetings."""
        if all_day:
            times = {"start": {"date": start.date().isoformat()}, "end": {"date": (start.date() + timedelta(days=1)).isoformat()}}
        else:
            moment = lambda value: {"dateTime": value.isoformat(), "timeZone": str(config.TIMEZONE)}
            times = {"start": moment(start), "end": moment(start + timedelta(minutes=30))}
        item = self._service("calendar", "v3").events().insert(calendarId="primary", body={
            "summary": title, "description": "Task added by PAXA", "transparency": "transparent", **times,
        }).execute()
        return self._event(item)

    @_friendly
    def delete_event(self, event_id: str):
        try:
            self._service("calendar", "v3").events().delete(calendarId="primary", eventId=event_id).execute()
        except HttpError as error:
            if error.status_code not in (404, 410):  # already gone is fine
                raise

    # --- Gmail ---

    @_friendly
    def emails(self, unread_only: bool, limit: int) -> list[dict]:
        messages = self._service("gmail", "v1").users().messages()
        found = messages.list(
            userId="me", labelIds=["INBOX"], maxResults=limit, **({"q": "is:unread"} if unread_only else {}),
        ).execute().get("messages", [])
        return [self._email(messages.get(
            userId="me", id=entry["id"], format="metadata", metadataHeaders=["From", "Subject", "Date"],
        ).execute()) for entry in found]

    @staticmethod
    def _headers(message: dict) -> dict:
        return {h["name"].lower(): h["value"] for h in message.get("payload", {}).get("headers", [])}

    def _email(self, message: dict) -> dict:
        headers = self._headers(message)
        name, address = parseaddr(headers.get("from", ""))
        return {
            "id": message["id"], "name": name or address, "address": address,
            "subject": headers.get("subject") or "No subject", "date": headers.get("date", ""),
            "snippet": html.unescape(message.get("snippet", "")),
        }

    @_friendly
    def send_email(self, to: str, subject: str, body: str, reply_to: str | None = None):
        messages = self._service("gmail", "v1").users().messages()
        email = EmailMessage()
        email["To"], email["Subject"] = to, subject
        email.set_content(body)
        payload = {}
        if reply_to:
            original = messages.get(userId="me", id=reply_to, format="metadata", metadataHeaders=["Message-ID"]).execute()
            message_id = self._headers(original).get("message-id")
            if message_id:
                email["In-Reply-To"] = email["References"] = message_id
            payload["threadId"] = original["threadId"]
        payload["raw"] = base64.urlsafe_b64encode(email.as_bytes()).decode()
        messages.send(userId="me", body=payload).execute()
