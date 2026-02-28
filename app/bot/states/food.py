from aiogram.fsm.state import State, StatesGroup


class FoodLogState(StatesGroup):
    waiting_for_weight = State()
