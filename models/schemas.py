from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# 1. Standard Email Structure
class Email(BaseModel):
    id: str
    sender: str
    subject: str
    body: str
    received_at: datetime

# 2. Standard Task Structure (What the AI will extract)
class Task(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: str = Field(default="normal", description="Can be high, normal, or low")

# 3. Standard AI Output (How the Agent replies to the Orchestrator)
class AgentResponse(BaseModel):
    intent: str = Field(description="The main goal of the user's message")
    confidence_score: float
    extracted_tasks: List[Task] = []
    suggested_reply: Optional[str] = None