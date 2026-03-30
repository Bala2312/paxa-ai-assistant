from agents.mail_agent import MailAgent
from agents.calendar_agent import CalendarAgent

class Orchestrator:
    def __init__(self):
        # Initialize our agents
        self.mail_agent = MailAgent()
        self.calendar_agent = CalendarAgent()

    async def route_request(self, user_input: str) -> str:
        input_lower = user_input.lower()
        
        # 1. Route to Calendar Agent
        if any(word in input_lower for word in ["calendar", "schedule", "day", "events", "meetings"]):
            print("Orchestrator: Activating Calendar Agent...")
            return await self.calendar_agent.extract_tasks(user_input)
            
        # 2. Route to Mail Agent
        elif any(word in input_lower for word in ["email", "inbox", "mail", "read", "check"]):
            print("Orchestrator: Activating Mail Agent...")
            return await self.mail_agent.extract_tasks(user_input)
            
        # 3. Default Fallback
        else:
            return "I'm not sure how to handle that yet. Try asking me to check your inbox or your schedule!"

# Create the single instance of PAXA to be used by the API
paxa_boss = Orchestrator()