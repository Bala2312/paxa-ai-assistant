import asyncio
from datetime import datetime, timedelta

from agents.base_agent import BaseAgent
from core.errors import PaxaError
from core.timeutil import clock, day_name, now


class TaskAgent(BaseAgent):
    async def add(self, description: str, priority: str = "Medium", day: datetime | None = None, timed: bool = False) -> dict:
        """Save a task and put it on the calendar: at its time, or all day when it has none."""
        description = description[:300]
        priority = priority if priority in ("High", "Medium", "Low") else "Medium"
        start = day or now()
        if (timed and start < now() - timedelta(minutes=5)) or start.date() < now().date():
            raise PaxaError(f"{day_name(start).capitalize()}{f' at {clock(start)}' if timed else ''} has already passed. Pick a later time.")
        event_id, problem = None, None
        try:
            event_id = (await asyncio.to_thread(self.provider.create_task_event, description, start, not timed))["id"]
        except PaxaError as error:
            problem = str(error)  # a calendar problem must not lose the task
        await asyncio.to_thread(self.store.add_task, description, priority, event_id)
        if problem:
            return {"changed": True, "problem": True, "reply": f"Added **{description}** to your tasks, but not to your calendar. {problem}"}
        when = f"{day_name(start)} at {clock(start)}" if timed else f"{day_name(start)}, all day"
        return {"changed": True, "reply": f"Added **{description}** to your tasks and your calendar ({when})."}

    async def delete(self, task_id: int) -> bool:
        """Remove a task and the calendar entry PAXA made for it."""
        task = next((t for t in await asyncio.to_thread(self.store.tasks) if t["id"] == task_id), None)
        if task and task["event_id"]:
            await asyncio.to_thread(self.provider.delete_event, task["event_id"])
        return await asyncio.to_thread(self.store.delete_task, task_id)

    async def list(self) -> dict:
        tasks = await asyncio.to_thread(self.store.tasks)
        if not tasks:
            return {"reply": "You have no open tasks."}
        return {"reply": "Your open tasks:\n" + "\n".join(f"- {t['description']} ({t['priority']})" for t in tasks)}

    async def complete(self, task_id) -> dict:
        tasks = await asyncio.to_thread(self.store.tasks)
        task = next((t for t in tasks if str(t["id"]) == str(task_id)), None)
        if not task:
            return {"reply": "I couldn't tell which task you mean. Tick it off in your task list instead."}
        await asyncio.to_thread(self.store.set_task, task["id"], "Completed")
        return {"changed": True, "reply": f"Marked **{task['description']}** as done."}
