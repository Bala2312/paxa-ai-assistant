import json
import asyncio
from .base_agent import BaseAgent
from services.gmail_service import fetch_recent_emails

class MailAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            role_description=(
                "You are PAXA's highly intelligent Mail Assistant. "
                "You will be provided with the user's actual latest unread emails. "
                "Your job is to read them and provide a concise, friendly, and highly useful summary. "
                "Highlight any urgent deadlines, interview times, or action items. "
                "Do NOT output JSON. Talk to the user naturally like a real human assistant."
            )
        )

    async def extract_tasks(self, user_input: str) -> str:
        if "check" in user_input.lower() or "read" in user_input.lower() or "inbox" in user_input.lower():
            
            print("MailAgent: Fetching emails from Google...")
            
            # THE FIX: Run the synchronous Google API in a separate background thread!
            emails = await asyncio.to_thread(fetch_recent_emails, 3)
            
            print("MailAgent: Successfully fetched emails!")
            
            if isinstance(emails, str): 
                email_data = emails 
            else:
                email_data = json.dumps(emails, indent=2)
                
            augmented_prompt = f"User Request: {user_input}\n\nHere is the raw data of their latest unread emails:\n{email_data}"
            
            print("MailAgent: Sending email data to Groq AI for summarization...")
            response = await self._call_llm(augmented_prompt, require_json=False)
            print("MailAgent: Groq successfully responded!")
            
            return response
        
        return await self._call_llm(user_input, require_json=False)