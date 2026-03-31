from agents.mail_agent import MailAgent
from agents.calendar_agent import CalendarAgent
from services.db_service import save_message

class Orchestrator:
    def __init__(self):
        # Initialize our agents
        self.mail_agent = MailAgent()
        self.calendar_agent = CalendarAgent()

    async def route_request(self, user_input: str) -> str:
        input_lower = user_input.lower()
        response = ""
        
        # 1. Save what the user just said to the database
        save_message("user", user_input)
        
        # 2. Route the request
        if any(word in input_lower for word in ["calendar", "schedule", "day", "events", "meetings"]):
            print("Orchestrator: Activating Calendar Agent...")
            response = await self.calendar_agent.extract_tasks(user_input)
            
        elif any(word in input_lower for word in ["email", "inbox", "mail", "read", "check"]):
            print("Orchestrator: Activating Mail Agent...")
            response = await self.mail_agent.extract_tasks(user_input)
            
        else:
            # Fallback to the BaseAgent so PAXA can just chat normally!
            print("Orchestrator: Activating General Chat...")
            response = await self.mail_agent._call_llm(user_input, require_json=False)
            
        # 3. Save PAXA's reply to the database
        save_message("assistant", response)
        
        return response

# Create the single instance of PAXA to be used by the API
paxa_boss = Orchestrator()