from fastapi import FastAPI
from pydantic import BaseModel

# Initialize the PAXA API
app = FastAPI(
    title="PAXA AI Assistant API",
    description="The core backend for PAXA",
    version="1.0.0"
)

# A simple health-check route to make sure the server is awake
@app.get("/")
async def root():
    return {"status": "online", "message": "PAXA Backend Engine is running!"}

# A placeholder route for when we connect the AI later
@app.post("/api/v1/process-text")
async def process_text(text: str):
    # Later, this will send the text to your Orchestrator/Agents!
    return {"received_text": text, "status": "pending_ai_processing"}