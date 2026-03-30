import os
from groq import AsyncGroq
from dotenv import load_dotenv

# 1. Force Python to read the .env file and overwrite old memory
load_dotenv(override=True)

# 2. THE DEBUGGER: This will print your key in the terminal so we can see what Python is reading
print("\n--- DEBUGGING ---")
print("My Groq Key is:", os.getenv("GROQ_API_KEY"))
print("-----------------\n")

class BaseAgent:
    def __init__(self, role_description: str):
        self.role_description = role_description
        # Initialize the connection to Groq
        self.client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

    async def _call_llm(self, user_prompt: str):
        """
        The actual call to Groq's insanely fast Llama 3 model.
        """
        try:
            response = await self.client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": self.role_description},
                    {"role": "user", "content": user_prompt}
                ],
                # Force JSON output
                response_format={"type": "json_object"}
            )
            return response.choices[0].message.content
        except Exception as e:
            # Safely catch errors and return them as JSON
            return f'{{"error": "Failed calling Groq AI: {str(e)}"}}'