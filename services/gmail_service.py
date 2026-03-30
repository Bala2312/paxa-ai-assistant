import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# This scope allows us to read emails, but NOT delete or send them (safety first!)
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def get_gmail_service():
    creds = None
    # The file token.json stores the user's access and refresh tokens.
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        # Save the credentials for the next run
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
            
    return build('gmail', 'v1', credentials=creds)

def fetch_recent_emails(max_results=3):
    """Fetches the latest unread emails from the inbox."""
    try:
        service = get_gmail_service()
        # Search for unread emails in the inbox
        results = service.users().messages().list(userId='me', labelIds=['INBOX', 'UNREAD'], maxResults=max_results).execute()
        messages = results.get('messages', [])

        if not messages:
            return "No new unread emails found."

        email_list = []
        for msg in messages:
            # Fetch the actual email data (metadata only to keep it fast)
            msg_data = service.users().messages().get(userId='me', id=msg['id'], format='metadata', metadataHeaders=['Subject', 'From']).execute()
            headers = msg_data['payload']['headers']
            
            # Extract Subject and Sender
            subject = next((header['value'] for header in headers if header['name'] == 'Subject'), "No Subject")
            sender = next((header['value'] for header in headers if header['name'] == 'From'), "Unknown Sender")
            snippet = msg_data.get('snippet', '')

            email_list.append({
                "from": sender,
                "subject": subject,
                "snippet": snippet
            })
            
        return email_list

    except Exception as error:
        return f"An error occurred: {error}"

# --- This part runs only if we execute this file directly to test it ---
if __name__ == '__main__':
    print("Logging into Google and fetching emails...")
    emails = fetch_recent_emails(3)
    
    if isinstance(emails, list):
        for i, email in enumerate(emails, 1):
            print(f"\n--- Email {i} ---")
            print(f"From: {email['from']}")
            print(f"Subject: {email['subject']}")
            print(f"Snippet: {email['snippet']}")
    else:
        print(emails)