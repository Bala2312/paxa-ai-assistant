from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
import datetime

# 1. Setup the Engine
DB_PATH = "sqlite:///paxa_enterprise.db"
Base = declarative_base()
engine = create_engine(DB_PATH, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# --- THE SCHEMA ---

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, default="Admin")

class EmailData(Base):
    __tablename__ = 'email_data'
    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String)
    subject = Column(String)
    received_at = Column(DateTime, default=datetime.datetime.utcnow)
    analysis = relationship("AiEmailAnalysis", back_populates="email", uselist=False)

class AiEmailAnalysis(Base):
    __tablename__ = 'ai_email_analysis'
    id = Column(Integer, primary_key=True, index=True)
    email_id = Column(Integer, ForeignKey('email_data.id'))
    urgency_score = Column(Float)
    intent_label = Column(String)
    suggested_draft = Column(Text)
    email = relationship("EmailData", back_populates="analysis")

class TaskFollowup(Base):
    __tablename__ = 'tasks_followup'
    id = Column(Integer, primary_key=True, index=True)
    description = Column(Text)
    priority = Column(String) 
    status = Column(String, default="Pending")
    scheduled_time = Column(String, nullable=True) 
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class ChatHistory(Base):
    __tablename__ = 'chat_history'
    id = Column(Integer, primary_key=True, index=True)
    role = Column(String)
    content = Column(Text)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

# --- DATABASE FUNCTIONS ---

def init_db():
    Base.metadata.create_all(bind=engine)
    print("🗄️ Enterprise Database Schema initialized!")

def save_message(role: str, content: str):
    db = SessionLocal()
    try:
        msg = ChatHistory(role=role, content=content)
        db.add(msg)
        db.commit()
    finally:
        db.close()

# ✅ ADDED: This fixes your ImportError
def get_chat_history(limit=5):
    db = SessionLocal()
    try:
        rows = db.query(ChatHistory).order_by(ChatHistory.id.desc()).limit(limit * 2).all()
        return [{"role": r.role, "content": r.content} for r in reversed(rows)]
    finally:
        db.close()

def add_proactive_task(description: str, priority="High"):
    db = SessionLocal()
    try:
        new_task = TaskFollowup(description=description, priority=priority)
        db.add(new_task)
        db.commit()
    finally:
        db.close()

def get_pending_tasks():
    db = SessionLocal()
    try:
        return db.query(TaskFollowup).filter(TaskFollowup.status == "Pending").all()
    finally:
        db.close()

def update_task_schedule(task_id: int, iso_time: str):
    db = SessionLocal()
    try:
        task = db.query(TaskFollowup).filter(TaskFollowup.id == task_id).first()
        if task:
            task.scheduled_time = iso_time
            db.commit()
    finally:
        db.close()

def complete_task(task_id: int):
    db = SessionLocal()
    try:
        task = db.query(TaskFollowup).filter(TaskFollowup.id == task_id).first()
        if task:
            task.status = "Completed"
            db.commit()
    finally:
        db.close()

def delete_task(task_id: int):
    db = SessionLocal()
    try:
        task = db.query(TaskFollowup).filter(TaskFollowup.id == task_id).first()
        if task:
            db.delete(task)
            db.commit()
            return True
        return False
    finally:
        db.close()