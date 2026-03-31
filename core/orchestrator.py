from agents.mail_agent import MailAgent
from agents.calendar_agent import CalendarAgent
from agents.task_agent import TaskAgent
from services.db_service import save_message

class Orchestrator:
    def __init__(self):
        # Initialize all our agents
        self.mail_agent = MailAgent()
        self.calendar_agent = CalendarAgent()
        self.task_agent = TaskAgent()

    async def route_request(self, user_input: str) -> str:
        input_lower = user_input.lower()
        response = ""
        
        # 1. Save user input to the database for persistence
        save_message("user", user_input)
        
        try:
            # --- 2. INTELLIGENT ROUTING ---

            # A. CALENDAR DELETION
            if any(word in input_lower for word in ["delete", "remove", "cancel", "clear"]) and \
               any(word in input_lower for word in ["meeting", "event", "calendar", "task", "appointment"]):
                print("🧠 Orchestrator: Routing to Mail Agent for Deletion...")
                clean_name = input_lower.replace("delete", "").replace("remove", "").replace("the", "").replace("meeting", "").strip()
                response = await self.mail_agent.delete_calendar_event(clean_name)

            # B. AGENDA / TODAY'S EVENTS (Priority Fix)
            # This ensures "what events today" hits the search logic, not creation logic
            elif any(word in input_lower for word in ["what events", "agenda", "show my calendar", "what do i have today"]):
                print("🧠 Orchestrator: Routing to Calendar Agent (Search)...")
                response = await self.calendar_agent.process_calendar_request(user_input)

            # C. CALENDAR & SCHEDULING (Creation/Checking)
            elif any(word in input_lower for word in ["calendar", "schedule", "clash", "meeting", "appointment", "at 2pm", "at 3pm", "at 4pm", "at 1pm"]):
                print("🧠 Orchestrator: Routing to Calendar Agent (Scheduling)...")
                response = await self.calendar_agent.process_calendar_request(user_input)
            
            # D. EMAIL OPERATIONS (Task Extraction)
            elif any(word in input_lower for word in ["email", "inbox", "mail", "read", "check", "send"]):
                print("🧠 Orchestrator: Routing to Mail Agent...")
                # Ensure your MailAgent prompt is updated to NOT create events!
                response = await self.mail_agent.extract_tasks(user_input)
                
            # E. TASK MANAGEMENT
            elif any(word in input_lower for word in ["task", "todo", "to-do", "remind", "list"]):
                print("🧠 Orchestrator: Routing to Task Agent...")
                response = await self.task_agent.process_task(user_input)
                
            # F. GENERAL CHAT (Fallback)
            else:
                print("🧠 Orchestrator: Routing to General Chat...")
                response = await self.task_agent._call_llm(
                    f"User: {user_input}. Respond as PAXA, a professional executive assistant.", 
                    require_json=False
                )

        except Exception as e:
            print(f"❌ Orchestrator Error: {e}")
            response = f"⚠️ PAXA encountered a temporary connection issue: {str(e)}"

        # 3. Save PAXA's reply to the database
        save_message("assistant", response)
        
        return response

# Create the single instance of PAXA
paxa_boss = Orchestrator()