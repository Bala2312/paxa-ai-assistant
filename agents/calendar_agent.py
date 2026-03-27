from .base_agent import BaseAgent
from models.schemas import AgentResponse
import json

class CalendarAgent(BaseAgent):
    def __init__(self):
        instructions = (
            "You are PAXA's Scheduling Expert. Your job is to manage appointments, "
            "find free slots, and resolve meeting conflicts. Respond ONLY in JSON."
        )
        super().__init__(role_description=instructions)

    async def manage_schedule(self, user_query: str) -> AgentResponse:
        """
        Takes a natural language request about a meeting and turns it into a schedule action.
        """
        prompt = f"Analyze this scheduling request: {user_query}"
        
        # This calls the LLM logic from BaseAgent
        raw_output = await self._call_llm(prompt)
        return raw_output