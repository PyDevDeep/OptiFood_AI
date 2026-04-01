from aiogram.fsm.state import State, StatesGroup


class SettingsState(StatesGroup):
    """FSM states for the settings flow."""

    waiting_for_calorie_goal = State()
