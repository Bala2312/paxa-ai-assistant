from fastapi import FastAPI
import json  # <-- We need this to parse the AI's string!
from core.orchestrator import paxa_boss
from fastapi import FastAPI
from pydantic import BaseModel
from core.orchestrator import paxa_boss
from services.db_service import init_db

# Initialize the database on startup
init_db()

app = FastAPI(
    title="PAXA AI Assistant API",
    description="The backend API for the Personal AI eXecutive Assistant.",
    version="0.1.0"
)


app = FastAPI(
    title="PAXA AI Assistant API",
    version="0.1.0",
    description="The backend API for the Personal AI eXecutive Assistant."
)

@app.get("/")
def read_root():
    return {"message": "PAXA API is online."}

@app.post("/api/v1/chat", summary="Chat With Paxa")
async def chat_with_paxa(message: str):
    """
    The main entrance for the user to talk to PAXA.
    """
    # 1. Get the raw text string from the AI
    raw_response = await paxa_boss.route_request(message)
    
    # 2. Try to convert that text string into a real JSON dictionary
    try:
        parsed_json = json.loads(raw_response)
        return {"paxa_response": parsed_json}
    except json.JSONDecodeError:
        # If the AI accidentally forgets to format as JSON, just return the text
        return {"paxa_response": raw_response}