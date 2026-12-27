"""The unread-email summary PAXA refreshes every few minutes."""
import asyncio

from core.errors import PaxaError
from core.timeutil import now

SHOWN, CHECKED = 5, 10


class InboxDigest:
    def __init__(self, boss):
        self.boss = boss
        self.known: dict[str, dict] = {}  # email id -> description, so each email goes to the AI once
        self.items: list[dict] = []
        self.checked_at: str | None = None
        self.problem: str | None = None

    async def check(self):
        try:
            emails = await asyncio.to_thread(self.boss.provider.emails, True, CHECKED)
            new = [e for e in emails if e["id"] not in self.known]
            if new:
                described = await self.boss.mail.describe(new)
                await self._add_urgent_tasks(described)
                self.known.update(described)
            self.known = {e["id"]: self.known[e["id"]] for e in emails if e["id"] in self.known}
            # Most important first; Gmail already lists the newest first within each level.
            ranked = sorted((e for e in emails if e["id"] in self.known), key=lambda e: -self.known[e["id"]]["importance"])
            self.items = [{"id": e["id"], "name": e["name"], "subject": e["subject"], "summary": self.known[e["id"]]["summary"],
                           "urgent": self.known[e["id"]]["importance"] == 3} for e in ranked[:SHOWN]]
            self.checked_at, self.problem = now().isoformat(), None
        except PaxaError as error:
            self.problem = str(error)

    async def _add_urgent_tasks(self, described: dict[str, dict]):
        store = self.boss.store
        fresh = await asyncio.to_thread(store.unseen, list(described))
        for email_id in fresh:
            if described[email_id]["task"]:
                await asyncio.to_thread(store.add_task, described[email_id]["task"], "High")
        await asyncio.to_thread(store.mark_seen, list(fresh))

    def view(self) -> dict:
        return {"items": self.items, "checked_at": self.checked_at, "problem": self.problem}
