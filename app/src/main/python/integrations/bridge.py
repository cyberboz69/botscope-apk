import os
import json
import sqlite3
import logging

from pathlib import Path
from datetime import datetime, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("botscope.bridge")

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "botscope.sqlite3"
MAIN_DB_PATH = BASE_DIR / "botscope.db"


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def initialize():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bs_bridge_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                direction TEXT NOT NULL,
                source TEXT NOT NULL,
                update_id INTEGER,
                chat_id INTEGER,
                message_id INTEGER,
                user_id INTEGER,
                username TEXT,
                first_name TEXT,
                text TEXT,
                message_date TEXT,
                payload TEXT NOT NULL,
                received_at TEXT NOT NULL,
                UNIQUE(direction, chat_id, message_id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_bs_bridge_chat
            ON bs_bridge_messages(chat_id, received_at)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_bs_bridge_direction
            ON bs_bridge_messages(direction)
        """)

        conn.commit()


def authorized(request):
    secret = os.environ.get("BOTSCOPE_BRIDGE_SECRET", "").strip()

    # Local development can run without a configured secret.
    if not secret:
        return True

    supplied = request.headers.get(
        "X-BotScope-Secret", ""
    )

    return supplied == secret


def extract_message(payload):
    """
    Accept either a Telegram Update dictionary,
    a Telegram Message dictionary, or a wrapped message.
    """

    if not isinstance(payload, dict):
        return {}

    for key in ("message", "edited_message",
                "channel_post", "edited_channel_post"):

        value = payload.get(key)

        if isinstance(value, dict):
            return value

    value = payload.get("result")

    if isinstance(value, dict):
        return extract_message(value) or value

    return payload


def save_message(payload, direction, source):
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")

    message = extract_message(payload)

    chat = message.get("chat") or {}
    sender = message.get("from") or message.get("sender") or {}

    chat_id = chat.get("id") or message.get("chat_id")
    message_id = message.get("message_id") or message.get("id")

    update_id = payload.get("update_id")

    text = (
        message.get("text")
        or message.get("caption")
        or ""
    )

    message_date = message.get("date")

    if isinstance(message_date, (int, float)):
        message_date = datetime.fromtimestamp(
            message_date,
            timezone.utc
        ).isoformat()

    elif not message_date:
        message_date = datetime.now(timezone.utc).isoformat()

    received_at = datetime.now(timezone.utc).isoformat()

    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        default=str
    )

    with get_db() as conn:
        conn.execute("""
            INSERT INTO bs_bridge_messages (
                direction,
                source,
                update_id,
                chat_id,
                message_id,
                user_id,
                username,
                first_name,
                text,
                message_date,
                payload,
                received_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(direction, chat_id, message_id)
            DO NOTHING
        """, (
            direction,
            source,
            update_id,
            chat_id,
            message_id,
            sender.get("id"),
            sender.get("username"),
            sender.get("first_name"),
            text,
            str(message_date),
            serialized,
            received_at,
        ))

        inserted = conn.execute(
            "SELECT changes()"
        ).fetchone()[0]

        conn.commit()

    # Also write into BotScope's existing chat history database.
    if chat_id is not None and message_id is not None:
        try:
            media_type = "text"
            file_id = ""
            file_name = ""

            for field in ("photo", "video", "animation", "document",
                          "audio", "voice", "video_note", "sticker"):
                value = message.get(field)
                if value:
                    if field == "photo" and isinstance(value, list):
                        value = value[-1] if value else {}
                    if isinstance(value, dict):
                        media_type = field
                        file_id = value.get("file_id", "") or ""
                        file_name = value.get("file_name", "") or ""
                    break

            if message.get("location"):
                media_type = "location"
            elif message.get("contact"):
                media_type = "contact"

            reply = message.get("reply_to_message") or {}
            reply_sender = reply.get("from") or {}
            reply_name = " ".join(filter(None, [
                reply_sender.get("first_name"),
                reply_sender.get("last_name")
            ])) or reply_sender.get("username") or ""

            sender_name = " ".join(filter(None, [
                sender.get("first_name"),
                sender.get("last_name")
            ])) or sender.get("username") or ""

            try:
                created_at = int(message.get("date") or datetime.now(timezone.utc).timestamp())
            except (TypeError, ValueError):
                created_at = int(datetime.now(timezone.utc).timestamp())

            edited = int(
                "edited_message" in payload or
                "edited_channel_post" in payload
            )

            with sqlite3.connect(MAIN_DB_PATH, timeout=30) as main:
                main.execute("""
                    INSERT INTO messages (
                        chat_id, tg_msg_id, sender_id, sender_name,
                        sender_username, direction, media_type, file_id,
                        file_name, text, reply_to_id, reply_to_sender,
                        reply_to_text, is_tag, is_edited, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    ON CONFLICT(chat_id, tg_msg_id) DO UPDATE SET
                        sender_id=excluded.sender_id,
                        sender_name=excluded.sender_name,
                        sender_username=excluded.sender_username,
                        direction=excluded.direction,
                        media_type=excluded.media_type,
                        file_id=excluded.file_id,
                        file_name=excluded.file_name,
                        text=excluded.text,
                        reply_to_id=excluded.reply_to_id,
                        reply_to_sender=excluded.reply_to_sender,
                        reply_to_text=excluded.reply_to_text,
                        is_edited=excluded.is_edited
                """, (
                    int(chat_id), int(message_id), sender.get("id"),
                    sender_name, sender.get("username") or "",
                    "out" if direction == "outgoing" else "in",
                    media_type, file_id, file_name, text,
                    reply.get("message_id"), reply_name,
                    reply.get("text") or reply.get("caption") or "",
                    edited, created_at
                ))
                main.commit()
        except Exception:
            logger.exception("Could not mirror bridge message into BotScope chat history")

    return {
        "saved": bool(inserted),
        "duplicate": not bool(inserted),
        "direction": direction,
        "chat_id": chat_id,
        "message_id": message_id,
    }


async def ingest(request: Request):
    if not authorized(request):
        return JSONResponse(
            {"ok": False, "error": "Unauthorized"},
            status_code=401
        )

    try:
        payload = await request.json()

        result = save_message(
            payload,
            direction="incoming",
            source="soniya"
        )

        return JSONResponse({
            "ok": True,
            **result
        })

    except (ValueError, TypeError) as exc:
        return JSONResponse(
            {"ok": False, "error": str(exc)},
            status_code=400
        )

    except Exception:
        logger.exception("Incoming bridge ingestion failed")

        return JSONResponse(
            {"ok": False, "error": "Ingestion failed"},
            status_code=500
        )


async def ingest_sent(request: Request):
    if not authorized(request):
        return JSONResponse(
            {"ok": False, "error": "Unauthorized"},
            status_code=401
        )

    try:
        payload = await request.json()

        result = save_message(
            payload,
            direction="outgoing",
            source="soniya"
        )

        return JSONResponse({
            "ok": True,
            **result
        })

    except (ValueError, TypeError) as exc:
        return JSONResponse(
            {"ok": False, "error": str(exc)},
            status_code=400
        )

    except Exception:
        logger.exception("Outgoing bridge ingestion failed")

        return JSONResponse(
            {"ok": False, "error": "Ingestion failed"},
            status_code=500
        )


def register_routes(app):
    initialize()

    existing = {
        getattr(route, "path", None)
        for route in app.routes
    }

    routes = [
        ("/api/ingest", ingest),
        ("/api/ingest-sent", ingest_sent),
    ]

    for path, endpoint in routes:
        if path not in existing:
            app.add_route(
                path,
                endpoint,
                methods=["POST"]
            )

    logger.info("BotScope HTTP bridge registered")
