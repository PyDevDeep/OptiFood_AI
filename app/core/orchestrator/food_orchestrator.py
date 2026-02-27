from app.core.skills.llm_analyzer import LLMAnalyzer

class FoodOrchestrator:
    def __init__(self):
        self.skills = {
            'llm_analyzer': LLMAnalyzer()
        }

    async def route(self, user_message):
        # Logic to route user message to the appropriate skill
        return await self.skills['llm_analyzer'].execute(user_message)
