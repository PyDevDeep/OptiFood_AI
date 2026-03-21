from aiogram.fsm.state import State, StatesGroup


class FoodLogState(StatesGroup):
    waiting_for_weight = State()


class EditWeightState(StatesGroup):
    waiting_for_new_weight = State()


class CorrectProductState(StatesGroup):
    """
    Стан для ручного виправлення назви продукту після невдалого розпізнавання.

    FSM зберігає:
      correct_item_id  — ID рядка MealItem у БД, який треба замінити
      target_msg_id    — ID картки прийому їжі в чаті (для edit_message_text)
      prompt_msg_id    — ID нашого промпт-повідомлення (видалимо після введення)
    """

    waiting_for_product_name = State()
