"""Checks real AI answers against sample data: python tests/live_routing.py"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
from core.orchestrator import Orchestrator
from core.timeutil import parse_time
from services.demo_service import DemoProvider, MemoryStore

CASES = [
    ("What's on my calendar today?", lambda r: "stand-up" in r["reply"]),
    ("Book a dentist appointment tomorrow at 5pm", lambda r: r.get("changed") and r["event"]["start"][11:16] == "17:00"),
    ("Schedule a call tomorrow at 11:15 am", lambda r: r.get("conflict")),
    ("Cancel my mock interview", lambda r: r["delete_choices"][0]["title"] == "Mock interview"),
    ("Read my unread email", lambda r: "Meera" in r["reply"] or "slides" in r["reply"].lower()),
    ("Reply to Meera that the slides will be there by noon", lambda r: r["draft"]["to"] == "meera.nair@example.com"),
    ("Remind me to pay the electricity bill", lambda r: r.get("changed") and "lectricity" in r["reply"]),
    ("Add a task to submit the report on Friday at 4pm", lambda r: "Friday" in r["reply"] and "4:00 PM" in r["reply"]),
    ("Book a haircut on Wednesday at 6pm", lambda r: parse_time(r["event"]["start"]).strftime("%A %H") == "Wednesday 18"),
    ("I returned the library book, tick it off", lambda r: r.get("changed") and "library" in r["reply"]),
    ("Clear my tasks for the weekend", lambda r: "delete_choices" not in r),
    ("Thanks, what can you do?", lambda r: len(r["reply"]) > 20),
]


async def run(text, check):
    reply = await Orchestrator(DemoProvider(), MemoryStore()).handle(text)
    try:
        ok = not reply.get("problem") and bool(check(reply))
    except (KeyError, IndexError):
        ok = False
    return f"{'PASS' if ok else 'FAIL'}  {text}\n      {str(reply)[:260]}", ok


async def main():
    wanted = sys.argv[1:]  # optional case numbers, starting at 0
    results = []
    for number, case in enumerate(CASES):
        if not wanted or str(number) in wanted:
            results.append(await run(*case))
            await asyncio.sleep(3)  # stay under the free AI tier's per-minute limit
    print("\n".join(line for line, _ in results))
    sys.exit(not all(ok for _, ok in results))

asyncio.run(main())
