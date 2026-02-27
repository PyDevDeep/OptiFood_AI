# Code Snippets for Calorie Counting Bot

## app/infrastructure/database/models.py
```python
from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.infrastructure.database import Base

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    name = Column(String)
    food_logs = relationship('FoodLog', back_populates='user')

class FoodLog(Base):
    __tablename__ = 'food_logs'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    food_item = Column(String)
    calories = Column(Integer)
    user = relationship('User', back_populates='food_logs')
```

## app/core/skills/base.py
```python
from abc import ABC, abstractmethod

class BaseSkill(ABC):
    @abstractmethod
    async def execute(self, user_message):
        pass
```

## app/core/skills/llm_analyzer.py
```python
from app.core.skills.base import BaseSkill

class LLMAnalyzer(BaseSkill):
    async def execute(self, user_message):
        # Logic for analyzing food text
        return 'Analyzed food text'
```

## app/core/orchestrator/food_orchestrator.py
```python
from app.core.skills.llm_analyzer import LLMAnalyzer

class FoodOrchestrator:
    def __init__(self):
        self.skills = {
            'llm_analyzer': LLMAnalyzer()
        }

    async def route(self, user_message):
        # Logic to route user message to the appropriate skill
        return await self.skills['llm_analyzer'].execute(user_message)
```

## app/bot/handlers/common.py
```python
# Common bot handlers

def start_handler():
    return 'Bot started!'
```

## app/bot/handlers/food.py
```python
# Food message handlers

def food_message_handler(message):
    return f'Food message received: {message}'
```

## app/worker/tasks.py
```python
# Placeholder for asynchronous tasks

def async_task_placeholder():
    pass
```

## requirements.txt
```
aiogram==3.x
SQLAlchemy==1.x
pydantic-settings==0.x
```

## docker-compose.yml
```yaml
version: '3.8'
services:
  db:
    image: postgres
    environment:
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
      POSTGRES_DB: food_bot
  redis:
    image: redis