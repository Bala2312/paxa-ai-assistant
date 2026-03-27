import os
from openai import AsyncOpenAI
from dotenv import load_dotenv

# This loads the secret key from your .env file
load_dotenv()

class BaseAgent:
    def __init__(self, role_description: str):
        self.role_description = role_description
        # Initialize the connection to OpenAI
        self.client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    async def _call_llm(self, user_prompt: str):
        """
        The actual call to OpenAI's GPT-4o-mini.
        """
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": self.role_description},
                    {"role": "user", "content": user_prompt}
                ],
                # This forces the AI to reply in structured JSON, not regular chat text!
                response_format={ "type": "json_object" } 
            )
            return response.choices[0].message.content
        except Exception as e:
            return f'{{"error": "Failed calling AI: {str(e)}"}}'