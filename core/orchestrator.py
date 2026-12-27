import asyncio

from agents.base_agent import BaseAgent
from agents.calendar_agent import CalendarAgent
from agents.mail_agent import MailAgent
from agents.task_agent import TaskAgent
from core.errors import PaxaError
from core.timeutil import now, parse_time

ROUTER = """You route requests for PAXA, an executive assistant. Now: {now}. Open tasks: {tasks}
Return JSON with "intent" and only the fields that intent needs:
- "agenda": see the calendar. "date" (YYYY-MM-DD)
- "schedule": add a calendar event. "title", "start" (YYYY-MM-DDTHH:MM:SS), "minutes" (default 60)
- "delete_event": remove a calendar event. "search" (words from its title, or ""), "date" or null
- "read_email": read, check or summarise the inbox
- "draft_email": write, reply to or send an email
- "add_task": add a to-do or reminder. "title", "priority" (High, Medium or Low)
- "list_tasks": see to-dos
- "complete_task": finish or remove a to-do. "task_id" (from the open tasks)
- "chat": anything else
Work out dates like "tomorrow" or "Friday" from the current time. If the user wants an event and gives a time, always use "schedule", even if other details are missing:
make a short title such as "Call". If they give no time, use "chat".
Use the conversation to resolve words like "it" or "that"."""

CHAT = """You are PAXA, a professional and friendly executive assistant. Now: {now}. Answer in a few short sentences.
You can show the calendar, book events, delete events the user picks, summarise unread email, draft emails and track tasks.
You cannot move events, invite people or search the web. In this reply you have done none of those things, so never claim that you have. If details are missing, ask for them."""


class Orchestrator(BaseAgent):
    def __init__(self, provider, store):
        super().__init__(provider, store)
        self.mail = MailAgent(provider, store)
        self.calendar = CalendarAgent(provider, store)
        self.tasks = TaskAgent(provider, store)

    async def handle(self, message: str) -> dict:
        history = await asyncio.to_thread(self.store.history)
        try:
            result = await self._route(message, history)
        except PaxaError as error:
            result = {"reply": str(error), "problem": True}
        saved = result["reply"]
        if result.get("draft"):
            saved += f"\nTo: {result['draft']['to']}\nSubject: {result['draft']['subject']}\n{result['draft']['body']}"
        await asyncio.to_thread(self.store.save_message, "user", message)
        await asyncio.to_thread(self.store.save_message, "assistant", saved)
        return result

    async def _route(self, message: str, history: list[dict]) -> dict:
        tasks = await asyncio.to_thread(self.store.tasks)
        moment = f"{now():%A %Y-%m-%d %H:%M}"
        listing = "; ".join(f"{t['id']}: {t['description']}" for t in tasks) or "none"
        plan = await self.ask(ROUTER.format(now=moment, tasks=listing), message, history, as_json=True)
        text = lambda key: str(plan.get(key) or "").strip()
        date = parse_time(text("date")) if text("date") else None

        match plan.get("intent"):
            case "agenda":
                return await self.calendar.agenda(date or now())
            case "schedule" if text("start"):
                minutes = plan.get("minutes")
                return await self.calendar.schedule(text("title") or "Meeting", parse_time(text("start")),
                                                    int(minutes) if isinstance(minutes, (int, float)) else 60)
            case "delete_event":
                return await self.calendar.find_to_delete(text("search"), date)
            case "read_email":
                return await self.mail.summarise(message)
            case "draft_email":
                return await self.mail.draft(message, history)
            case "add_task" if text("title"):
                return await self.tasks.add(text("title"), text("priority"))
            case "list_tasks":
                return await self.tasks.list()
            case "complete_task":
                return await self.tasks.complete(plan.get("task_id"))
        return {"reply": await self.ask(CHAT.format(now=moment), message, history)}
