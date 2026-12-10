(function () {
  if (window._bsExtUiLoaded) return;
  window._bsExtUiLoaded = true;

  const PERM_LABELS = [
    ["can_send_messages", "Send Messages"],
    ["can_send_photos", "Send Photos"],
    ["can_send_videos", "Send Videos"],
    ["can_send_audios", "Send Music / Audio"],
    ["can_send_documents", "Send Files"],
    ["can_send_voice_notes", "Send Voice Messages"],
    ["can_send_video_notes", "Send Video Notes"],
    ["can_send_other_messages", "Send Stickers & GIFs"],
    ["can_add_web_page_previews", "Embed Links"],
    ["can_send_polls", "Send Polls"],
    ["can_invite_users", "Add Members"],
    ["can_pin_messages", "Pin Messages"],
    ["can_change_info", "Change Group Info"],
  ];

  const PERM_MAP = Object.fromEntries(PERM_LABELS);

  const DURATIONS = [
    [0, "Forever"],
    [3600, "1 Hour"],
    [86400, "24 Hours"],
    [604800, "7 Days"],
    [2592000, "30 Days"],
  ];

  const escH = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const notify = (msg) => (typeof toast === "function" ? toast(msg) : alert(msg));

  async function req(url, opts = {}) {
    if (typeof api === "function") return api(url, opts);
    const res = await fetch(url, { headers: { "Content-Type": "application/json" }, ...opts });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || data.error || `HTTP ${res.status}`);
    return data;
  }

  function isActiveGroup() {
    if (typeof activeChatId === "undefined" || !activeChatId) return false;
    if (Number(activeChatId) < 0) return true;
    const c = typeof state !== "undefined" && state.chats ? state.chats.find((x) => String(x.chat_id) === String(activeChatId)) : null;
    return c ? c.chat_type !== "private" : false;
  }

  const st = document.createElement("style");
  st.textContent = `
    .bse-ov{position:fixed;inset:0;z-index:9999;background:rgba(4,7,15,.72);backdrop-filter:blur(10px);display:none;align-items:flex-end;justify-content:center;font-family:system-ui,-apple-system,sans-serif;}
    .bse-ov.open{display:flex;}
    .bse-sheet{width:100%;max-width:520px;max-height:88vh;display:flex;flex-direction:column;background:rgba(15,20,34,.96);border:1px solid rgba(255,255,255,.12);border-radius:24px 24px 0 0;box-shadow:0 -12px 40px rgba(0,0,0,.65);color:#f1f5f9;overflow:hidden;}
    .bse-hdr{display:flex;align-items:center;justify-content:space-between;padding:14px 16px;border-bottom:1px solid rgba(255,255,255,.08);}
    .bse-title{font-size:.98rem;font-weight:700;display:flex;align-items:center;gap:8px;flex-wrap:wrap;}
    .bse-sub{font-size:.74rem;color:#94a3b8;margin-top:2px;}
    .bse-x{background:rgba(255,255,255,.08);border:none;color:#e2e8f0;width:30px;height:30px;border-radius:50%;font-size:1rem;cursor:pointer;}
    .bse-body{padding:12px 16px;overflow-y:auto;flex:1;}
    .bse-foot{padding:12px 16px;border-top:1px solid rgba(255,255,255,.08);display:flex;gap:8px;}
    .bse-chips{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;}
    .bse-chip{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);color:#cbd5e1;padding:6px 11px;border-radius:999px;font-size:.75rem;font-weight:600;cursor:pointer;}
    .bse-chip.on{background:rgba(56,189,248,.22);border-color:rgba(56,189,248,.55);color:#7dd3fc;}
    .bse-row{display:flex;align-items:center;justify-content:space-between;padding:9px 2px;border-bottom:1px solid rgba(255,255,255,.06);gap:8px;}
    .bse-row:last-child{border-bottom:none;}
    .bse-lbl{font-size:.85rem;color:#e2e8f0;display:flex;align-items:center;gap:6px;flex-wrap:wrap;}
    .bse-off{font-size:.63rem;padding:2px 6px;border-radius:999px;background:rgba(245,158,11,.16);color:#fcd34d;border:1px solid rgba(245,158,11,.38);font-weight:600;}
    .bse-sw{position:relative;width:44px;height:24px;flex-shrink:0;}
    .bse-sw input{opacity:0;width:0;height:0;}
    .bse-sl{position:absolute;inset:0;background:rgba(148,163,184,.28);border-radius:999px;transition:.18s;cursor:pointer;}
    .bse-sl:before{content:"";position:absolute;width:18px;height:18px;left:3px;top:3px;background:#fff;border-radius:50%;transition:.18s;}
    .bse-sw input:checked+.bse-sl{background:#38bdf8;}
    .bse-sw input:checked+.bse-sl:before{transform:translateX(20px);}
    .bse-btn{flex:1;padding:11px;border-radius:14px;border:none;font-weight:700;font-size:.88rem;cursor:pointer;}
    .bse-btn.pri{background:linear-gradient(135deg,#0ea5e9,#2563eb);color:#fff;}
    .bse-btn.sec{background:rgba(255,255,255,.08);color:#cbd5e1;flex:0 0 auto;padding:11px 16px;}
    .bse-btn.warn{background:rgba(245,158,11,.18);border:1px solid rgba(245,158,11,.45);color:#fde68a;width:100%;padding:9px 12px;border-radius:12px;font-size:.8rem;margin-top:8px;}
    .bse-btn.danger{background:rgba(239,68,68,.16);border:1px solid rgba(239,68,68,.42);color:#fca5a5;width:100%;padding:9px 12px;border-radius:12px;font-size:.8rem;margin-top:8px;}
    .bse-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:10px 12px;margin-bottom:10px;font-size:.76rem;color:#cbd5e1;line-height:1.4;}
    .bse-card.alert{background:rgba(245,158,11,.14);border-color:rgba(245,158,11,.45);color:#fde68a;}
    .bse-badge{font-size:.66rem;padding:2px 7px;border-radius:999px;background:rgba(56,189,248,.16);color:#7dd3fc;border:1px solid rgba(56,189,248,.3);}
    .bse-log{padding:10px 12px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.07);margin-bottom:8px;}
    .bse-log-top{display:flex;justify-content:space-between;align-items:center;font-size:.74rem;color:#94a3b8;margin-bottom:4px;}
    .bse-log-txt{font-size:.84rem;color:#f1f5f9;line-height:1.35;}
    .bse-fab{position:fixed;right:12px;top:64px;z-index:80;display:none;gap:6px;align-items:center;}
    .bse-fab.show{display:flex;}
    .bse-pill{background:rgba(15,23,42,.88);backdrop-filter:blur(14px);border:1px solid rgba(56,189,248,.35);color:#e0f2fe;padding:5px 10px;border-radius:999px;font-size:.74rem;font-weight:600;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.4);}
  `;
  document.head.appendChild(st);

  const host = document.createElement("div");
  host.innerHTML = `
    <div class="bse-fab" id="bse-grp-bar">
      <button class="bse-pill" onclick="openRecentActionsModal()">📋 Recent Actions</button>
    </div>
    <div class="bse-ov" id="bse-perm-ov" onclick="if(event.target===this)closeBseModals()">
      <div class="bse-sheet">
        <div class="bse-hdr">
          <div>
            <div class="bse-title" id="bse-perm-title">Member Permissions</div>
            <div class="bse-sub" id="bse-perm-sub">Loading...</div>
          </div>
          <button class="bse-x" onclick="closeBseModals()">✕</button>
        </div>
        <div class="bse-body" id="bse-perm-body"></div>
        <div class="bse-foot">
          <button class="bse-btn sec" onclick="closeBseModals()">Cancel</button>
          <button class="bse-btn pri" id="bse-perm-save" onclick="saveMemberPermsModal()">Save Permissions</button>
        </div>
      </div>
    </div>
    <div class="bse-ov" id="bse-log-ov" onclick="if(event.target===this)closeBseModals()">
      <div class="bse-sheet">
        <div class="bse-hdr">
          <div>
            <div class="bse-title">📋 Recent Actions <span class="bse-badge" id="bse-log-src">Live</span></div>
            <div class="bse-sub" id="bse-log-sub">Group admin & activity log</div>
          </div>
          <div style="display:flex;gap:6px;">
            <button class="bse-x" onclick="loadRecentActions(window._bseLogCat||'all')" title="Refresh">↻</button>
            <button class="bse-x" onclick="closeBseModals()">✕</button>
          </div>
        </div>
        <div class="bse-body">
          <div class="bse-chips" id="bse-log-cats"></div>
          <div id="bse-log-list"></div>
        </div>
      </div>
    </div>
  `;
  document.body.appendChild(host);

  let _permCtx = null;
  let _permDur = 0;

  window.closeBseModals = function () {
    document.getElementById("bse-perm-ov").classList.remove("open");
    document.getElementById("bse-log-ov").classList.remove("open");
  };

  function renderPermModalContent(data, blockedList = []) {
    const body = document.getElementById("bse-perm-body");
    const gDef = data.group_defaults || {};
    const status = data.status || "member";
    const isAdmin = status === "administrator";
    const isCreator = status === "creator";

    document.getElementById("bse-perm-title").innerHTML =
      `⚙️ ${escH(_permCtx.name)} <span class="bse-badge">${escH(status)}</span>`;

    let topBox = "";
    if (blockedList.length > 0) {
      const names = blockedList.map((k) => PERM_MAP[k] || k).join(", ");
      topBox += `
        <div class="bse-card alert">
          <b>Blocked by Group Default Lock:</b> ${escH(names)}<br>
          Telegram does not allow enabling a permission for a normal member when it is OFF for the whole group.
          <button class="bse-btn warn" onclick="toggleMemberBypass(true)">🔓 Allow Anyway (Zero-Power Bypass)</button>
        </div>`;
    }

    if (isCreator) {
      topBox += `<div class="bse-card alert">Group Owner permissions cannot be restricted by bots.</div>`;
    } else if (isAdmin) {
      topBox += `
        <div class="bse-card">
          <b>Bypass / Admin Active:</b> This user currently bypasses group locks. Demote them first if you want to apply individual restrictions.
          <button class="bse-btn danger" onclick="toggleMemberBypass(false)">🔒 Demote to Normal Member</button>
        </div>`;
    } else if (Object.values(gDef).some((v) => v === false) && blockedList.length === 0) {
      topBox += `
        <div class="bse-card">
          Permissions tagged <span class="bse-off">Group OFF</span> are locked group-wide. To allow this member anyway without unlocking the whole group:
          <button class="bse-btn warn" onclick="toggleMemberBypass(true)">🔓 Allow Anyway (Bypass Lock)</button>
        </div>`;
    }

    const presets = `
      <div class="bse-chips">
        <button class="bse-chip" onclick="applyPermPreset('all')">✓ Allow All</button>
        <button class="bse-chip" onclick="applyPermPreset('text')">💬 Text Only</button>
        <button class="bse-chip" onclick="applyPermPreset('mute')">🔇 Mute All</button>
      </div>`;

    const durs = `
      <div style="font-size:.74rem;color:#94a3b8;margin:4px 0 6px;">Restriction Duration</div>
      <div class="bse-chips" id="bse-dur-chips">
        ${DURATIONS.map(([sec, lbl]) => `<button class="bse-chip ${sec === _permDur ? "on" : ""}" data-sec="${sec}" onclick="setPermDur(${sec})">${lbl}</button>`).join("")}
      </div>`;

    const toggles = PERM_LABELS.map(([key, lbl]) => {
      const chk = data.permissions && data.permissions[key] ? "checked" : "";
      const offBadge = gDef[key] === false ? `<span class="bse-off">Group OFF</span>` : "";
      return `
        <div class="bse-row">
          <span class="bse-lbl">${lbl} ${offBadge}</span>
          <label class="bse-sw"><input type="checkbox" data-pkey="${key}" ${chk}><span class="bse-sl"></span></label>
        </div>`;
    }).join("");

    body.innerHTML = topBox + presets + durs + `<div style="margin-top:6px;">${toggles}</div>`;
  }

  window.openMemberPermsModal = async function (userId, fallbackName = "") {
    if (!isActiveGroup()) return notify("Open a group chat first");
    const ov = document.getElementById("bse-perm-ov");
    const body = document.getElementById("bse-perm-body");
    document.getElementById("bse-perm-title").innerHTML = `⚙️ Permissions`;
    document.getElementById("bse-perm-sub").textContent = `${fallbackName || "User"} (${userId}) — Loading...`;
    body.innerHTML = `<div style="text-align:center;color:#94a3b8;padding:24px;">Fetching current permissions...</div>`;
    ov.classList.add("open");
    _permDur = 0;

    try {
      const data = await req(`/api/chats/${activeChatId}/member-perms/${userId}`);
      _permCtx = { chatId: activeChatId, userId, name: data.name || fallbackName || String(userId) };
      document.getElementById("bse-perm-sub").textContent = `ID: ${userId}${data.username ? " • @" + data.username : ""}`;
      renderPermModalContent(data, []);
    } catch (e) {
      body.innerHTML = `<div style="color:#fca5a5;padding:16px;text-align:center;">${escH(e.message)}</div>`;
    }
  };

  window.setPermDur = function (sec) {
    _permDur = sec;
    document.querySelectorAll("#bse-dur-chips .bse-chip").forEach((el) => {
      el.classList.toggle("on", Number(el.dataset.sec) === sec);
    });
  };

  window.applyPermPreset = function (mode) {
    document.querySelectorAll('#bse-perm-body input[data-pkey]').forEach((cb) => {
      const k = cb.dataset.pkey;
      if (mode === "all") cb.checked = k !== "can_change_info" && k !== "can_pin_messages";
      else if (mode === "mute") cb.checked = false;
      else if (mode === "text") cb.checked = k === "can_send_messages";
    });
  };

  window.toggleMemberBypass = async function (enable) {
    if (!_permCtx) return;
    try {
      await req(`/api/chats/${_permCtx.chatId}/member-bypass/${_permCtx.userId}`, {
        method: "POST",
        body: JSON.stringify({ enable, target_name: _permCtx.name }),
      });
      notify(enable ? `Lock bypass enabled for ${_permCtx.name}` : `${_permCtx.name} demoted to normal member`);
      const fresh = await req(`/api/chats/${_permCtx.chatId}/member-perms/${_permCtx.userId}`);
      renderPermModalContent(fresh, []);
    } catch (e) {
      notify(e.message + " (Bot needs 'Add New Admins' right for Bypass)");
    }
  };

  window.saveMemberPermsModal = async function () {
    if (!_permCtx) return;
    const btn = document.getElementById("bse-perm-save");
    const perms = {};
    document.querySelectorAll('#bse-perm-body input[data-pkey]').forEach((cb) => {
      perms[cb.dataset.pkey] = !!cb.checked;
    });
    btn.disabled = true;
    btn.textContent = "Verifying...";
    try {
      const res = await req(`/api/chats/${_permCtx.chatId}/member-perms/${_permCtx.userId}`, {
        method: "POST",
        body: JSON.stringify({ permissions: perms, duration_sec: _permDur, target_name: _permCtx.name }),
      });
      const blocked = res.blocked_by_group || [];
      if (blocked.length > 0) {
        renderPermModalContent(res, blocked);
        notify(`${blocked.length} permission(s) blocked by Group Default Lock — tap Bypass`);
      } else {
        notify(`Verified & saved permissions for ${_permCtx.name}`);
        closeBseModals();
      }
    } catch (e) {
      notify(e.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Save Permissions";
    }
  };

  const LOG_CATS = [
    ["all", "All"],
    ["perms", "Permissions"],
    ["joins", "Joins / Leaves"],
    ["mod", "Moderation"],
    ["settings", "Settings"],
  ];

  window.openRecentActionsModal = function () {
    if (!isActiveGroup()) return notify("Open a group chat first");
    document.getElementById("bse-log-ov").classList.add("open");
    loadRecentActions("all");
  };

  window.loadRecentActions = async function (cat = "all") {
    window._bseLogCat = cat;
    document.getElementById("bse-log-cats").innerHTML = LOG_CATS.map(
      ([k, lbl]) => `<button class="bse-chip ${k === cat ? "on" : ""}" onclick="loadRecentActions('${k}')">${lbl}</button>`
    ).join("");
    const list = document.getElementById("bse-log-list");
    list.innerHTML = `<div style="text-align:center;color:#94a3b8;padding:24px;">Loading recent actions...</div>`;
    try {
      const data = await req(`/api/chats/${activeChatId}/recent-actions?category=${encodeURIComponent(cat)}`);
      document.getElementById("bse-log-src").textContent = data.mtproto_active ? "Telegram 48h + Live" : "Live Bot Log";
      const items = data.actions || [];
      if (!items.length) {
        list.innerHTML = `<div style="text-align:center;color:#94a3b8;padding:24px;font-size:.82rem;">No recent actions recorded yet.${data.mtproto_active ? "" : "<br><br>Tip: Unlock MTProto in BotScope to also pull Telegram's 48-hour admin history."}</div>`;
        return;
      }
      list.innerHTML = items
        .map((it) => {
          const dt = new Date((it.created_at || 0) * 1000);
          const tm = dt.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
          const src = it.source === "telegram" ? "TG" : "BOT";
          return `
            <div class="bse-log">
              <div class="bse-log-top">
                <span><b>${escH(it.actor_name || "Admin")}</b> • ${escH(it.category)}</span>
                <span>${src} • ${escH(tm)}</span>
              </div>
              <div class="bse-log-txt">${escH(it.summary)}</div>
            </div>`;
        })
        .join("");
    } catch (e) {
      list.innerHTML = `<div style="color:#fca5a5;padding:16px;text-align:center;">${escH(e.message)}</div>`;
    }
  };

  function injectPermsButtons() {
    const bar = document.getElementById("bse-grp-bar");
    if (bar) bar.classList.toggle("show", isActiveGroup());

    document.querySelectorAll('button[onclick*="user_id"]').forEach((btn) => {
      const parent = btn.parentElement;
      if (!parent || parent.dataset.bsePermDone === "1") return;
      const oc = btn.getAttribute("onclick") || "";
      const m = oc.match(/user_id\s*:\s*(\d+)/);
      if (!m) return;
      parent.dataset.bsePermDone = "1";
      const uid = Number(m[1]);
      const row = parent.closest("div")?.parentElement || parent;
      const rawName = (row.innerText || "").split("\n")[0].trim().slice(0, 32);
      const pBtn = document.createElement("button");
      pBtn.className = btn.className || "chip";
      pBtn.textContent = "⚙️ Perms";
      pBtn.title = "Edit member permissions";
      pBtn.onclick = (e) => {
        e.stopPropagation();
        openMemberPermsModal(uid, rawName);
      };
      parent.insertBefore(pBtn, parent.firstChild);
    });
  }

  if (typeof openMsgMenu === "function" && !window._bseMsgMenuWrapped) {
    window._bseMsgMenuWrapped = true;
    const _origMenu = openMsgMenu;
    openMsgMenu = function (m) {
      _origMenu(m);
      if (!isActiveGroup() || !m || !m.sender_id || m.direction === "out") return;
      setTimeout(() => {
        const menuBox =
          document.querySelector("#msg-menu .sheet, #msg-menu .modal-box, #msg-actions, .msg-menu-body") ||
          document.getElementById("msg-menu");
        if (!menuBox) return;
        menuBox.querySelectorAll(".bse-menu-perm").forEach((x) => x.remove());
        const b = document.createElement("button");
        b.className = "chip bse-menu-perm";
        b.style.cssText = "width:100%;margin-top:8px;padding:10px;border-radius:12px;font-weight:600;";
        b.textContent = `⚙️ Edit Permissions (${m.sender_name || m.sender_id})`;
        b.onclick = () => {
          if (typeof closeModals === "function") closeModals();
          openMemberPermsModal(m.sender_id, m.sender_name || "");
        };
        menuBox.appendChild(b);
      }, 30);
    };
  }

  const mo = new MutationObserver(() => injectPermsButtons());
  mo.observe(document.body, { childList: true, subtree: true });
  setInterval(injectPermsButtons, 800);
})();
