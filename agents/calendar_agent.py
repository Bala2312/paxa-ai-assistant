import json
import asyncio
from .base_agent import BaseAgent
from services.calendar_service import get_todays_schedule

class CalendarAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            role_description=(
                "You are PAXA's highly intelligent Calendar Assistant. "
                "You will be provided with the user's upcoming calendar events. "
                "Your job is to read them and provide a concise, friendly overview of their day. "
                "Highlight any immediate meetings, busy blocks, or free time. "
                "Do NOT output JSON. Talk to the user naturally like a real human assistant."
            )
        )

    async def extract_tasks(self, user_input: str) -> str:
        print("CalendarAgent: Fetching schedule from Google Calendar...")
        
        # Run Google API in a background thread so FastAPI doesn't time out
        events = await asyncio.to_thread(get_todays_schedule)
        
        print("CalendarAgent: Successfully fetched schedule!")
        
        if isinstance(events, str): 
            schedule_data = events 
        else:
            schedule_data = json.dumps(events, indent=2)
            
        augmented_prompt = f"User Request: {user_input}\n\nHere is the raw data of their upcoming events:\n{schedule_data}"
        
        print("CalendarAgent: Sending schedule data to Groq AI...")
        response = await self._call_llm(augmented_prompt, require_json=False)
        print("CalendarAgent: Groq successfully responded!")
        
        return response