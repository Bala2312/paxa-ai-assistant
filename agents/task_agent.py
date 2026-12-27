import asyncio

from agents.base_agent import BaseAgent


class TaskAgent(BaseAgent):
    async def add(self, description: str, priority: str) -> dict:
        priority = priority if priority in ("High", "Medium", "Low") else "Medium"
        await asyncio.to_thread(self.store.add_task, description[:300], priority)
        return {"changed": True, "reply": f"Added **{description[:300]}** to your tasks."}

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
