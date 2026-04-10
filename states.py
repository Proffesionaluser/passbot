from aiogram.fsm.state import State, StatesGroup


class VerifyStates(StatesGroup):
    waiting_email = State()
    waiting_otp = State()
