from aiogram.fsm.state import State, StatesGroup


class FoodLogState(StatesGroup):
    waiting_for_weight = State()


class EditWeightState(StatesGroup):
    waiting_for_new_weight = State()
