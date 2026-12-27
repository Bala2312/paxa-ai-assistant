import os
import sys
import tempfile
from pathlib import Path

# Set before anything imports core.config, so tests never use real accounts or data.
os.environ.update(
    PAXA_PASSWORD="correct-horse-battery", GROQ_API_KEY="test", INBOX_WATCH="off",
    DATABASE_URL="sqlite:///" + (Path(tempfile.mkdtemp()) / "test.db").as_posix(), GOOGLE_TOKEN_CONTENT="{}",
)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
