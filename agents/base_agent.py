import os
from openai import AsyncOpenAI
from dotenv import load_dotenv

# Load the secret keys from the .env file
load_dotenv()

class BaseAgent:
    def __init__(self, role_description: str):
        """
        Initializes the agent with a specific role and connects it to OpenAI.
        """
        # We grab the API key securely from your environment
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or api_key == "your-api-key-goes-here":
            print("WARNING: OpenAI API key is missing or invalid. Check your .env file.")
            
        self.client = AsyncOpenAI(api_key=api_key)
        self.role_description = role_description
        self.model = "gpt-3.5-turbo" # We can change this to gpt-4 later if needed

    async def _call_llm(self, prompt: str) -> str:
        """
        The core engine. This talks to OpenAI and returns the AI's response.
        """
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.role_description},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2 # Lower temperature = more logical/strict output
            )
            return response.choices[0].message.content
            
        except Exception as e:
            return f"Error communicating with AI: {str(e)}"