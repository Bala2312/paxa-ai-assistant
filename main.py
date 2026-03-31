import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from core.orchestrator import paxa_boss
from services.db_service import init_db, add_task

async def paxa_heartbeat():
    """PAXA's proactive background process using REAL emails."""
    print("🫀 PAXA Heartbeat started...")
    
    while True:
        # Wait 60 seconds before checking so the server has time to start completely
        await asyncio.sleep(60) 
        
        print("🔍 PAXA Background: Scanning REAL inbox for urgent items...")
        
        try:
            # 1. We send a "hidden" prompt directly to the Mail Agent
            hidden_prompt = """
            Read my latest unread emails. Check if any of them contain the words 'urgent', 'internship', 'interview', 'action required', or 'offer'. 
            If you find one, reply ONLY with a short summary starting exactly with '🚨 PROACTIVE ALERT:'. 
            If you do NOT find any urgent emails, reply with EXACTLY the word 'NO_URGENT_MAILS'. Do not say anything else.
            """
            
            # 2. The Mail Agent fetches real emails and asks Llama 3.1 to analyze them!
            response = await paxa_boss.mail_agent.extract_tasks(hidden_prompt)
            
            # 3. We parse the AI's response
            if "NO_URGENT_MAILS" not in response and "🚨 PROACTIVE ALERT:" in response:
                add_task(response.strip())
                print("✅ PAXA Background: Urgent email found! Added to To-Do list.")
            else:
                print("😴 PAXA Background: Inbox is safe. Nothing urgent.")
                
        except Exception as e:
            print(f"⚠️ PAXA Background Error: {e}")
        
        # Sleep for 5 minutes (300 seconds) before checking again to avoid hitting Google API rate limits
        await asyncio.sleep(300) 


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize the database on startup
    init_db()
    
    # 2. Start PAXA's heartbeat in the background!
    heartbeat_task = asyncio.create_task(paxa_heartbeat())
    
    yield # This tells FastAPI to run the main web server now
    
    # 3. Shut down the heartbeat safely when you stop the server
    heartbeat_task.cancel()


# Initialize FastAPI with the new lifespan
app = FastAPI(
    title="PAXA AI Assistant API",
    description="The backend API for the Personal AI eXecutive Assistant.",
    version="0.1.0",
    lifespan=lifespan
)

@app.get("/")
def read_root():
    return {"message": "PAXA Backend is running! Go to /docs for the Swagger UI."}

@app.post("/api/v1/chat")
async def chat_with_paxa(message: str):
    """The main entrance for the user to talk to PAXA."""
    # Send the user's message to the Orchestrator
    raw_response = await paxa_boss.route_request(message)
    return {"paxa_response": raw_response}