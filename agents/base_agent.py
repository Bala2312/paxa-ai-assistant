import os
import json
from groq import AsyncGroq
from services.db_service import get_chat_history
import os
import json
from groq import AsyncGroq
from dotenv import load_dotenv
from services.db_service import get_chat_history

# Load the secret keys from the .env file!
load_dotenv()

class BaseAgent:
    def __init__(self, role_description: str):
        self.role_description = role_description
        # Initialize the Groq client
        self.client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
        # We'll use the blazing fast Llama 3 model
        self.model = "llama-3.1-8b-instant"

    async def _call_llm(self, prompt: str, require_json: bool = False) -> str:
        """Internal method to talk to Groq, now with Long-Term Memory!"""
        
        # 1. Start with the system prompt
        messages = [
            {"role": "system", "content": self.role_description}
        ]
        
        # 2. Inject the last 5 things you and PAXA talked about!
        history = get_chat_history(limit=5)
        messages.extend(history)
        
        # 3. Add the brand new question
        messages.append({"role": "user", "content": prompt})

        # Set up the API call
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.5,
        }
        
        if require_json:
            kwargs["response_format"] = {"type": "json_object"}

        response = await self.client.chat.completions.create(**kwargs)
        return response.choices[0].message.content