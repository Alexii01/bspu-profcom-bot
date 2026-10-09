from typing import Any

from telegram import (
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)

from bspu_profcom_bot_hayeu.context import ChatContext
from bspu_profcom_bot_hayeu.models import Keyboard


def log_one_time_keyboard(
    chat_data: ChatContext,
    keyboard: Keyboard,
    buttons: dict[str, str],
    inline_button_params: dict[str, dict[str, Any]] | None = None,
) -> InlineKeyboardMarkup | ReplyKeyboardMarkup:

    chat_data.apply_after_update["last_keyboard_type"] = keyboard.type

    if keyboard.type == "reply":
        return keyboard(buttons)  # type: ignore
    else:
        [markup, representation] = keyboard(buttons, inline_button_params)  # type: ignore
        chat_data.apply_after_update["token_store"] = representation
        return markup
