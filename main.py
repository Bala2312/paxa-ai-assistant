from fastapi import FastAPI
from models.schemas import Email
from agents.mail_agent import MailAgent

app = FastAPI(title="PAXA AI Assistant API")
mail_agent = MailAgent() # Initialize the agent

@app.get("/")
async def root():
    return {"status": "online"}

@app.post("/api/v1/test-mail-extraction")
async def test_mail(email: Email):
    """
    Test endpoint to see if the Mail Agent can process a dummy email.
    """
    result = await mail_agent.analyze_email(email)
    return {"analysis": result}