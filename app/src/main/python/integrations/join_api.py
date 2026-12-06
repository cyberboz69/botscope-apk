import os
import httpx
import logging

from pathlib import Path
from starlette.requests import Request
from starlette.responses import JSONResponse

from integrations.join_requests import (
    initialize,
    get_requests,
    update_status,
)

logger = logging.getLogger("botscope.join_api")


def get_bot_token():
    token = os.environ.get("BOT_TOKEN")

    if token:
        return token

    # Read token from existing .env files without printing it.
    try:
        from dotenv import dotenv_values

        candidates = [
            Path.home() / "soniyabot" / ".env",
            Path.home() / "botscope" / ".env",
        ]

        for path in candidates:
            if path.exists():
                token = dotenv_values(path).get("BOT_TOKEN")
                if token:
                    return token

    except Exception:
        logger.exception("Could not load bot token")

    return None


async def telegram_action(method, chat_id, user_id):
    token = get_bot_token()

    if not token:
        return False, "BOT_TOKEN not configured"

    url = f"https://api.telegram.org/bot{token}/{method}"

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                url,
                json={
                    "chat_id": int(chat_id),
                    "user_id": int(user_id),
                },
            )

            data = response.json()

        if response.status_code == 200 and data.get("ok"):
            return True, "success"

        return False, data.get(
            "description",
            "Telegram API request failed",
        )

    except Exception:
        logger.exception("Telegram API action failed")
        return False, "Telegram connection failed"


async def list_join_requests(request: Request):
    try:
        initialize()

        chat_id = request.query_params.get("chat_id")
        status = request.query_params.get("status", "pending")

        allowed = ("pending", "approved", "declined")

        if status not in allowed:
            return JSONResponse(
                {"success": False, "error": "Invalid status"},
                status_code=400,
            )

        rows = get_requests(
            chat_id=int(chat_id) if chat_id else None,
            status=status,
            limit=request.query_params.get("limit", 200),
        )

        return JSONResponse({
            "success": True,
            "count": len(rows),
            "requests": rows,
        })

    except (ValueError, TypeError):
        return JSONResponse(
            {"success": False, "error": "Invalid parameters"},
            status_code=400,
        )

    except Exception:
        logger.exception("Could not list join requests")
        return JSONResponse(
            {"success": False, "error": "Internal server error"},
            status_code=500,
        )


async def join_request_count(request: Request):
    try:
        initialize()

        chat_id = request.query_params.get("chat_id")

        rows = get_requests(
            chat_id=int(chat_id) if chat_id else None,
            status="pending",
            limit=1000,
        )

        return JSONResponse({
            "success": True,
            "count": len(rows),
        })

    except Exception:
        logger.exception("Join request count failed")
        return JSONResponse(
            {"success": False, "error": "Internal server error"},
            status_code=500,
        )


async def resolve_join_request(request: Request):
    chat_id = request.path_params["chat_id"]
    user_id = request.path_params["user_id"]
    action = request.path_params["action"]

    if action not in ("approve", "decline"):
        return JSONResponse(
            {"success": False, "error": "Invalid action"},
            status_code=400,
        )

    try:
        initialize()

        # Verify that the request exists and is pending.
        from integrations.join_requests import get_connection

        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT status FROM bs_join_requests
                WHERE chat_id = ? AND user_id = ?
                """,
                (int(chat_id), int(user_id)),
            ).fetchone()

        if not row:
            return JSONResponse(
                {"success": False, "error": "Request not found"},
                status_code=404,
            )

        if row["status"] != "pending":
            return JSONResponse(
                {"success": False, "error": "Request already resolved"},
                status_code=409,
            )

        method = (
            "approveChatJoinRequest"
            if action == "approve"
            else "declineChatJoinRequest"
        )

        success, message = await telegram_action(
            method,
            chat_id,
            user_id,
        )

        if not success:
            return JSONResponse(
                {
                    "success": False,
                    "error": message,
                },
                status_code=502,
            )

        new_status = (
            "approved" if action == "approve" else "declined"
        )

        update_status(chat_id, user_id, new_status)

        return JSONResponse({
            "success": True,
            "chat_id": int(chat_id),
            "user_id": int(user_id),
            "status": new_status,
        })

    except Exception:
        logger.exception("Join request resolution failed")

        return JSONResponse(
            {"success": False, "error": "Internal server error"},
            status_code=500,
        )


def register_routes(app):
    initialize()

    existing = {
        getattr(route, "path", None)
        for route in app.routes
    }

    routes = [
        ("/api/join-requests", list_join_requests, ["GET"]),
        ("/api/join-requests/count", join_request_count, ["GET"]),
        (
            "/api/join-requests/{chat_id:int}/{user_id:int}/{action}",
            resolve_join_request,
            ["POST"],
        ),
    ]

    for path, endpoint, methods in routes:
        if path not in existing:
            app.add_route(
                path,
                endpoint,
                methods=methods,
            )

    logger.info("BotScope join request API registered")
