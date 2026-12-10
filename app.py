import asyncio
import json
import os
import re
import sqlite3
import time
from contextlib import asynccontextmanager
from typing import Any

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket, WebSocketDisconnect

try:
    from telethon import TelegramClient
    from telethon.tl.functions.messages import CheckChatInviteRequest, GetFullChatRequest
    from telethon.tl.types import (
        Channel,
        ChannelParticipantsBanned,
        ChannelParticipantsKicked,
        ChannelParticipantsRecent,
        ChatInviteAlready,
    )
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False

DB_PATH = "botscope.db"
MEDIA_DIR = "media"
TG_API = "https://api.telegram.org"
os.makedirs(MEDIA_DIR, exist_ok=True)

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail


async def handle_api_error(request: Request, exc: ApiError):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


def ensure_col(table: str, col: str, col_def: str):
    cols = [r["name"] for r in db.execute(f"PRAGMA table_info({table})").fetchall()]
    if col not in cols:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


def init_db():
    db.executescript("""
    CREATE TABLE IF NOT EXISTS bot_config (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        token TEXT NOT NULL,
        bot_id INTEGER,
        name TEXT,
        username TEXT,
        avatar_file_id TEXT DEFAULT '',
        commands TEXT DEFAULT '[]',
        api_id INTEGER,
        api_hash TEXT DEFAULT '',
        can_read_all INTEGER DEFAULT 0,
        last_update_id INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS chats (
        chat_id INTEGER PRIMARY KEY,
        chat_type TEXT,
        title TEXT,
        username TEXT,
        description TEXT DEFAULT '',
        avatar_file_id TEXT DEFAULT '',
        member_count INTEGER DEFAULT 0,
        bot_status TEXT DEFAULT 'member',
        permissions TEXT DEFAULT '{}',
        chat_permissions TEXT DEFAULT '{}',
        last_message TEXT DEFAULT '',
        unread_count INTEGER DEFAULT 0,
        unread_mentions INTEGER DEFAULT 0,
        is_archived INTEGER DEFAULT 0,
        is_pinned INTEGER DEFAULT 0,
        updated_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        tg_msg_id INTEGER,
        sender_id INTEGER,
        sender_name TEXT,
        sender_username TEXT DEFAULT '',
        direction TEXT,
        media_type TEXT DEFAULT 'text',
        file_id TEXT DEFAULT '',
        file_name TEXT DEFAULT '',
        text TEXT DEFAULT '',
        reply_to_id INTEGER,
        reply_to_sender TEXT DEFAULT '',
        reply_to_text TEXT DEFAULT '',
        is_tag INTEGER DEFAULT 0,
        is_edited INTEGER DEFAULT 0,
        is_deleted INTEGER DEFAULT 0,
        created_at INTEGER,
        UNIQUE(chat_id, tg_msg_id)
    );
    CREATE TABLE IF NOT EXISTS chat_members (
        chat_id INTEGER,
        user_id INTEGER,
        full_name TEXT,
        username TEXT DEFAULT '',
        role TEXT DEFAULT 'member',
        custom_title TEXT DEFAULT '',
        updated_at INTEGER DEFAULT 0,
        PRIMARY KEY (chat_id, user_id)
    );
    CREATE TABLE IF NOT EXISTS join_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        user_id INTEGER,
        full_name TEXT,
        username TEXT DEFAULT '',
        bio TEXT DEFAULT '',
        created_at INTEGER,
        UNIQUE(chat_id, user_id)
    );
    """)
    for tbl, col, cdef in [
        ("bot_config", "can_read_all", "INTEGER DEFAULT 0"),
        ("bot_config", "bridge_mode", "INTEGER DEFAULT 0"),
        ("chats", "last_read_msg_id", "INTEGER DEFAULT 0"),
        ("chats", "unread_mentions", "INTEGER DEFAULT 0"),
        ("messages", "sender_username", "TEXT DEFAULT ''"),
        ("messages", "reply_to_sender", "TEXT DEFAULT ''"),
        ("messages", "reply_to_text", "TEXT DEFAULT ''"),
        ("messages", "is_tag", "INTEGER DEFAULT 0"),
    ]:
        ensure_col(tbl, col, cdef)
    db.commit()


init_db()


class ConnectionManager:
    def __init__(self):
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)

    async def broadcast(self, payload: dict[str, Any]):
        dead = []
        for ws in list(self.active):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.discard(ws)


ws_manager = ConnectionManager()
http_client = httpx.AsyncClient(timeout=35.0)
tg_mtproto: Any = None
poll_state = {"ok": False, "warning": "", "last_poll": 0, "received": 0}


async def tg_call(
    token: str,
    method: str,
    payload: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
) -> Any:
    url = f"{TG_API}/bot{token}/{method}"
    clean = {k: v for k, v in (payload or {}).items() if v is not None}
    if files:
        data = {k: (json.dumps(v) if isinstance(v, (dict, list)) else str(v)) for k, v in clean.items()}
        res = await http_client.post(url, data=data, files=files)
    else:
        res = await http_client.post(url, json=clean)
    body = res.json()
    if not body.get("ok"):
        raise ApiError(body.get("error_code", 400), body.get("description", "Telegram API Error"))
    return body["result"]


def upsert_member(chat_id: int, user: dict[str, Any], role: str = "member", custom_title: str = ""):
    uid = user.get("id")
    if not uid:
        return
    fname = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or user.get("title") or f"User {uid}"
    uname = user.get("username") or ""
    db.execute("""
        INSERT INTO chat_members (chat_id, user_id, full_name, username, role, custom_title, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(chat_id, user_id) DO UPDATE SET
            full_name=excluded.full_name,
            username=CASE WHEN excluded.username != '' THEN excluded.username ELSE chat_members.username END,
            role=CASE WHEN excluded.role != 'member' THEN excluded.role ELSE chat_members.role END,
            custom_title=CASE WHEN excluded.custom_title != '' THEN excluded.custom_title ELSE chat_members.custom_title END,
            updated_at=excluded.updated_at
    """, (chat_id, uid, fname, uname, role, custom_title, int(time.time())))


async def start_mtproto(token: str, api_id: int | None, api_hash: str | None):
    global tg_mtproto
    if tg_mtproto:
        try:
            await tg_mtproto.disconnect()
        except Exception:
            pass
        tg_mtproto = None
    if not (TELETHON_AVAILABLE and api_id and api_hash):
        return False
    try:
        client = TelegramClient(
            "botscope_mtproto", int(api_id), str(api_hash).strip(), receive_updates=False
        )
        await client.start(bot_token=token)
        tg_mtproto = client
        return True
    except Exception:
        tg_mtproto = None
        return False


async def resolve_mtproto_entity(chat_id: int, token: str):
    if not tg_mtproto:
        return None
    try:
        return await tg_mtproto.get_entity(chat_id)
    except Exception:
        pass

    row = db.execute("SELECT username FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
    if row and row["username"]:
        try:
            return await tg_mtproto.get_entity(row["username"])
        except Exception:
            pass

    try:
        info = await tg_call(token, "getChat", {"chat_id": chat_id})
        if info.get("username"):
            return await tg_mtproto.get_entity(info["username"])
        inv = info.get("invite_link") or ""
        if not inv:
            try:
                inv = await tg_call(token, "exportChatInviteLink", {"chat_id": chat_id})
            except Exception:
                inv = ""
        m = re.search(r"(?:joinchat/|\+)([A-Za-z0-9_-]+)", inv)
        if m:
            res = await tg_mtproto(CheckChatInviteRequest(m.group(1)))
            if isinstance(res, ChatInviteAlready) and getattr(res, "chat", None):
                return res.chat
    except Exception:
        pass
    return None


async def sync_chat_info(token: str, bot_id: int, chat_id: int, chat_type: str):
    try:
        info = await tg_call(token, "getChat", {"chat_id": chat_id})
        avatar_id = (info.get("photo") or {}).get("small_file_id", "")
        desc = info.get("description") or info.get("bio") or ""
        chat_perms = info.get("permissions") or {}
        title = info.get("title") or " ".join(
            filter(None, [info.get("first_name"), info.get("last_name")])
        ) or f"Chat {chat_id}"

        member_count, bot_status, bot_perms = 0, "private", {}
        if chat_type != "private":
            try:
                member_count = await tg_call(token, "getChatMemberCount", {"chat_id": chat_id})
            except Exception:
                pass
            try:
                m = await tg_call(token, "getChatMember", {"chat_id": chat_id, "user_id": bot_id})
                bot_status = m.get("status", "member")
                bot_perms = {k: bool(v) for k, v in m.items() if k.startswith("can_")}
            except Exception:
                pass
            try:
                admins = await tg_call(token, "getChatAdministrators", {"chat_id": chat_id})
                for a in admins:
                    upsert_member(chat_id, a.get("user", {}), a.get("status", "administrator"), a.get("custom_title", ""))
            except Exception:
                pass

        db.execute("""
            UPDATE chats SET
                title = ?, username = ?, description = ?, avatar_file_id = ?,
                member_count = ?, bot_status = ?, permissions = ?, chat_permissions = ?
            WHERE chat_id = ?
        """, (
            title, info.get("username") or "", desc, avatar_id,
            member_count, bot_status, json.dumps(bot_perms), json.dumps(chat_perms), chat_id
        ))
        db.commit()
    except Exception:
        pass


def extract_media(msg: dict[str, Any]) -> tuple[str, str, str, str]:
    if "photo" in msg:
        return "photo", msg["photo"][-1]["file_id"], "photo.jpg", "📷 Photo"
    if "video" in msg:
        v = msg["video"]
        return "video", v["file_id"], v.get("file_name", "video.mp4"), "🎬 Video"
    if "voice" in msg:
        return "voice", msg["voice"]["file_id"], "voice.ogg", "🎤 Voice"
    if "audio" in msg:
        a = msg["audio"]
        return "audio", a["file_id"], a.get("file_name", "audio.mp3"), "🎵 Audio"
    if "document" in msg:
        d = msg["document"]
        return "document", d["file_id"], d.get("file_name", "file"), f"📎 {d.get('file_name', 'File')}"
    if "sticker" in msg:
        s = msg["sticker"]
        if s.get("is_video"):
            return "video_sticker", s["file_id"], "sticker.webm", f"{s.get('emoji', '🌟')} Video Sticker"
        if s.get("is_animated"):
            th = (s.get("thumbnail") or s.get("thumb") or {}).get("file_id") or s["file_id"]
            return "sticker", th, "sticker.webp", f"{s.get('emoji', '🌟')} Animated Sticker"
        return "sticker", s["file_id"], "sticker.webp", f"{s.get('emoji', '🌟')} Sticker"
    if "animation" in msg:
        a = msg["animation"]
        return "animation", a["file_id"], a.get("file_name", "gif.mp4"), "🎞️ GIF"
    if "location" in msg:
        loc = msg["location"]
        return "location", "", "", f"📍 Location ({loc.get('latitude')}, {loc.get('longitude')})"
    if "contact" in msg:
        c = msg["contact"]
        return "contact", "", "", f"👤 Contact: {c.get('first_name', '')} {c.get('phone_number', '')}"
    return "text", "", "", ""


async def process_update(token: str, bot_id: int, bot_username: str, upd: dict[str, Any]):
    if upd.get("chat_member"):
        cm = upd["chat_member"]
        u = cm.get("new_chat_member", {}).get("user", {})
        st = cm.get("new_chat_member", {}).get("status", "member")
        upsert_member(cm["chat"]["id"], u, st)
        db.commit()

    my_member = upd.get("my_chat_member")
    if my_member:
        chat = my_member["chat"]
        cid = chat["id"]
        title = chat.get("title") or chat.get("first_name") or f"Chat {cid}"
        new_m = my_member["new_chat_member"]
        perms = {k: bool(v) for k, v in new_m.items() if k.startswith("can_")}
        db.execute("""
            INSERT INTO chats (chat_id, chat_type, title, username, bot_status, permissions, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                title=excluded.title, bot_status=excluded.bot_status,
                permissions=excluded.permissions, updated_at=excluded.updated_at
        """, (cid, chat["type"], title, chat.get("username") or "", new_m.get("status", "member"), json.dumps(perms), int(time.time())))
        db.commit()
        await sync_chat_info(token, bot_id, cid, chat["type"])
        await ws_manager.broadcast({"type": "refresh"})

    join_req = upd.get("chat_join_request")
    if join_req:
        cid = join_req["chat"]["id"]
        u = join_req["from"]
        fname = " ".join(filter(None, [u.get("first_name"), u.get("last_name")])) or f"User {u['id']}"
        upsert_member(cid, u)
        db.execute("""
            INSERT INTO join_requests (chat_id, user_id, full_name, username, bio, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET full_name=excluded.full_name, created_at=excluded.created_at
        """, (cid, u["id"], fname, u.get("username") or "", join_req.get("bio") or "", join_req.get("date", int(time.time()))))
        db.commit()
        await ws_manager.broadcast({"type": "join_request", "chat_id": cid})

    is_edit = "edited_message" in upd or "edited_channel_post" in upd
    msg = upd.get("message") or upd.get("edited_message") or upd.get("channel_post") or upd.get("edited_channel_post")
    if not msg:
        return

    chat = msg["chat"]
    cid, ctype = chat["id"], chat["type"]
    title = chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) or f"User {cid}"
    sender = msg.get("from") or msg.get("sender_chat") or {}
    sid = sender.get("id", 0)
    suname = sender.get("username") or ""
    sname = sender.get("title") or " ".join(filter(None, [sender.get("first_name"), sender.get("last_name")])) or "Unknown"
    if sid:
        upsert_member(cid, sender)
    for nm in msg.get("new_chat_members") or []:
        upsert_member(cid, nm)

    mtype, fid, fname, fallback = extract_media(msg)
    if msg.get("new_chat_members"):
        joined = ", ".join(m.get("first_name", "User") for m in msg["new_chat_members"])
        fallback = f"👋 {joined} joined"
    elif msg.get("left_chat_member"):
        fallback = f"👋 {msg['left_chat_member'].get('first_name', 'User')} left"
    text = msg.get("text") or msg.get("caption") or fallback or "[Service Message]"
    mdate = msg.get("date", int(time.time()))

    rep = msg.get("reply_to_message") or {}
    reply_id = rep.get("message_id")
    rep_from = rep.get("from") or rep.get("sender_chat") or {}
    rep_sender = rep_from.get("title") or " ".join(filter(None, [rep_from.get("first_name"), rep_from.get("last_name")])) or ""
    rep_text = (rep.get("text") or rep.get("caption") or ("Media" if reply_id else ""))[:80]
    if rep_from.get("id"):
        upsert_member(cid, rep_from)

    is_tag = 0
    if rep_from.get("id") == bot_id:
        is_tag = 1
    elif bot_username and f"@{bot_username.lower()}" in text.lower():
        is_tag = 1

    exists = db.execute("SELECT 1 FROM chats WHERE chat_id = ?", (cid,)).fetchone()
    db.execute("""
        INSERT INTO chats (chat_id, chat_type, title, username, last_message, unread_count, unread_mentions, updated_at)
        VALUES (?, ?, ?, ?, ?, 1, ?, ?)
        ON CONFLICT(chat_id) DO UPDATE SET
            title=excluded.title, last_message=excluded.last_message,
            unread_count=chats.unread_count + ?,
            unread_mentions=chats.unread_mentions + ?,
            updated_at=excluded.updated_at
    """, (cid, ctype, title, chat.get("username") or "", text, is_tag, mdate, 0 if is_edit else 1, 0 if is_edit else is_tag))

    db.execute("""
        INSERT INTO messages (
            chat_id, tg_msg_id, sender_id, sender_name, sender_username, direction,
            media_type, file_id, file_name, text, reply_to_id, reply_to_sender, reply_to_text,
            is_tag, is_edited, created_at
        ) VALUES (?, ?, ?, ?, ?, 'in', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(chat_id, tg_msg_id) DO UPDATE SET text=excluded.text, is_edited=1
    """, (cid, msg["message_id"], sid, sname, suname, mtype, fid, fname, text, reply_id, rep_sender, rep_text, is_tag, 1 if is_edit else 0, mdate))
    db.commit()

    if not exists:
        asyncio.create_task(sync_chat_info(token, bot_id, cid, ctype))

    poll_state["received"] += 1
    await ws_manager.broadcast({
        "type": "edit_message" if is_edit else "new_message",
        "chat_id": cid,
        "message": {
            "tg_msg_id": msg["message_id"], "sender_id": sid, "sender_name": sname, "sender_username": suname,
            "direction": "in", "media_type": mtype, "file_id": fid, "file_name": fname, "text": text,
            "reply_to_id": reply_id, "reply_to_sender": rep_sender, "reply_to_text": rep_text,
            "is_tag": is_tag, "is_edited": 1 if is_edit else 0, "created_at": mdate
        }
    })


async def polling_loop():
    cleared_token = None
    while True:
        row = db.execute("SELECT * FROM bot_config WHERE id = 1").fetchone()
        if not row:
            poll_state["ok"] = False
            await asyncio.sleep(1.5)
            continue
        if row["bridge_mode"]:
            poll_state["ok"] = True
            if poll_state["warning"]:
                poll_state["warning"] = ""
                await ws_manager.broadcast({"type": "refresh"})
            await asyncio.sleep(2)
            continue
        token, bot_id, bot_username, offset = row["token"], row["bot_id"], row["username"] or "", row["last_update_id"]
        try:
            if cleared_token != token:
                await tg_call(token, "deleteWebhook", {"drop_pending_updates": False})
                me = await tg_call(token, "getMe")
                db.execute("UPDATE bot_config SET can_read_all = ? WHERE id = 1", (1 if me.get("can_read_all_group_messages") else 0,))
                db.commit()
                cleared_token = token
            updates = await tg_call(token, "getUpdates", {
                "offset": offset + 1 if offset else None,
                "timeout": 15,
                "limit": 100,
                "allowed_updates": [
                    "message", "edited_message", "channel_post", "edited_channel_post",
                    "my_chat_member", "chat_member", "chat_join_request"
                ]
            })
            poll_state["ok"] = True
            poll_state["last_poll"] = int(time.time())
            if poll_state["warning"]:
                poll_state["warning"] = ""
                await ws_manager.broadcast({"type": "refresh"})
            for upd in updates:
                await process_update(token, bot_id, bot_username, upd)
                db.execute("UPDATE bot_config SET last_update_id = ? WHERE id = 1", (upd["update_id"],))
                db.commit()
        except ApiError as e:
            poll_state["ok"] = False
            if e.status_code == 409:
                poll_state["warning"] = "Conflict (409): Yahi bot token kisi aur jagah/script mein chal raha hai! Wahan se band karo warna messages miss honge."
                await ws_manager.broadcast({"type": "refresh"})
            await asyncio.sleep(2.5)
        except Exception:
            poll_state["ok"] = False
            await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: Starlette):
    row = db.execute("SELECT token, api_id, api_hash FROM bot_config WHERE id = 1").fetchone()
    if row and row["api_id"] and row["api_hash"]:
        await start_mtproto(row["token"], row["api_id"], row["api_hash"])
    task = asyncio.create_task(polling_loop())
    yield
    task.cancel()
    if tg_mtproto:
        await tg_mtproto.disconnect()
    await http_client.aclose()


def require_bot():
    bot = db.execute("SELECT * FROM bot_config WHERE id = 1").fetchone()
    if not bot:
        raise ApiError(401, "Bot not connected")
    return bot


async def index(request: Request):
    return FileResponse("index.html")


async def connect_bot(request: Request):
    body = await request.json()
    token = str(body.get("token", "")).strip()
    api_id = body.get("api_id")
    api_hash = str(body.get("api_hash", "")).strip()
    if not token:
        raise ApiError(400, "Bot token required")

    me = await tg_call(token, "getMe")
    can_read_all = 1 if me.get("can_read_all_group_messages") else 0
    avatar_id = ""
    try:
        photos = await tg_call(token, "getUserProfilePhotos", {"user_id": me["id"], "limit": 1})
        if photos.get("photos"):
            avatar_id = photos["photos"][0][-1]["file_id"]
    except Exception:
        pass

    commands = []
    try:
        commands = await tg_call(token, "getMyCommands")
    except Exception:
        pass

    mt_ok = await start_mtproto(token, int(api_id) if api_id else None, api_hash)
    db.execute("DELETE FROM bot_config")
    db.execute("""
        INSERT INTO bot_config
        (id, token, bot_id, name, username, avatar_file_id, commands, api_id, api_hash, can_read_all, last_update_id)
        VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
    """, (
        token, me["id"], me.get("first_name", "Bot"), me.get("username", ""),
        avatar_id, json.dumps(commands), int(api_id) if api_id else None, api_hash, can_read_all
    ))
    db.commit()
    return JSONResponse({"ok": True, "bot": me, "mtproto_active": mt_ok, "can_read_all": bool(can_read_all)})


async def connect_mtproto(request: Request):
    bot = require_bot()
    if not TELETHON_AVAILABLE:
        raise ApiError(400, "Telethon installed nahi hai. Termux mein 'pip install telethon' run karein.")
    body = await request.json()
    try:
        api_id = int(str(body.get("api_id", "")).strip())
    except ValueError:
        raise ApiError(400, "Valid numeric API_ID daalein")
    api_hash = str(body.get("api_hash", "")).strip()
    if not api_hash:
        raise ApiError(400, "API_HASH required hai")

    ok = await start_mtproto(bot["token"], api_id, api_hash)
    if not ok:
        raise ApiError(400, "MTProto connect fail — API_ID aur API_HASH dobara check karein.")
    db.execute("UPDATE bot_config SET api_id = ?, api_hash = ? WHERE id = 1", (api_id, api_hash))
    db.commit()
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "mtproto_active": True, "detail": "Full Member List unlocked!"})


async def ingest_sent(request: Request):
    bot = db.execute("SELECT bot_id, name, username FROM bot_config WHERE id = 1").fetchone()
    if not bot:
        return JSONResponse({"ok": False, "detail": "Not connected"})
    body = await request.json()
    chat_id = int(body["chat_id"])
    msg_id = int(body["message_id"])
    text = str(body.get("text", "") or "")
    mtype = str(body.get("media_type", "text") or "text")
    fid = str(body.get("file_id", "") or "")
    fname = str(body.get("file_name", "") or "")
    reply_to_id = body.get("reply_to_id")
    now = int(body.get("created_at") or time.time())

    rep_sender, rep_text = "", ""
    if reply_to_id:
        rrow = db.execute(
            "SELECT sender_name, text FROM messages WHERE chat_id = ? AND tg_msg_id = ?",
            (chat_id, int(reply_to_id)),
        ).fetchone()
        if rrow:
            rep_sender = rrow["sender_name"]
            rep_text = (rrow["text"] or "")[:80]

    db.execute("""
        INSERT OR REPLACE INTO messages
        (chat_id, tg_msg_id, sender_id, sender_name, sender_username, direction, media_type, file_id, file_name, text, reply_to_id, reply_to_sender, reply_to_text, is_tag, created_at)
        VALUES (?, ?, ?, ?, ?, 'out', ?, ?, ?, ?, ?, ?, ?, 0, ?)
    """, (chat_id, msg_id, bot["bot_id"], bot["name"], bot["username"] or "", mtype, fid, fname, text, reply_to_id, rep_sender, rep_text, now))
    db.execute("UPDATE chats SET last_message = ?, updated_at = ? WHERE chat_id = ?", (text, now, chat_id))
    db.commit()

    msg_obj = {
        "tg_msg_id": msg_id, "sender_id": bot["bot_id"], "sender_name": bot["name"],
        "sender_username": bot["username"] or "", "direction": "out", "media_type": mtype,
        "file_id": fid, "file_name": fname, "text": text, "reply_to_id": reply_to_id,
        "reply_to_sender": rep_sender, "reply_to_text": rep_text, "is_tag": 0, "is_edited": 0, "created_at": now
    }
    await ws_manager.broadcast({"type": "new_message", "chat_id": chat_id, "message": msg_obj})
    return JSONResponse({"ok": True})


async def ingest_update(request: Request):
    bot = db.execute("SELECT token, bot_id, username FROM bot_config WHERE id = 1").fetchone()
    if not bot:
        return JSONResponse({"ok": False, "detail": "Not connected"})
    upd = await request.json()
    poll_state["ok"] = True
    poll_state["warning"] = ""
    poll_state["last_poll"] = int(time.time())
    asyncio.create_task(process_update(bot["token"], bot["bot_id"], bot["username"] or "", upd))
    return JSONResponse({"ok": True})


async def toggle_bridge(request: Request):
    require_bot()
    body = await request.json()
    enabled = 1 if body.get("enabled") else 0
    db.execute("UPDATE bot_config SET bridge_mode = ? WHERE id = 1", (enabled,))
    db.commit()
    if enabled:
        poll_state["warning"] = ""
        poll_state["ok"] = True
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "bridge_mode": bool(enabled)})


async def mark_chat_read(request: Request):
    require_bot()
    chat_id = int(request.path_params["chat_id"])
    try:
        body = await request.json()
    except Exception:
        body = {}
    up_to = int(body.get("last_msg_id") or 0)
    if not up_to:
        row = db.execute("SELECT MAX(tg_msg_id) AS m FROM messages WHERE chat_id = ?", (chat_id,)).fetchone()
        up_to = int((row["m"] if row and row["m"] else 0))
    db.execute(
        "UPDATE chats SET unread_count = 0, unread_mentions = 0, last_read_msg_id = MAX(COALESCE(last_read_msg_id, 0), ?) WHERE chat_id = ?",
        (up_to, chat_id),
    )
    if up_to:
        db.execute("UPDATE messages SET is_tag = 0 WHERE chat_id = ? AND tg_msg_id <= ?", (chat_id, up_to))
    else:
        db.execute("UPDATE messages SET is_tag = 0 WHERE chat_id = ?", (chat_id,))
    db.commit()
    return JSONResponse({"ok": True, "chat_id": chat_id, "last_read_msg_id": up_to})


async def mark_all_read(request: Request):
    require_bot()
    db.execute("UPDATE chats SET unread_count = 0, unread_mentions = 0, last_read_msg_id = MAX(COALESCE(last_read_msg_id, 0), COALESCE((SELECT MAX(tg_msg_id) FROM messages WHERE messages.chat_id = chats.chat_id), 0))")
    db.execute("UPDATE messages SET is_tag = 0 WHERE is_tag = 1")
    db.commit()
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True})


async def logout_bot(request: Request):
    global tg_mtproto
    clear_data = request.query_params.get("clear_data") == "true"
    db.execute("DELETE FROM bot_config")
    if clear_data:
        db.execute("DELETE FROM chats")
        db.execute("DELETE FROM messages")
        db.execute("DELETE FROM chat_members")
        db.execute("DELETE FROM join_requests")
    db.commit()
    if tg_mtproto:
        try:
            await tg_mtproto.disconnect()
        except Exception:
            pass
        tg_mtproto = None
    return JSONResponse({"ok": True})


async def get_state(request: Request):
    bot = db.execute(
        "SELECT bot_id, name, username, avatar_file_id, commands, can_read_all, bridge_mode FROM bot_config WHERE id = 1"
    ).fetchone()
    if not bot:
        return JSONResponse({"connected": False, "telethon_available": TELETHON_AVAILABLE})

    req_counts = dict(db.execute("SELECT chat_id, COUNT(*) FROM join_requests GROUP BY chat_id").fetchall())
    chats = db.execute("SELECT * FROM chats ORDER BY is_pinned DESC, updated_at DESC").fetchall()
    chat_list = []
    for c in chats:
        item = dict(c)
        item["permissions"] = json.loads(item["permissions"] or "{}")
        item["chat_permissions"] = json.loads(item["chat_permissions"] or "{}")
        item["pending_requests"] = req_counts.get(item["chat_id"], 0)
        chat_list.append(item)

    bot_info = dict(bot)
    bot_info["commands"] = json.loads(bot_info["commands"] or "[]")
    bot_info["mtproto_active"] = tg_mtproto is not None
    bot_info["telethon_available"] = TELETHON_AVAILABLE
    bot_info["poll_ok"] = poll_state["ok"]
    bot_info["poll_warning"] = poll_state["warning"]
    return JSONResponse({"connected": True, "bot": bot_info, "chats": chat_list})


async def get_stickers(request: Request):
    bot = require_bot()
    pack = request.query_params.get("pack", "").strip()
    if pack:
        res = await tg_call(bot["token"], "getStickerSet", {"name": pack})
        items = []
        for st in (res.get("stickers") or [])[:60]:
            is_vid = bool(st.get("is_video"))
            is_ani = bool(st.get("is_animated"))
            preview = (st.get("thumbnail") or st.get("thumb") or {}).get("file_id") if is_ani else st["file_id"]
            items.append({
                "file_id": st["file_id"],
                "preview_id": preview or st["file_id"],
                "emoji": st.get("emoji", "✨"),
                "is_video": is_vid
            })
        return JSONResponse({"title": res.get("title", pack), "stickers": items})
    rows = db.execute("""
        SELECT DISTINCT file_id, media_type, text FROM messages
        WHERE media_type IN ('sticker', 'video_sticker') AND file_id != ''
        ORDER BY id DESC LIMIT 40
    """).fetchall()
    return JSONResponse({"title": "Recent Stickers", "stickers": [
        {"file_id": r["file_id"], "preview_id": r["file_id"], "emoji": (r["text"] or "✨")[:2], "is_video": r["media_type"] == "video_sticker"}
        for r in rows
    ]})


async def proxy_file(request: Request):
    file_id = request.path_params["file_id"]
    bot = require_bot()
    safe_name = "".join(c for c in file_id if c.isalnum() or c in "-_")[:80]
    cache_path = os.path.join(MEDIA_DIR, safe_name)
    if os.path.exists(cache_path):
        with open(cache_path, "rb") as _f:
            head = _f.read(16)
        mt = "application/octet-stream"
        if head.startswith(b"RIFF") and b"WEBP" in head: mt = "image/webp"
        elif head.startswith(b"\x1a\x45\xdf\xa3"): mt = "video/webm"
        elif head.startswith(b"\xff\xd8"): mt = "image/jpeg"
        elif head.startswith(b"\x89PNG"): mt = "image/png"
        elif b"ftyp" in head: mt = "video/mp4"
        return FileResponse(cache_path, media_type=mt)
    info = await tg_call(bot["token"], "getFile", {"file_id": file_id})
    fpath = info.get("file_path")
    if not fpath:
        raise ApiError(404, "File not available")
    res = await http_client.get(f"{TG_API}/file/bot{bot['token']}/{fpath}")
    if res.status_code != 200:
        raise ApiError(404, "Failed to download file")
    with open(cache_path, "wb") as f:
        f.write(res.content)
    return Response(content=res.content, media_type=res.headers.get("content-type", "application/octet-stream"))


async def chat_avatar(request: Request):
    chat_id = int(request.path_params["chat_id"])
    bot = require_bot()
    cache_path = os.path.join(MEDIA_DIR, f"chat_{chat_id}.jpg")
    if not request.query_params.get("refresh") and os.path.exists(cache_path) and time.time() - os.path.getmtime(cache_path) < 3600:
        return FileResponse(cache_path, media_type="image/jpeg")
    row = db.execute("SELECT avatar_file_id FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
    fid = row["avatar_file_id"] if row else ""
    if not fid or request.query_params.get("refresh"):
        try:
            info = await tg_call(bot["token"], "getChat", {"chat_id": chat_id})
            fid = (info.get("photo") or {}).get("small_file_id", "")
            if fid:
                db.execute("UPDATE chats SET avatar_file_id = ? WHERE chat_id = ?", (fid, chat_id))
                db.commit()
        except Exception:
            pass
    if not fid:
        return Response(status_code=404)
    try:
        finfo = await tg_call(bot["token"], "getFile", {"file_id": fid})
        res = await http_client.get(f"{TG_API}/file/bot{bot['token']}/{finfo['file_path']}")
        if res.status_code == 200:
            with open(cache_path, "wb") as f:
                f.write(res.content)
            return Response(content=res.content, media_type="image/jpeg")
    except Exception:
        pass
    return Response(status_code=404)


async def user_avatar(request: Request):
    user_id = int(request.path_params["user_id"])
    bot = require_bot()
    cache_path = os.path.join(MEDIA_DIR, f"user_{user_id}.jpg")
    if os.path.exists(cache_path) and time.time() - os.path.getmtime(cache_path) < 86400:
        return FileResponse(cache_path, media_type="image/jpeg")
    try:
        photos = await tg_call(bot["token"], "getUserProfilePhotos", {"user_id": user_id, "limit": 1})
        if not photos.get("photos"):
            return Response(status_code=404)
        fid = photos["photos"][0][0]["file_id"]
        finfo = await tg_call(bot["token"], "getFile", {"file_id": fid})
        res = await http_client.get(f"{TG_API}/file/bot{bot['token']}/{finfo['file_path']}")
        if res.status_code == 200:
            with open(cache_path, "wb") as f:
                f.write(res.content)
            return Response(content=res.content, media_type="image/jpeg")
    except Exception:
        pass
    return Response(status_code=404)


async def get_messages(request: Request):
    chat_id = int(request.path_params["chat_id"])
    after_id = request.query_params.get("after_id")
    db.execute("UPDATE chats SET unread_count = 0, unread_mentions = 0 WHERE chat_id = ?", (chat_id,))
    db.commit()
    if after_id and after_id.isdigit():
        rows = db.execute("""
            SELECT * FROM messages
            WHERE chat_id = ? AND tg_msg_id > ?
            ORDER BY tg_msg_id ASC LIMIT 200
        """, (chat_id, int(after_id))).fetchall()
        return JSONResponse([dict(r) for r in rows])

    rows = db.execute("""
        SELECT * FROM (
            SELECT * FROM messages WHERE chat_id = ? ORDER BY tg_msg_id DESC, id DESC LIMIT 300
        ) ORDER BY tg_msg_id ASC, id ASC
    """, (chat_id,)).fetchall()
    return JSONResponse([dict(r) for r in rows])


async def send_message(request: Request):
    chat_id = int(request.path_params["chat_id"])
    body = await request.json()
    bot = require_bot()
    msg_type = body.get("type", "text")
    reply_to_id = body.get("reply_to_id")

    if msg_type == "location":
        lat, lon = float(body["latitude"]), float(body["longitude"])
        sent = await tg_call(bot["token"], "sendLocation", {
            "chat_id": chat_id, "latitude": lat, "longitude": lon, "reply_to_message_id": reply_to_id
        })
        text, mtype = f"📍 Location ({lat}, {lon})", "location"
    elif msg_type == "contact":
        phone, fname = str(body["phone_number"]), str(body.get("first_name", "Contact"))
        sent = await tg_call(bot["token"], "sendContact", {
            "chat_id": chat_id, "phone_number": phone, "first_name": fname, "reply_to_message_id": reply_to_id
        })
        text, mtype = f"👤 Contact: {fname} {phone}", "contact"
    elif msg_type == "sticker":
        sfid = str(body.get("file_id", "")).strip()
        if not sfid:
            raise ApiError(400, "Sticker file_id required")
        sent = await tg_call(bot["token"], "sendSticker", {
            "chat_id": chat_id, "sticker": sfid, "reply_to_message_id": reply_to_id
        })
        mtype, fid, fname, text = extract_media(sent)
        now = sent.get("date", int(time.time()))
        db.execute("""
            INSERT OR REPLACE INTO messages
            (chat_id, tg_msg_id, sender_id, sender_name, sender_username, direction, media_type, file_id, file_name, text, reply_to_id, created_at)
            VALUES (?, ?, ?, ?, ?, 'out', ?, ?, ?, ?, ?, ?)
        """, (chat_id, sent["message_id"], bot["bot_id"], bot["name"], bot["username"] or "", mtype, fid, fname, text, reply_to_id, now))
        db.execute("UPDATE chats SET last_message = ?, updated_at = ? WHERE chat_id = ?", (text, now, chat_id))
        db.commit()
        msg_obj = {
            "tg_msg_id": sent["message_id"], "sender_id": bot["bot_id"], "sender_name": bot["name"],
            "sender_username": bot["username"] or "", "direction": "out", "media_type": mtype,
            "file_id": fid, "file_name": fname, "text": text, "reply_to_id": reply_to_id,
            "reply_to_sender": "", "reply_to_text": "", "is_tag": 0, "is_edited": 0, "created_at": now
        }
        await ws_manager.broadcast({"type": "new_message", "chat_id": chat_id, "message": msg_obj})
        return JSONResponse(msg_obj)
    else:
        text = str(body.get("text", "")).strip()
        if not text:
            raise ApiError(400, "Message text required")
        payload = {"chat_id": chat_id, "text": text, "reply_to_message_id": reply_to_id}
        if "<tg-emoji" in text:
            payload["parse_mode"] = "HTML"
        sent = await tg_call(bot["token"], "sendMessage", payload)
        mtype = "text"

    rep_sender, rep_text = "", ""
    if reply_to_id:
        rrow = db.execute(
            "SELECT sender_name, text FROM messages WHERE chat_id = ? AND tg_msg_id = ?", (chat_id, reply_to_id)
        ).fetchone()
        if rrow:
            rep_sender, rep_text = rrow["sender_name"], (rrow["text"] or "")[:80]

    now = sent.get("date", int(time.time()))
    db.execute("""
        INSERT OR REPLACE INTO messages
        (chat_id, tg_msg_id, sender_id, sender_name, sender_username, direction, media_type, text, reply_to_id, reply_to_sender, reply_to_text, is_tag, created_at)
        VALUES (?, ?, ?, ?, ?, 'out', ?, ?, ?, ?, ?, 0, ?)
    """, (chat_id, sent["message_id"], bot["bot_id"], bot["name"], bot["username"] or "", mtype, text, reply_to_id, rep_sender, rep_text, now))
    db.execute("UPDATE chats SET last_message = ?, updated_at = ? WHERE chat_id = ?", (text, now, chat_id))
    db.commit()

    msg_obj = {
        "tg_msg_id": sent["message_id"], "sender_id": bot["bot_id"], "sender_name": bot["name"],
        "sender_username": bot["username"] or "", "direction": "out", "media_type": mtype,
        "file_id": "", "file_name": "", "text": text, "reply_to_id": reply_to_id,
        "reply_to_sender": rep_sender, "reply_to_text": rep_text, "is_tag": 0, "is_edited": 0, "created_at": now
    }
    await ws_manager.broadcast({"type": "new_message", "chat_id": chat_id, "message": msg_obj})
    return JSONResponse(msg_obj)


async def send_media(request: Request):
    chat_id = int(request.path_params["chat_id"])
    bot = require_bot()
    form = await request.form()
    upload = form.get("file")
    media_type = str(form.get("media_type", "document"))
    caption = str(form.get("caption", "")).strip() or None
    reply_to_id = form.get("reply_to_id")
    if not upload:
        raise ApiError(400, "File is required")

    content = await upload.read()
    filename = getattr(upload, "filename", "file")
    method_map = {
        "photo": ("sendPhoto", "photo"), "video": ("sendVideo", "video"),
        "voice": ("sendVoice", "voice"), "audio": ("sendAudio", "audio"),
        "animation": ("sendAnimation", "animation"), "document": ("sendDocument", "document"),
    }
    method, field = method_map.get(media_type, ("sendDocument", "document"))
    r_int = int(reply_to_id) if reply_to_id else None
    sent = await tg_call(
        bot["token"], method,
        {"chat_id": chat_id, "caption": caption, "reply_to_message_id": r_int},
        files={field: (filename, content)},
    )
    mtype, fid, fname, fallback = extract_media(sent)
    text = caption or fallback or f"📎 {filename}"
    now = sent.get("date", int(time.time()))

    db.execute("""
        INSERT OR REPLACE INTO messages
        (chat_id, tg_msg_id, sender_id, sender_name, direction, media_type, file_id, file_name, text, reply_to_id, created_at)
        VALUES (?, ?, ?, ?, 'out', ?, ?, ?, ?, ?, ?)
    """, (chat_id, sent["message_id"], bot["bot_id"], bot["name"], mtype, fid, fname, text, r_int, now))
    db.execute("UPDATE chats SET last_message = ?, updated_at = ? WHERE chat_id = ?", (text, now, chat_id))
    db.commit()

    msg_obj = {
        "tg_msg_id": sent["message_id"], "sender_id": bot["bot_id"], "sender_name": bot["name"],
        "sender_username": bot["username"] or "", "direction": "out", "media_type": mtype,
        "file_id": fid, "file_name": fname, "text": text, "reply_to_id": r_int,
        "reply_to_sender": "", "reply_to_text": "", "is_tag": 0, "is_edited": 0, "created_at": now
    }
    await ws_manager.broadcast({"type": "new_message", "chat_id": chat_id, "message": msg_obj})
    return JSONResponse(msg_obj)


async def update_chat_flags(request: Request):
    chat_id = int(request.path_params["chat_id"])
    body = await request.json()
    if "is_archived" in body:
        db.execute("UPDATE chats SET is_archived = ? WHERE chat_id = ?", (1 if body["is_archived"] else 0, chat_id))
    if "is_pinned" in body:
        db.execute("UPDATE chats SET is_pinned = ? WHERE chat_id = ?", (1 if body["is_pinned"] else 0, chat_id))
    db.commit()
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True})


async def get_chat_profile(request: Request):
    chat_id = int(request.path_params["chat_id"])
    bot = require_bot()
    chat = db.execute("SELECT * FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
    if not chat:
        raise ApiError(404, "Chat not found")

    await sync_chat_info(bot["token"], bot["bot_id"], chat_id, chat["chat_type"])
    chat = db.execute("SELECT * FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
    data = dict(chat)
    data["permissions"] = json.loads(data["permissions"] or "{}")
    data["chat_permissions"] = json.loads(data["chat_permissions"] or "{}")

    if data["chat_type"] != "private":
        try:
            live_reqs = await tg_call(bot["token"], "getChatJoinRequests", {"chat_id": chat_id, "limit": 50})
            for r in (live_reqs or []):
                u = r.get("from") or r.get("user") or {}
                c_obj = r.get("chat") or {}
                cid = c_obj.get("id", chat_id)
                if u.get("id"):
                    fn = " ".join(filter(None, [u.get("first_name"), u.get("last_name")])) or "User"
                    db.execute("""
                        INSERT OR REPLACE INTO join_requests
                        (chat_id, user_id, full_name, username, bio, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (cid, u["id"], fn, u.get("username", ""), u.get("bio", ""), r.get("date", int(time.time()))))
            db.commit()
        except Exception:
            pass
    reqs = db.execute(
        "SELECT * FROM join_requests WHERE chat_id = ? ORDER BY created_at DESC", (chat_id,)
    ).fetchall()
    data["join_requests"] = [dict(r) for r in reqs]

    admins = []
    if data["chat_type"] != "private":
        try:
            raw_admins = await tg_call(bot["token"], "getChatAdministrators", {"chat_id": chat_id})
            for a in raw_admins:
                u = a.get("user", {})
                upsert_member(chat_id, u, a.get("status", "administrator"), a.get("custom_title", ""))
                admins.append({
                    "user_id": u.get("id"),
                    "full_name": " ".join(filter(None, [u.get("first_name"), u.get("last_name")])) or "Admin",
                    "username": u.get("username", ""),
                    "status": a.get("status", "administrator"),
                    "custom_title": a.get("custom_title", ""),
                    "is_bot": u.get("is_bot", False),
                })
            db.commit()
        except Exception:
            pass

    data["admins"] = admins
    data["mtproto_active"] = tg_mtproto is not None
    data["telethon_available"] = TELETHON_AVAILABLE
    return JSONResponse(data)


async def get_chat_members(request: Request):
    chat_id = int(request.path_params["chat_id"])
    flt = request.query_params.get("filter", "recent")
    bot = require_bot()

    if flt == "admins":
        raw = await tg_call(bot["token"], "getChatAdministrators", {"chat_id": chat_id})
        items = []
        for a in raw:
            u = a.get("user", {})
            upsert_member(chat_id, u, a.get("status", "administrator"), a.get("custom_title", ""))
            items.append({
                "user_id": u.get("id"),
                "full_name": " ".join(filter(None, [u.get("first_name"), u.get("last_name")])) or "Admin",
                "username": u.get("username", ""),
                "role": a.get("status", "administrator"),
                "custom_title": a.get("custom_title", ""),
            })
        db.commit()
        return JSONResponse({"source": "bot_api", "mtproto_active": tg_mtproto is not None, "members": items})

    if tg_mtproto:
        try:
            entity = await resolve_mtproto_entity(chat_id, bot["token"])
            if not entity:
                raise RuntimeError("Group resolve nahi hua — bot ko Admin banayein (invite link permission ke saath) ya public username set karein.")
            items = []
            if isinstance(entity, Channel):
                fmap = {
                    "recent": ChannelParticipantsRecent(),
                    "banned": ChannelParticipantsKicked(q=""),
                    "restricted": ChannelParticipantsBanned(q=""),
                }
                parts = await tg_mtproto.get_participants(entity, filter=fmap.get(flt, ChannelParticipantsRecent()), limit=500)
                for p in parts:
                    po = getattr(p, "participant", None)
                    pn = type(po).__name__.lower() if po else ""
                    role = "creator" if "creator" in pn else ("administrator" if "admin" in pn else "member")
                    ct = getattr(po, "rank", "") or ""
                    fn = " ".join(filter(None, [p.first_name, p.last_name])) or f"User {p.id}"
                    if flt == "recent":
                        upsert_member(chat_id, {"id": p.id, "first_name": fn, "username": p.username or ""}, role, ct)
                    items.append({"user_id": p.id, "full_name": fn, "username": p.username or "", "role": role, "custom_title": ct})
            elif flt == "recent":
                full = await tg_mtproto(GetFullChatRequest(entity.id))
                for u in full.users:
                    fn = " ".join(filter(None, [u.first_name, u.last_name])) or f"User {u.id}"
                    upsert_member(chat_id, {"id": u.id, "first_name": fn, "username": u.username or ""}, "member", "")
                    items.append({"user_id": u.id, "full_name": fn, "username": u.username or "", "role": "member", "custom_title": ""})
            db.commit()
            return JSONResponse({"source": "mtproto", "mtproto_active": True, "members": items})
        except Exception as e:
            rows = db.execute(
                "SELECT user_id, full_name, username, role, custom_title FROM chat_members WHERE chat_id = ? ORDER BY updated_at DESC LIMIT 300",
                (chat_id,),
            ).fetchall()
            return JSONResponse({
                "source": "mtproto_fallback", "mtproto_active": True,
                "detail": f"MTProto note: {e}",
                "members": [dict(r) for r in rows] if flt == "recent" else []
            })

    rows = db.execute(
        "SELECT user_id, full_name, username, role, custom_title FROM chat_members WHERE chat_id = ? ORDER BY updated_at DESC LIMIT 300",
        (chat_id,),
    ).fetchall()
    return JSONResponse({
        "source": "bot_api_observed", "mtproto_active": False, "telethon_available": TELETHON_AVAILABLE,
        "detail": "Bot API sirf active/admin members deta hai. Full member & banned list ke liye niche API_ID + API_HASH connect karein.",
        "members": [dict(r) for r in rows] if flt == "recent" else []
    })


async def handle_join_request(request: Request):
    chat_id = int(request.path_params["chat_id"])
    body = await request.json()
    bot = require_bot()
    user_id = int(body["user_id"])
    approve = bool(body.get("approve", True))
    method = "approveChatJoinRequest" if approve else "declineChatJoinRequest"
    await tg_call(bot["token"], method, {"chat_id": chat_id, "user_id": user_id})
    db.execute("DELETE FROM join_requests WHERE chat_id = ? AND user_id = ?", (chat_id, user_id))
    db.commit()
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "detail": "Request approved" if approve else "Request declined"})


async def update_group_settings(request: Request):
    chat_id = int(request.path_params["chat_id"])
    body = await request.json()
    bot = require_bot()
    token = bot["token"]

    if "title" in body and body["title"].strip():
        await tg_call(token, "setChatTitle", {"chat_id": chat_id, "title": body["title"].strip()})
        db.execute("UPDATE chats SET title = ? WHERE chat_id = ?", (body["title"].strip(), chat_id))
    if "description" in body:
        await tg_call(token, "setChatDescription", {"chat_id": chat_id, "description": body["description"]})
        db.execute("UPDATE chats SET description = ? WHERE chat_id = ?", (body["description"], chat_id))
    if "chat_permissions" in body:
        await tg_call(token, "setChatPermissions", {"chat_id": chat_id, "permissions": body["chat_permissions"]})
        db.execute("UPDATE chats SET chat_permissions = ? WHERE chat_id = ?", (json.dumps(body["chat_permissions"]), chat_id))
    db.commit()
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "detail": "Group settings updated"})


async def update_group_photo(request: Request):
    chat_id = int(request.path_params["chat_id"])
    bot = require_bot()
    form = await request.form()
    upload = form.get("photo")
    if not upload:
        raise ApiError(400, "Photo file required")
    content = await upload.read()
    await tg_call(bot["token"], "setChatPhoto", {"chat_id": chat_id}, files={"photo": ("group.jpg", content)})
    await sync_chat_info(bot["token"], bot["bot_id"], chat_id, "supergroup")
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "detail": "Group photo updated"})


async def run_bot_power(request: Request):
    chat_id = int(request.path_params["chat_id"])
    body = await request.json()
    bot = require_bot()
    token = bot["token"]
    action = body.get("action")
    user_id = body.get("user_id")
    message_id = body.get("message_id")
    value = body.get("value")

    if action == "edit_msg":
        await tg_call(token, "editMessageText", {"chat_id": chat_id, "message_id": message_id, "text": value})
        db.execute("UPDATE messages SET text = ?, is_edited = 1 WHERE chat_id = ? AND tg_msg_id = ?", (value, chat_id, message_id))
        db.commit()
        await ws_manager.broadcast({"type": "edit_message", "chat_id": chat_id})
        return JSONResponse({"ok": True, "detail": "Message edited"})
    elif action == "delete_msg":
        await tg_call(token, "deleteMessage", {"chat_id": chat_id, "message_id": message_id})
        db.execute("UPDATE messages SET text = '[Deleted]', is_deleted = 1 WHERE chat_id = ? AND tg_msg_id = ?", (chat_id, message_id))
        db.commit()
        await ws_manager.broadcast({"type": "edit_message", "chat_id": chat_id})
        return JSONResponse({"ok": True, "detail": "Message deleted"})
    elif action == "pin_msg":
        await tg_call(token, "pinChatMessage", {"chat_id": chat_id, "message_id": message_id})
        return JSONResponse({"ok": True, "detail": "Message pinned"})
    elif action == "unpin_msg":
        await tg_call(token, "unpinChatMessage", {"chat_id": chat_id, "message_id": message_id})
        return JSONResponse({"ok": True, "detail": "Message unpinned"})
    elif action == "ban_user":
        await tg_call(token, "banChatMember", {"chat_id": chat_id, "user_id": user_id})
        return JSONResponse({"ok": True, "detail": f"User {user_id} banned"})
    elif action == "unban_user":
        await tg_call(token, "unbanChatMember", {"chat_id": chat_id, "user_id": user_id, "only_if_banned": True})
        return JSONResponse({"ok": True, "detail": f"User {user_id} unbanned"})
    elif action == "mute_user":
        dur = int(body.get("duration_sec", 3600))
        until = int(time.time()) + dur if dur > 0 else 0
        await tg_call(token, "restrictChatMember", {
            "chat_id": chat_id, "user_id": user_id, "until_date": until,
            "permissions": {"can_send_messages": False}
        })
        return JSONResponse({"ok": True, "detail": f"User {user_id} muted"})
    elif action == "unmute_user":
        await tg_call(token, "restrictChatMember", {
            "chat_id": chat_id, "user_id": user_id,
            "permissions": {
                "can_send_messages": True, "can_send_audios": True, "can_send_documents": True,
                "can_send_photos": True, "can_send_videos": True, "can_send_other_messages": True
            }
        })
        return JSONResponse({"ok": True, "detail": f"User {user_id} unmuted"})
    elif action == "promote_user":
        perms = body.get("permissions") or {"can_delete_messages": True, "can_restrict_members": True, "can_pin_messages": True}
        await tg_call(token, "promoteChatMember", {"chat_id": chat_id, "user_id": user_id, **perms})
        return JSONResponse({"ok": True, "detail": f"User {user_id} promoted"})
    elif action == "demote_user":
        await tg_call(token, "promoteChatMember", {
            "chat_id": chat_id, "user_id": user_id,
            "can_manage_chat": False, "can_delete_messages": False, "can_restrict_members": False,
            "can_promote_members": False, "can_change_info": False, "can_invite_users": False, "can_pin_messages": False
        })
        return JSONResponse({"ok": True, "detail": f"User {user_id} demoted"})
    elif action == "invite_link":
        link = await tg_call(token, "exportChatInviteLink", {"chat_id": chat_id})
        return JSONResponse({"ok": True, "detail": link})
    elif action == "create_invite_link":
        res = await tg_call(token, "createChatInviteLink", {
            "chat_id": chat_id, "creates_join_request": bool(body.get("creates_join_request", False))
        })
        return JSONResponse({"ok": True, "detail": res.get("invite_link", "")})
    elif action == "set_title":
        await tg_call(token, "setChatTitle", {"chat_id": chat_id, "title": value})
        db.execute("UPDATE chats SET title = ? WHERE chat_id = ?", (value, chat_id))
        db.commit()
        return JSONResponse({"ok": True, "detail": "Group title updated"})

    elif action == "add_member":
        uid = int(user_id)
        try:
            await tg_call(token, "addChatMember", {"chat_id": chat_id, "user_id": uid})
            return JSONResponse({"ok": True, "detail": f"User {uid} added"})
        except Exception as e:
            link = ""
            try:
                link = await tg_call(token, "exportChatInviteLink", {"chat_id": chat_id})
            except Exception:
                pass
            msg_err = str(e)
            if link:
                msg_err += f" | Invite Link: {link}"
            raise ApiError(400, msg_err)

    raise ApiError(400, "Unknown action")


async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            txt = await ws.receive_text()
            if txt == "ping":
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)



# --- SLABOT GROUP MANAGEMENT & RECENT ACTIONS ---
def _ensure_audit():
    db.execute("""CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        actor TEXT,
        category TEXT,
        target TEXT,
        detail TEXT,
        created_at INTEGER
    )""")
    db.commit()

def log_audit(chat_id: int, actor: str, category: str, target: str, detail: str):
    try:
        _ensure_audit()
        db.execute("INSERT INTO audit_logs (chat_id, actor, category, target, detail, created_at) VALUES (?,?,?,?,?,?)",
                   (chat_id, actor, category, target, detail, int(time.time())))
        db.commit()
    except Exception:
        pass

async def get_group_permissions(request: Request):
    chat_id = int(request.path_params["chat_id"])
    bot = require_bot()
    info = await tg_call(bot["token"], "getChat", {"chat_id": chat_id})
    return JSONResponse({"permissions": info.get("permissions") or {}, "invite_link": info.get("invite_link") or "", "username": info.get("username") or ""})

async def set_group_permissions(request: Request):
    chat_id = int(request.path_params["chat_id"])
    body = await request.json()
    bot = require_bot()
    perms = body.get("permissions") or {}
    await tg_call(bot["token"], "setChatPermissions", {"chat_id": chat_id, "permissions": perms})
    en = [k.replace("can_", "").replace("_", " ") for k, v in perms.items() if v]
    dis = [k.replace("can_", "").replace("_", " ") for k, v in perms.items() if not v]
    lines = ["+ " + x for x in en] + ["- " + x for x in dis]
    log_audit(chat_id, bot.get("first_name") or "Bot", "settings", "Group Permissions", "\n".join(lines) or "Updated permissions")
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "detail": "Permissions saved"})

async def get_recent_actions(request: Request):
    chat_id = int(request.path_params["chat_id"])
    require_bot()
    _ensure_audit()
    rows = db.execute("SELECT * FROM audit_logs WHERE chat_id = ? ORDER BY id DESC LIMIT 100", (chat_id,)).fetchall()
    return JSONResponse({"actions": [dict(r) for r in rows]})

async def leave_group_chat(request: Request):
    chat_id = int(request.path_params["chat_id"])
    bot = require_bot()
    await tg_call(bot["token"], "leaveChat", {"chat_id": chat_id})
    db.execute("DELETE FROM chats WHERE chat_id = ?", (chat_id,))
    db.commit()
    await ws_manager.broadcast({"type": "refresh"})
    return JSONResponse({"ok": True, "detail": "Left group"})

routes = [
    Route("/api/chats/{chat_id}/permissions", get_group_permissions, methods=["GET"]),
    Route("/api/chats/{chat_id}/permissions", set_group_permissions, methods=["POST"]),
    Route("/api/chats/{chat_id}/actions", get_recent_actions, methods=["GET"]),
    Route("/api/chats/{chat_id}/leave", leave_group_chat, methods=["POST"]),

    Route("/", index, methods=["GET"]),
    Route("/api/connect", connect_bot, methods=["POST"]),
    Route("/api/mtproto", connect_mtproto, methods=["POST"]),
    Route("/api/ingest", ingest_update, methods=["POST"]),
    Route("/api/ingest-sent", ingest_sent, methods=["POST"]),
    Route("/api/bridge", toggle_bridge, methods=["POST"]),
    Route("/api/chats/{chat_id}/read", mark_chat_read, methods=["POST"]),
    Route("/api/chats/read-all", mark_all_read, methods=["POST"]),
    Route("/api/logout", logout_bot, methods=["POST"]),
    Route("/api/state", get_state, methods=["GET"]),
    Route("/api/stickers", get_stickers, methods=["GET"]),
    Route("/api/files/{file_id:path}", proxy_file, methods=["GET"]),
    Route("/api/chats/{chat_id}/avatar", chat_avatar, methods=["GET"]),
    Route("/api/users/{user_id}/avatar", user_avatar, methods=["GET"]),
    Route("/api/chats/{chat_id}/messages", get_messages, methods=["GET"]),
    Route("/api/chats/{chat_id}/send", send_message, methods=["POST"]),
    Route("/api/chats/{chat_id}/send-media", send_media, methods=["POST"]),
    Route("/api/chats/{chat_id}/flags", update_chat_flags, methods=["POST"]),
    Route("/api/chats/{chat_id}/profile", get_chat_profile, methods=["GET"]),
    Route("/api/chats/{chat_id}/members", get_chat_members, methods=["GET"]),
    Route("/api/chats/{chat_id}/join-request", handle_join_request, methods=["POST"]),
    Route("/api/chats/{chat_id}/settings", update_group_settings, methods=["POST"]),
    Route("/api/chats/{chat_id}/photo", update_group_photo, methods=["POST"]),
    Route("/api/chats/{chat_id}/action", run_bot_power, methods=["POST"]),
    WebSocketRoute("/ws", websocket_endpoint),
]

app = Starlette(
    routes=routes,
    lifespan=lifespan,
    exception_handlers={ApiError: handle_api_error},
)

# BOTSCOPE_MESSAGE_API
from integrations.message_api import register_routes as _register_message_api
_register_message_api(app)


# BOTSCOPE_HTTP_BRIDGE
from integrations.bridge import register_routes as _register_bridge_routes
_register_bridge_routes(app)



# BOTSCOPE_JOIN_API_INTEGRATION
try:
    from integrations.join_api import register_routes
    register_routes(app)
except Exception:
    import logging
    logging.getLogger("botscope").exception(
        "Join request API registration failed"
    )

import ext_perms_logs as _ext_pl
_ext_pl.attach_ext(globals())
