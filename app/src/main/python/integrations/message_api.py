import logging
from datetime import datetime, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse

from integrations.bridge import get_db, initialize

logger = logging.getLogger("botscope.messages")


def initialize_read_state():
    initialize()

    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bs_message_read_state (
                chat_id INTEGER PRIMARY KEY,
                last_read_message_id INTEGER DEFAULT 0,
                updated_at TEXT NOT NULL
            )
        """)
        conn.commit()


async def list_messages(request: Request):
    try:
        initialize_read_state()

        chat_id = request.query_params.get("chat_id")
        direction = request.query_params.get("direction")

        limit = min(
            max(int(request.query_params.get("limit", 50)), 1),
            200
        )

        offset = max(
            int(request.query_params.get("offset", 0)), 0
        )

        query = """
            SELECT m.*,
                COALESCE(r.last_read_message_id, 0)
                AS last_read_message_id
            FROM bs_bridge_messages m
            LEFT JOIN bs_message_read_state r
                ON r.chat_id = m.chat_id
            WHERE 1=1
        """

        params = []

        if chat_id is not None:
            query += " AND m.chat_id = ?"
            params.append(int(chat_id))

        if direction:
            if direction not in ("incoming", "outgoing"):
                return JSONResponse(
                    {"ok": False, "error": "Invalid direction"},
                    status_code=400
                )

            query += " AND m.direction = ?"
            params.append(direction)

        query += """
            ORDER BY m.received_at DESC
            LIMIT ? OFFSET ?
        """

        params.extend([limit, offset])

        with get_db() as conn:
            rows = conn.execute(query, params).fetchall()

        messages = []

        for row in rows:
            item = dict(row)

            messages.append({
                "id": item["id"],
                "direction": item["direction"],
                "source": item["source"],
                "chat_id": item["chat_id"],
                "message_id": item["message_id"],
                "user_id": item["user_id"],
                "username": item["username"],
                "first_name": item["first_name"],
                "text": item["text"],
                "message_date": item["message_date"],
                "received_at": item["received_at"],
                "last_read_message_id": item["last_read_message_id"],
                "payload": item["payload"],
            })

        return JSONResponse({
            "ok": True,
            "count": len(messages),
            "limit": limit,
            "offset": offset,
            "messages": messages
        })

    except (ValueError, TypeError):
        return JSONResponse(
            {"ok": False, "error": "Invalid parameters"},
            status_code=400
        )

    except Exception:
        logger.exception("Message retrieval failed")
        return JSONResponse(
            {"ok": False, "error": "Message retrieval failed"},
            status_code=500
        )


async def mark_messages_read(request: Request):
    try:
        initialize_read_state()

        data = await request.json()

        chat_id = int(data["chat_id"])
        message_id = int(data["message_id"])

        if message_id < 0:
            raise ValueError("Invalid message ID")

        now = datetime.now(timezone.utc).isoformat()

        with get_db() as conn:
            conn.execute("""
                INSERT INTO bs_message_read_state (
                    chat_id,
                    last_read_message_id,
                    updated_at
                )
                VALUES (?, ?, ?)

                ON CONFLICT(chat_id)
                DO UPDATE SET
                    last_read_message_id = MAX(
                        bs_message_read_state.last_read_message_id,
                        excluded.last_read_message_id
                    ),
                    updated_at = excluded.updated_at
            """, (chat_id, message_id, now))

            conn.commit()

        return JSONResponse({
            "ok": True,
            "chat_id": chat_id,
            "last_read_message_id": message_id
        })

    except (ValueError, TypeError, KeyError):
        return JSONResponse(
            {"ok": False, "error": "Invalid request"},
            status_code=400
        )

    except Exception:
        logger.exception("Read-state update failed")
        return JSONResponse(
            {"ok": False, "error": "Read-state update failed"},
            status_code=500
        )


async def unread_counts(request: Request):
    try:
        initialize_read_state()

        with get_db() as conn:
            rows = conn.execute("""
                SELECT
                    m.chat_id,
                    COUNT(*) AS unread_count
                FROM bs_bridge_messages m
                LEFT JOIN bs_message_read_state r
                    ON r.chat_id = m.chat_id
                WHERE m.direction = 'incoming'
                  AND (
                    r.last_read_message_id IS NULL
                    OR m.message_id > r.last_read_message_id
                  )
                GROUP BY m.chat_id
            """).fetchall()

        return JSONResponse({
            "ok": True,
            "chats": {
                str(row["chat_id"]): row["unread_count"]
                for row in rows
            }
        })

    except Exception:
        logger.exception("Unread count retrieval failed")
        return JSONResponse(
            {"ok": False, "error": "Unread count failed"},
            status_code=500
        )


def register_routes(app):
    initialize_read_state()

    existing = {
        getattr(route, "path", None)
        for route in app.routes
    }

    routes = [
        ("/api/bridge/messages", list_messages, ["GET"]),
        ("/api/bridge/read", mark_messages_read, ["POST"]),
        ("/api/bridge/unread", unread_counts, ["GET"]),
    ]

    for path, endpoint, methods in routes:
        if path not in existing:
            app.add_route(path, endpoint, methods=methods)

    logger.info("BotScope message API registered")
