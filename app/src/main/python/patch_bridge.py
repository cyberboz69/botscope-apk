from pathlib import Path

path = Path("integrations/bridge.py")
src = path.read_text()

old_db = 'DB_PATH = BASE_DIR / "botscope.sqlite3"'
new_db = old_db + '\nMAIN_DB_PATH = BASE_DIR / "botscope.db"'

if "MAIN_DB_PATH" not in src:
    if src.count(old_db) != 1:
        raise SystemExit("STOP: Database configuration not found.")
    src = src.replace(old_db, new_db, 1)

anchor = '''        conn.commit()

    return {
        "saved": bool(inserted),'''

if "Also write into BotScope's existing chat history database." not in src:
    if src.count(anchor) != 1:
        raise SystemExit("STOP: Save-message insertion point not found. No file written.")

    integration = '''        conn.commit()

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
        "saved": bool(inserted),'''

    src = src.replace(anchor, integration, 1)

path.write_text(src)
print("PATCH APPLIED")
