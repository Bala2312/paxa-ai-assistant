import os
import datetime
import json
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Dual SCOPES for Gmail and Calendar
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/calendar'
]

def get_calendar_service():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
            
    return build('calendar', 'v3', credentials=creds)

# 1. READ: Get Today's Schedule
def get_todays_schedule():
    try:
        service = get_calendar_service()
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        events_result = service.events().list(
            calendarId='primary', timeMin=now,
            maxResults=10, singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        return [{"time": e['start'].get('dateTime', e['start'].get('date')), "summary": e['summary']} for e in events] if events else "Clear schedule! 🎉"
    except Exception as e:
        return f"Error: {str(e)}"

# 2. CHECK: Conflict Detection Logic (CRITICAL for Submission 3)
def check_for_conflicts(start_time_iso):
    """
    Checks if an event exists within a 1-hour window of the requested time.
    """
    try:
        service = get_calendar_service()
        # Parse the start time and create a 1-hour end window
        start_dt = datetime.datetime.fromisoformat(start_time_iso.replace('Z', ''))
        end_dt = (start_dt + datetime.timedelta(hours=1)).isoformat() + "Z"
        
        events_result = service.events().list(
            calendarId='primary', 
            timeMin=start_time_iso if 'Z' in start_time_iso else start_time_iso + "Z",
            timeMax=end_time_iso, 
            singleEvents=True
        ).execute()
        
        return events_result.get('items', [])
    except Exception:
        return []

# 3. WRITE: Add Event to Calendar
def add_calendar_event(summary, start_time_iso):
    try:
        service = get_calendar_service()
        start_dt = datetime.datetime.fromisoformat(start_time_iso.replace('Z', ''))
        end_time_iso = (start_dt + datetime.timedelta(hours=1)).isoformat() + "Z"
        
        event = {
            'summary': summary,
            'description': 'Created by PAXA AI',
            'start': {'dateTime': start_time_iso if 'Z' in start_time_iso else start_time_iso + "Z"},
            'end': {'dateTime': end_time_iso},
            'reminders': {'useDefault': False, 'overrides': [{'method': 'popup', 'minutes': 60}]}
        }
        
        result = service.events().insert(calendarId='primary', body=event).execute()
        return result.get('htmlLink')
    except Exception as e:
        return f"Error adding event: {e}"