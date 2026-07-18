import json
from agents.base_agent import BaseAgent
# UPDATED: Using new function names from db_service
from services.db_service import add_proactive_task, get_pending_tasks, complete_task

class TaskAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            role_description="""You are an AI Task Manager. 
            Your job is to analyze the user's input and determine if they want to 'add', 'list', or 'complete' a task.
            You must ALWAYS respond in valid JSON format with this exact structure:
            {
                "action": "add" or "list" or "complete" or "unknown",
                "task_description": "The task details (if adding, else null)",
                "task_id": 123 (extract the integer ID if completing, else null)
            }"""
        )
        
    async def process_task(self, user_input: str) -> str:
        # 1. Ask Groq to parse the intent into JSON
        json_str = await self._call_llm(user_input, require_json=True)
        
        try:
            # 2. Convert the JSON string into a Python dictionary
            data = json.loads(json_str)
            action = data.get("action")
            
            # 3. Execute the database action using SQLAlchemy logic
            if action == "add":
                task_desc = data.get("task_description")
                # UPDATED: Use the new function name
                add_proactive_task(task_desc, priority="Medium")
                return f"✅ I've added **'{task_desc}'** to your to-do list."
                
            elif action == "list":
                tasks = get_pending_tasks()
                if not tasks:
                    return "🎉 Your to-do list is completely empty! Great job."
                
                response = "📋 **Here is your current To-Do list:**\n"
                for t in tasks:
                    # UPDATED: Accessing attributes via .id and .description (SQLAlchemy style)
                    response += f"- [ID: {t.id}] {t.description} (Priority: {t.priority})\n"
                return response
                
            elif action == "complete":
                task_id = data.get("task_id")
                if task_id:
                    # We will ensure this function exists in db_service next
                    complete_task(task_id)
                    return f"✅ Marked task #{task_id} as complete!"
                return "I couldn't figure out which task ID you wanted to complete."
                
            else:
                return "I'm not sure what you want to do with your tasks."
                
        except Exception as e:
            return f"Oops, I had trouble managing your tasks: {e}"
        