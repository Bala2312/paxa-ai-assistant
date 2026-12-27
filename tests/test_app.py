import asyncio
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import main
from agents.base_agent import BaseAgent
from core import security
from core.errors import PaxaError
from core.inbox import InboxDigest
from core.orchestrator import Orchestrator
from core.timeutil import day_bounds, now, parse_time
from services.db_service import DbStore, init_db
from services.demo_service import DemoProvider, MemoryStore
from services.google_service import GoogleProvider

PASSWORD = "correct-horse-battery"


@pytest.fixture
def client():
    for limit in (main.login_by_ip, main.login_overall, main.demo_chat_by_ip, main.demo_chat_overall, main.demo_chat_burst):
        limit._hits.clear()
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def answers(monkeypatch):
    """Queue of replies the fake AI gives, in order."""
    queue = []

    async def ask(self, system, prompt, history=None, as_json=False):
        return queue.pop(0)
    monkeypatch.setattr(BaseAgent, "ask", ask)
    return queue


def tomorrow(hour):
    return (day_bounds(now())[1] + timedelta(hours=hour)).replace(tzinfo=None).isoformat()


def test_visitor_never_reaches_owner_data(client, monkeypatch):
    def fail(*a, **k):
        raise AssertionError("owner account used")
    for name in ("events", "emails", "send_email", "delete_event", "create_event"):
        monkeypatch.setattr(main.owner.provider, name, fail)
    main.owner.store.add_task("PRIVATE TASK")
    assert client.get("/api/v1/session").json()["mode"] == "demo"
    assert "PRIVATE TASK" not in client.get("/api/v1/today").text
    sent = client.post("/api/v1/email", json={"to": "a@b.co", "subject": "x", "body": "y"})
    assert sent.json() == {"sent": True, "simulated": True}
    for forged in ("9999999999.bad", "²." + "0" * 64, "", "abc"):
        assert not security.owner_cookie_ok(forged)
    client.cookies.set(main.OWNER_COOKIE, "9999999999." + "0" * 64)
    assert client.get("/api/v1/session").json()["mode"] == "demo"


def test_visitors_are_separate_from_each_other(client):
    client.post("/api/v1/tasks", json={"description": "only mine"})
    assert "only mine" in client.get("/api/v1/today").text
    client.cookies.clear()
    assert "only mine" not in client.get("/api/v1/today").text


def test_login_logout_and_lockout(client):
    assert client.post("/api/v1/login", json={"password": "wrong"}).status_code == 401
    ok = client.post("/api/v1/login", json={"password": PASSWORD})
    assert ok.status_code == 200 and "httponly" in ok.headers["set-cookie"].lower() and "samesite=strict" in ok.headers["set-cookie"].lower()
    assert client.get("/api/v1/session").json()["mode"] == "owner"
    client.post("/api/v1/logout")
    assert client.get("/api/v1/session").json()["mode"] == "demo"
    for _ in range(3):
        client.post("/api/v1/login", json={"password": "wrong"})
    assert client.post("/api/v1/login", json={"password": PASSWORD}).status_code == 429


def test_expired_cookie_and_missing_password(monkeypatch):
    monkeypatch.setattr(security.time, "time", lambda: 1000)
    cookie = security.new_owner_cookie()
    assert security.owner_cookie_ok(cookie)
    monkeypatch.setattr(security.time, "time", lambda: 1000 + security.SESSION_SECONDS + 1)
    assert not security.owner_cookie_ok(cookie)
    monkeypatch.setattr(security.config, "OWNER_ENABLED", False)
    assert not security.password_ok("") and not security.owner_cookie_ok(cookie)


def test_owner_tasks_survive_google_outage(client, monkeypatch):
    def down(*a, **k):
        raise PaxaError("Google is down")
    monkeypatch.setattr(main.owner.provider, "events", down)
    client.post("/api/v1/login", json={"password": PASSWORD})
    client.post("/api/v1/tasks", json={"description": "keep me"})
    task_id = main.owner.store.tasks()[-1]["id"]
    today = client.get("/api/v1/today").json()
    assert today["problem"] == "Google is down" and "keep me" in str(today["tasks"])
    # A failed booking must leave the task open.
    assert client.post(f"/api/v1/tasks/{task_id}/schedule", json={"start": tomorrow(9)}).status_code == 422
    assert "keep me" in str(client.get("/api/v1/today").json()["tasks"])


def test_task_complete_delete_schedule_conflict(client):
    ids = [t["id"] for t in client.get("/api/v1/today").json()["tasks"]]
    assert client.post(f"/api/v1/tasks/{ids[0]}/complete").status_code == 200
    assert client.delete(f"/api/v1/tasks/{ids[1]}").status_code == 200
    assert client.delete(f"/api/v1/tasks/{ids[1]}").status_code == 404
    clash = client.post(f"/api/v1/tasks/{ids[2]}/schedule", json={"start": tomorrow(11.5)})
    assert clash.status_code == 409 and "Mock interview" in clash.json()["detail"]
    assert client.post(f"/api/v1/tasks/{ids[2]}/schedule", json={"start": "nonsense"}).status_code == 422
    assert client.post(f"/api/v1/tasks/{ids[2]}/schedule", json={"start": tomorrow(16)}).status_code == 200
    assert client.get("/api/v1/today").json()["tasks"] == []


def test_chat_delete_only_offers_choices(client, answers):
    answers.append({"intent": "delete_event", "search": "gym", "date": None})
    before = len(client.get("/api/v1/today").json()["events"])
    reply = client.post("/api/v1/chat", json={"message": "delete gym"}).json()
    assert len(client.get("/api/v1/today").json()["events"]) == before
    if reply.get("delete_choices"):  # empty when the tests run late in the evening
        client.delete(f"/api/v1/events/{reply['delete_choices'][0]['id']}")
        assert len(client.get("/api/v1/today").json()["events"]) == before - 1
    answers.append({"intent": "delete_event", "search": "", "date": None})
    assert "delete_choices" not in client.post("/api/v1/chat", json={"message": "delete meeting"}).json()


def test_draft_recipient_is_never_invented(client, answers):
    answers += [{"intent": "draft_email"}, {"to": "ceo@invented.com", "subject": "Hi", "body": "Text"}]
    assert client.post("/api/v1/chat", json={"message": "email my boss"}).json()["draft"]["to"] == ""
    answers += [{"intent": "draft_email"}, {"reply_to_id": 0, "to": "evil@x.com", "subject": "", "body": "Text"}]
    draft = client.post("/api/v1/chat", json={"message": "reply to Meera"}).json()["draft"]
    assert draft["to"] == "meera.nair@example.com" and draft["subject"].startswith("Re: Slides")


def test_bad_ai_output_and_bad_input(client, answers):
    answers += [{"intent": "schedule", "title": "x", "start": "soonish"}]
    assert client.post("/api/v1/chat", json={"message": "book it"}).json()["problem"]
    assert client.post("/api/v1/chat", json={"message": ""}).status_code == 422
    for to in ("nope", "a@b.co, c@d.co", "a@b.co\nBcc: c@d.co"):
        assert client.post("/api/v1/email", json={"to": to, "subject": "s", "body": "b"}).status_code == 422


def test_demo_chat_is_limited(client, answers, monkeypatch):
    monkeypatch.setattr(main.demo_chat_burst, "limit", 1000)
    answers += [{"intent": "list_tasks"}] * 20
    codes = [client.post("/api/v1/chat", json={"message": "tasks"}).status_code for _ in range(21)]
    assert codes == [200] * 20 + [429]


def test_digest_summarises_once_and_ranks(answers):
    init_db()
    boss = Orchestrator(DemoProvider(), DbStore())
    digest = InboxDigest(boss)
    answers.append({"emails": [
        {"id": "4", "summary": "News", "importance": 1, "task": "Read it"},
        {"id": "0", "summary": "Wants slides", "importance": 3, "task": "Send Meera the slides"},
        {"id": "made-up", "summary": "x", "importance": 3, "task": "Ignore"}, "junk"]})
    answers.append({"emails": [{"id": i, "summary": "ok", "importance": 2, "task": None} for i in "123"]})
    asyncio.run(digest.check())
    assert [i["id"] for i in digest.items] == ["0", "4"] and digest.items[0]["urgent"]
    asyncio.run(digest.check())  # the three the AI skipped are asked about again
    asyncio.run(digest.check())  # nothing new, so the AI isn't asked
    assert [i["id"] for i in digest.items] == ["0", "1", "2", "3", "4"] and not answers
    tasks = [t["description"] for t in boss.store.tasks()]
    assert tasks.count("Send Meera the slides") == 1 and "Read it" not in tasks and "Ignore" not in tasks
    boss.provider._emails.pop(0)  # read in Gmail
    asyncio.run(digest.check())
    assert "0" not in [i["id"] for i in digest.items]


def test_digest_keeps_last_summary_when_google_fails():
    boss = Orchestrator(DemoProvider(), MemoryStore())
    digest = InboxDigest(boss)
    digest.items = [{"id": "old"}]

    def down(*a):
        raise PaxaError("Google is down")
    boss.provider.emails = down
    asyncio.run(digest.check())
    assert digest.view()["items"] == [{"id": "old"}] and digest.view()["problem"] == "Google is down"


def test_visitor_inbox_is_sample_data(client):
    main.digest.items = [{"summary": "PRIVATE MAIL"}]
    assert "PRIVATE MAIL" not in client.get("/api/v1/inbox").text
    client.post("/api/v1/login", json={"password": PASSWORD})
    assert "PRIVATE MAIL" in client.get("/api/v1/inbox").text


def test_task_goes_on_calendar_and_leaves_with_it(client, answers):
    def today():
        return client.get("/api/v1/today").json()
    client.post("/api/v1/tasks", json={"description": "Buy milk"})
    entry = next(e for e in today()["events"] if e["title"] == "Buy milk")
    assert entry["all_day"] and not entry["busy"]
    task = next(t for t in today()["tasks"] if t["description"] == "Buy milk")
    client.delete(f"/api/v1/tasks/{task['id']}")
    assert "Buy milk" not in str(today())
    # A booking replaces the all-day entry instead of adding a second one.
    client.post("/api/v1/tasks", json={"description": "Call bank"})
    task = next(t for t in today()["tasks"] if t["description"] == "Call bank")
    assert client.post(f"/api/v1/tasks/{task['id']}/schedule", json={"start": tomorrow(16)}).status_code == 200
    assert "Call bank" not in str(today())
    # A task with a time may overlap a meeting, because it is only a reminder.
    answers.append({"intent": "add_task", "title": "Ring Kavin", "start": tomorrow(11)})
    assert "tomorrow at 11:00 AM" in client.post("/api/v1/chat", json={"message": "x"}).json()["reply"]
    answers.append({"intent": "add_task", "title": "Late", "date": "2020-01-01"})
    assert client.post("/api/v1/chat", json={"message": "x"}).json()["problem"]


def test_task_is_kept_when_calendar_fails(client, monkeypatch):
    def down(*a, **k):
        raise PaxaError("Google is down")
    monkeypatch.setattr(main.owner.provider, "create_task_event", down)
    client.post("/api/v1/login", json={"password": PASSWORD})
    result = client.post("/api/v1/tasks", json={"description": "still here"}).json()
    assert result["problem"] and "still here" in str(main.owner.store.tasks())


def test_old_database_gains_event_column():
    from sqlalchemy import text
    from services.db_service import engine
    init_db()
    with engine.begin() as db:
        db.execute(text("ALTER TABLE tasks_followup DROP COLUMN event_id"))
    init_db()
    DbStore().add_task("migrated", "Low", "e1")
    assert DbStore().tasks()[-1]["event_id"] == "e1"


def test_all_day_event_and_past_booking():
    event = GoogleProvider._event({"id": "1", "start": {"date": "2026-12-25"}, "end": {"date": "2026-12-26"}})
    assert event["all_day"] and event["start"].startswith("2026-12-25T00:00:00+05:30")
    assert parse_time("2026-12-25T10:00:00Z").hour == 15
    with pytest.raises(PaxaError):
        asyncio.run(Orchestrator(DemoProvider(), MemoryStore()).calendar.schedule("x", now() - timedelta(hours=1)))
