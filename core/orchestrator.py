from agents.mail_agent import MailAgent
from agents.calendar_agent import CalendarAgent

class Orchestrator:
    def __init__(self):
        # Initialize our specialist team (they will load the OpenAI key automatically)
        self.mail_agent = MailAgent()
        self.calendar_agent = CalendarAgent()

    async def route_request(self, user_input: str):
        """
        The Brain: Detects keywords and triggers the actual AI agents.
        """
        user_input_lower = user_input.lower()

        # Keywords to trigger specific agents
        mail_keywords = ["email", "mail", "inbox", "gmail", "message"]
        calendar_keywords = ["calendar", "meeting", "schedule", "appointment", "event", "zoom"]

        # 1. Trigger the Mail Agent
        if any(word in user_input_lower for word in mail_keywords):
            print("Orchestrator: Activating Mail Agent...")
            # We await the AI's actual thinking process
            return await self.mail_agent.extract_tasks(user_input)
        
        # 2. Trigger the Calendar Agent
        elif any(word in user_input_lower for word in calendar_keywords):
            print("Orchestrator: Activating Calendar Agent...")
            # We await the AI's actual thinking process
            return await self.calendar_agent.manage_schedule(user_input)
        
        # 3. Fallback (If the user asks something unrelated)
        else:
            print("Orchestrator: No matching agent found. Requesting clarification.")
            return '{"paxa_response": "I can help manage your emails or schedule meetings. What would you like to do?"}'

# Create the single instance to be used by the API
paxa_boss = Orchestrator()