import os
import json
import base64
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from googleapiclient.discovery import build
from agents.base_agent import BaseAgent

class MailAgent(BaseAgent):
    def __init__(self):
        super().__init__(role_description="You are PAXA's Email and Calendar Specialist. You extract tasks from emails, draft replies, and manage Google Calendar events.")
        self.local_tz = 'Asia/Kolkata' # IST Timezone
        self.ist_offset = "+05:30"

    def _get_google_service(self, name, version):
        """Helper to build Google API services."""
        if not self.creds:
            return None
        return build(name, version, credentials=self.creds)

    def _format_iso_time(self, time_str: str):
        """Standardizes time strings for Google API."""
        clean_time = time_str.replace('Z', '')
        if 'T' not in clean_time:
            clean_time = f"{datetime.now().strftime('%Y-%m-%d')}T{clean_time}"
        return clean_time

    # --- CALENDAR METHODS ---

    async def delete_calendar_event(self, event_name: str):
        """Searches for an event by name and deletes it."""
        service = self._get_google_service('calendar', 'v3')
        if not service: return "❌ Calendar service unavailable."

        try:
            now = datetime.utcnow()
            time_min = (now - timedelta(days=7)).isoformat() + 'Z'
            
            events_result = service.events().list(
                calendarId='primary', q=event_name, timeMin=time_min,
                singleEvents=True, orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
            if not events:
                return f"🔍 Could not find an event named '{event_name}' on your calendar."

            event_id = events[0]['id']
            event_title = events[0].get('summary', 'Unknown Event')
            service.events().delete(calendarId='primary', eventId=event_id).execute()
            
            return f"🗑️ Successfully deleted '{event_title}' from your calendar."
            
        except Exception as e:
            return f"❌ Delete Error: {str(e)}"

    async def check_calendar_conflict(self, start_time: str):
        """Checks for conflicts using the correct IST offset."""
        service = self._get_google_service('calendar', 'v3')
        if not service: return []

        start_iso = self._format_iso_time(start_time)
        dt_start = datetime.fromisoformat(start_iso)
        dt_end = dt_start + timedelta(hours=1)

        events_result = service.events().list(
            calendarId='primary',
            timeMin=dt_start.isoformat() + self.ist_offset,
            timeMax=dt_end.isoformat() + self.ist_offset,
            singleEvents=True,
            orderBy='startTime'
        ).execute()

        return events_result.get('items', [])

    async def create_calendar_event(self, summary: str, start_time: str):
        """Creates a 1-hour event in IST."""
        service = self._get_google_service('calendar', 'v3')
        if not service: return "❌ Calendar service unavailable."

        start_iso = self._format_iso_time(start_time)
        dt_start = datetime.fromisoformat(start_iso)
        dt_end = dt_start + timedelta(hours=1)

        event = {
            'summary': summary,
            'description': 'Scheduled by PAXA Executive Assistant',
            'start': {
                'dateTime': dt_start.isoformat(),
                'timeZone': self.local_tz,
            },
            'end': {
                'dateTime': dt_end.isoformat(),
                'timeZone': self.local_tz,
            },
        }

        try:
            res = service.events().insert(calendarId='primary', body=event).execute()
            return f"✅ Event Created: [View on Google Calendar]({res.get('htmlLink')})"
        except Exception as e:
            return f"❌ Calendar Error: {str(e)}"

    # --- EMAIL METHODS ---

    async def extract_tasks(self, user_input: str):
        """Reads unread emails and summarizes tasks WITHOUT creating events."""
        service = self._get_google_service('gmail', 'v1')
        if not service: return "Gmail service unavailable."

        results = service.users().messages().list(userId='me', labelIds=['INBOX'], q='is:unread', maxResults=5).execute()
        messages = results.get('messages', [])

        if not messages:
            return "📬 No new unread emails found."

        email_data = ""
        for msg in messages:
            m = service.users().messages().get(userId='me', id=msg['id']).execute()
            snippet = m.get('snippet', '')
            email_data += f"- {snippet}\n"

        prompt = f"""
        You are PAXA, a concise Executive Assistant. 
        Analyze these email snippets: {email_data}

        STRICT OUTPUT RULES:
        1. Provide ONLY a bulleted "To-Do List". 
        2. Limit to the top 5 most urgent items.
        3. Format: [Task Name] - [Deadline/Time]
        4. DO NOT explain your reasoning.
        5. DO NOT include "ID: X" markers or repeat old summaries.
        6. If an item is not urgent, ignore it.

        Example Output:
        📋 **PAXA TO-DO LIST**
        * 🚨 **Internship Application** - TODAY @ 12:00 PM
        * 💻 **LG Soft Coding Test** - TODAY @ 3:00 PM
        """
        return await self._call_llm(prompt)

    async def send_email(self, recipient: str, subject: str, body: str):
        """Sends an email."""
        service = self._get_google_service('gmail', 'v1')
        if not service: return "Gmail service unavailable."

        message = MIMEText(body)
        message['to'] = recipient
        message['subject'] = subject
        
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        try:
            service.users().messages().send(userId='me', body={'raw': raw}).execute()
            return f"📧 Email sent to {recipient}!"
        except Exception as e:
            return f"❌ Email Error: {str(e)}"

    # --- DRAFTING METHOD (Fixed for Streamlit UI Buttons) ---
    async def draft_email(self, user_input: str):
        """Drafts an email and ensures the [DRAFT] tag triggers the UI buttons."""
        service = self._get_google_service('gmail', 'v1')
        if not service: return "Gmail service unavailable."

        # Fetch recent context to find the right recipient
        results = service.users().messages().list(userId='me', labelIds=['INBOX'], maxResults=10).execute()
        messages = results.get('messages', [])

        email_context = ""
        if messages:
            for msg in messages:
                m = service.users().messages().get(userId='me', id=msg['id']).execute()
                headers = m.get('payload', {}).get('headers', [])
                sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
                subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
                email_context += f"- From: {sender} | Subject: {subject}\n"

        prompt = f"""
        SYSTEM INSTRUCTIONS:
        You are PAXA. You are currently in 'Drafting Mode'. 
        You must find the correct recipient from this inbox context:
        {email_context}

        USER REQUEST: "{user_input}"

        STRICT OUTPUT FORMATTING RULES:
        1. Your response MUST start with the exact string: [DRAFT]
        2. You MUST include the recipient's email address in this format: Target: [email]
        3. You MUST include the message content in this format: Body: [message]
        4. Keep the tone professional and concise.
        5. DO NOT provide any introductory text or conversational filler.

        EXAMPLE OF IDEAL OUTPUT:
        [DRAFT]
        Target: HR@company.com
        Body: Dear Team, I have successfully submitted my internship application form. Thank you.
        """
        
        return await self._call_llm(prompt)