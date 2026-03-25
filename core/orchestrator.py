from agents.mail_agent import MailAgent
# We will import CalendarAgent here later!

class Orchestrator:
    def __init__(self):
        # Initialize all the specialized agents
        self.mail_agent = MailAgent()
        # self.calendar_agent = CalendarAgent()

    async def route_request(self, user_input: str):
        """
        The Brain: Decides where to send the user's request.
        """
        user_input_lower = user_input.lower()

        # Simple logic for now; we can upgrade this to AI-routing later
        if "email" in user_input_lower or "mail" in user_input_lower:
            print(f"Orchestrator: Routing to Mail Agent...")
            # For now, we'll return a placeholder message
            return "Routing this to your Mail Specialist..."
        
        elif "calendar" in user_input_lower or "meeting" in user_input_lower:
            print(f"Orchestrator: Routing to Calendar Agent...")
            return "Routing this to your Calendar Specialist..."
        
        else:
            return "I'm not sure which agent should handle this. Can you clarify?"

# Create a single instance to be used by the API
paxa_boss = Orchestrator()