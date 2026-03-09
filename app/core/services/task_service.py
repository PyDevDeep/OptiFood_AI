from celery.result import AsyncResult

from app.worker.celery_app import celery_app


class TaskService:
    """
    Ізольований фасад для роботи з фоновими чергами.
    """

    @staticmethod
    def submit_image_task(image_bytes: bytes, user_id: int, language: str) -> str:
        # Відправляємо задачу за її строковим ім'ям, зареєстрованим у Celery
        task = celery_app.send_task(
            "process_food_image_task", args=[image_bytes, user_id, language]
        )
        return task.id

    @staticmethod
    def submit_text_task(text: str, user_id: int, language: str) -> str:
        task = celery_app.send_task(
            "process_food_text_task", args=[text, user_id, language]
        )
        return task.id

    @staticmethod
    def submit_voice_task(voice_bytes: bytes, user_id: int, language: str) -> str:
        task = celery_app.send_task(
            "process_food_voice_task", args=[voice_bytes, user_id, language]
        )
        return task.id

    @staticmethod
    def get_task_result(task_id: str) -> dict | None:
        """Повертає результат, якщо задача завершена, інакше None."""
        task = AsyncResult(task_id, app=celery_app)
        if task.ready():
            return task.result
        return None
