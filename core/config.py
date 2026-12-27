"""All settings come from environment variables (see .env.example)."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
TIMEZONE = ZoneInfo(os.getenv("PAXA_TIMEZONE", "Asia/Kolkata"))

# Without a password the real mailbox stays locked and only sample data is served.
PASSWORD = os.getenv("PAXA_PASSWORD", "").strip()
MIN_PASSWORD_LENGTH = 10
OWNER_ENABLED = len(PASSWORD) >= MIN_PASSWORD_LENGTH

# Google sign-in: token JSON from the environment (hosting) or from token.json (laptop).
GOOGLE_TOKEN_CONTENT = os.getenv("GOOGLE_TOKEN_CONTENT", "").strip()
GOOGLE_TOKEN_FILE = ROOT / "token.json"

INBOX_WATCH = os.getenv("INBOX_WATCH", "on").lower() == "on"
INBOX_WATCH_SECONDS = 300

DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or f"sqlite:///{(ROOT / 'paxa_enterprise.db').as_posix()}"
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(prefix):]
