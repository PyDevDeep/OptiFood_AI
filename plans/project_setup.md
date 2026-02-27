# Project Setup Plan

## Directory Structure
- app/
  - bot/
    - handlers/
  - core/
    - orchestrator/
    - skills/
  - infrastructure/
    - database/
  - worker/

## Files to Create
1. **app/main.py**: Entry point for the application.
2. **app/infrastructure/database/models.py**: Define User and FoodLog models.
3. **app/core/skills/base.py**: Define BaseSkill class.
4. **app/core/skills/llm_analyzer.py**: Implement LLMAnalyzer skill.
5. **app/core/orchestrator/food_orchestrator.py**: Implement FoodOrchestrator class.
6. **app/bot/handlers/common.py**: Implement common bot handlers.
7. **app/bot/handlers/food.py**: Implement food message handlers.
8. **app/worker/tasks.py**: Create placeholder for asynchronous tasks.
9. **requirements.txt**: List necessary dependencies.
10. **docker-compose.yml**: Configuration for PostgreSQL and Redis.

## Technical Requirements
- All imports must be absolute.
- Use pydantic-settings for configuration management in app/main.py.
- Ensure no spaghetti code; handlers should interact with the orchestrator, which accesses the repository.