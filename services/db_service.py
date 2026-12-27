"""Tasks, chat history and already-checked emails."""
import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from core.config import DATABASE_URL

Base = declarative_base()
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine)


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class TaskFollowup(Base):
    __tablename__ = "tasks_followup"
    id = Column(Integer, primary_key=True, index=True)
    description = Column(Text)
    priority = Column(String)
    status = Column(String, default="Pending")
    scheduled_time = Column(String, nullable=True)
    event_id = Column(String, nullable=True)  # the task's own entry on the calendar
    created_at = Column(DateTime, default=_utcnow)


class ChatHistory(Base):
    __tablename__ = "chat_history"
    id = Column(Integer, primary_key=True, index=True)
    role = Column(String)
    content = Column(Text)
    timestamp = Column(DateTime, default=_utcnow)


class SeenEmail(Base):
    """Emails the inbox watch has already judged, so one email never raises two alerts."""
    __tablename__ = "seen_emails"
    id = Column(String, primary_key=True)


def init_db():
    Base.metadata.create_all(bind=engine)
    # Databases made before tasks were linked to the calendar lack this column.
    if "event_id" not in {c["name"] for c in inspect(engine).get_columns("tasks_followup")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE tasks_followup ADD COLUMN event_id VARCHAR"))


class DbStore:
    def tasks(self) -> list[dict]:
        with SessionLocal() as db:
            rows = db.query(TaskFollowup).filter(TaskFollowup.status == "Pending").order_by(TaskFollowup.id).all()
            return [{"id": t.id, "description": t.description, "priority": t.priority, "event_id": t.event_id} for t in rows]

    def add_task(self, description: str, priority: str = "Medium", event_id: str | None = None) -> int:
        with SessionLocal() as db:
            task = TaskFollowup(description=description, priority=priority, event_id=event_id)
            db.add(task)
            db.commit()
            return task.id

    def set_task(self, task_id: int, status: str, scheduled_time: str | None = None) -> bool:
        with SessionLocal() as db:
            task = db.get(TaskFollowup, task_id)
            if not task or task.status != "Pending":
                return False
            task.status = status
            if scheduled_time:
                task.scheduled_time = scheduled_time
            db.commit()
            return True

    def delete_task(self, task_id: int) -> bool:
        with SessionLocal() as db:
            task = db.get(TaskFollowup, task_id)
            if not task:
                return False
            db.delete(task)
            db.commit()
            return True

    def history(self, limit: int = 6) -> list[dict]:
        with SessionLocal() as db:
            rows = db.query(ChatHistory).order_by(ChatHistory.id.desc()).limit(limit).all()
            return [{"role": r.role, "content": r.content} for r in reversed(rows)]

    def save_message(self, role: str, content: str):
        with SessionLocal() as db:
            db.add(ChatHistory(role=role, content=content))
            db.commit()

    def unseen(self, ids: list[str]) -> set[str]:
        with SessionLocal() as db:
            seen = {row.id for row in db.query(SeenEmail).filter(SeenEmail.id.in_(ids))}
        return set(ids) - seen

    def mark_seen(self, ids: list[str]):
        with SessionLocal() as db:
            for email_id in ids:
                db.merge(SeenEmail(id=email_id))
            db.commit()
