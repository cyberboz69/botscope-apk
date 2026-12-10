const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const ic={back:"M15 5l-7 7 7 7",search:"M11 4a7 7 0 100 14 7 7 0 000-14zM20 20l-4-4",plus:"M12 5v14M5 12h14",send:"M4 12l16-8-6 16-3-7z",shield:"M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",clip:"M20 11l-8 8a5 5 0 01-7-7l8-8a3.5 3.5 0 015 5l-8 8a2 2 0 01-3-3l7-7",smile:"M12 2a10 10 0 100 20 10 10 0 000-20zM8 14s1.5 2 4 2 4-2 4-2M9 9h.01M15 9h.01",chat:"M4 5h16v11H9l-5 4z",bot:"M5 8h14v10H5zM12 4v4M9 13h.01M15 13h.01",gear:"M12 9a3 3 0 100 6 3 3 0 000-6zM12 2v3M12 19v3M2 12h3M19 12h3",ban:"M12 3a9 9 0 100 18 9 9 0 000-18zM6 6l12 12",mute:"M11 5L6 9H3v6h3l5 4zM16 9l5 6M21 9l-5 6",pin:"M9 4h6l-1 6 3 3H7l3-3zM12 13v8",up:"M12 19V6M6 11l6-6 6 6",trash:"M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13",link:"M10 14a4 4 0 005 0l3-3a4 4 0 00-5-5l-1 1M14 10a4 4 0 00-5 0l-3 3a4 4 0 005 5l1-1",dots:"M12 5h.01M12 12h.01M12 19h.01",x:"M6 6l12 12M18 6L6 18",copy:"M9 9h11v11H9zM5 15V4h11",edit:"M4 20h4L19 9l-4-4L4 16z"};
const I=n=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${ic[n]||ic.chat}"/></svg>`;
const G=[["#ff8a5c","#ff3d8b"],["#3aa7ff","#7c5cff"],["#37e08a","#12b3a6"],["#ffc857","#ff7a59"],["#b06bff","#ff5fa2"]];
const BGS={default:"",ocean:"linear-gradient(160deg,#081c2c,#0d324d,#071422)",midnight:"linear-gradient(160deg,#0b0c1a,#1b1738,#090a14)",emerald:"linear-gradient(160deg,#061c18,#0c382e,#051412)",sunset:"linear-gradient(160deg,#24101f,#3b182c,#140c18)",oled:"#000000"};
let chats=[],msgsMap={},curId=null,folder="All",showArch=0,selChat=null,RP=null,ED=null,SM=null,ws=null,botInfo=null,qs="";
let prefs={theme:0,rm:0,n1:1,n2:1,bg:"default",fs:15,folders:["All","Groups","Private","Channels","Unread"]};
try{Object.assign(prefs,JSON.parse(localStorage.getItem("slabot_p")||"{}"))}catch(_){}
const getCur=()=>chats.find(c=>c.id==curId),esc=s=>String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;");
const fmtT=ts=>ts?new Date(ts*1000).toTimeString().slice(0,5):"";
const fmtDay=ts=>{if(!ts)return"";const d=new Date(ts*1000),n=new Date(),k=x=>x.toDateString();if(k(d)===k(n))return"Today";n.setDate(n.getDate()-1);if(k(d)===k(n))return"Yesterday";return d.toLocaleDateString(undefined,{month:"short",day:"numeric",year:d.getFullYear()!==new Date().getFullYear()?"numeric":undefined})};
const fmtTxt=s=>esc(s).replace(/(https?:\/\/[^\s<]+)/g,"<a href=\"$1\" target=\"_blank\" rel=\"noopener\">$1</a>");

const copyTxt=t=>{const fb=()=>{const a=document.createElement("textarea");a.value=t;a.style.position="fixed";a.style.opacity="0";document.body.appendChild(a);a.select();try{document.execCommand("copy")}catch(_){}a.remove()};if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(t).catch(fb);else fb();toast("Copied")};
function beep(){if(!prefs.n2)return;try{const c=new(window.AudioContext||window.webkitAudioContext)(),o=c.createOscillator(),g=c.createGain();o.type="sine";o.frequency.value=660;g.gain.value=0.06;o.connect(g);g.connect(c.destination);o.start();o.stop(c.currentTime+0.11)}catch(_){}}
function renderFolders(){const el=$("#folders");if(!el)return;if(!prefs.folders.includes(folder))folder="All";el.innerHTML=prefs.folders.map(f=>`<button class="${f==folder?"on":""}">${esc(f)}</button>`).join("")}
function applyPrefs(){
  document.documentElement.dataset.theme=prefs.theme?"light":"";
  document.body.classList.toggle("rm",!!prefs.rm);
  document.documentElement.style.setProperty("--bfs",(prefs.fs||15)+"px");
  if($("#chat"))$("#chat").style.background=BGS[prefs.bg]||"";
  ["theme","rm","n1","n2"].forEach(k=>{const t=$(`#t2 [data-t="${k}"] .tg`);if(t)t.classList.toggle("on",!!prefs[k])});
  renderFolders();
}
const savePrefs=()=>{try{localStorage.setItem("slabot_p",JSON.stringify(prefs))}catch(_){}applyPrefs()};
if($("#word"))$("#word").innerHTML=[..."Slabot"].map((l,i)=>`<span style="animation-delay:${.35+i*.07}s">${l}</span>`).join("");
["si:search","fab:plus","bk:back","shield:shield","clip:clip","stk:smile","snd:send","mo:dots","pb:back","sx:x","rx:x","vx:x"].forEach(x=>{const[a,b]=x.split(":");const e=$("#"+a);if(e)e.innerHTML=I(b)});
if($("#nav"))$("#nav").innerHTML=[["chat","Chats"],["bot","Bot"],["gear","Settings"]].map((x,i)=>`<button data-i="${i}" class="${i?"":"on"}">${I(x[0])}${x[1]}</button>`).join("");
const fileIn=document.createElement("input");fileIn.type="file";fileIn.hidden=true;document.body.appendChild(fileIn);
const dpIn=document.createElement("input");dpIn.type="file";dpIn.accept="image/*";dpIn.hidden=true;document.body.appendChild(dpIn);
const hideLater=e=>setTimeout(()=>{if(!e.classList.contains("on"))e.hidden=true},600);
const showEl=(e,on)=>{if(!e)return;if(on){e.hidden=false;void e.offsetWidth;e.classList.add("on")}else{e.classList.remove("on");hideLater(e)}};
const show=id=>["splash","login","main"].forEach(s=>showEl($("#"+s),s==id));
function toast(t){const e=$("#toast");if(!e)return;e.textContent=t;e.classList.add("on");clearTimeout(toast.t);toast.t=setTimeout(()=>e.classList.remove("on"),2200)}
function sheet(h){$("#sheet").innerHTML=h;$("#sheet").classList.add("on");$("#veil").classList.add("on")}
function closeSheet(){$("#sheet").classList.remove("on");$("#veil").classList.remove("on")}$("#veil").onclick=closeSheet;
function openViewer(src,cap){$("#vs").innerHTML=`<img src="${src}">`;$("#vc").textContent=cap||"";$("#vw").classList.add("on")}
function closeViewer(){$("#vw").classList.remove("on");$("#vs").innerHTML=""}$("#vx").onclick=closeViewer;$("#vs").onclick=closeViewer;
async function api(u,o){const r=await fetch(u,o),d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.detail||d.error||"HTTP "+r.status);return d}
const av=c=>`<div class="av" style="background:linear-gradient(135deg,${G[c.c][0]},${G[c.c][1]})">${esc((c.n||"?")[0].toUpperCase())}<img src="/api/chats/${c.id}/avatar" loading="lazy" onerror="this.remove()"></div>`;
applyPrefs();

const mapChat=c=>({id:c.chat_id,n:c.title||c.username||String(c.chat_id),t:c.chat_type||"private",m:c.last_message||"",tm:fmtT(c.updated_at),u:c.unread_count||0,pin:c.is_pinned?1:0,arch:c.is_archived?1:0,adm:/admin|creator/i.test(c.bot_status||"")?1:0,mem:c.member_count?(c.member_count+" members"):(c.username?"@"+c.username:c.chat_type),c:Math.abs(c.chat_id)%5});
function render(){
  const q=($("#q").value||"").toLowerCase();
  const inF=c=>folder=="All"||(folder=="Groups"&&/group/.test(c.t))||(folder=="Private"&&c.t=="private")||(folder=="Channels"&&c.t=="channel")||(folder=="Unread"&&c.u>0)||(folder=="Admin"&&c.adm);
  const f=chats.filter(c=>!!c.arch==!!showArch&&inF(c)&&(c.n.toLowerCase().includes(q)||c.m.toLowerCase().includes(q))).sort((a,b)=>(b.pin||0)-(a.pin||0)),na=chats.filter(c=>c.arch).length;
  const ar=(i,t,s)=>`<div class="row" data-id="arch"><div class="av" style="background:var(--in)">${i}</div><div class="m"><b>${t}</b><small>${s}</small></div></div>`;
  $("#list").innerHTML=(showArch?ar("←","Back to chats",na+" archived"):(na&&!q?ar("🗄","Archived chats",na+" chats"):""))+(f.map(c=>`<div class="row" data-id="${c.id}">${av(c)}<div class="m"><b>${c.pin?"📌 ":""}${esc(c.n)}</b><small>${esc(c.m)}</small></div><div class="r">${c.tm}<br>${c.u?`<span class="badge">${c.u}</span>`:""}</div></div>`).join("")||`<p style="color:var(--mut);text-align:center;margin-top:40px">No chats found.</p>`);
  const st=$$("#t1 .stats b");if(st.length>=3){st[0].textContent=chats.filter(c=>/group/.test(c.t)).length;st[1].textContent=chats.filter(c=>c.t=="private").length;st[2].textContent=chats.filter(c=>c.t=="channel").length}
  $("#adm").innerHTML=chats.filter(c=>c.adm).map(c=>`<div class="row" data-id="${c.id}">${av(c)}<div class="m"><b>${esc(c.n)}</b><small>${esc(c.mem)}</small></div></div>`).join("")||`<p style="color:var(--mut);padding:12px">Bot is not admin in any group yet.</p>`;
}
async function syncState(){
  const st=await api("/api/state");if(!st.connected)return false;
  botInfo=st.bot||{};const un=botInfo.username?"@"+botInfo.username:(botInfo.first_name||"Slabot");
  $("#bn").textContent=un;if($("#t1 .glass b"))$("#t1 .glass b").textContent=botInfo.first_name||"Slabot";
  if($("#t1 .glass small"))$("#t1 .glass small").textContent=un+" · ID "+(botInfo.id||"");
  if($("#t1 .glass .av"))$("#t1 .glass .av").innerHTML=esc((botInfo.first_name||"S")[0].toUpperCase())+(botInfo.id?`<img src="/api/users/${botInfo.id}/avatar" onerror="this.remove()">`:"");
  if($("#mtp_st"))$("#mtp_st").textContent=st.mtproto?"Connected":"Setup";
  chats=(st.chats||[]).map(mapChat);render();return true;
}
function renderMsgs(fs){
  const c=getCur();if(!c)return;
  const rows=(msgsMap[c.id]||[]).filter(m=>!m.is_deleted&&(!qs||(m.text||"").toLowerCase().includes(qs.toLowerCase())));
  const e=$("#msgs"),atBot=fs||!e.children.length||(e.scrollHeight-e.scrollTop-e.clientHeight<120);
  let ld="";e.innerHTML=rows.map(m=>{const dy=fmtDay(m.created_at),dh=(dy&&dy!==ld)?`<div class="day">${dy}</div>`:"";if(dy)ld=dy;
    const out=m.direction==="out";let md="";const fUrl=m.file_id?"/api/files/"+encodeURIComponent(m.file_id):"";
    if(fUrl&&m.media_type==="photo")md=`<img class="mimg" src="${fUrl}" data-cap="${esc(m.text||"")}" style="max-width:220px;border-radius:12px;display:block;margin-bottom:4px;cursor:pointer">`;
    else if(fUrl&&m.media_type==="sticker")md=`<img src="${fUrl}" style="width:140px;height:140px;object-fit:contain;display:block">`;
    else if(fUrl&&m.media_type==="video_sticker")md=`<video src="${fUrl}" autoplay loop muted playsinline style="width:140px;height:140px;object-fit:contain;display:block"></video>`;
    else if(fUrl&&m.media_type==="video")md=`<video src="${fUrl}" controls playsinline style="max-width:220px;border-radius:12px;display:block;margin-bottom:4px"></video>`;
    else if(fUrl&&(m.media_type==="voice"||m.media_type==="audio"))md=`<audio src="${fUrl}" controls style="max-width:220px;margin-bottom:4px"></audio>`;
    else if(fUrl)md=`<div class="att"><div class="ai">📄</div><span><b>${esc(m.file_name||m.media_type)}</b><small><a href="${fUrl}" style="color:var(--acc)">Open / Download</a></small></span></div>`;
    const who=(!out&&/group/.test(c.t)&&m.sender_name)?`<span class="who">${esc(m.sender_name)}</span>`:"";
    const rep=m.reply_to_text?`<q>${esc(m.reply_to_text)}</q>`:"";
    const txt=(m.media_type==="sticker"||m.media_type==="video_sticker")?"":fmtTxt(m.text||"");
    return dh+`<div class="b ${out?"o":""}" data-mid="${m.tg_msg_id||m.id}">${who}${rep}${md}${txt}<i>${m.is_edited?"edited · ":""}${fmtT(m.created_at)}${out?" ✓✓":""}</i></div>`;
  }).join("")||`<div class="day">No messages in this chat yet</div>`;
  if(atBot&&!qs)e.scrollTop=1e6;
}
async function loadMsgs(id,fs){const r=await api("/api/chats/"+id+"/messages");msgsMap[id]=Array.isArray(r)?r:[];if(curId==id)renderMsgs(fs)}
async function openChat(id){
  curId=id;RP=ED=null;qs="";$("#sb").hidden=true;$("#sq").value="";$("#rb").hidden=true;$("#inp").value="";
  const c=getCur();if(!c)return;
  $("#ca").style.background=`linear-gradient(135deg,${G[c.c][0]},${G[c.c][1]})`;
  $("#ca").innerHTML=`${esc((c.n||"?")[0].toUpperCase())}<img src="/api/chats/${c.id}/avatar" onerror="this.remove()">`;
  if(c.u){c.u=0;render()}$("#cn").textContent=c.n;$("#cs").textContent=c.mem;$("#shield").style.display=c.adm?"":"none";
  showEl($("#chat"),1);document.body.classList.add("deep");renderMsgs(1);
  try{await loadMsgs(id,1);fetch("/api/chats/"+id+"/read",{method:"POST"}).catch(()=>{})}catch(e){toast(e.message)}
}
function closeChat(){curId=null;showEl($("#chat"),0);document.body.classList.remove("deep");$("#main").hidden=false}
$("#bk").onclick=closeChat;
let sending=0;
async function send(){
  if(sending)return;const v=$("#inp").value.trim(),c=getCur();if(!v||!c)return;sending=1;$("#inp").value="";
  try{
    if(ED){await api("/api/chats/"+c.id+"/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"edit_msg",message_id:ED.tg_msg_id||ED.id,value:v})});ED=null;$("#rb").hidden=true}
    else{await api("/api/chats/"+c.id+"/send",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({type:"text",text:v,reply_to_id:RP?(RP.tg_msg_id||RP.id):null})});RP=null;$("#rb").hidden=true}
    await loadMsgs(c.id,1);
  }catch(e){$("#inp").value=v;toast("Send failed: "+e.message)}finally{sending=0}
}
$("#snd").onclick=send;$("#inp").onkeydown=e=>{if(e.key==="Enter")send()};
$("#rx").onclick=()=>{RP=ED=null;$("#rb").hidden=true;$("#inp").value=""};
$("#fab").onclick=()=>sheet(`<h3>Message by Chat ID</h3><input id="f_cid" class="s_in" placeholder="Chat / User ID (e.g. 123456789)"><input id="f_txt" class="s_in" placeholder="First message"><button class="s_btn" data-act="newchat">Send & Open</button>`);

$("#clip").onclick=()=>{fileIn.value="";fileIn.click()};
fileIn.onchange=async()=>{
  const f=fileIn.files[0],c=getCur();if(!f||!c)return;
  const mt=f.type.startsWith("image/")?"photo":f.type.startsWith("video/")?"video":f.type.startsWith("audio/")?"audio":"document";
  const fd=new FormData();fd.append("file",f);fd.append("media_type",mt);
  const cap=$("#inp").value.trim();if(cap)fd.append("caption",cap);if(RP)fd.append("reply_to_id",RP.tg_msg_id||RP.id);toast("Uploading...");
  try{await api("/api/chats/"+c.id+"/send-media",{method:"POST",body:fd});if(cap)$("#inp").value="";RP=null;$("#rb").hidden=true;await loadMsgs(c.id,1);toast("Sent!")}catch(e){toast("Upload failed: "+e.message)}
};
dpIn.onchange=async()=>{
  const f=dpIn.files[0],c=getCur();if(!f||!c)return;
  const fd=new FormData();fd.append("photo",f);toast("Updating photo...");
  try{
    await api("/api/chats/"+c.id+"/photo",{method:"POST",body:fd});
    const ts=Date.now();$("#ca").innerHTML=`${esc((c.n||"?")[0].toUpperCase())}<img src="/api/chats/${c.id}/avatar?refresh=1&t=${ts}" onerror="this.remove()">`;
    await syncState();if($("#pg").classList.contains("on"))openProfile();toast("Group photo updated!");
  }catch(e){toast("Photo failed: "+e.message)}
};
async function loadStickers(pack){
  sheet(`<h3>Stickers</h3><div style="display:flex;gap:6px"><input id="spack" class="s_in" style="margin:0;flex:1" value="${esc(pack||"")}" placeholder="Sticker pack name (optional)"><button class="s_btn" style="width:auto;margin:0;padding:0 16px" data-act="loadpack">Load</button></div><div id="sbox" style="padding:18px;text-align:center;color:var(--mut)">Loading...</div>`);
  try{
    const r=await api("/api/stickers"+(pack?"?pack="+encodeURIComponent(pack):""));
    const items=r.stickers||[];
    $("#sbox").innerHTML=items.length?`<div class="sgrid">${items.map(s=>`<img data-sfid="${esc(s.file_id)}" src="/api/files/${encodeURIComponent(s.preview_id||s.file_id)}" title="${esc(s.emoji||"")}">`).join("")}</div>`:`<p style="color:var(--mut)">No stickers found. Enter a Telegram pack name above.</p>`;
  }catch(e){$("#sbox").innerHTML=`<p style="color:#ff7a8a">${esc(e.message)}</p>`}
}
$("#stk").onclick=()=>loadStickers("");
function openGroupEdit(curTitle,curDesc){
  const c=getCur();if(!c)return;
  sheet(`<h3>Edit Group</h3><input id="ge_t" class="s_in" value="${esc(curTitle||c.n)}" placeholder="Group title"><input id="ge_d" class="s_in" value="${esc(curDesc||"")}" placeholder="Description"><button class="s_btn" data-act="savegrp">Save Changes</button>`);
}
$("#msgs").onclick=e=>{
  const img=e.target.closest(".mimg");if(img){openViewer(img.src,img.dataset.cap||"");return}
  if(e.target.closest("a,video,audio"))return;
  const b=e.target.closest(".b");if(!b)return;
  SM=(msgsMap[curId]||[]).find(m=>String(m.tg_msg_id||m.id)===String(b.dataset.mid));if(!SM)return;
  const own=SM.direction==="out";
  sheet(`<h3>Message</h3><div class="grid"><button data-ma="reply">${I("back")}Reply</button><button data-ma="copy">${I("copy")}Copy</button>${own?`<button data-ma="edit">${I("edit")}Edit</button>`:""}<button data-ma="pin_msg">${I("pin")}Pin</button><button data-ma="unpin_msg">${I("up")}Unpin</button><button class="red" data-ma="delete_msg">${I("trash")}Delete</button></div>`);
};
$("#shield").onclick=()=>{
  const c=getCur();if(!c)return;
  sheet(`<h3>Bot Controls · ${esc(c.n)}</h3><div class="grid"><button data-bp="invite_link">${I("link")}Invite Link</button><button data-bp="create_invite_link">${I("plus")}New Link</button><button data-bp="editgrp">${I("edit")}Edit Group</button><button data-bp="setdp">${I("clip")}Group Photo</button><button data-bp="mute_user">${I("mute")}Mute</button><button data-bp="unmute_user">${I("up")}Unmute</button><button class="red" data-bp="ban_user">${I("ban")}Ban</button><button data-bp="unban_user">${I("up")}Unban</button><button data-bp="add_member">${I("plus")}Add Member</button></div>`);
};
async function openProfile(){
  const c=getCur();if(!c)return;
  $("#pt").textContent=c.n;$("#pgb").innerHTML=`<p style="padding:20px;color:var(--mut)">Loading...</p>`;showEl($("#pg"),1);
  try{
    const prof=await api("/api/chats/"+c.id+"/profile"),mems=await api("/api/chats/"+c.id+"/members").catch(()=>({members:[]})),reqs=prof.join_requests||[];
    window._lastDesc=prof.description||"";
    const admActs=c.adm?`<div style="display:flex;gap:8px;justify-content:center;margin-top:12px"><button class="pill" data-gact="edit">Edit Info</button><button class="pill" data-gact="dp">Change Photo</button></div>`:"";
    const rh=reqs.length?`<div class="sec">Pending Join Requests (${reqs.length})</div><div class="list glass">${reqs.map(r=>`<div class="item"><span><b>${esc(r.full_name||r.user_id)}</b><small>${esc(r.username?"@"+r.username:"ID "+r.user_id)}</small></span><button class="pill" data-jr="approve" data-uid="${r.user_id}">Approve</button><button class="pill x" data-jr="decline" data-uid="${r.user_id}">Decline</button></div>`).join("")}</div>`:"";
    const ml=(mems.members||[]).slice(0,50),mh=ml.length?`<div class="sec">Members & Admins (${ml.length})</div><div class="list glass">${ml.map(m=>`<div class="item" data-muid="${m.user_id}" data-mname="${esc(m.full_name||m.user_id)}" style="${c.adm?"cursor:pointer":""}"><div style="display:flex;align-items:center;gap:10px"><div class="av" style="width:36px;height:36px;font-size:13px;background:linear-gradient(135deg,${G[Math.abs(m.user_id)%5][0]},${G[Math.abs(m.user_id)%5][1]})">${esc((m.full_name||"?")[0].toUpperCase())}<img src="/api/users/${m.user_id}/avatar" loading="lazy" onerror="this.remove()"></div><span><b>${esc(m.full_name||m.user_id)}</b><small>${esc(m.username?"@"+m.username:"ID "+m.user_id)}</small></span></div><em>${esc(m.role||"")}</em></div>`).join("")}</div>`:"";
    $("#pgb").innerHTML=`<div class="hero">${av(c)}<h2>${esc(c.n)}</h2><small>${esc(c.mem)}</small>${admActs}</div><div class="list glass"><div class="item"><span><b>Chat ID</b><small>${c.id}</small></span></div>${prof.description?`<div class="item"><span><b>Description</b><small>${esc(prof.description)}</small></span></div>`:""}</div>${rh}${mh}`;
  }catch(e){$("#pgb").innerHTML=`<p style="padding:20px;color:#ff7a8a">${esc(e.message)}</p>`}
}
$(".hd .m").onclick=openProfile;$("#pb").onclick=()=>showEl($("#pg"),0);
$("#pgb").onclick=async e=>{
  const jr=e.target.closest("[data-jr]");
  if(jr){try{await api("/api/chats/"+curId+"/join-request",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:+jr.dataset.uid,approve:jr.dataset.jr==="approve"})});jr.closest(".item").remove();toast(jr.dataset.jr==="approve"?"Approved":"Declined")}catch(err){toast(err.message)}return}
  const ga=e.target.closest("[data-gact]");
  if(ga){if(ga.dataset.gact==="edit")openGroupEdit(getCur()?.n,window._lastDesc||"");else{dpIn.value="";dpIn.click()}return}
  const mb=e.target.closest("[data-muid]");const c=getCur();
  if(mb&&c&&c.adm){sheet(`<h3>${esc(mb.dataset.mname)}</h3><div class="grid"><button data-qmod="mute_user" data-uid="${mb.dataset.muid}">${I("mute")}Mute</button><button data-qmod="unmute_user" data-uid="${mb.dataset.muid}">${I("up")}Unmute</button><button class="red" data-qmod="ban_user" data-uid="${mb.dataset.muid}">${I("ban")}Ban</button><button data-qmod="unban_user" data-uid="${mb.dataset.muid}">${I("up")}Unban</button><button data-qmod="promote_user" data-uid="${mb.dataset.muid}">${I("shield")}Promote</button><button data-qmod="demote_user" data-uid="${mb.dataset.muid}">${I("x")}Demote</button></div>`)}
};
$("#mo").onclick=()=>{const c=getCur();sheet(`<h3>${esc(c?.n||"")}</h3><div class="list"><button class="item" data-x="search"><span>Search messages</span></button><button class="item" data-x="info"><span>Chat Info & Members</span></button>${c&&c.adm?`<button class="item" data-x="editgrp"><span>Edit Group Info</span></button>`:""}</div>`)};
$("#sq").oninput=()=>{qs=$("#sq").value.trim();renderMsgs()};$("#sx").onclick=()=>{qs="";$("#sq").value="";$("#sb").hidden=true;renderMsgs()};

function openFolderSheet(){
  const opts=["Groups","Private","Channels","Unread","Admin"];
  sheet(`<h3>Chat Folders</h3><div class="list">${opts.map(f=>`<button class="item" data-ftog="${f}"><span>${f}</span><i class="tg ${prefs.folders.includes(f)?"on":""}"></i></button>`).join("")}</div>`);
}
$("#sheet").onclick=async e=>{
  const sf=e.target.closest("[data-sfid]");
  if(sf){const fid=sf.dataset.sfid;closeSheet();try{await api("/api/chats/"+curId+"/send",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({type:"sticker",file_id:fid,sticker:fid,reply_to_id:RP?(RP.tg_msg_id||RP.id):null})});RP=null;$("#rb").hidden=true;await loadMsgs(curId)}catch(err){toast("Sticker failed: "+err.message)}return}
  const b=e.target.closest("button");if(!b)return;const d=b.dataset;
  if(d.act==="loadpack"){loadStickers($("#spack").value.trim());return}
  if(d.ftog){const i=prefs.folders.indexOf(d.ftog);if(i>-1)prefs.folders.splice(i,1);else prefs.folders.push(d.ftog);savePrefs();openFolderSheet();return}
  if(d.act==="newchat"){const cid=$("#f_cid").value.trim(),txt=$("#f_txt").value.trim();if(!cid||!txt){toast("Enter Chat ID & message");return}closeSheet();try{await api("/api/chats/"+encodeURIComponent(cid)+"/send",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({type:"text",text:txt})});await syncState();openChat(Number(cid));toast("Sent!")}catch(err){toast(err.message)}return}
  if(d.act==="savegrp"){const t=$("#ge_t").value.trim(),ds=$("#ge_d").value.trim();closeSheet();try{await api("/api/chats/"+curId+"/settings",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({title:t,description:ds})});await syncState();if(t)$("#cn").textContent=t;if($("#pg").classList.contains("on"))openProfile();toast("Group updated!")}catch(err){toast(err.message)}return}
  if(d.act==="runmod"){const uid=$("#mod_uid").value.trim();if(!uid||!/^-?\d+$/.test(uid)){toast("Enter valid numeric User ID");return}closeSheet();try{const r=await api("/api/chats/"+curId+"/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:d.mact,user_id:Number(uid)})});toast(r.detail||"Done")}catch(err){toast(err.message)}return}
  if(d.act==="savemtp"){const id=$("#m_id").value.trim(),hs=$("#m_hash").value.trim();if(!id||!hs){toast("Enter API ID & Hash");return}closeSheet();toast("Connecting MTProto...");try{await api("/api/mtproto",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({api_id:id,api_hash:hs})});await syncState();toast("MTProto connected!")}catch(err){toast(err.message)}return}
  if(d.bg){prefs.bg=d.bg;savePrefs();closeSheet();toast("Background updated");return}
  if(d.fs){prefs.fs=+d.fs;savePrefs();closeSheet();toast("Text size: "+d.fs+"px");return}
  closeSheet();
  if(d.ma&&SM){
    if(d.ma==="reply"){RP=SM;ED=null;$("#rb").hidden=false;$("#rt").textContent="Reply: "+(SM.text||"Media").slice(0,50);$("#inp").focus()}
    else if(d.ma==="copy")copyTxt(SM.text||"");
    else if(d.ma==="edit"){ED=SM;RP=null;$("#rb").hidden=false;$("#rt").textContent="Editing...";$("#inp").value=SM.text||"";$("#inp").focus()}
    else if(["pin_msg","unpin_msg","delete_msg"].includes(d.ma)){try{const r=await api("/api/chats/"+curId+"/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:d.ma,message_id:SM.tg_msg_id||SM.id})});await loadMsgs(curId);toast(r.detail||"Done")}catch(err){toast(err.message)}}
  }else if(d.bp){
    if(d.bp==="editgrp"){openGroupEdit(getCur()?.n,window._lastDesc||"");return}
    if(d.bp==="setdp"){dpIn.value="";dpIn.click();return}
    try{
      if(d.bp==="invite_link"||d.bp==="create_invite_link"){const r=await api("/api/chats/"+curId+"/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:d.bp})});copyTxt(r.detail||"")}
      else{const lbl=d.bp.replace("_"," ");sheet(`<h3>${esc(lbl)}</h3><input id="mod_uid" class="s_in" inputmode="numeric" placeholder="Enter Telegram User ID"><button class="s_btn" data-act="runmod" data-mact="${esc(d.bp)}">Confirm ${esc(lbl)}</button>`);setTimeout(()=>$("#mod_uid")&&$("#mod_uid").focus(),120)}
    }catch(err){toast(err.message)}
  }else if(d.qmod&&d.uid){
    try{const r=await api("/api/chats/"+curId+"/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:d.qmod,user_id:Number(d.uid)})});toast(r.detail||"Done");if($("#pg").classList.contains("on"))openProfile()}catch(err){toast(err.message)}
  }else if(d.cf&&selChat){
    const body=d.cf==="pin"?{is_pinned:!selChat.pin}:{is_archived:!selChat.arch};
    try{await api("/api/chats/"+selChat.id+"/flags",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});await syncState()}catch(err){toast(err.message)}
  }else if(d.x==="search"){$("#sb").hidden=false;$("#sq").focus()}
  else if(d.x==="info")openProfile();
  else if(d.x==="editgrp")openGroupEdit(getCur()?.n,window._lastDesc||"");
};
let lp,moved=0,lpx=0,lpy=0;
$("#list").onpointerdown=e=>{const r=e.target.closest(".row");if(!r||r.dataset.id==="arch")return;moved=0;lpx=e.clientX;lpy=e.clientY;lp=setTimeout(()=>{moved=1;selChat=chats.find(c=>c.id==r.dataset.id);if(!selChat)return;sheet(`<h3>${esc(selChat.n)}</h3><div class="grid"><button data-cf="pin">${I("pin")}${selChat.pin?"Unpin":"Pin"}</button><button data-cf="arch">${I("up")}${selChat.arch?"Unarchive":"Archive"}</button></div>`)},450)};
$("#list").addEventListener("pointermove",e=>{if(Math.hypot(e.clientX-lpx,e.clientY-lpy)>10)clearTimeout(lp)});
["pointerup","pointercancel"].forEach(ev=>$("#list").addEventListener(ev,()=>clearTimeout(lp)));
$("#list").onclick=e=>{const r=e.target.closest(".row");if(!r||moved)return;if(r.dataset.id==="arch"){showArch=!showArch;render()}else openChat(+r.dataset.id)};
$("#adm").onclick=e=>{const r=e.target.closest(".row");if(r)openChat(+r.dataset.id)};
$("#q").oninput=render;
$("#folders").onclick=e=>{if(e.target.tagName!="BUTTON")return;$$("#folders button").forEach(b=>b.classList.toggle("on",b==e.target));folder=e.target.textContent;render()};
$("#nav").onclick=e=>{const b=e.target.closest("button");if(!b)return;$$("#nav button").forEach(x=>x.classList.toggle("on",x==b));$$(".tab").forEach((t,i)=>t.classList.toggle("on",i==b.dataset.i))};
$("#t2").onclick=async e=>{
  const b=e.target.closest(".item");if(!b||!b.dataset.t)return;const k=b.dataset.t;
  if(["theme","rm","n1","n2"].includes(k)){
    prefs[k]=prefs[k]?0:1;savePrefs();
    if(k==="n1"&&prefs.n1&&window.Notification&&Notification.permission==="default")Notification.requestPermission().catch(()=>{});
    if(k==="n2"&&prefs.n2)beep();
  }else if(k==="f")openFolderSheet();
  else if(k==="b")sheet(`<h3>Chat Background</h3><div class="list">${Object.keys(BGS).map(x=>`<button class="item" data-bg="${x}"><span style="text-transform:capitalize">${x}</span><em>${prefs.bg===x?"Active":""}</em></button>`).join("")}</div>`);
  else if(k==="s")sheet(`<h3>Text Size</h3><div class="list">${[[13,"Small"],[15,"Normal"],[17,"Large"],[19,"Extra Large"]].map(x=>`<button class="item" data-fs="${x[0]}"><span>${x[1]} (${x[0]}px)</span><em>${(prefs.fs||15)==x[0]?"Active":""}</em></button>`).join("")}</div>`);
  else if(k==="readall"){try{await api("/api/chats/read-all",{method:"POST"});await syncState();toast("All chats marked read")}catch(err){toast(err.message)}}
  else if(k==="mtp")sheet(`<h3>MTProto Setup</h3><p style="font-size:13px;color:var(--mut);margin:4px 0 8px">Get API ID & Hash from my.telegram.org for full group history.</p><input id="m_id" class="s_in" placeholder="API ID (numbers)"><input id="m_hash" class="s_in" placeholder="API Hash"><button class="s_btn" data-act="savemtp">Connect MTProto</button>`);
};
function connectWS(){
  if(ws&&ws.readyState<2)return;
  ws=new WebSocket((location.protocol==="https:"?"wss://":"ws://")+location.host+"/ws");let pt;ws.onopen=()=>{const d=$(".dot");if(d)d.classList.remove("off");clearInterval(pt);pt=setInterval(()=>{if(ws&&ws.readyState===1)ws.send("ping")},25000)};
  ws.onmessage=async e=>{
    try{
      const ev=JSON.parse(e.data);
      if(["new_message","edit_message","refresh","join_request"].includes(ev.type)){
        if(ev.type==="new_message"||ev.type==="join_request"){
          beep();
          if(ev.type==="join_request"&&prefs.n1)toast("New join request!");
          else if(ev.type==="new_message"&&prefs.n1&&ev.chat_id&&ev.chat_id!=curId)toast("New message received");
        }
        await syncState();
        if(curId&&(!ev.chat_id||ev.chat_id==curId||ev.type==="refresh"))await loadMsgs(curId);
      }
    }catch(_){}
  };
  ws.onclose=()=>{clearInterval(pt);const d=$(".dot");if(d)d.classList.add("off");setTimeout(connectWS,3000)};ws.onerror=()=>{try{ws.close()}catch(_){}};
}
$("#go").onclick=async()=>{const v=$("#tok").value.trim();if(!/^\d{6,}:[\w-]{30,}$/.test(v)){$("#err").textContent="Invalid token format.";return}$("#err").textContent="";$("#go").classList.add("load");$("#go").textContent="Connecting...";try{await api("/api/connect",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({token:v})});await syncState();connectWS();show("main");toast("Connected!")}catch(e){$("#err").textContent=e.message}finally{$("#go").classList.remove("load");$("#go").textContent="Connect bot"}};
$("#out").onclick=async()=>{try{await api("/api/logout",{method:"POST"})}catch(_){}if(ws)ws.close();chats=[];msgsMap={};curId=null;$("#tok").value="";show("login");toast("Logged out")};
window.handleBack=()=>{if($("#vw").classList.contains("on")){closeViewer();return true}if($("#sheet").classList.contains("on")){closeSheet();return true}if(!$("#sb").hidden){$("#sx").click();return true}if($("#pg").classList.contains("on")){showEl($("#pg"),0);return true}if($("#chat").classList.contains("on")){closeChat();return true}return false};
setTimeout(async()=>{try{const ok=await syncState();if(ok){connectWS();show("main")}else show("login")}catch(_){show("login")}},1400);

document.addEventListener("visibilitychange",()=>{if(!document.hidden&&botInfo){connectWS();syncState().catch(()=>{});if(curId)loadMsgs(curId).catch(()=>{})}});
if(window.visualViewport)window.visualViewport.addEventListener("resize",()=>{if(curId&&$("#msgs"))$("#msgs").scrollTop=1e6});

if($("#msgs")&&$("#down")){$("#msgs").addEventListener("scroll",()=>{const e=$("#msgs");$("#down").classList.toggle("on",e.scrollHeight-e.scrollTop-e.clientHeight>220)});$("#down").onclick=()=>$("#msgs").scrollTo({top:1e6,behavior:"smooth"})}

// === TG_GROUP_UI_START ===
(()=>{
let tgView="prof", tgPerms={}, tgLogs=[], tgFilter={members:1,settings:1,messages:1,admins:null}, tgLink="";
const pBox=()=>document.querySelector("#pbody,#pc,#prof .sc,#prof .body")||$("#prof").lastElementChild;
const PERM_KEYS=[
  ["can_send_messages","Send messages"],
  ["can_send_photos","Send photos"],
  ["can_send_videos","Send videos"],
  ["can_send_other_messages","Send stickers & GIFs"],
  ["can_send_polls","Send polls"],
  ["can_add_web_page_previews","Embed links"],
  ["can_change_info","Change group info"],
  ["can_invite_users","Add users"],
  ["can_pin_messages","Pin messages"]
];

async function renderTgProfile(){
  const c=getCur(); if(!c)return;
  tgView="prof";
  $("#pt").textContent="Group Info";
  const pa=$("#pa");
  if(pa){pa.hidden=!c.adm; pa.innerHTML=I("edit"); pa.onclick=()=>renderTgEdit();}
  const box=pBox(); if(!box)return;
  box.innerHTML=`<div class="tg-hero"><div class="av">${esc((c.n||"G")[0].toUpperCase())}<img src="/api/chats/${c.id}/avatar" onerror="this.remove()"></div><h2>${esc(c.n)}</h2><small>${esc(c.mem||"Group")}</small></div><div style="text-align:center;padding:24px;color:var(--mut)">Loading...</div>`;
  let info={}, mems=[];
  try{
    const [pRes, mRes]=await Promise.all([
      api("/api/chats/"+c.id+"/permissions").catch(()=>({})),
      api("/api/chats/"+c.id+"/members").catch(()=>({members:[]}))
    ]);
    tgPerms=pRes.permissions||{};
    tgLink=pRes.invite_link||(pRes.username?"https://t.me/"+pRes.username:"");
    mems=Array.isArray(mRes)?mRes:(mRes.members||[]);
  }catch(_){}
  const desc=c.desc||"";
  box.innerHTML=`
    <div class="tg-hero">
      <div class="av">${esc((c.n||"G")[0].toUpperCase())}<img src="/api/chats/${c.id}/avatar" onerror="this.remove()"></div>
      <h2>${esc(c.n)}</h2>
      <small>${esc(c.mem||(mems.length+" members"))}</small>
    </div>
    <div class="tg-acts">
      <button class="tg-act" data-tga="msg">${I("back")}<span>Message</span></button>
      <button class="tg-act" data-tga="link">${I("link")}<span>Invite</span></button>
      <button class="tg-act" data-tga="logs">${I("shield")}<span>Actions</span></button>
      <button class="tg-act red" data-tga="leave">${I("x")}<span>Leave</span></button>
    </div>
    <div class="tg-card">
      ${desc?`<div class="tg-row" style="flex-direction:column;align-items:flex-start;gap:4px"><div>${fmtTxt(desc)}</div><small style="color:var(--mut)">Description</small></div>`:""}
      <button class="tg-row" data-tga="link"><div style="flex:1"><div style="font-weight:600">${esc(tgLink?tgLink.replace(/^https?:\/\//,""):"Get Invite Link")}</div><small style="color:var(--mut)">Invite Link</small></div>${I("copy")}</button>
    </div>
    <div class="tg-card">
      ${c.adm?`<button class="tg-row" data-tga="addm">${I("plus")}<span style="color:var(--acc,#3aa7ff);font-weight:600">Add Members</span></button>`:""}
      ${mems.map(m=>{
        const st=m.status||m.role||"";
        const b=st==="creator"||st==="owner"?`<span class="tg-b own">Owner</span>`:(st==="administrator"||st==="admin"?`<span class="tg-b adm">Admin</span>`:"");
        const nm=m.name||m.first_name||("User "+m.user_id);
        const uid=m.user_id||m.id||"";
        return `<button class="tg-row" data-muid="${uid}" data-mname="${esc(nm)}"><div class="av" style="width:38px;height:38px;font-size:15px">${esc(nm[0].toUpperCase())}${uid?`<img src="/api/users/${uid}/avatar" onerror="this.remove()">`:""}</div><div style="flex:1;min-width:0"><div style="font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(nm)}</div><small style="color:var(--mut)">${esc(m.username?"@"+m.username:("ID "+uid))}</small></div>${b}</button>`;
      }).join("")||`<div class="tg-row" style="color:var(--mut);justify-content:center">No members loaded</div>`}
    </div>`;
}

async function renderTgEdit(){
  const c=getCur(); if(!c)return;
  tgView="edit";
  $("#pt").textContent="Edit";
  const pa=$("#pa");
  if(pa){pa.hidden=false; pa.innerHTML="<span style=\"font-size:13px;font-weight:700;padding:0 6px\">Save</span>"; pa.onclick=saveTgEdit;}
  const onCnt=PERM_KEYS.filter(([k])=>tgPerms[k]).length;
  pBox().innerHTML=`
    <div class="tg-card" style="padding:14px">
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px">
        <div class="av" style="width:56px;height:56px;font-size:22px">${esc((c.n||"G")[0].toUpperCase())}<img src="/api/chats/${c.id}/avatar" onerror="this.remove()"></div>
        <input id="tg_title" class="s_in" style="margin:0;flex:1" value="${esc(c.n)}" placeholder="Group Name">
      </div>
      <button class="tg-row" style="padding:10px 4px" data-tga="setdp">${I("clip")}<span style="color:var(--acc,#3aa7ff);font-weight:600">Set New Photo</span></button>
      <textarea id="tg_desc" class="s_in" rows="3" style="margin-top:10px" placeholder="Description">${esc(c.desc||"")}</textarea>
    </div>
    <div class="tg-card">
      <button class="tg-row" data-tga="perms">${I("shield")}<span>Permissions</span><span class="val">${onCnt}/${PERM_KEYS.length}</span></button>
      <button class="tg-row" data-tga="logs">${I("edit")}<span>Recent Actions</span></button>
    </div>
    <div class="tg-card">
      <button class="tg-row red" data-tga="leave">Leave Group</button>
    </div>`;
}

async function saveTgEdit(){
  const c=getCur(); if(!c)return;
  const title=($("#tg_title")&&$("#tg_title").value.trim())||c.n;
  const desc=($("#tg_desc")&&$("#tg_desc").value.trim())||"";
  try{
    await api("/api/chats/"+c.id+"/settings",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({title,description:desc})});
    c.n=title; c.desc=desc;
    if($("#cn"))$("#cn").textContent=title;
    toast("Group updated");
    renderTgProfile();
  }catch(e){toast(e.message);}
}

function renderTgPerms(){
  const c=getCur(); if(!c)return;
  tgView="perms";
  $("#pt").textContent="Permissions";
  const pa=$("#pa");
  if(pa){pa.hidden=false; pa.innerHTML="<span style=\"font-size:13px;font-weight:700;padding:0 6px\">Save</span>"; pa.onclick=saveTgPerms;}
  pBox().innerHTML=`<div class="tg-card">${PERM_KEYS.map(([k,lbl])=>`
    <label class="tg-row" style="justify-content:space-between">
      <span>${lbl}</span>
      <input type="checkbox" data-pk="${k}" ${tgPerms[k]?"checked":""} style="width:20px;height:20px;accent-color:var(--acc,#3aa7ff)">
    </label>`).join("")}</div>`;
}

async function saveTgPerms(){
  const c=getCur(); if(!c)return;
  const np={};
  pBox().querySelectorAll("input[data-pk]").forEach(el=>np[el.dataset.pk]=el.checked);
  try{
    const r=await api("/api/chats/"+c.id+"/permissions",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({permissions:np})});
    tgPerms=np; toast(r.detail||"Permissions saved"); renderTgEdit();
  }catch(e){toast(e.message);}
}

async function renderTgLogs(){
  const c=getCur(); if(!c)return;
  tgView="logs";
  $("#pt").textContent="Recent Actions";
  const pa=$("#pa"); if(pa)pa.hidden=true;
  pBox().innerHTML=`<div style="text-align:center;padding:30px;color:var(--mut)">Loading actions...</div>`;
  try{
    const r=await api("/api/chats/"+c.id+"/actions");
    tgLogs=r.actions||[];
  }catch(_){tgLogs=[];}
  paintTgLogs();
}

function paintTgLogs(){
  const rows=tgLogs.filter(x=>{
    const cat=x.category||"settings";
    if(!tgFilter[cat])return false;
    if(tgFilter.admins && !tgFilter.admins.includes(x.actor))return false;
    return true;
  });
  pBox().innerHTML=(rows.length?rows.map(x=>`
    <div class="tg-log">
      <span class="who">${esc(x.actor||"Admin")}</span>
      <div>${esc(x.target||x.category||"Action")}</div>
      <pre>${esc(x.detail||"")}</pre>
      <i>${fmtT(x.created_at)}</i>
    </div>`).join(""):`<div style="text-align:center;padding:40px;color:var(--mut)">No recent actions</div>`)
    +`<div class="tg-fbar"><button class="tg-fbtn" data-tga="lfilt">Settings / Filter</button></div>`;
}

function openLogFilter(){
  const actors=[...new Set(tgLogs.map(x=>x.actor).filter(Boolean))];
  sheet(`<h3>Recent Actions</h3>
    <div class="tg-card" style="margin:8px 0">
      <label class="tg-row" style="justify-content:space-between"><span>Members & Admins</span><input type="checkbox" id="lf_m" ${tgFilter.members?"checked":""}></label>
      <label class="tg-row" style="justify-content:space-between"><span>Group Settings</span><input type="checkbox" id="lf_s" ${tgFilter.settings?"checked":""}></label>
      <label class="tg-row" style="justify-content:space-between"><span>Messages</span><input type="checkbox" id="lf_g" ${tgFilter.messages?"checked":""}></label>
    </div>
    ${actors.length?`<div class="tg-card" style="margin:8px 0">${actors.map(a=>`<label class="tg-row" style="justify-content:space-between"><span>${esc(a)}</span><input type="checkbox" class="lf_a" value="${esc(a)}" ${!tgFilter.admins||tgFilter.admins.includes(a)?"checked":""}></label>`).join("")}</div>`:""}
    <button class="s_btn" data-tga="applylf">Apply Filter</button>`);
}

document.addEventListener("click", async e=>{
  const b=e.target.closest("[data-tga]"); if(!b)return;
  const a=b.dataset.tga, c=getCur(); if(!c)return;
  if(a==="msg"){showEl($("#prof"),0);return;}
  if(a==="link"){
    if(tgLink){copyTxt(tgLink);return;}
    try{const r=await api("/api/chats/"+c.id+"/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"invite_link"})});tgLink=r.detail||"";copyTxt(tgLink);}catch(err){toast(err.message);}
    return;
  }
  if(a==="logs"){renderTgLogs();return;}
  if(a==="perms"){renderTgPerms();return;}
  if(a==="lfilt"){openLogFilter();return;}
  if(a==="applylf"){
    tgFilter.members=$("#lf_m").checked;
    tgFilter.settings=$("#lf_s").checked;
    tgFilter.messages=$("#lf_g").checked;
    const ch=[...document.querySelectorAll(".lf_a")];
    tgFilter.admins=ch.length?ch.filter(x=>x.checked).map(x=>x.value):null;
    closeSheet(); paintTgLogs(); return;
  }
  if(a==="addm"){
    sheet(`<h3>Add Member</h3><input id="mod_uid" class="s_in" inputmode="numeric" placeholder="Enter Telegram User ID"><button class="s_btn" data-act="runmod" data-mact="add_member">Add to Group</button>`);
    return;
  }
  if(a==="setdp"){
    const fi=document.createElement("input"); fi.type="file"; fi.accept="image/*";
    fi.onchange=async()=>{if(!fi.files[0])return;const fd=new FormData();fd.append("file",fi.files[0]);toast("Updating photo...");try{await api("/api/chats/"+c.id+"/photo",{method:"POST",body:fd});toast("Photo updated");renderTgEdit();}catch(err){toast(err.message);}};
    fi.click(); return;
  }
  if(a==="leave"){
    sheet(`<h3>Leave ${esc(c.n)}?</h3><p style="color:var(--mut);font-size:13px;margin:0 0 12px">The bot will leave this group immediately.</p><button class="s_btn" style="background:#ff4d5e" data-tga="leave_yes">Yes, Leave Group</button>`);
    return;
  }
  if(a==="leave_yes"){
    closeSheet();
    try{await api("/api/chats/"+c.id+"/leave",{method:"POST"});toast("Left group");showEl($("#prof"),0);showEl($("#chat"),0);document.body.classList.remove("deep");curId=null;syncState();}catch(err){toast(err.message);}
  }
});

const _origProf=typeof openProfile==="function"?openProfile:null;
window.openProfile=()=>{const c=getCur();if(c&&(c.t==="group"||c.t==="supergroup"||c.adm)){showEl($("#prof"),1);renderTgProfile();}else if(_origProf)_origProf();};
const chHdr=$("#cn")&&$("#cn").closest(".hd");
if(chHdr)chHdr.addEventListener("click",e=>{if(e.target.closest("button"))return;const c=getCur();if(c&&(c.t==="group"||c.t==="supergroup"||c.adm)){e.stopImmediatePropagation();showEl($("#prof"),1);renderTgProfile();}},true);

const pb=$("#pb");
if(pb)pb.addEventListener("click",e=>{
  if(tgView==="perms"||tgView==="logs"){e.stopImmediatePropagation();renderTgEdit();}
  else if(tgView==="edit"){e.stopImmediatePropagation();renderTgProfile();}
},true);

const _origBack=window.handleBack;
window.handleBack=()=>{
  if($("#prof")&&$("#prof").classList.contains("on")){
    if(tgView==="perms"||tgView==="logs"){renderTgEdit();return true;}
    if(tgView==="edit"){renderTgProfile();return true;}
  }
  return _origBack?_origBack():false;
};
})();
// === TG_GROUP_UI_END ===
