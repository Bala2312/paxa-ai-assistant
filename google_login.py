"""Run this on your own computer to connect PAXA to Google. It writes token.json."""
from google_auth_oauthlib.flow import InstalledAppFlow

from core.config import GOOGLE_TOKEN_FILE, ROOT
from services.google_service import SCOPES

if __name__ == "__main__":
    flow = InstalledAppFlow.from_client_secrets_file(str(ROOT / "credentials.json"), SCOPES)
    GOOGLE_TOKEN_FILE.write_text(flow.run_local_server(port=0).to_json(), encoding="utf-8")
    print("Connected. For hosting, copy the contents of token.json into GOOGLE_TOKEN_CONTENT.")
