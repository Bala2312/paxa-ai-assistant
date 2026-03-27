from agents.mail_agent import MailAgent
from agents.calendar_agent import CalendarAgent # Now officially hired!

class Orchestrator:
    def __init__(self):
        # Initialize our specialist team
        self.mail_agent = MailAgent()
        self.calendar_agent = CalendarAgent()

    async def route_request(self, user_input: str):
        """
        The Brain: Upgraded to detect more intent keywords.
        """
        user_input_lower = user_input.lower()

        # Keywords for Mail Agent
        mail_keywords = ["email", "mail", "inbox", "gmail", "message"]
        
        # Keywords for Calendar Agent
        calendar_keywords = ["calendar", "meeting", "schedule", "appointment", "event", "zoom"]

        # 1. Check if it's a Mail Task
        if any(word in user_input_lower for word in mail_keywords):
            print(f"Orchestrator: Routing to Mail Agent...")
            return "PAXA: Sending this to your Mail Specialist. 📧"
        
        # 2. Check if it's a Calendar Task
        elif any(word in user_input_lower for word in calendar_keywords):
            print(f"Orchestrator: Routing to Calendar Agent...")
            return "PAXA: Sending this to your Calendar Specialist. 📅"
        
        # 3. Fallback
        else:
            return "PAXA: I'm not sure if you want to check your mail or your calendar. Could you clarify?"

# Create the singleton instance
paxa_boss = Orchestrator()