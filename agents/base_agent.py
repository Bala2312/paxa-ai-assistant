import os
import json
from groq import AsyncGroq
from dotenv import load_dotenv
from services.db_service import get_chat_history

# Google Auth Imports
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

load_dotenv()

class BaseAgent:
    def __init__(self, role_description: str):
        self.role_description = role_description
        self.client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = "llama-3.1-8b-instant"
        
        # --- FIXED: Added Calendar Scope ---
        self.scopes = [
            'https://www.googleapis.com/auth/gmail.modify',
            'https://www.googleapis.com/auth/calendar'  # <-- CRITICAL ADDITION
        ]
        self.creds = self._authenticate_google()

    def _authenticate_google(self):
        """Standard Google OAuth2 flow with multi-scope support."""
        creds = None
        
        # 1. Try to load existing token
        if os.path.exists('token.json'):
            creds = Credentials.from_authorized_user_file('token.json', self.scopes)
        
        # 2. Check if creds are missing, invalid, or scopes have changed
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception:
                    # If refresh fails (common if scopes changed), force new login
                    creds = None
            
            if not creds:
                if not os.path.exists('credentials.json'):
                    print("❌ ERROR: credentials.json missing from root!")
                    return None
                
                # Start the fresh OAuth flow
                flow = InstalledAppFlow.from_client_secrets_file('credentials.json', self.scopes)
                creds = flow.run_local_server(port=0)
            
            # Save the new token (now containing both Gmail and Calendar access)
            with open('token.json', 'w') as token:
                token.write(creds.to_json())
                
        return creds

    async def _call_llm(self, prompt: str, require_json: bool = False) -> str:
        """Internal method to talk to Groq with Long-Term Memory."""
        messages = [{"role": "system", "content": self.role_description}]
        
        # Inject chat history for context-aware responses
        try:
            history = get_chat_history(limit=5)
            messages.extend(history)
        except Exception:
            pass # Fallback if DB is busy
        
        messages.append({"role": "user", "content": prompt})

        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.5,
        }
        
        if require_json:
            kwargs["response_format"] = {"type": "json_object"}

        response = await self.client.chat.completions.create(**kwargs)
        return response.choices[0].message.content