import asyncio
import re

from agents.base_agent import UNTRUSTED, BaseAgent
from core.timeutil import now

ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _listing(emails: list[dict]) -> str:
    return "\n".join(f"[id {e['id']}] From: {e['name']} <{e['address']}> | Subject: {e['subject']} | {e['snippet']}" for e in emails)


class MailAgent(BaseAgent):
    async def summarise(self, request: str) -> dict:
        emails = await asyncio.to_thread(self.provider.emails, True, 10)
        if not emails:
            return {"reply": "You have no unread email."}
        reply = await self.ask(
            f"You are PAXA, a concise executive assistant. It is {now():%A %d %B %Y, %H:%M}. {UNTRUSTED} "
            "Say what needs action, most urgent first, as at most five short markdown bullets: "
            "**what to do**, then who asked and any deadline. Mention only facts from the emails. "
            "End with one line counting the emails that need nothing. Never show ids.",
            f"Request: {request}\n\nUnread emails:\n{_listing(emails)}",
        )
        return {"reply": reply}

    async def draft(self, request: str, history: list[dict]) -> dict:
        """Writes a draft. It is only sent when the user approves it on screen."""
        emails = await asyncio.to_thread(self.provider.emails, False, 10)
        data = await self.ask(
            f"You draft emails for the user. It is {now():%A %d %B %Y}. {UNTRUSTED} "
            'Return JSON: {"reply_to_id": id of the inbox email being answered or null, "to": address or "", '
            '"subject": string, "body": string}. Be professional and brief. Never invent facts, names or addresses. '
            "Leave the closing signature without a name unless the user gave it.",
            f"Request: {request}\n\nRecent inbox:\n{_listing(emails)}", history, as_json=True,
        )
        original = next((e for e in emails if e["id"] == str(data.get("reply_to_id"))), None)
        subject = str(data.get("subject") or "").replace("\n", " ").strip()
        if original:
            to = original["address"]
            subject = original["subject"] if original["subject"].lower().startswith("re:") else f"Re: {original['subject']}"
        else:
            # Accept only an address the user typed or one that is in the inbox.
            known = {a.lower() for a in ADDRESS.findall(request)} | {e["address"].lower() for e in emails}
            to = str(data.get("to") or "").strip()
            to = to if to.lower() in known else ""
        return {
            "reply": "Here's a draft. It won't be sent until you approve it." if to
            else "Here's a draft. Add the recipient's address, then approve it.",
            "draft": {"to": to, "subject": subject, "body": str(data.get("body") or "").strip(),
                      "reply_to": original["id"] if original else None},
        }

    async def find_urgent(self, emails: list[dict]) -> list[str]:
        data = await self.ask(
            f"Pick emails that need the user's action within a day: interviews, offers, deadlines, urgent personal requests. "
            f"Never pick newsletters, promotions or automatic notices. {UNTRUSTED} "
            'Return JSON: {"urgent": [{"id": string, "task": "short action, at most 12 words"}]}.',
            f"It is {now():%A %d %B %Y, %H:%M}.\n{_listing(emails)}", as_json=True,
        )
        ids = {e["id"] for e in emails}
        picked = data.get("urgent") if isinstance(data.get("urgent"), list) else []
        return [str(p["task"])[:200] for p in picked if isinstance(p, dict) and str(p.get("id")) in ids and p.get("task")]
