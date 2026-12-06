import asyncio
import logging
import os

import httpx

from telegram import Bot
from telegram.ext import MessageHandler, filters

logger = logging.getLogger("botscope.soniya_bridge")

BASE_URL = os.getenv(
    "BOTSCOPE_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

SECRET = os.getenv("BOTSCOPE_BRIDGE_SECRET", "")

TIMEOUT = 2.0
_PATCHED = False


def _headers():
    if SECRET:
        return {"X-BotScope-Secret": SECRET}
    return {}


async def _post(endpoint, payload):
    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT
        ) as client:
            await client.post(
                BASE_URL + endpoint,
                json=payload,
                headers=_headers()
            )

    except Exception:
        logger.debug(
            "BotScope temporarily unavailable: %s",
            endpoint,
            exc_info=True
        )


def _schedule(endpoint, payload):
    try:
        task = asyncio.create_task(
            _post(endpoint, payload)
        )

        def finished(t):
            try:
                t.result()
            except Exception:
                logger.debug(
                    "Bridge background task failed",
                    exc_info=True
                )

        task.add_done_callback(finished)

    except RuntimeError:
        logger.debug("No active event loop for bridge")


def _serialize_message(message):
    if not message:
        return None

    try:
        return message.to_dict()
    except Exception:
        logger.exception("Message serialization failed")
        return None


async def incoming_message(update, context):
    try:
        message = update.effective_message

        if message is None:
            return

        payload = update.to_dict()

        _schedule("/api/ingest", payload)

    except Exception:
        logger.exception("Incoming message bridge failed")


def install_outgoing_hook():
    global _PATCHED

    if _PATCHED:
        return

    methods = [
        "send_message",
        "send_photo",
        "send_video",
        "send_document",
        "send_audio",
        "send_animation",
        "send_voice",
        "send_video_note",
        "send_sticker",
        "send_location",
        "send_venue",
        "send_contact",
        "send_poll",
        "forward_message",
        "forward_messages",
        "send_media_group",
    ]

    patched = []

    for method_name in methods:
        original = getattr(Bot, method_name, None)

        if original is None:
            continue

        if getattr(original, "_botscope_wrapped", False):
            continue

        def make_wrapper(original_method, name):

            async def wrapper(self, *args, **kwargs):
                result = await original_method(
                    self,
                    *args,
                    **kwargs
                )

                try:
                    results = (
                        result if isinstance(result, (list, tuple))
                        else [result]
                    )

                    for item in results:
                        payload = _serialize_message(item)

                        if payload:
                            _schedule(
                                "/api/ingest-sent",
                                {"message": payload}
                            )

                except Exception:
                    logger.exception(
                        "Outgoing message capture failed: %s",
                        name
                    )

                return result

            wrapper._botscope_wrapped = True
            return wrapper

        setattr(
            Bot,
            method_name,
            make_wrapper(original, method_name)
        )

        patched.append(method_name)

    _PATCHED = True

    logger.info(
        "BotScope outgoing hooks installed: %s",
        ", ".join(patched)
    )


def install(application):
    """
    Install the bridge on an existing PTB Application.
    Does not start polling or create another Telegram connection.
    """

    existing = getattr(
        application,
        "_botscope_bridge_installed",
        False
    )

    if existing:
        return

    install_outgoing_hook()

    application.add_handler(
        MessageHandler(
            filters.ALL,
            incoming_message
        ),
        group=-9999
    )

    application._botscope_bridge_installed = True

    logger.info("BotScope Soniya bridge installed")
