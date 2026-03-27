from .base_agent import BaseAgent

class MailAgent(BaseAgent):
    def __init__(self):
        instructions = (
            "You are PAXA's Mail Specialist. Your job is to extract actionable tasks, "
            "deadlines, and urgent items from the user's request. "
            "You must ALWAYS respond in valid JSON format."
        )
        super().__init__(role_description=instructions)

    async def extract_tasks(self, user_query: str):
        """
        Takes a natural language request about emails and extracts tasks using the LLM.
        """
        prompt = f"Analyze this mail request: {user_query}"
        
        # This calls the OpenAI logic we just built in BaseAgent!
        return await self._call_llm(prompt)