import os
import sqlite3
import logging
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import (
    Application,
    ChatJoinRequestHandler,
    ContextTypes,
)

logger = logging.getLogger("botscope.join_requests")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(BASE_DIR, "botscope.sqlite3")


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def initialize():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bs_join_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                chat_title TEXT,
                chat_username TEXT,
                first_name TEXT,
                last_name TEXT,
                username TEXT,
                bio TEXT,
                invite_link TEXT,
                request_date TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(chat_id, user_id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_bs_join_status
            ON bs_join_requests(status, chat_id)
        """)

        conn.commit()


def save_request(request):
    chat = request.chat
    user = request.from_user
    now = datetime.now(timezone.utc).isoformat()

    request_date = (
        request.date.isoformat()
        if request.date else now
    )

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO bs_join_requests (
                chat_id,
                user_id,
                chat_title,
                chat_username,
                first_name,
                last_name,
                username,
                bio,
                invite_link,
                request_date,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)

            ON CONFLICT(chat_id, user_id)
            DO UPDATE SET
                chat_title = excluded.chat_title,
                chat_username = excluded.chat_username,
                first_name = excluded.first_name,
                last_name = excluded.last_name,
                username = excluded.username,
                bio = excluded.bio,
                invite_link = excluded.invite_link,
                request_date = excluded.request_date,
                updated_at = excluded.updated_at
            WHERE bs_join_requests.status = 'pending'
        """, (
            chat.id,
            user.id,
            chat.title,
            chat.username,
            user.first_name,
            user.last_name,
            user.username,
            getattr(request, "bio", None),
            getattr(getattr(request, "invite_link", None), "invite_link", None),
            request_date,
            now,
            now,
        ))

        conn.commit()


def get_requests(chat_id=None, status="pending", limit=200):
    query = "SELECT * FROM bs_join_requests WHERE 1=1"
    params = []

    if chat_id is not None:
        query += " AND chat_id = ?"
        params.append(int(chat_id))

    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY request_date DESC LIMIT ?"
    params.append(max(1, min(int(limit), 1000)))

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def update_status(chat_id, user_id, status):
    if status not in ("approved", "declined"):
        raise ValueError("Invalid join request status")

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        result = conn.execute("""
            UPDATE bs_join_requests
            SET status = ?, updated_at = ?
            WHERE chat_id = ? AND user_id = ?
        """, (status, now, int(chat_id), int(user_id)))

        conn.commit()
        return result.rowcount > 0


async def handle_join_request(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    request = update.chat_join_request

    if not request:
        return

    try:
        initialize()
        save_request(request)

        logger.info(
            "Join request captured: chat=%s user=%s",
            request.chat.id,
            request.from_user.id,
        )

        # Optional dashboard synchronization callback.
        callback = context.application.bot_data.get(
            "botscope_join_request_callback"
        )

        if callback:
            try:
                result = callback({
                    "event": "join_request",
                    "chat_id": request.chat.id,
                    "user_id": request.from_user.id,
                    "chat_title": request.chat.title,
                    "first_name": request.from_user.first_name,
                    "username": request.from_user.username,
                    "status": "pending",
                })

                if hasattr(result, "__await__"):
                    await result

            except Exception:
                logger.exception("Dashboard join request sync failed")

    except Exception:
        logger.exception("Failed to capture join request")


async def resolve_request(bot, chat_id, user_id, action):
    """
    Approve or decline a pending Telegram join request.

    action: approve / decline
    """

    initialize()

    chat_id = int(chat_id)
    user_id = int(user_id)

    with get_connection() as conn:
        row = conn.execute("""
            SELECT status FROM bs_join_requests
            WHERE chat_id = ? AND user_id = ?
        """, (chat_id, user_id)).fetchone()

    if not row:
        raise ValueError("Join request not found")

    if row["status"] != "pending":
        raise ValueError("Join request is no longer pending")

    if action == "approve":
        await bot.approve_chat_join_request(
            chat_id=chat_id,
            user_id=user_id,
        )
        new_status = "approved"

    elif action == "decline":
        await bot.decline_chat_join_request(
            chat_id=chat_id,
            user_id=user_id,
        )
        new_status = "declined"

    else:
        raise ValueError("Action must be approve or decline")

    update_status(chat_id, user_id, new_status)

    return {
        "success": True,
        "chat_id": chat_id,
        "user_id": user_id,
        "status": new_status,
    }


def register(application: Application):
    """
    Register the join request handler with an existing PTB application.
    Call only once during application setup.
    """

    initialize()

    application.add_handler(
        ChatJoinRequestHandler(handle_join_request),
        group=5,
    )

    logger.info("BotScope join request handler registered")
