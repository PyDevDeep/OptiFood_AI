from app.core.skills.base import BaseSkill

class LLMAnalyzer(BaseSkill):
    async def execute(self, user_message):
        # Logic for analyzing food text
        return 'Analyzed food text'
