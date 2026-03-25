from fastapi import FastAPI
from core.orchestrator import paxa_boss

app = FastAPI(title="PAXA AI Assistant API")

@app.get("/")
async def root():
    return {"status": "online", "message": "PAXA Boss is in the building!"}

@app.post("/api/v1/chat")
async def chat_with_paxa(message: str):
    """
    The main entrance for the user to talk to PAXA.
    """
    response = await paxa_boss.route_request(message)
    return {"paxa_response": response}