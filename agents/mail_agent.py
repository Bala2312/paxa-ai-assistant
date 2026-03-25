from .base_agent import BaseAgent
from models.schemas import Email, AgentResponse, Task
import json

class MailAgent(BaseAgent):
    def __init__(self):
        # We give the Agent its specific instructions (System Prompt)
        instructions = (
            "You are PAXA's Mail Specialist. Your job is to read emails and "
            "extract actionable tasks. You must respond ONLY in valid JSON format "
            "matching the AgentResponse schema."
        )
        super().__init__(role_description=instructions)

    async def analyze_email(self, email: Email) -> AgentResponse:
        """
        Takes a raw email and uses AI to turn it into structured tasks.
        """
        prompt = f"""
        Analyze this email:
        From: {email.sender}
        Subject: {email.subject}
        Body: {email.body}
        
        Extract any tasks, deadlines, and suggest a polite reply.
        """
        
        # Call the LLM (inherited from BaseAgent)
        raw_ai_output = await self._call_llm(prompt)
        
        # In a real app, we'd parse the JSON string back into an AgentResponse object
        # For now, let's just return what the AI said
        return raw_ai_output