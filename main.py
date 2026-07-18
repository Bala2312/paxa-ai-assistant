import os 
import sys

def write_cloud_file(filename, env_var_name):
    content = os.getenv(env_var_name)
    if content:
        # Path 1: Root directory folder
        paths = [filename, os.path.join("services", filename)]
        for path in paths:
            dir_name = os.path.dirname(path)
            if dir_name and not os.path.exists(dir_name):
                os.makedirs(dir_name, exist_ok=True)
            with open(path, "w") as f:
                f.write(content)
        print(file=sys.stderr) # Clear log line

# Write credentials and tokens to all potential paths
write_cloud_file("credentials.json", "GOOGLE_CREDENTIALS_CONTENT")
write_cloud_file("token.json", "GOOGLE_TOKEN_CONTENT")

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
    def disabled_run_local_server(*args, **kwargs):
        raise RuntimeError(
            "Google OAuth attempted a browser login! This means your token.json "
            "is either missing from the Render Env Variables, or it has expired. "
            "Please check your Render Environment settings."
        )
    InstalledAppFlow.run_local_server = disabled_run_local_server
except ImportError:
    pass
import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException
from core.orchestrator import paxa_boss
from services.db_service import (
    init_db, add_proactive_task, get_pending_tasks, 
    SessionLocal, TaskFollowup
)



from fastapi import FastAPI
from core.orchestrator import paxa_boss
# ... import any other things you need here ...

app = FastAPI()

@app.get("/")
def health_check():
    return {"status": "healthy", "message": "PAXA Backend is active"}
# --- PAXA Background Heartbeat ---
async def paxa_heartbeat():
    """Proactive background process: Inbox Scanning + Scheduling Briefs."""
    print("🫀 PAXA Heartbeat started...")
    
    # Wait for Google API Services to initialize properly
    await asyncio.sleep(5) 
    
    while True:
        now = datetime.now()
        print(f"🔍 [{now.strftime('%H:%M')}] PAXA Scanning for urgent items...")
        
        try:
            # Safety check: Ensure the MailAgent is ready and has the method
            if hasattr(paxa_boss.mail_agent, 'extract_tasks'):
                hidden_prompt = """
                Read unread emails. If urgent (internship, interview, offer), 
                reply ONLY with '🚨 PROACTIVE ALERT: [Summary]'. 
                Otherwise reply 'NO_URGENT_MAILS'.
                """
                response = await paxa_boss.mail_agent.extract_tasks(hidden_prompt)
                
                if "🚨 PROACTIVE ALERT:" in response:
                    add_proactive_task(response.strip(), priority="High")
                    print("✅ Urgent item logged to DB.")
            else:
                print("⏳ Heartbeat: Waiting for MailAgent to initialize...")

        except Exception as e:
            print(f"⚠️ Scan Error: {e}")

        # MORNING BRIEF (Triggered at 8:00 AM)
        if now.hour == 8 and now.minute == 0:
            tasks = get_pending_tasks()
            print(f"☀️ MORNING BRIEF: {len(tasks)} tasks pending.")

        await asyncio.sleep(300) # Check every 5 minutes

# --- FastAPI Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    heartbeat_task = asyncio.create_task(paxa_heartbeat())
    yield
    heartbeat_task.cancel()

app = FastAPI(title="PAXA Assistant PRO", version="0.4.0", lifespan=lifespan)

# --- UI DATA ENDPOINTS ---

@app.get("/api/v1/tasks")
async def fetch_tasks():
    """Returns the live Task List for the Streamlit Sidebar."""
    tasks = get_pending_tasks()
    return {
        "tasks": [
            {
                "id": t.id, 
                "description": t.description, 
                "priority": t.priority, 
                "status": t.status
            } for t in tasks
        ]
    }

@app.post("/api/v1/schedule-task")
async def schedule_task(task_id: int, start_time: str):
    """Checks for Calendar conflicts and schedules the event."""
    db = SessionLocal()
    try:
        task = db.query(TaskFollowup).filter(TaskFollowup.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        # 1. Conflict Check
        conflicts = await paxa_boss.mail_agent.check_calendar_conflict(start_time)
        if conflicts:
            conflict_name = conflicts[0].get('summary', 'an existing event')
            return {"status": "conflict", "message": f"⚠️ Conflict: {conflict_name}"}

        # 2. Create Event (MailAgent handles +1hr logic)
        result = await paxa_boss.mail_agent.create_calendar_event(
            summary=task.description,
            start_time=start_time
        )
        
        # 3. Update Status
        task.status = "Scheduled"
        db.commit()
        return {"status": "success", "detail": result}

    except Exception as e:
        print(f"❌ Schedule Error: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        db.close()

@app.post("/api/v1/chat")
async def chat_with_paxa(message: str):
    """Main Chat Endpoint - Routed through Orchestrator."""
    try:
        raw_response = await paxa_boss.route_request(message)
        return {"paxa_response": raw_response}
    except Exception as e:
        return {"paxa_response": f"⚠️ PAXA Error: {str(e)}"}

@app.post("/api/v1/execute-action")
async def execute_action(action_type: str, recipient: str, subject: str, body: str):
    """Handles specific tools like sending emails."""
    try:
        if action_type == "send_email":
            result = await paxa_boss.mail_agent.send_email(recipient, subject, body)
            return {"status": "success", "detail": result}
        return {"status": "error", "detail": "Unknown action"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)