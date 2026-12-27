"""Made-up inbox, calendar and tasks for visitors. Nothing here reaches a real account."""
from datetime import datetime, timedelta

from core.timeutil import day_bounds, now, parse_time


SAMPLE_DIGEST = [
    {"id": "0", "name": "Meera Nair", "subject": "Slides for the project review", "summary": "Needs your final slides by 1 PM today, before you meet.", "urgent": True},
    {"id": "1", "name": "Placement Cell", "subject": "Interview slot confirmation", "summary": "Mock interview tomorrow at 11 AM. Reply by 6 PM today to keep your slot.", "urgent": True},
    {"id": "3", "name": "Arjun Rao", "subject": "Dataset access", "summary": "Asks you to check the shared dataset folder opens before the 9 PM call.", "urgent": False},
    {"id": "2", "name": "Library", "subject": "Book due tomorrow", "summary": "'Designing Data-Intensive Applications' is due back tomorrow by 5 PM.", "urgent": False},
    {"id": "4", "name": "Weekly Digest", "subject": "This week in tech", "summary": "Newsletter with ten articles from this week.", "urgent": False},
]


class DemoProvider:
    configured = True

    def __init__(self):
        midnight, _ = day_bounds(now())
        self._events, self._next = [], 1
        for title, hour, minutes in (
            ("Team stand-up", 10, 30), ("Lunch with Kavin", 13, 60),
            ("Project review with Meera", 15, 60), ("Gym", 18.5, 60),
        ):
            self._add(title, midnight + timedelta(hours=hour), minutes)
        self._add("Mock interview", midnight + timedelta(days=1, hours=11), 45)
        self._emails = [{"id": str(i), "name": n, "address": a, "subject": s, "snippet": b, "date": ""} for i, (n, a, s, b) in enumerate((
            ("Meera Nair", "meera.nair@example.com", "Slides for the project review", "Please send me the final slides by 1 PM today so I can go through them before we meet."),
            ("Placement Cell", "placements@example.edu", "Interview slot confirmation", "Your mock interview is tomorrow at 11:00 AM. Reply by 6 PM today to confirm your slot."),
            ("Library", "library@example.edu", "Book due tomorrow", "'Designing Data-Intensive Applications' is due back tomorrow by 5 PM."),
            ("Arjun Rao", "arjun.rao@example.com", "Dataset access", "I have shared the dataset folder. Can you check that you can open it before tonight's call at 9 PM?"),
            ("Weekly Digest", "news@example.com", "This week in tech", "Ten articles you may have missed this week."),
        ))]

    def _add(self, title: str, start: datetime, minutes: int) -> dict:
        event = {"id": f"demo-{self._next}", "title": title, "start": start.isoformat(),
                 "end": (start + timedelta(minutes=minutes)).isoformat(), "all_day": False, "busy": True}
        self._next += 1
        self._events.append(event)
        return event

    def events(self, start: datetime, end: datetime, search: str = "") -> list[dict]:
        words = search.lower().split()
        return sorted((e for e in self._events
                       if parse_time(e["end"]) > start and parse_time(e["start"]) < end
                       and all(w in e["title"].lower() for w in words)), key=lambda e: e["start"])

    def create_event(self, title: str, start: datetime, minutes: int) -> dict:
        return self._add(title, start, minutes)

    def create_task_event(self, title: str, start: datetime, all_day: bool) -> dict:
        event = self._add(title, day_bounds(start)[0] if all_day else start, 24 * 60 if all_day else 30)
        event.update(all_day=all_day, busy=False)
        return event

    def delete_event(self, event_id: str):
        self._events = [e for e in self._events if e["id"] != event_id]

    def emails(self, unread_only: bool, limit: int) -> list[dict]:
        return self._emails[:limit]

    def send_email(self, to: str, subject: str, body: str, reply_to: str | None = None):
        pass


class MemoryStore:
    def __init__(self):
        self._tasks, self._messages, self._next = [], [], 1
        self.add_task("Send final slides to Meera", "High")
        self.add_task("Return the library book", "Medium")
        self.add_task("Book train tickets for the weekend", "Low")

    def tasks(self) -> list[dict]:
        return [dict(t) for t in self._tasks]

    def add_task(self, description: str, priority: str = "Medium", event_id: str | None = None) -> int:
        self._tasks = self._tasks[-49:] + [{"id": self._next, "description": description, "priority": priority, "event_id": event_id}]
        self._next += 1
        return self._next - 1

    def set_task(self, task_id: int, status: str, scheduled_time: str | None = None) -> bool:
        return self.delete_task(task_id)

    def delete_task(self, task_id: int) -> bool:
        before = len(self._tasks)
        self._tasks = [t for t in self._tasks if t["id"] != task_id]
        return len(self._tasks) < before

    def history(self, limit: int = 6) -> list[dict]:
        return self._messages[-limit:]

    def save_message(self, role: str, content: str):
        self._messages = self._messages[-19:] + [{"role": role, "content": content}]
