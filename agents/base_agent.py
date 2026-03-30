import os
from groq import AsyncGroq
from dotenv import load_dotenv

# 1. Force Python to read the .env file and overwrite old memory
load_dotenv(override=True)

# 2. THE DEBUGGER
print("\n--- DEBUGGING ---")
print("My Groq Key is:", os.getenv("GROQ_API_KEY"))
print("-----------------\n")

class BaseAgent:
    def __init__(self, role_description: str):
        self.role_description = role_description
        self.client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

    # Notice the new "require_json=True" parameter!
    async def _call_llm(self, user_prompt: str, require_json: bool = True):
        """
        The actual call to Groq's insanely fast Llama 3 model.
        """
        try:
            params = {
                "model": "llama-3.1-8b-instant",
                "messages": [
                    {"role": "system", "content": self.role_description},
                    {"role": "user", "content": user_prompt}
                ]
            }
            
            # Only force JSON if the agent specifically needs it
            if require_json:
                params["response_format"] = {"type": "json_object"}

            response = await self.client.chat.completions.create(**params)
            return response.choices[0].message.content
            
        except Exception as e:
            return f'{{"error": "Failed calling Groq AI: {str(e)}"}}'