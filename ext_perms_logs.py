import os
import time
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

PERM_KEYS = [
    "can_send_messages",
    "can_send_photos",
    "can_send_videos",
    "can_send_audios",
    "can_send_documents",
    "can_send_voice_notes",
    "can_send_video_notes",
    "can_send_other_messages",
    "can_add_web_page_previews",
    "can_send_polls",
    "can_invite_users",
    "can_pin_messages",
    "can_change_info",
]


def _full_name(u):
    if not isinstance(u, dict):
        return "User"
    fn = " ".join(filter(None, [u.get("first_name"), u.get("last_name")])).strip()
    return fn or (f"@{u['username']}" if u.get("username") else str(u.get("id", "User")))


def _init_table(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS recent_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            actor_name TEXT DEFAULT '',
            target_name TEXT DEFAULT '',
            target_id INTEGER DEFAULT 0,
            category TEXT DEFAULT 'general',
            summary TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS idx_ra_chat ON recent_actions(chat_id, created_at DESC)")
    db.commit()


def _log_action(db, chat_id, category, summary, actor_name="Bot", target_name="", target_id=0, ts=None):
    try:
        db.execute(
            "INSERT INTO recent_actions (chat_id, actor_name, target_name, target_id, category, summary, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (int(chat_id), actor_name or "Bot", target_name or "", int(target_id or 0), category, summary, int(ts or time.time())),
        )
        db.commit()
    except Exception:
        pass


def _find_mtproto_client(g):
    for val in g.values():
        if val is not None and hasattr(val, "is_connected") and hasattr(val, "is_user_authorized") and hasattr(val, "get_entity"):
            return val
    return None


async def _fetch_mtproto_admin_log(g, chat_id: int, limit: int = 40):
    client = _find_mtproto_client(g)
    if not client:
        return []
    try:
        if not client.is_connected() or not await client.is_user_authorized():
            return []
        from telethon.tl.functions.channels import GetAdminLogRequest
        entity = await client.get_entity(chat_id)
        res = await client(GetAdminLogRequest(channel=entity, q="", max_id=0, min_id=0, limit=limit))
        users_map = {}
        for u in getattr(res, "users", []) or []:
            nm = " ".join(filter(None, [getattr(u, "first_name", ""), getattr(u, "last_name", "")])).strip()
            users_map[u.id] = nm or (f"@{u.username}" if getattr(u, "username", None) else str(u.id))

        items = []
        for ev in getattr(res, "events", []) or []:
            act = getattr(ev, "action", None)
            aname = act.__class__.__name__.replace("ChannelAdminLogEventAction", "") if act else "Action"
            low = aname.lower()
            cat = "general"
            if "banned" in low or "restrict" in low or "rights" in low or "default" in low:
                cat = "perms"
            elif "join" in low or "leave" in low or "invite" in low:
                cat = "joins"
            elif "delete" in low or "kick" in low:
                cat = "mod"
            elif "title" in low or "about" in low or "photo" in low or "pin" in low:
                cat = "settings"

            actor = users_map.get(getattr(ev, "user_id", 0), "Admin")
            summary = aname
            for attr in ("new_value", "new_title", "new_about"):
                v = getattr(act, attr, None)
                if isinstance(v, str) and v:
                    summary = f"{aname}: {v[:90]}"
                    break
            items.append({
                "id": f"mt_{ev.id}",
                "actor_name": actor,
                "target_name": "",
                "category": cat,
                "summary": summary,
                "source": "telegram",
                "created_at": int(ev.date.timestamp()) if getattr(ev, "date", None) else int(time.time()),
            })
        return items
    except Exception:
        return []


def _extract_group_defaults(chat_info):
    raw_def = (chat_info or {}).get("permissions") or {}
    out = {}
    for k in PERM_KEYS:
        if k in raw_def:
            out[k] = bool(raw_def[k])
        else:
            out[k] = k not in ("can_change_info", "can_pin_messages")
    return out


def _extract_member_perms(member, group_defaults):
    status = (member or {}).get("status", "member")
    if status in ("administrator", "creator"):
        return {k: True for k in PERM_KEYS}
    if status == "restricted":
        return {k: bool(member.get(k, False)) for k in PERM_KEYS}
    return dict(group_defaults)


def attach_ext(g):
    app = g["app"]
    db = g["db"]
    tg_call = g["tg_call"]
    require_bot = g["require_bot"]
    _init_table(db)

    async def member_perms_handler(request: Request):
        bot = require_bot()
        chat_id = int(request.path_params["chat_id"])
        user_id = int(request.path_params["user_id"])

        chat_info = {}
        try:
            chat_info = await tg_call(bot["token"], "getChat", {"chat_id": chat_id})
        except Exception:
            pass
        group_defaults = _extract_group_defaults(chat_info)

        if request.method == "GET":
            member = await tg_call(bot["token"], "getChatMember", {"chat_id": chat_id, "user_id": user_id})
            user_obj = member.get("user") or {}
            return JSONResponse({
                "chat_id": chat_id,
                "user_id": user_id,
                "name": _full_name(user_obj),
                "username": user_obj.get("username", ""),
                "status": member.get("status", "member"),
                "until_date": member.get("until_date", 0),
                "permissions": _extract_member_perms(member, group_defaults),
                "group_defaults": group_defaults,
            })

        # POST: Update & verify actual Telegram state
        body = await request.json()
        raw_p = body.get("permissions") or {}
        perms = {k: bool(raw_p.get(k, False)) for k in PERM_KEYS}
        dur_sec = int(body.get("duration_sec") or 0)
        target_name = str(body.get("target_name") or user_id)

        payload = {
            "chat_id": chat_id,
            "user_id": user_id,
            "permissions": perms,
            "use_independent_chat_permissions": True,
        }
        if dur_sec >= 60:
            payload["until_date"] = int(time.time()) + dur_sec

        await tg_call(bot["token"], "restrictChatMember", payload)

        # Re-fetch member to verify what Telegram actually applied
        after = await tg_call(bot["token"], "getChatMember", {"chat_id": chat_id, "user_id": user_id})
        actual = _extract_member_perms(after, group_defaults)
        blocked = [k for k in PERM_KEYS if perms[k] and not actual.get(k, False)]

        allowed_cnt = sum(1 for v in actual.values() if v)
        dur_txt = f" ({dur_sec // 3600}h)" if dur_sec >= 3600 else (" (Forever)" if dur_sec == 0 else "")
        _log_action(
            db, chat_id, "perms",
            f"Updated permissions for {target_name}: {allowed_cnt}/{len(PERM_KEYS)} active{dur_txt}",
            actor_name=bot["name"], target_name=target_name, target_id=user_id,
        )
        return JSONResponse({
            "ok": True,
            "status": after.get("status", "member"),
            "permissions": actual,
            "group_defaults": group_defaults,
            "blocked_by_group": blocked,
        })

    async def member_bypass_handler(request: Request):
        bot = require_bot()
        chat_id = int(request.path_params["chat_id"])
        user_id = int(request.path_params["user_id"])
        body = await request.json()
        enable = bool(body.get("enable", True))
        target_name = str(body.get("target_name") or user_id)

        payload = {
            "chat_id": chat_id,
            "user_id": user_id,
            "is_anonymous": False,
            "can_manage_chat": enable,
            "can_delete_messages": False,
            "can_manage_video_chats": False,
            "can_restrict_members": False,
            "can_promote_members": False,
            "can_change_info": False,
            "can_invite_users": False,
            "can_pin_messages": False,
        }
        await tg_call(bot["token"], "promoteChatMember", payload)
        _log_action(
            db, chat_id, "perms",
            f"{'Enabled' if enable else 'Removed'} group-lock bypass for {target_name}",
            actor_name=bot["name"], target_name=target_name, target_id=user_id,
        )
        return JSONResponse({"ok": True, "bypass_enabled": enable})

    async def get_recent_actions(request: Request):
        require_bot()
        chat_id = int(request.path_params["chat_id"])
        cat = (request.query_params.get("category") or "all").strip().lower()

        mt_items = await _fetch_mtproto_admin_log(g, chat_id, limit=40)
        rows = db.execute(
            "SELECT * FROM recent_actions WHERE chat_id = ? ORDER BY created_at DESC, id DESC LIMIT 80",
            (chat_id,),
        ).fetchall()
        local_items = [{
            "id": f"loc_{r['id']}",
            "actor_name": r["actor_name"],
            "target_name": r["target_name"],
            "category": r["category"],
            "summary": r["summary"],
            "source": "bot",
            "created_at": r["created_at"],
        } for r in rows]

        combined = mt_items + local_items
        combined.sort(key=lambda x: x["created_at"], reverse=True)
        if cat != "all":
            combined = [x for x in combined if x["category"] == cat]

        return JSONResponse({
            "mtproto_active": bool(mt_items),
            "actions": combined[:80],
        })

    async def serve_ext_ui(request: Request):
        js_path = os.path.expanduser("~/botscope/ext_ui.js")
        if os.path.exists(js_path):
            return FileResponse(js_path, media_type="application/javascript", headers={"Cache-Control": "no-store"})
        return JSONResponse({"error": "ext_ui.js missing"}, status_code=404)

    orig_pu = g.get("process_update")
    if callable(orig_pu) and not getattr(orig_pu, "_ext_ra_wrapped", False):
        async def _wrapped_pu(upd, *args, **kwargs):
            try:
                if isinstance(upd, dict):
                    cm = upd.get("chat_member") or upd.get("my_chat_member")
                    if cm and cm.get("chat"):
                        cid = cm["chat"]["id"]
                        actor = _full_name(cm.get("from"))
                        old_s = (cm.get("old_chat_member") or {}).get("status", "")
                        new_m = cm.get("new_chat_member") or {}
                        new_s = new_m.get("status", "")
                        t_u = new_m.get("user") or {}
                        t_name = _full_name(t_u)
                        if old_s != new_s:
                            cat = "perms" if new_s == "restricted" else ("mod" if new_s == "kicked" else "joins")
                            _log_action(db, cid, cat, f"{t_name}: {old_s} -> {new_s}", actor, t_name, t_u.get("id", 0), cm.get("date"))
                    jr = upd.get("chat_join_request") or upd.get("chatJoinRequest")
                    if jr and jr.get("chat"):
                        u = jr.get("from") or {}
                        _log_action(db, jr["chat"]["id"], "joins", f"Join request from {_full_name(u)}", _full_name(u), _full_name(u), u.get("id", 0), jr.get("date"))
                    msg = upd.get("message")
                    if isinstance(msg, dict) and msg.get("chat"):
                        cid = msg["chat"]["id"]
                        actor = _full_name(msg.get("from"))
                        if msg.get("new_chat_members"):
                            names = ", ".join(_full_name(x) for x in msg["new_chat_members"])
                            _log_action(db, cid, "joins", f"Joined/Added: {names}", actor, names, 0, msg.get("date"))
                        elif msg.get("left_chat_member"):
                            ln = _full_name(msg["left_chat_member"])
                            _log_action(db, cid, "joins", f"Left/Removed: {ln}", actor, ln, msg["left_chat_member"].get("id", 0), msg.get("date"))
                        elif msg.get("new_chat_title"):
                            _log_action(db, cid, "settings", f"Changed title to \"{msg['new_chat_title']}\"", actor, "", 0, msg.get("date"))
                        elif msg.get("pinned_message"):
                            pt = (msg["pinned_message"].get("text") or msg["pinned_message"].get("caption") or "a message")[:60]
                            _log_action(db, cid, "settings", f"Pinned: {pt}", actor, "", 0, msg.get("date"))
            except Exception:
                pass
            return await orig_pu(upd, *args, **kwargs)
        _wrapped_pu._ext_ra_wrapped = True
        g["process_update"] = _wrapped_pu

    new_routes = [
        Route("/api/chats/{chat_id}/member-perms/{user_id}", member_perms_handler, methods=["GET", "POST"]),
        Route("/api/chats/{chat_id}/member-bypass/{user_id}", member_bypass_handler, methods=["POST"]),
        Route("/api/chats/{chat_id}/recent-actions", get_recent_actions, methods=["GET"]),
        Route("/ext_ui.js", serve_ext_ui, methods=["GET"]),
    ]
    for r in reversed(new_routes):
        app.router.routes.insert(0, r)
