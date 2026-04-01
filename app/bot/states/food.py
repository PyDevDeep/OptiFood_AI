from aiogram.fsm.state import State, StatesGroup


class FoodLogState(StatesGroup):
    waiting_for_weight = State()


class EditWeightState(StatesGroup):
    waiting_for_new_weight = State()


class CorrectProductState(StatesGroup):
    """
    State for manually correcting a product name after a failed recognition.

    FSM stores:
      correct_item_id  — MealItem DB row to replace
      target_msg_id    — meal card message ID in chat (for edit_message_text)
      prompt_msg_id    — our prompt message ID (deleted after user input)
    """

    waiting_for_product_name = State()
