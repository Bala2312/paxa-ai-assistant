import sqlite3
import os

# This will create a local database file right in your project folder
DB_PATH = "paxa_memory.db"

def init_db():
    """Creates the database and tables if they don't exist yet."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Table for conversation history
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT,
            content TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Database initialized!")

def save_message(role: str, content: str):
    """Saves a single message to the database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT INTO chat_history (role, content) VALUES (?, ?)', (role, content))
    conn.commit()
    conn.close()

def get_chat_history(limit=5):
    """Fetches the last few interactions to give PAXA context."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # We fetch the last N messages, but order them chronologically for the AI
    cursor.execute('''
        SELECT role, content FROM (
            SELECT id, role, content FROM chat_history ORDER BY id DESC LIMIT ?
        ) ORDER BY id ASC
    ''', (limit * 2,)) # limit * 2 because a conversation is 1 user msg + 1 AI msg
    
    rows = cursor.fetchall()
    conn.close()
    
    # Format it exactly how Groq expects it
    return [{"role": row[0], "content": row[1]} for row in rows]