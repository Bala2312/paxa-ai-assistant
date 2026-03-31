import json
import asyncio
from datetime import datetime, time
from .base_agent import BaseAgent
from agents.mail_agent import MailAgent 

class CalendarAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            role_description="PAXA Scheduling Expert. Extracts dates, checks conflicts, and views agendas."
        )
        self.mail_helper = MailAgent()

    async def get_todays_agenda(self) -> str:
        """Fetches all events for the current day from Google Calendar."""
        service = self.mail_helper._get_google_service('calendar', 'v3')
        if not service: return "❌ Calendar service unavailable."

        now = datetime.now()
        # Define the start and end of TODAY in IST (+05:30)
        start_of_day = datetime.combine(now.date(), time.min).isoformat() + "+05:30"
        end_of_day = datetime.combine(now.date(), time.max).isoformat() + "+05:30"

        try:
            events_result = service.events().list(
                calendarId='primary',
                timeMin=start_of_day,
                timeMax=end_of_day,
                singleEvents=True,
                orderBy='startTime'
            ).execute()

            events = events_result.get('items', [])
            if not events:
                return "📅 Your calendar is clear for today!"

            agenda_text = "🗓️ **Here is your agenda for today:**\n"
            for event in events:
                start = event['start'].get('dateTime', event['start'].get('date'))
                # Formats "2026-03-31T13:00:00+05:30" to "01:00 PM"
                time_obj = datetime.fromisoformat(start.replace('Z', '+00:00'))
                time_str = time_obj.strftime('%I:%M %p')
                agenda_text += f"- **{time_str}**: {event.get('summary', 'No Title')}\n"
            
            return agenda_text
        except Exception as e:
            return f"❌ Error fetching agenda: {str(e)}"

    async def process_calendar_request(self, user_input: str) -> str:
        today_context = datetime.now().strftime("%Y-%m-%d")
        
        intent_prompt = f"""
        Today's Date is: {today_context}
        User said: "{user_input}"

        Instructions:
        1. Identify if the intent is "view" (asking what is on the calendar) or "schedule" (adding something).
        2. If "view", return intent "view".
        3. If "schedule", extract the time into ISO format (YYYY-MM-DDTHH:MM:SS) and a task_name.
        4. If only a time is given (e.g., "2pm"), use today's date: {today_context}.

        Return JSON only:
        {{
            "intent": "view" | "schedule",
            "time_iso": "YYYY-MM-DDTHH:MM:SS" | null,
            "task_name": "string" | null
        }}
        """
        
        try:
            analysis_str = await self._call_llm(intent_prompt, require_json=True)
            data = json.loads(analysis_str)

            # --- CASE 1: VIEW AGENDA ---
            if data.get("intent") == "view":
                print("📅 Orchestrator: Fetching Today's Agenda...")
                return await self.get_todays_agenda()

            # --- CASE 2: SCHEDULE EVENT ---
            if data.get("intent") == "schedule" and data.get("time_iso"):
                start_time = data["time_iso"]
                print(f"📅 Checking conflicts for: {start_time}")
                
                conflicts = await self.mail_helper.check_calendar_conflict(start_time)
                
                if conflicts:
                    c_name = conflicts[0].get('summary', 'an existing event')
                    return f"⚠️ **Conflict Detected!** You already have '{c_name}' at that time. Try another slot?"
                
                return await self.mail_helper.create_calendar_event(
                    summary=data.get("task_name", "Meeting"),
                    start_time=start_time
                )

            return "I couldn't identify if you want to view or schedule. Could you please clarify?"
            
        except Exception as e:
            return f"❌ Logic Error: {str(e)}"