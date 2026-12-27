import asyncio
from datetime import datetime, timedelta

from agents.base_agent import BaseAgent
from core.errors import PaxaError
from core.timeutil import clock, day_bounds, day_name, now, parse_time


class CalendarAgent(BaseAgent):
    async def day(self, day: datetime) -> list[dict]:
        return await asyncio.to_thread(self.provider.events, *day_bounds(day))

    async def agenda(self, day: datetime) -> dict:
        events = await self.day(day)
        name = day_name(day)
        if not events:
            return {"reply": f"Your calendar is clear {name}."}
        lines = [f"- **{'All day' if e['all_day'] else clock(parse_time(e['start']))}** {e['title']}" for e in events]
        return {"reply": f"Here's your calendar for {name}:\n" + "\n".join(lines)}

    async def schedule(self, title: str, start: datetime, minutes: int = 60) -> dict:
        if start < now() - timedelta(minutes=5):
            raise PaxaError(f"{clock(start)} {day_name(start)} has already passed. Pick a later time.")
        minutes = min(max(minutes, 5), 24 * 60)
        # Check and create must see the same calendar, so any failure here stops the booking.
        nearby = await asyncio.to_thread(self.provider.events, start, start + timedelta(minutes=minutes))
        clash = next((e for e in nearby if e["busy"] and not e["all_day"]), None)
        if clash:
            return {"conflict": True, "reply": f"You already have **{clash['title']}** from {clock(parse_time(clash['start']))} "
                                               f"to {clock(parse_time(clash['end']))} {day_name(start)}. Nothing was booked. Try another time."}
        event = await asyncio.to_thread(self.provider.create_event, title, start, minutes)
        return {"changed": True, "event": event, "reply": f"Booked **{title}** for {clock(start)} {day_name(start)}."}

    async def find_to_delete(self, search: str, day: datetime | None) -> dict:
        """Offers matches. Nothing is deleted until the user picks one."""
        if not search and not day:
            return {"reply": "Which event should I delete? Tell me its name or its day."}
        window = day_bounds(day) if day else (now() - timedelta(hours=12), now() + timedelta(days=60))
        events = await asyncio.to_thread(self.provider.events, *window, search)
        if not events:
            return {"reply": f"I couldn't find {f'an event called “{search}”' if search else 'any events'} "
                             f"{day_name(day) if day else 'in the next 60 days'}."}
        return {"reply": "Choose the event to delete.", "delete_choices": events[:5]}
