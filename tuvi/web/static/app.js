/* AppTuVi – trang quản trị */
"use strict";

// ------------------------------------------------------------------ tiện ích
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const h = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const o = { ...opts };
  if (o.body && !(o.body instanceof FormData) && typeof o.body !== "string") {
    o.body = JSON.stringify(o.body);
    o.headers = { "Content-Type": "application/json" };
  }
  const r = await fetch(path, o);
  if (!r.ok) {
    let m = r.statusText;
    try { m = (await r.json()).detail || m; } catch (_) { /* bỏ qua */ }
    throw new Error(typeof m === "string" ? m : JSON.stringify(m));
  }
  return r.json();
}

const P = {
  home: '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-5h4v5"/>',
  film: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
  spark: '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><path d="M16 4.6a3.5 3.5 0 010 6.8M18 14.6c1.9.6 3.1 2.4 3.5 5.4"/>',
  trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
  sliders: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  load: '<path d="M12 3a9 9 0 109 9"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  alert: '<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.5h.01"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M15 8l2 2"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
  play: '<path d="M7 5l12 7-12 7z"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  refresh: '<path d="M20 11a8 8 0 10-2.3 5.7"/><path d="M20 4v7h-7"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M4 20h16"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  send: '<path d="M4 12l16-8-6 16-3-7z"/>',
  out: '<path d="M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10"/>',
  power: '<path d="M12 3v8"/><path d="M6.3 7a8 8 0 1011.4 0"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  chrome: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M6.5 6.5h.01M9 6.5h.01"/>',
  down: '<path d="M6 9l6 6 6-6"/>',
};
const ic = (n, cls = "") => `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || ""}</svg>`;

function toast(msg, kind = "ok") {
  const t = document.createElement("div");
  t.className = `toast ${kind}`;
  t.innerHTML = ic(kind === "err" ? "alert" : "check") + `<div>${h(msg)}</div>`;
  $("#toasts").appendChild(t);
  setTimeout(() => t.remove(), kind === "err" ? 7000 : 4000);
}

const pad = (n) => String(n).padStart(2, "0");
const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const WD = ["Chủ Nhật", "Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy"];
function fmtWhen(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const t = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const today = new Date();
  const y = new Date(); y.setDate(today.getDate() - 1);
  const tm = new Date(); tm.setDate(today.getDate() + 1);
  const same = (a, b) => a.toDateString() === b.toDateString();
  if (same(d, today)) return `${t} hôm nay`;
  if (same(d, y)) return `${t} hôm qua`;
  if (same(d, tm)) return `${t} ngày mai`;
  return `${t} ${d.getDate()}/${d.getMonth() + 1}`;
}
const fmtDur = (s) => s ? `${Math.floor(s / 60)}:${pad(Math.round(s % 60))}` : "";
const AV = ["#A3262E", "#2E7D5B", "#8C6A22", "#4B4A9C", "#7A2E6B", "#2F6C8F"];
const avColor = (name) => AV[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % AV.length];
const avatar = (name, url) => url ? `<img class="avatar" src="${h(url)}" alt="">`
  : `<span class="avatar" style="background:${avColor(name)}">${h(name.slice(0, 1).toUpperCase())}${h(name.replace(/\D/g, "").slice(-1))}</span>`;
const fmtK = (n) => n == null ? "?" : n >= 1e6 ? `${(n / 1e6).toFixed(1).replace(".", ",").replace(",0", "")}Tr` : n >= 1e4 ? `${Math.round(n / 1e3)}K` : n >= 1e3 ? `${(n / 1e3).toFixed(1).replace(".", ",").replace(",0", "")}K` : String(n);
const tkStats = (tk) => tk && tk.followers != null ? `${fmtK(tk.followers)} follower · ${fmtK(tk.likes)} thích · ${fmtK(tk.videos)} video` : "";

const STATUS = {
  ready: "Chờ đăng", posting: "Đang đăng", posted: "Đã đăng", failed: "Lỗi", expired: "Hết hạn", saved: "Lưu riêng",
};
const pill = (s, label) => `<span class="pill s-${h(s)}">${h(label || STATUS[s] || s)}</span>`;
const CONTENT = { ngay_homnay: "Tử vi hôm nay", ngay_mai: "Tử vi ngày mai", tuoi: "Tuổi theo tháng" };
const STYLE = { thay: "Thầy tử vi", cosmic: "Vũ trụ" };
const MODE = { post: "Đăng luôn", draft: "Lưu nháp" };

// ------------------------------------------------------------------ trạng thái chung
const S = { status: null, jobs: [], meta: null, pageTimer: null, jobWatch: {} };

const NAV = [
  ["#/", "home", "Tổng quan"], ["#/videos", "film", "Video"], ["#/create", "spark", "Tạo video"],
  ["#/accounts", "users", "Tài khoản"], ["#/trends", "trend", "Xu hướng"], ["#/settings", "sliders", "Cài đặt"],
  ["#/logs", "list", "Nhật ký"],
];

function renderNav() {
  const cur = location.hash.split("?")[0] || "#/";
  const st = S.status;
  const badges = {
    "#/videos": st?.counts.failed || 0,
    "#/accounts": st ? st.accounts.filter((a) => a.enabled && !a.logged_in).length : 0,
  };
  $("#nav").innerHTML = NAV.map(([href, icon, label]) =>
    `<a href="${href}" class="${cur === href ? "on" : ""}" ${cur === href ? 'aria-current="page"' : ""}>${ic(icon)}<span class="t">${label}</span>${badges[href] ? `<span class="count">${badges[href]}</span>` : ""}</a>`).join("");
}

function renderChrome() {
  const st = S.status;
  if (!st) return;
  const on = st.scheduler.running;
  $("#autoBtn").classList.toggle("on", on);
  $("#autoBtn").setAttribute("aria-pressed", on);
  $("#autoText").textContent = on ? "Tự động đang chạy" : "Tự động đang tắt";
  const np = st.scheduler.next_produce ? fmtWhen(st.scheduler.next_produce) : "";
  const up = st.update || {};
  $("#sideFoot").innerHTML = `<div class="lunar" id="sideLunar"></div><div>${on ? `Làm video lúc ${h(np)}` : "Chế độ tự động đang tắt"}</div>`
    + (up.pending === "reload" ? `<div style="color:var(--gold);margin-top:6px">Có code mới. Phần mềm sẽ tự khởi động lại khi làm xong việc đang dở.</div>`
      : up.pending ? `<div style="color:var(--gold);margin-top:6px">Đang chờ rảnh để cập nhật...</div>`
      : up.behind ? `<a href="#/settings" data-to-update style="color:var(--gold);display:block;margin-top:6px">Có ${up.behind} bản cập nhật mới</a>` : "");
  if (S.today) $("#sideLunar").textContent = `${S.today.lunar_text}, ngày ${S.today.day_canchi}`;
  renderNav();
}

async function refreshStatus() {
  try {
    S.status = await api("/api/status");
    const build = S.status.build || S.status.version;
    if (S.version && build && S.version !== build) { location.reload(); return; }
    S.version = S.version || build;
    if (!S.today) S.today = await api("/api/schedule/today");
    renderChrome();
  } catch (e) { /* máy chủ đang bận */ }
}

$("#autoBtn").addEventListener("click", async () => {
  const on = S.status?.scheduler.running;
  if (on) {
    const ok = await confirmBox("Tắt chế độ tự động?", "Phần mềm sẽ ngừng tự làm video và tự đăng theo giờ vàng. Việc đang làm dở sẽ chạy nốt.", "Tắt tự động");
    if (!ok) return;
  }
  await api(`/api/scheduler/${on ? "stop" : "start"}`, { method: "POST" });
  toast(on ? "Đã tắt chế độ tự động" : "Đã bật chế độ tự động");
  await refreshStatus();
  if (route.current === "dash") route.reload();
});

// ------------------------------------------------------------------ việc nền
async function refreshJobs() {
  try {
    const { jobs } = await api("/api/jobs");
    const prev = Object.fromEntries(S.jobs.map((j) => [j.id, j.status]));
    S.jobs = jobs;
    for (const j of jobs) {
      if (prev[j.id] === "running" && j.status !== "running") {
        if (j.status === "done") toast(j.kind === "open" ? `Đã đóng ${j.title}` : `Xong: ${j.title}`);
        else toast(`${j.title}: ${j.error || "lỗi"}`, "err");
        const cb = S.jobWatch[j.id];
        if (cb) { delete S.jobWatch[j.id]; cb(j); }
        refreshStatus();
        if (route.onJob) route.onJob(j);
      }
    }
    renderJobs();
  } catch (_) { /* bỏ qua */ }
  const busy = S.jobs.some((j) => j.status === "running");
  setTimeout(refreshJobs, busy ? 2000 : 6000);
}

function renderJobs() {
  const running = S.jobs.filter((j) => j.status === "running");
  $("#jobsBtn").classList.toggle("busy", running.length > 0);
  $("#jobsIcon").innerHTML = ic(running.length ? "load" : "clock");
  $("#jobsText").textContent = running.length ? "Đang làm" : "Việc nền";
  $("#jobsBadge").hidden = !running.length;
  $("#jobsBadge").textContent = running.length;
  const pop = $("#jobsPop");
  if (!pop.hidden) {
    pop.innerHTML = S.jobs.length ? S.jobs.map((j) => `
      <div class="job ${j.status}">
        <div class="job-h">${ic(j.status === "running" ? "load" : j.status === "done" ? "check" : "alert")}<b>${h(j.title)}</b>
        ${j.status === "running" && (j.kind === "login" || j.kind === "open") ? `<button class="btn sm" data-cancel="${j.id}">${j.kind === "open" ? "Đóng" : "Hủy"}</button>` : ""}</div>
        <div class="ln">${h(j.status === "error" ? j.error : (j.lines.slice(-2).join("\n") || (j.status === "done" ? "Đã xong" : "Đang bắt đầu...")))}</div>
      </div>`).join("") : `<div class="empty"><p>Chưa có việc nào chạy nền.</p></div>`;
    $$("[data-cancel]", pop).forEach((b) => b.onclick = () => api(`/api/jobs/${b.dataset.cancel}/cancel`, { method: "POST" }));
  }
}
$("#jobsBtn").addEventListener("click", (e) => {
  e.stopPropagation();
  const pop = $("#jobsPop");
  pop.hidden = !pop.hidden;
  $("#jobsBtn").setAttribute("aria-expanded", !pop.hidden);
  renderJobs();
});
document.addEventListener("click", (e) => { if (!$("#jobsPop").contains(e.target)) $("#jobsPop").hidden = true; });

function watchJob(job, cb) { S.jobWatch[job.id] = cb; S.jobs.unshift(job); renderJobs(); }

// ------------------------------------------------------------------ drawer, modal
function openDrawer(html, onClose) {
  const d = $("#drawer");
  d.innerHTML = html;
  d.hidden = false;
  $("#drawerBack").hidden = false;
  d._onClose = onClose;
  $$("[data-close]", d).forEach((b) => b.onclick = closeDrawer);
  setTimeout(() => ($("input:not([readonly]),textarea,select,button.primary", d) || d).focus(), 50);
  return d;
}
function closeDrawer() {
  const d = $("#drawer");
  if (d.hidden) return;
  d.hidden = true;
  $("#drawerBack").hidden = true;
  $$("video", d).forEach((v) => v.pause());
  d.innerHTML = "";
  if (d._onClose) d._onClose();
}
$("#drawerBack").onclick = closeDrawer;
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeDrawer(); $("#modalBack").hidden = true; } });

function modal(html) {
  $("#modal").innerHTML = html;
  $("#modalBack").hidden = false;
  return $("#modal");
}
function closeModal() { $("#modalBack").hidden = true; }
function confirmBox(title, text, okLabel = "Đồng ý", danger = false) {
  return new Promise((res) => {
    const m = modal(`<h2>${h(title)}</h2><p>${h(text)}</p><div class="row"><button class="btn" data-no>Hủy</button><button class="btn ${danger ? "primary" : "primary"}" data-yes>${h(okLabel)}</button></div>`);
    $("[data-no]", m).onclick = () => { closeModal(); res(false); };
    $("[data-yes]", m).onclick = () => { closeModal(); res(true); };
    $("[data-yes]", m).focus();
  });
}

// ------------------------------------------------------------------ router
const route = {
  current: null, onJob: null,
  async go() {
    clearInterval(S.pageTimer);
    route.onJob = null;
    closeDrawer();
    const key = (location.hash.split("?")[0] || "#/");
    const pages = { "#/": ["dash", "Tổng quan", pageDash], "#/videos": ["videos", "Video", pageVideos],
      "#/create": ["create", "Tạo video", pageCreate], "#/accounts": ["accounts", "Tài khoản TikTok", pageAccounts],
      "#/trends": ["trends", "Xu hướng tử vi", pageTrends], "#/settings": ["settings", "Cài đặt", pageSettings],
      "#/logs": ["logs", "Nhật ký hoạt động", pageLogs] };
    const [id, title, fn] = pages[key] || pages["#/"];
    route.current = id;
    $("#pageTitle").textContent = title;
    document.title = `${title} – AppTuVi`;
    renderNav();
    const v = $("#view");
    v.innerHTML = `<div class="empty"><div class="spinner" style="margin:0 auto 10px"></div></div>`;
    try { await fn(v); } catch (e) { v.innerHTML = `<div class="panel empty"><h3>Không tải được trang</h3><p>${h(e.message)}</p><button class="btn" onclick="route.reload()">Thử lại</button></div>`; }
  },
  reload() { route.go(); },
};
window.addEventListener("hashchange", route.go);
const qparam = (k) => new URLSearchParams(location.hash.split("?")[1] || "").get(k);

// ================================================================== TỔNG QUAN
async function pageDash(v) {
  const [st, sch, lg] = await Promise.all([api("/api/status"), api("/api/schedule/today"), api("/api/logs?lines=80")]);
  S.status = st; S.today = sch; renderChrome();
  const d = new Date(sch.date + "T00:00:00");
  const hd = sch.hoang_dao.map((i) => sch.chi[i]).join(", ");
  const c = st.counts;
  v.innerHTML = `
    <section class="today">
      <div><h2>${WD[d.getDay()]}, ${d.getDate()} tháng ${d.getMonth() + 1}</h2>
      <p>Ngày ${h(sch.day_canchi)}, ${h(sch.lunar_text)} âm lịch, năm ${h(sch.year_canchi)}. Giờ hoàng đạo: <span class="gold">${h(hd)}</span>.</p></div>
      <div class="stats">
        <a class="stat" href="#/videos?status="><b>${c.made_today}</b><span>Video làm hôm nay</span></a>
        <a class="stat" href="#/videos?status=posted"><b>${c.posted_today}</b><span>Đã đăng hôm nay</span></a>
        <a class="stat" href="#/videos?status=ready"><b>${c.ready}</b><span>Đang chờ đăng</span></a>
        <a class="stat ${c.failed ? "warn" : ""}" href="#/videos?status=failed"><b>${c.failed}</b><span>Đăng lỗi</span></a>
      </div>
    </section>
    <section class="panel" style="margin-bottom:20px">
      <div class="panel-h"><h2>Lịch đăng hôm nay</h2><span class="sub">Theo 12 canh giờ, giờ hoàng đạo tô vàng</span>
        <div class="right"><a class="btn sm" href="#/accounts">${ic("clock")}Sửa giờ đăng</a></div></div>
      <div id="ribbon"></div>
    </section>
    <section class="panel" style="margin-bottom:20px">
      <div class="panel-h"><h2>Tăng trưởng kênh TikTok</h2><span class="sub" id="growSub"></span>
        <div class="right"><a class="btn sm ghost" href="#/settings?sec=telegram">${ic("send")}Báo cáo Telegram</a></div></div>
      <div id="growth"><p class="muted small" style="padding:16px 20px;margin:0">Đang tải...</p></div>
    </section>
    <div class="grid2">
      <section class="panel"><div class="panel-h"><h2>Cần bạn xử lý</h2></div><ul class="todo" id="todo"></ul></section>
      <section class="panel"><div class="panel-h"><h2>Hoạt động gần đây</h2><div class="right"><a class="btn sm ghost" href="#/logs">Xem nhật ký</a></div></div><ul class="feed" id="feed"></ul></section>
    </div>`;
  drawRibbon(sch);
  drawTodo(st);
  drawFeed(lg.lines);
  api("/api/channels/growth?days=30").then(drawGrowth).catch(() => { const g = $("#growth"); if (g) g.innerHTML = ""; });
  S.pageTimer = setInterval(async () => {
    try {
      const [s2, l2] = await Promise.all([api("/api/schedule/today"), api("/api/logs?lines=80")]);
      S.today = s2; drawRibbon(s2); drawFeed(l2.lines); drawTodo(S.status);
    } catch (_) { /* bỏ qua */ }
  }, 20000);
  route.onJob = () => setTimeout(route.reload, 400);
}

const fmtN = (n) => n == null ? "?" : Number(n).toLocaleString("vi-VN");
const fmtD = (n) => n == null ? `<span class="muted">–</span>` : `<span class="${n > 0 ? "up" : n < 0 ? "down" : "muted"}">${n > 0 ? "+" : ""}${fmtN(n)}</span>`;

function spark(series) {
  const pts = (series || []).filter((p) => p.followers != null);
  if (pts.length < 2) return `<span class="muted small">Cần số liệu từ 2 ngày</span>`;
  const W = 140, H = 34, P = 4;
  const ys = pts.map((p) => p.followers), lo = Math.min(...ys), hi = Math.max(...ys), span = hi - lo || 1;
  const x = (i) => P + i * (W - 2 * P) / (pts.length - 1), y = (v) => H - P - (v - lo) * (H - 2 * P) / span;
  const d = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.followers).toFixed(1)}`).join("");
  const dots = pts.map((p, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(p.followers).toFixed(1)}" r="6" fill="transparent"><title>${h(p.day.slice(8, 10) + "/" + p.day.slice(5, 7))}: ${fmtN(p.followers)} follower</title></circle>`).join("");
  const last = pts.length - 1;
  return `<svg class="spark" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Follower ${pts.length} ngày qua"><path d="${d}" fill="none" stroke="var(--red)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${x(last).toFixed(1)}" cy="${y(pts[last].followers).toFixed(1)}" r="3" fill="var(--red)"/>${dots}</svg>`;
}

function drawGrowth(g) {
  const el = $("#growth");
  if (!el) return;
  const rows = (g.channels || []).filter((c) => c.enabled);
  const sub = $("#growSub");
  if (sub) sub.textContent = g.goal ? `Mục tiêu ${fmtN(g.goal)} follower mỗi kênh` : "";
  if (!rows.length) { el.innerHTML = `<p class="muted small" style="padding:16px 20px;margin:0">Chưa có tài khoản nào đang bật.</p>`; return; }
  const acc = Object.fromEntries((S.status?.accounts || []).map((a) => [a.name, a]));
  el.innerHTML = `<div class="growth-wrap"><table class="table growth"><thead><tr><th>Kênh</th><th class="num">Follower</th><th class="num">Hôm nay</th><th class="num">7 ngày</th><th>30 ngày qua</th><th class="num">Lượt xem</th><th>Mục tiêu</th></tr></thead><tbody>${rows.map((c) => {
    const a = acc[c.account] || {};
    const old = c.day && c.day !== todayISO() ? ` <span class="muted small" title="Số liệu chưa cập nhật hôm nay">(${h(c.day.slice(8, 10) + "/" + c.day.slice(5, 7))})</span>` : "";
    const goal = c.followers == null ? `<span class="muted small">Chưa có số liệu. Bấm “Lấy thông tin kênh” ở trang Tài khoản.</span>`
      : !g.goal ? "" : c.followers >= g.goal ? `<b style="color:var(--jade)">Đã đạt</b>`
      : `<div class="goal"><div class="gbar"><i style="width:${c.goal_pct || 0}%"></i></div><span class="small">${c.goal_pct || 0}%${c.eta_days ? ` · còn ~${c.eta_days} ngày` : ""}</span></div>`;
    return `<tr><td><div class="acc">${avatar(c.account, a.avatar_url)}<div><b>${h(c.account)}</b><span>${h(c.handle ? "@" + c.handle : a.channel_name || "")}</span></div></div></td>
      <td class="num"><b>${fmtN(c.followers)}</b>${old}</td><td class="num">${fmtD(c.followers_1d)}</td><td class="num">${fmtD(c.followers_7d)}</td>
      <td>${spark(c.series)}</td><td class="num">${c.views != null ? `<span title="Tổng lượt xem ${c.views_videos} video mới nhất trên trang kênh">${fmtK(c.views)}</span> ${c.views_1d != null ? fmtD(c.views_1d) : ""}` : `<span class="muted">–</span>`}</td><td>${goal}</td></tr>`;
  }).join("")}</tbody></table></div>`;
}

function drawRibbon(sch) {
  const el = $("#ribbon");
  if (!el) return;
  const pct = (min) => (min / 1440 * 100).toFixed(3) + "%";
  const toMin = (t) => { const [a, b] = t.split(":").map(Number); return a * 60 + b; };
  const segs = [];
  for (let i = 0; i < 12; i++) {
    const s = i * 120 - 60;
    const hdOn = sch.hoang_dao.includes(i);
    if (s < 0) { segs.push([0, 60, i, hdOn, true]); segs.push([1380, 1440, i, hdOn, false]); }
    else segs.push([s, s + 120, i, hdOn, true]);
  }
  const scale = segs.map(([a, b, i, hdOn, lab]) =>
    `<div class="band ${hdOn ? "hd" : ""}" style="left:${pct(a)};width:${pct(b - a)}">${lab ? `<b>${h(sch.chi[i])}</b><i>${b - a >= 120 ? h(sch.hours[i].replace("–", "-")) : ""}</i>` : ""}</div>`).join("");
  const grid = segs.map(([a, b, , hdOn]) => `<div class="grid-band ${hdOn ? "hd" : ""}" style="left:${pct(a)};width:${pct(b - a)}"></div>`).join("");
  const now = new Date();
  const nowMin = now.getHours() * 60 + now.getMinutes();
  const accMap = Object.fromEntries((S.status?.accounts || []).map((a) => [a.name, a]));
  const SL = { posted: "Đã đăng", sent: "Đã gửi sang điện thoại, chờ điện thoại đăng", failed: "Đăng lỗi", due: "Đang tới giờ", planned: "Sắp đăng", missed: "Đã lỡ giờ", empty: "Không có video", off: "Tài khoản đang tắt", skipped: "Bỏ qua (đang tắt đăng TikTok)" };
  const lanes = sch.lanes.map((ln) => {
    const acc = accMap[ln.account] || {};
    const dcls = !ln.enabled ? "off" : acc.logged_in === false ? "warn" : "";
    const pins = ln.slots.map((s) => {
      const tip = `${s.time} – ${SL[s.status] || s.status}${s.title ? ": " + s.title : (s.status === "planned" ? ": chưa có video sẵn" : "")}`;
      return `<button class="pin ${s.status} ${s.video_id ? "" : "novideo"}" style="left:${pct(toMin(s.time))}" data-tip="${h(tip)}" ${s.video_id ? `data-vid="${s.video_id}"` : ""} aria-label="${h(tip)}"><span class="mk"></span><span class="tm">${h(s.time)}</span></button>`;
    }).join("");
    return `<div class="lane"><div class="lane-name"><i class="dot ${dcls}" title="${dcls === "warn" ? "Chưa đăng nhập" : ""}"></i><span>${h(ln.account)}</span></div><div class="track">${grid}${pins}</div></div>`;
  }).join("");
  el.innerHTML = sch.lanes.length ? `
    <div class="ribbon">
      <div class="rib-head"><div></div><div class="rib-scale">${scale}
        <div class="producer" style="left:${pct(toMin(sch.produce_at))};top:auto;bottom:-18px">${ic("film")}Làm video ${h(sch.produce_at)}</div></div></div>
      <div class="rib-body" style="margin-top:20px">${lanes}
        <div class="lane" style="position:absolute;inset:0;border:0;pointer-events:none;background:none"><div></div><div class="track" style="height:100%"><div class="nowline" style="left:${pct(nowMin)}"><span>${pad(now.getHours())}:${pad(now.getMinutes())}</span></div></div></div>
      </div>
    </div>
    <div class="rib-legend"><span><i style="background:var(--jade);border-color:var(--jade)"></i>Đã đăng</span><span><i></i>Sắp đăng</span><span><i style="border-style:dashed"></i>Chưa có video sẵn</span><span><i style="background:var(--red);border-color:var(--red)"></i>Lỗi</span><span><i style="background:var(--grey-soft);border-color:#BDB6C8"></i>Lỡ giờ hoặc bỏ qua</span></div>`
    : `<div class="empty"><h3>Chưa có tài khoản TikTok nào</h3><p>Thêm tài khoản để phần mềm biết đăng video lên đâu và vào giờ nào.</p><a class="btn primary" href="#/accounts?add=1">${ic("plus")}Thêm tài khoản</a></div>`;
  let tip;
  $$(".pin", el).forEach((p) => {
    p.onmouseenter = () => { tip = document.createElement("div"); tip.className = "tip"; tip.textContent = p.dataset.tip; document.body.appendChild(tip); const r = p.getBoundingClientRect(); tip.style.left = Math.min(r.left, innerWidth - 320) + "px"; tip.style.top = r.bottom + 6 + "px"; };
    p.onmouseleave = () => tip && tip.remove();
    if (p.dataset.vid) p.onclick = () => { tip && tip.remove(); openVideo(+p.dataset.vid); };
  });
}

function drawTodo(st) {
  const el = $("#todo");
  if (!el || !st) return;
  const items = [];
  const it = (tone, icon, title, text, btn) => items.push(`<li><span class="ic ${tone}">${ic(icon)}</span><div class="tx"><b>${h(title)}</b><span>${h(text)}</span></div>${btn || ""}</li>`);
  if (st.accounts_error) it("red", "alert", "File danh sách tài khoản bị lỗi", st.accounts_error, `<a class="btn sm" href="#/accounts">Mở tài khoản</a>`);
  if (!st.accounts.length && !st.accounts_error) it("amber", "users", "Chưa có tài khoản TikTok", "Thêm ít nhất 1 tài khoản để bắt đầu đăng tự động.", `<a class="btn sm primary" href="#/accounts?add=1">Thêm tài khoản</a>`);
  for (const a of st.accounts.filter((x) => x.enabled && !x.logged_in)) it("amber", "key", `${a.name} chưa đăng nhập TikTok`, "Cần đăng nhập 1 lần để phần mềm đăng video giúp bạn.", `<button class="btn sm" data-login="${h(a.name)}">Đăng nhập</button>`);
  for (const a of st.accounts.filter((x) => x.enabled && x.proxy_check && x.proxy_check.proxy && !x.proxy_check.ok)) it("red", "globe", `Proxy của ${a.name} không kết nối được`, a.proxy_check.error || "", `<button class="btn sm" data-proxy="${h(a.name)}">Kiểm tra lại</button>`);
  if (st.counts.failed) it("red", "alert", `${st.counts.failed} video đăng không thành công`, "Xem lý do lỗi rồi đăng lại hoặc xóa.", `<a class="btn sm" href="#/videos?status=failed">Xem video lỗi</a>`);
  if (!st.scheduler.running) it("amber", "power", "Chế độ tự động đang tắt", "Phần mềm sẽ không tự làm video và tự đăng theo giờ vàng.", `<button class="btn sm primary" data-auto>Bật tự động</button>`);
  if (!st.tiktok_enabled) it("amber", "send", "Đăng TikTok đang tắt", "Video vẫn được làm nhưng không tự đăng.", `<a class="btn sm" href="#/settings?sec=tiktok">Mở cài đặt</a>`);
  if (!items.length) it("jade", "check", "Mọi thứ đang ổn", `Lần làm video tiếp theo: ${fmtWhen(st.scheduler.next_produce)}.`);
  el.innerHTML = items.join("");
  $$("[data-login]", el).forEach((b) => b.onclick = () => loginFlow(b.dataset.login));
  $$("[data-proxy]", el).forEach((b) => b.onclick = () => proxyCheck(b.dataset.proxy, b));
  $$("[data-auto]", el).forEach((b) => b.onclick = () => $("#autoBtn").click());
}

function drawFeed(lines) {
  const el = $("#feed");
  if (!el) return;
  const items = lines.filter((l) => !/uvicorn|apptuvi\.web: Lỗi API/.test(l.msg)).slice(-14).reverse();
  el.innerHTML = items.length ? items.map((l) => `<li><time>${h(l.time.slice(11, 16))}</time><span class="${l.level}">${h(l.msg.replace(/^[\w.]+: /, "").split("\n")[0])}</span></li>`).join("")
    : `<li><span></span><span class="muted">Chưa có hoạt động nào.</span></li>`;
}

// ================================================================== VIDEO
async function pageVideos(v) {
  const status = qparam("status") ?? "ready";
  const account = qparam("account") || "";
  const [data, accs] = await Promise.all([api(`/api/videos?status=${status}&account=${encodeURIComponent(account)}`), api("/api/accounts")]);
  const cnt = data.counts;
  const total = Object.values(cnt).reduce((a, b) => a + b, 0);
  const tabs = [["ready", "Chờ đăng"], ["posted", "Đã đăng"], ["failed", "Lỗi"], ["expired", "Hết hạn"], ["saved", "Lưu riêng"], ["", "Tất cả"]];
  const link = (s, a) => `#/videos?status=${s}&account=${encodeURIComponent(a)}`;
  v.innerHTML = `
    <div class="toolbar">
      <div class="seg" role="tablist">${tabs.map(([k, l]) => `<button role="tab" aria-selected="${status === k}" class="${status === k ? "on" : ""}" data-s="${k}">${l}<span class="n">${k ? cnt[k] || 0 : total}</span></button>`).join("")}</div>
      <select class="input sm" id="accF" aria-label="Lọc theo tài khoản"><option value="">Tất cả tài khoản</option>${accs.accounts.map((a) => `<option ${a.name === account ? "selected" : ""}>${h(a.name)}</option>`).join("")}</select>
      <div class="right"><a class="btn primary" href="#/create">${ic("plus")}Tạo video</a></div>
    </div>
    <div id="vlist"></div>`;
  $$(".seg button", v).forEach((b) => b.onclick = () => location.hash = link(b.dataset.s, account));
  $("#accF").onchange = (e) => location.hash = link(status, e.target.value);
  const list = $("#vlist");
  if (!data.videos.length) {
    const msg = { ready: ["Không có video nào đang chờ đăng", "Video được làm tự động lúc rạng sáng, hoặc bạn có thể tạo ngay một video."], failed: ["Không có video lỗi", "Các video đều đăng thành công."], posted: ["Chưa đăng video nào", "Video đã đăng sẽ hiện ở đây."] }[status] || ["Chưa có video", "Tạo video đầu tiên để xem trước trước khi đăng."];
    list.innerHTML = `<div class="panel empty"><h3>${msg[0]}</h3><p>${msg[1]}</p><a class="btn primary" href="#/create">${ic("spark")}Tạo video</a></div>`;
    return;
  }
  list.innerHTML = `<div class="vgrid">${data.videos.map(videoCard).join("")}</div>`;
  $$(".vcard", list).forEach((c) => c.onclick = () => openVideo(+c.dataset.id));
  route.onJob = (j) => { if (["post", "make", "produce"].includes(j.kind)) setTimeout(route.reload, 300); };
}

function videoCard(x) {
  const when = x.status === "posted" ? `Đăng ${fmtWhen(x.posted_at)}` : x.status === "ready" ? `Từ ${fmtWhen(x.not_before)}` : fmtWhen(x.created_at);
  return `<button class="vcard" data-id="${x.id}">
    <div class="vthumb" style="${x.exists ? `background-image:url('/api/videos/${x.id}/thumb')` : ""}">${pill(x.status)}${x.exists ? `<span class="dur">${fmtDur(x.duration)}</span>` : `<span class="missing">File video đã bị xóa</span>`}</div>
    <div class="vtitle">${h(x.title)}</div>
    <div class="vmeta"><span class="chip">${h(x.account)}</span><span>${h(when)}</span></div>
  </button>`;
}

async function openVideo(id) {
  const [{ videos }, accs] = await Promise.all([api(`/api/videos?limit=500`), api("/api/accounts")]);
  const x = videos.find((y) => y.id === id);
  if (!x) return toast("Không thấy video", "err");
  const d = openDrawer(`
    <div class="drawer-h"><h2>Chi tiết video</h2>${pill(x.status)}<button class="btn ghost x" data-close aria-label="Đóng">${ic("x")}</button></div>
    <div class="drawer-b">
      ${x.exists ? `<video class="player" src="/api/videos/${x.id}/file" controls preload="metadata"></video>` : `<div class="panel empty" style="margin-bottom:18px"><p>File video không còn trên máy.</p></div>`}
      <div class="field"><div class="lab">${h(x.title)}</div><div class="help">Làm lúc ${h(fmtWhen(x.created_at))}${x.duration ? `, dài ${fmtDur(x.duration)}` : ""}${x.status === "ready" ? `. Được đăng trong khoảng ${h(fmtWhen(x.not_before))} đến ${h(fmtWhen(x.expires_at))}` : ""}${x.posted_at ? `. Đã đăng ${h(fmtWhen(x.posted_at))}` : ""}.</div></div>
      ${x.error ? `<div class="field"><div class="lab" style="color:var(--red)">Lý do lỗi</div><div class="help">${h(x.error)}</div></div>` : ""}
      <div class="field"><label for="vAcc">Đăng lên tài khoản</label><select class="input" id="vAcc">${accs.accounts.map((a) => `<option ${a.name === x.account ? "selected" : ""}>${h(a.name)}</option>`).join("")}</select></div>
      <div class="field"><label for="vCap">Nội dung bài đăng</label><textarea class="input" id="vCap" rows="3">${h(x.caption)}</textarea></div>
      <div class="field"><label for="vTags">Hashtag</label><input class="input" id="vTags" value="${h(x.hashtags.join(" "))}"><div class="help">Cách nhau bằng dấu cách.</div></div>
    </div>
    <div class="drawer-f">
      <button class="btn ghost danger" id="vDel">${ic("trash")}Xóa</button>
      <div class="right">
        ${["failed", "expired", "saved"].includes(x.status) ? `<button class="btn" id="vRe">${ic("refresh")}Đưa vào hàng chờ</button>` : ""}
        <button class="btn" id="vSave">Lưu thay đổi</button>
        ${x.status !== "posted" && x.exists ? `<button class="btn primary" id="vPost">${ic("send")}Đăng ngay</button>` : ""}
      </div>
    </div>`);
  const body = () => ({ caption: $("#vCap").value, hashtags: $("#vTags").value.split(/\s+/).filter(Boolean), account: $("#vAcc").value });
  $("#vSave", d).onclick = async () => { await api(`/api/videos/${id}`, { method: "PATCH", body: body() }); toast("Đã lưu thay đổi"); closeDrawer(); if (route.current === "videos") route.reload(); };
  if ($("#vRe", d)) $("#vRe", d).onclick = async () => { await api(`/api/videos/${id}`, { method: "PATCH", body: { ...body(), status: "ready" } }); toast("Đã đưa video vào hàng chờ đăng"); closeDrawer(); route.reload(); };
  if ($("#vPost", d)) $("#vPost", d).onclick = async () => {
    await api(`/api/videos/${id}`, { method: "PATCH", body: body() });
    const acc = $("#vAcc").value;
    const ok = await confirmBox("Đăng video này ngay?", `Phần mềm sẽ mở Chrome của ${acc} và đăng lên TikTok ngay bây giờ.`, "Đăng ngay");
    if (!ok) return;
    const job = await api(`/api/videos/${id}/post`, { method: "POST" });
    watchJob(job, () => {});
    toast(`Đang đăng lên ${acc}...`);
    closeDrawer();
  };
  $("#vDel", d).onclick = async () => {
    if (!await confirmBox("Xóa video này?", "Video sẽ bị xóa khỏi hàng chờ và khỏi máy tính.", "Xóa video", true)) return;
    await api(`/api/videos/${id}`, { method: "DELETE" });
    toast("Đã xóa video"); closeDrawer(); route.reload();
  };
}

// ================================================================== TẠO VIDEO
async function pageCreate(v) {
  const [accs, meta] = await Promise.all([api("/api/accounts"), S.meta || api("/api/meta")]);
  S.meta = meta;
  if (!accs.accounts.length) {
    v.innerHTML = `<div class="panel empty"><h3>Cần có tài khoản trước</h3><p>Giọng đọc và kiểu video được lấy theo từng tài khoản. Hãy thêm 1 tài khoản TikTok trước.</p><a class="btn primary" href="#/accounts?add=1">${ic("plus")}Thêm tài khoản</a></div>`;
    return;
  }
  const t = new Date();
  const f = { kind: "ngay", label: "HÔM NAY", date: todayISO(), chi: 6, month: `${t.getFullYear()}-${pad(t.getMonth() + 1)}`, account: accs.accounts[0].name, queue: true };
  v.innerHTML = `
    <div class="make">
      <section class="panel"><div class="panel-h"><h2>Tạo một video</h2></div><div class="panel-b">
        <div class="field"><div class="lab">Loại video</div><div class="tiles" id="kind">
          <button class="tile" data-k="ngay"><b>Tử vi theo ngày</b><span>12 con giáp: ai may mắn, ai cần cẩn trọng, giờ hoàng đạo</span></button>
          <button class="tile" data-k="thang"><b>Tử vi tuổi theo tháng</b><span>Một con giáp: công việc, tài lộc, tình duyên, ngày đẹp</span></button></div></div>
        <div id="kindFields"></div>
        <div class="field"><label for="fAcc">Làm theo giọng đọc và kiểu video của</label><select class="input" id="fAcc">${accs.accounts.map((a) => `<option value="${h(a.name)}">${h(a.name)} – ${h(STYLE[a.style] || a.style)}, giọng ${h(a.voice || "mặc định")}</option>`).join("")}</select></div>
        <label class="switch field" style="flex-direction:row"><input type="checkbox" id="fQueue" checked><span class="tr"></span><span>Đưa vào hàng chờ để tự đăng lên tài khoản này</span></label>
        <button class="btn primary" id="go">${ic("spark")}Tạo video</button>
        <p class="small muted" style="margin:10px 0 0">Mỗi video mất khoảng 1–3 phút. Bạn có thể rời trang này, video vẫn được làm tiếp.</p>
      </div></section>
      <div class="stack">
        <section class="panel"><div class="panel-h"><h2>Video đang làm</h2></div><div id="mk"></div></section>
        <section class="panel"><div class="panel-h"><h2>Làm cả lô hôm nay</h2></div><div class="panel-b">
          <p style="margin:0 0 12px" class="muted">Làm ngay toàn bộ video của hôm nay cho mọi tài khoản đang bật, giống như chế độ tự động vẫn làm lúc rạng sáng. Video đã có sẽ được bỏ qua.</p>
          <button class="btn gold" id="batch">${ic("film")}Làm video cho tất cả tài khoản</button></div></section>
      </div>
    </div>`;
  const drawKind = () => {
    $$("#kind .tile").forEach((b) => b.classList.toggle("on", b.dataset.k === f.kind));
    const kf = $("#kindFields");
    if (f.kind === "ngay") {
      kf.innerHTML = `<div class="row" style="gap:16px;align-items:flex-start">
        <div class="field"><label for="fDate">Ngày</label><input type="date" class="input" id="fDate" value="${f.date}"></div>
        <div class="field"><div class="lab">Tiêu đề video</div><div class="seg" id="fLabel"><button data-l="HÔM NAY">Tử vi hôm nay</button><button data-l="NGÀY MAI">Tử vi ngày mai</button></div></div></div>`;
      $("#fDate").onchange = (e) => f.date = e.target.value;
      const dl = () => $$("#fLabel button").forEach((b) => b.classList.toggle("on", b.dataset.l === f.label));
      $$("#fLabel button").forEach((b) => b.onclick = () => { f.label = b.dataset.l; dl(); });
      dl();
    } else {
      kf.innerHTML = `<div class="field"><div class="lab">Con giáp</div><div class="chigrid" id="fChi">${meta.chi.map((c) => `<button class="chibtn" data-c="${c.i}" aria-label="Tuổi ${h(c.name)}"><img src="/assets/emoji/${c.emoji}.png" alt=""><b>${h(c.name)}</b><small>${h(c.animal)}</small></button>`).join("")}</div></div>
        <div class="field" style="max-width:220px"><label for="fMonth">Tháng</label><input type="month" class="input" id="fMonth" value="${f.month}"></div>`;
      const dc = () => $$("#fChi .chibtn").forEach((b) => b.classList.toggle("on", +b.dataset.c === f.chi));
      $$("#fChi .chibtn").forEach((b) => b.onclick = () => { f.chi = +b.dataset.c; dc(); });
      $("#fMonth").onchange = (e) => f.month = e.target.value;
      dc();
    }
  };
  $$("#kind .tile").forEach((b) => b.onclick = () => { f.kind = b.dataset.k; drawKind(); });
  drawKind();
  $("#go").onclick = async () => {
    f.account = $("#fAcc").value; f.queue = $("#fQueue").checked;
    $("#go").disabled = true;
    try { const job = await api("/api/make", { method: "POST", body: f }); watchJob(job, () => {}); toast("Đã bắt đầu làm video"); drawMk(); }
    catch (e) { toast(e.message, "err"); }
    $("#go").disabled = false;
  };
  $("#batch").onclick = async () => {
    const job = await api("/api/produce", { method: "POST", body: {} });
    watchJob(job, () => {}); toast("Đã bắt đầu làm video cho tất cả tài khoản"); drawMk();
  };
  const drawMk = () => {
    const el = $("#mk");
    if (!el) return;
    const js = S.jobs.filter((j) => j.kind === "make" || j.kind === "produce").slice(0, 6);
    el.innerHTML = js.length ? js.map((j) => `<div class="job ${j.status}"><div class="job-h">${ic(j.status === "running" ? "load" : j.status === "done" ? "check" : "alert")}<b>${h(j.title)}</b></div>
      <div class="ln">${h(j.status === "error" ? j.error : j.status === "done" ? "Đã xong" : (j.lines.slice(-1)[0] || "Đang bắt đầu..."))}</div>
      ${j.status === "done" && j.result?.video_id ? `<div class="result"><video src="/api/videos/${j.result.video_id}/file" controls preload="metadata"></video><button class="btn sm" data-open="${j.result.video_id}">Mở chi tiết</button></div>` : ""}</div>`).join("")
      : `<div class="empty"><p>Chưa có video nào đang làm. Chọn loại video rồi bấm Tạo video.</p></div>`;
    $$("[data-open]", el).forEach((b) => b.onclick = () => openVideo(+b.dataset.open));
  };
  drawMk();
  S.pageTimer = setInterval(() => { if (S.jobs.some((j) => j.status === "running" && (j.kind === "make" || j.kind === "produce"))) drawMk(); }, 2000);
  route.onJob = () => drawMk();
}

// ================================================================== TÀI KHOẢN
async function pageAccounts(v) {
  const data = await api("/api/accounts");
  const accs = data.accounts;
  v.innerHTML = `
    <div class="toolbar"><p class="muted" style="margin:0">Mỗi tài khoản dùng một Chrome riêng và có thể có proxy riêng. Mật khẩu TikTok không được lưu trong phần mềm.</p>
      <div class="right">${accs.some((a) => a.logged_in) ? `<button class="btn" id="tkAll" title="Lấy tên kênh, ảnh đại diện, số follower từ TikTok">${ic("refresh")}Cập nhật từ TikTok</button>` : ""}<button class="btn primary" id="addAcc">${ic("plus")}Thêm tài khoản</button></div></div>
    <section class="panel" id="accTable"></section>`;
  const t = $("#accTable");
  if (!accs.length) {
    t.innerHTML = `<div class="empty"><h3>Chưa có tài khoản nào</h3><p>Thêm tài khoản TikTok, chọn giờ đăng và loại video. Sau đó đăng nhập một lần là phần mềm tự đăng giúp bạn.</p><button class="btn primary" id="addAcc2">${ic("plus")}Thêm tài khoản đầu tiên</button></div>`;
    $("#addAcc2").onclick = () => accountForm(null, data);
  } else {
    t.innerHTML = `<table class="table"><thead><tr><th>Tài khoản</th><th>Đăng nhập</th><th>Proxy</th><th>Giờ đăng</th><th>Nội dung</th><th>Chế độ</th><th></th></tr></thead><tbody>${accs.map((a) => {
      const pc = a.proxy_check;
      const proxyCell = a.has_proxy
        ? `<div class="cell-stack"><span class="small">${h(a.proxy_server.replace(/^https?:\/\//, ""))}</span>${pc ? (pc.ok ? pill("ok", `IP ${pc.ip}${pc.country ? " (" + pc.country + ")" : ""}`) : pill("bad", "Không kết nối được")) : `<span class="small muted">Chưa kiểm tra</span>`}<button class="link small" data-proxy="${h(a.name)}">Kiểm tra</button></div>`
        : `<div class="cell-stack"><span class="small muted">Không dùng</span>${pc?.ok ? `<span class="small muted">IP máy ${h(pc.ip)}</span>` : ""}</div>`;
      return `<tr>
        <td><div class="acc">${avatar(a.name, a.avatar_url)}<div><b>${h(a.name)}</b><span>${h(a.channel_name || "Chưa có tên kênh")}${a.tiktok?.nickname ? ` · ${h(a.tiktok.nickname)}` : ""}</span>${a.tiktok ? `<span class="tk" title="Cập nhật ${h(fmtWhen(a.tiktok.updated_at))}">${h(tkStats(a.tiktok))}</span>` : ""}</div></div></td>
        <td><div class="cell-stack">${a.device === "phone" ? pill("ok", "Đăng nhập trên điện thoại") : a.logged_in ? pill("ok", "Đã đăng nhập") : pill("ready", "Cần đăng nhập")}${a.chrome_open ? pill("due", "Chrome đang mở") : a.busy ? pill("posting", "Đang dùng") : ""}<label class="switch small"><input type="checkbox" data-en="${h(a.name)}" ${a.enabled ? "checked" : ""}><span class="tr"></span>${a.enabled ? "Đang bật" : "Đang tắt"}</label></div></td>
        <td>${proxyCell}</td>
        <td class="hours"><div class="chips">${a.golden_hours.map((x) => `<span class="chip time">${h(x)}</span>`).join("")}</div></td>
        <td><div class="cell-stack"><div class="chips">${a.content.map((c) => `<span class="chip">${h(CONTENT[c])}${c === "tuoi" ? ` ×${a.tuoi_count}` : ""}</span>`).join("")}</div><span class="small muted">${h(STYLE[a.style])}, giọng ${h(a.voice || "mặc định")}</span></div></td>
        <td><div class="cell-stack">${a.device === "phone" ? pill("due", "Đăng bằng điện thoại") : pill(a.mode === "post" ? "ok" : "planned", MODE[a.mode])}</div></td>
        <td><div class="actions">
          ${a.chrome_open ? `<button class="btn sm gold" data-close-chrome="${h(a.name)}">${ic("x")}Đóng Chrome</button>`
            : `<div class="menu-wrap"><button class="btn sm" data-open-chrome="${h(a.name)}" aria-haspopup="true" ${a.busy ? "disabled title=\"Đang đăng video\"" : ""}>${ic("chrome")}Mở Chrome${ic("down", "caret")}</button></div>`}
          <button class="btn sm" data-login="${h(a.name)}" ${a.chrome_open || a.busy ? "disabled" : ""}>${ic("key")}${a.logged_in ? "Đăng nhập lại" : "Đăng nhập"}</button>
          <button class="btn sm ghost" data-edit="${h(a.name)}" aria-label="Sửa ${h(a.name)}">${ic("edit")}Sửa</button>
        </div></td></tr>`;
    }).join("")}</tbody></table>`;
  }
  $("#addAcc").onclick = () => accountForm(null, data);
  if ($("#tkAll")) $("#tkAll").onclick = async () => {
    try { watchJob(await api("/api/accounts-profile", { method: "POST" }), () => {}); toast("Đang lấy thông tin kênh từ TikTok. Mỗi tài khoản mất khoảng 15 giây."); }
    catch (err) { toast(err.message, "err"); }
  };
  $$("[data-edit]", v).forEach((b) => b.onclick = () => accountForm(accs.find((a) => a.name === b.dataset.edit), data));
  $$("[data-login]", v).forEach((b) => b.onclick = () => loginFlow(b.dataset.login));
  $$("[data-proxy]", v).forEach((b) => b.onclick = () => proxyCheck(b.dataset.proxy, b));
  $$("[data-open-chrome]", v).forEach((b) => b.onclick = (e) => { e.stopPropagation(); chromeMenu(b); });
  $$("[data-close-chrome]", v).forEach((b) => b.onclick = async () => { await api(`/api/accounts/${b.dataset.closeChrome}/close`, { method: "POST" }); toast("Đang đóng Chrome..."); });
  $$("[data-en]", v).forEach((c) => c.onchange = async () => {
    const a = accs.find((x) => x.name === c.dataset.en);
    await api(`/api/accounts/${a.name}`, { method: "PUT", body: { ...a, enabled: c.checked } });
    toast(c.checked ? `Đã bật ${a.name}` : `Đã tắt ${a.name}`); route.reload();
  });
  if (qparam("add")) accountForm(null, data);
  route.onJob = (j) => { if (["login", "open", "profile"].includes(j.kind)) route.reload(); };
}

function chromeMenu(btn) {
  $$(".menu").forEach((m) => m.remove());
  const name = btn.dataset.openChrome;
  const m = document.createElement("div");
  m.className = "menu";
  m.setAttribute("role", "menu");
  m.innerHTML = [["studio", "TikTok Studio", "Xem bài đã đăng và bản nháp"], ["home", "Trang TikTok", "Lướt TikTok như bình thường"], ["upload", "Trang đăng video", "Tự đăng một video bằng tay"]]
    .map(([k, t, d]) => `<button role="menuitem" data-p="${k}"><b>${t}</b><span>${d}</span></button>`).join("");
  btn.parentElement.appendChild(m);
  $$("button", m).forEach((x) => x.onclick = async (e) => {
    e.stopPropagation(); m.remove();
    try {
      const job = await api(`/api/accounts/${name}/open`, { method: "POST", body: { page: x.dataset.p } });
      watchJob(job, () => {});
      toast(`Đã mở Chrome của ${name}. Đóng cửa sổ Chrome khi dùng xong, phần mềm sẽ không tự đăng lên ${name} trong lúc này.`);
      setTimeout(() => route.current === "accounts" && route.reload(), 1500);
    } catch (err) { toast(err.message, "err"); }
  });
  $("button", m).focus();
  setTimeout(() => document.addEventListener("click", () => m.remove(), { once: true }), 0);
}

function accountForm(a, data) {
  const isNew = !a;
  const n = data.accounts.length + 1;
  const f = a ? JSON.parse(JSON.stringify(a)) : { name: `kenh${n}`, enabled: true, channel_name: "", proxy: "", golden_hours: [...(data.defaults.golden_hours || ["06:45", "11:45", "19:30", "21:15"])], content: ["ngay_homnay", "tuoi"], tuoi_count: 2, voice: data.voices[0]?.id || "", style: "thay", mode: "draft", device: "pc" };
  f.device = f.device || "pc";
  const voiceOpts = (cur) => {
    const g = (gd) => data.voices.filter((x) => x.gender === gd).map((x) => `<option value="${h(x.id)}" ${x.id === cur ? "selected" : ""}>${h(x.id)} – ${h(x.desc)}</option>`).join("");
    const custom = cur && !data.voices.some((x) => x.id === cur);
    return `<optgroup label="Giọng nam">${g("male")}</optgroup><optgroup label="Giọng nữ">${g("female")}</optgroup>${custom ? `<option value="${h(cur)}" selected>Giọng riêng: ${h(cur.split(/[\\/]/).pop())}</option>` : ""}`;
  };
  const d = openDrawer(`
    <div class="drawer-h"><h2>${isNew ? "Thêm tài khoản" : `Sửa ${h(f.name)}`}</h2><button class="btn ghost x" data-close aria-label="Đóng">${ic("x")}</button></div>
    <div class="drawer-b">
      <div class="field"><label for="aName">Tên gọi trong phần mềm</label><input class="input" id="aName" value="${h(f.name)}" ${isNew ? "" : "readonly"} maxlength="24"><div class="help">${isNew ? "Chữ không dấu, số, gạch dưới. Ví dụ kenh1, tuvi_ngo. Không đổi được sau khi tạo." : "Tên gọi không đổi được vì gắn với Chrome riêng của tài khoản."}</div></div>
      <div class="field"><label for="aCh">Tên kênh TikTok</label><div class="row" style="flex-wrap:nowrap"><input class="input" id="aCh" value="${h(f.channel_name)}" placeholder="@tenkenh">${isNew ? "" : `<button class="btn" id="aTk" ${a.logged_in ? "" : "disabled title=\"Cần đăng nhập TikTok trước\""}>${ic("refresh")}Lấy từ TikTok</button>`}</div>
        <div class="help" id="aTkr">${a?.tiktok ? `Kênh ${h("@" + a.tiktok.unique_id)}${a.tiktok.nickname ? ` (${h(a.tiktok.nickname)})` : ""}: ${h(tkStats(a.tiktok))}. Cập nhật ${h(fmtWhen(a.tiktok.updated_at))}.` : "Tự điền sau khi đăng nhập TikTok. Hiện trên thẻ theo dõi ở cuối video."}</div></div>
      <div class="field"><label for="aProxy">Proxy</label><div class="row" style="flex-wrap:nowrap"><input class="input" id="aProxy" value="${h(f.proxy)}" placeholder="Để trống nếu không dùng"><button class="btn" id="aPT">${ic("globe")}Kiểm tra</button></div>
        <div class="help" id="aPTr">Dạng ip:port:user:pass, http://user:pass@ip:port hoặc ip:port. SOCKS5 chỉ dùng loại không mật khẩu.</div></div>
      <div class="field"><div class="lab">Giờ đăng mỗi ngày</div><div class="chips" id="aHours"></div>
        <div class="row" style="margin-top:6px"><input type="time" class="input sm" id="aHourIn"><button class="btn sm" id="aHourAdd">${ic("plus")}Thêm giờ</button></div>
        <div class="help">Nên để lệch 15–25 phút so với các tài khoản khác.</div></div>
      <div class="field"><div class="lab">Loại video đăng</div><div class="tiles" id="aContent">${Object.entries(CONTENT).map(([k, l]) => `<button class="tile" data-c="${k}"><b>${l}</b><span>${{ ngay_homnay: "Đăng buổi sáng và trưa", ngay_mai: "Đăng buổi tối", tuoi: "Con giáp đang được tìm nhiều" }[k]}</span></button>`).join("")}</div></div>
      <div class="field" id="aTuoiF"><label for="aTuoi">Số video tuổi mỗi ngày</label><input type="number" class="input" id="aTuoi" min="0" max="6" value="${f.tuoi_count}" style="max-width:120px"></div>
      <div class="field"><label for="aVoice">Giọng đọc</label><select class="input" id="aVoice">${voiceOpts(f.voice)}</select>
        <div class="row" style="margin-top:6px"><label class="btn sm" for="aVoiceUp">${ic("upload")}Dùng giọng riêng từ file ghi âm</label><input type="file" id="aVoiceUp" accept=".wav,.mp3,.flac,.m4a" hidden></div>
        <div class="help">File ghi âm 3–8 giây, rõ tiếng, không nhạc nền. Chỉ dùng giọng của bạn hoặc người đã đồng ý.</div></div>
      <div class="field"><div class="lab">Kiểu video</div><div class="tiles" id="aStyle"><button class="tile" data-s="thay"><b>Thầy tử vi</b><span>Ông thầy hoạt hình nhép miệng, phụ đề karaoke</span></button><button class="tile" data-s="cosmic"><b>Vũ trụ</b><span>Đồ họa vòng 12 con giáp, chữ chuyển động</span></button></div></div>
      <div class="field"><label for="aCta">Câu kêu gọi riêng cuối video</label><textarea class="input" id="aCta" rows="3" placeholder="Để trống để dùng câu chung trong Cài đặt">${h((f.cta || []).join("\n"))}</textarea><div class="help">Mỗi dòng một câu. Ví dụ: Theo dõi kênh để xem tử vi {lich} nhé!</div></div>
      <div class="field"><div class="lab">Đăng bằng</div><div class="seg" id="aDev"><button data-d="pc">Máy tính (Chrome)</button><button data-d="phone">Điện thoại Android</button></div>
        <div class="help" id="aDevHelp"></div></div>
      <div class="field" id="aModeF"><div class="lab">Khi tới giờ đăng</div><div class="seg" id="aMode"><button data-m="draft">Lưu nháp để tôi duyệt</button><button data-m="post">Đăng luôn</button></div></div>
      <label class="switch field" style="flex-direction:row"><input type="checkbox" id="aEn" ${f.enabled ? "checked" : ""}><span class="tr"></span><span>Bật tài khoản này</span></label>
    </div>
    <div class="drawer-f">${isNew ? "" : `<button class="btn ghost danger" id="aDel">${ic("trash")}Xóa tài khoản</button><button class="btn ghost" id="aOut">${ic("out")}Đăng xuất</button>`}
      <div class="right"><button class="btn" data-close>Hủy</button><button class="btn primary" id="aSave">${isNew ? "Thêm tài khoản" : "Lưu thay đổi"}</button></div></div>`);
  const drawHours = () => {
    $("#aHours").innerHTML = f.golden_hours.length ? f.golden_hours.sort().map((x) => `<span class="chip time">${h(x)}<button aria-label="Bỏ giờ ${h(x)}" data-rm="${h(x)}">×</button></span>`).join("") : `<span class="small muted">Chưa có giờ đăng nào.</span>`;
    $$("[data-rm]", d).forEach((b) => b.onclick = () => { f.golden_hours = f.golden_hours.filter((y) => y !== b.dataset.rm); drawHours(); });
  };
  const drawTiles = () => {
    $$("#aContent .tile").forEach((b) => b.classList.toggle("on", f.content.includes(b.dataset.c)));
    $$("#aStyle .tile").forEach((b) => b.classList.toggle("on", b.dataset.s === f.style));
    $$("#aMode button").forEach((b) => b.classList.toggle("on", b.dataset.m === f.mode));
    $("#aTuoiF").hidden = !f.content.includes("tuoi");
    $$("#aDev button").forEach((b) => b.classList.toggle("on", b.dataset.d === f.device));
    $("#aModeF").hidden = f.device === "phone";
    $("#aDevHelp").textContent = f.device === "phone"
      ? "Tới giờ đăng, máy tính gửi video qua Telegram sang app AppTuVi Phone, điện thoại tự đăng trong app TikTok (đăng luôn, không lưu nháp). Đăng nhập tài khoản này trong app TikTok trên điện thoại và điền ô Tên kênh dạng @tenkenh để điện thoại chuyển sang đúng tài khoản. Cài trong Cài đặt > Điện thoại Android."
      : "Máy tính mở Chrome riêng của tài khoản để đăng trên TikTok Studio.";
  };
  drawHours(); drawTiles();
  $("#aHourAdd").onclick = () => { const t = $("#aHourIn").value; if (t && !f.golden_hours.includes(t)) { f.golden_hours.push(t); drawHours(); } $("#aHourIn").value = ""; };
  $$("#aContent .tile").forEach((b) => b.onclick = () => { const c = b.dataset.c; f.content = f.content.includes(c) ? f.content.filter((x) => x !== c) : [...f.content, c]; drawTiles(); });
  $$("#aStyle .tile").forEach((b) => b.onclick = () => { f.style = b.dataset.s; drawTiles(); });
  $$("#aMode button").forEach((b) => b.onclick = () => { f.mode = b.dataset.m; drawTiles(); });
  $$("#aDev button").forEach((b) => b.onclick = () => { f.device = b.dataset.d; drawTiles(); });
  $("#aVoiceUp").onchange = async (e) => {
    const file = e.target.files[0]; if (!file) return;
    const fd = new FormData(); fd.append("file", file);
    try { const r = await api("/api/upload-voice", { method: "POST", body: fd }); f.voice = r.path; $("#aVoice").innerHTML = voiceOpts(f.voice); toast("Đã thêm giọng riêng"); }
    catch (err) { toast(err.message, "err"); }
  };
  if ($("#aTk")) $("#aTk").onclick = async () => {
    const out = $("#aTkr"); $("#aTk").disabled = true; out.textContent = "Đang mở Chrome ẩn để đọc thông tin kênh, khoảng 15 giây...";
    try {
      const job = await api(`/api/accounts/${f.name}/profile`, { method: "POST" });
      watchJob(job, (j) => {
        $("#aTk").disabled = false;
        if (j.status === "done" && j.result) {
          const tk = j.result; f.channel_name = "@" + tk.unique_id; $("#aCh").value = f.channel_name;
          out.textContent = `Kênh @${tk.unique_id}${tk.nickname ? ` (${tk.nickname})` : ""}: ${tkStats(tk)}.`;
        } else out.innerHTML = `<span style="color:var(--red)">${h(j.error || "Không lấy được thông tin.")}</span>`;
      });
    } catch (err) { $("#aTk").disabled = false; out.innerHTML = `<span style="color:var(--red)">${h(err.message)}</span>`; }
  };
  $("#aPT").onclick = async () => {
    const out = $("#aPTr"); out.textContent = "Đang kiểm tra...";
    try {
      const r = await api("/api/proxy-test", { method: "POST", body: { proxy: $("#aProxy").value } });
      out.innerHTML = r.ok ? `<span style="color:var(--jade);font-weight:600">Kết nối được.</span> IP ${h(r.ip)}${r.city ? `, ${h(r.city)}` : ""}${r.country ? ` (${h(r.country)})` : ""}${r.proxy ? "" : ". Đây là IP của máy bạn vì chưa nhập proxy."}`
        : `<span style="color:var(--red);font-weight:600">Không kết nối được.</span> ${h(r.error || "")}`;
    } catch (err) { out.innerHTML = `<span style="color:var(--red)">${h(err.message)}</span>`; }
  };
  $("#aSave").onclick = async () => {
    Object.assign(f, { name: $("#aName").value.trim(), channel_name: $("#aCh").value.trim(), proxy: $("#aProxy").value.trim(), tuoi_count: +$("#aTuoi").value, voice: $("#aVoice").value, enabled: $("#aEn").checked, cta: $("#aCta").value.split("\n").map((x) => x.trim()).filter(Boolean) });
    try {
      await api(isNew ? "/api/accounts" : `/api/accounts/${f.name}`, { method: isNew ? "POST" : "PUT", body: f });
      toast(isNew ? `Đã thêm ${f.name}` : `Đã lưu ${f.name}`);
      closeDrawer(); await refreshStatus();
      if (location.hash.includes("add=1")) location.hash = "#/accounts"; else route.reload();
      if (isNew && await confirmBox(`Đăng nhập ${f.name} ngay?`, "Phần mềm sẽ mở một cửa sổ Chrome riêng của tài khoản này để bạn đăng nhập TikTok.", "Đăng nhập")) loginFlow(f.name);
    } catch (err) { toast(err.message, "err"); }
  };
  if (!isNew) {
    $("#aDel").onclick = async () => {
      if (!await confirmBox(`Xóa ${f.name}?`, "Tài khoản sẽ bị xóa khỏi phần mềm cùng phiên đăng nhập đã lưu. Video đã làm vẫn còn.", "Xóa tài khoản", true)) return;
      await api(`/api/accounts/${f.name}?remove_profile=true`, { method: "DELETE" });
      toast(`Đã xóa ${f.name}`); closeDrawer(); refreshStatus(); route.reload();
    };
    $("#aOut").onclick = async () => {
      if (!await confirmBox(`Đăng xuất ${f.name}?`, "Phiên đăng nhập đã lưu sẽ bị xóa. Lần sau cần đăng nhập lại.", "Đăng xuất")) return;
      await api(`/api/accounts/${f.name}/logout`, { method: "POST" });
      toast(`Đã đăng xuất ${f.name}`); closeDrawer(); refreshStatus(); route.reload();
    };
  }
}

async function loginFlow(name) {
  let job;
  try { job = await api(`/api/accounts/${name}/login`, { method: "POST" }); } catch (e) { return toast(e.message, "err"); }
  const m = modal(`<div class="spinner"></div><h2>Đăng nhập ${h(name)}</h2><p>Một cửa sổ Chrome riêng của <b>${h(name)}</b> vừa mở. Hãy đăng nhập đúng tài khoản TikTok này trên cửa sổ đó (quét mã QR, điện thoại hoặc email).</p><p class="small muted" id="lgLine">Trang này sẽ tự cập nhật khi bạn đăng nhập xong.</p><div class="row"><button class="btn" id="lgCancel">Hủy</button></div>`);
  $("#lgCancel", m).onclick = async () => { await api(`/api/jobs/${job.id}/cancel`, { method: "POST" }); };
  const iv = setInterval(() => { const j = S.jobs.find((x) => x.id === job.id); if (j && $("#lgLine")) $("#lgLine").textContent = j.lines.slice(-1)[0] || "Đang mở Chrome..."; }, 1500);
  watchJob(job, (j) => {
    clearInterval(iv); closeModal();
    if (j.status === "done" && j.result) toast(`Đã đăng nhập ${name}`);
    else if (j.status === "done") toast(`Chưa đăng nhập được ${name}`, "err");
    refreshStatus(); if (["accounts", "dash"].includes(route.current)) route.reload();
  });
}

async function proxyCheck(name, btn) {
  if (btn) btn.disabled = true;
  try {
    const r = await api(`/api/accounts/${name}/proxy-test`, { method: "POST" });
    toast(r.ok ? `${name}: IP ${r.ip}${r.country ? " (" + r.country + ")" : ""}` : `${name}: proxy không kết nối được`, r.ok ? "ok" : "err");
  } catch (e) { toast(e.message, "err"); }
  await refreshStatus();
  if (["accounts", "dash"].includes(route.current)) route.reload();
}

// ================================================================== XU HƯỚNG
async function pageTrends(v) {
  const r = await api("/api/trends");
  const running = S.jobs.find((j) => j.kind === "trends" && j.status === "running");
  const aiRunning = S.jobs.find((j) => j.kind === "trends_ai" && j.status === "running");
  const head = `<div class="toolbar"><p class="muted" style="margin:0">Phần mềm đọc tiêu đề tin tức, gợi ý tìm kiếm Google và Google Trends để biết con giáp nào đang được quan tâm. Bật Agent AI Claude thì Claude còn tìm thêm trên web và gợi ý chủ đề, câu mở đầu, hashtag.</p>
    <div class="right"><button class="btn" id="scan" ${running ? "disabled" : ""}>${ic("refresh")}${running ? "Đang quét..." : "Quét miễn phí"}</button><button class="btn primary" id="scanAi" ${aiRunning ? "disabled" : ""}>${ic("spark")}${aiRunning ? "Claude đang tìm..." : "Tìm trend bằng Claude"}</button></div></div>`;
  const ai = r.ai;
  const aiPanel = ai ? `<section class="panel" style="margin-bottom:16px"><div class="panel-h"><h2>Claude thấy gì hôm nay</h2><span class="sub">${h(fmtWhen(ai.at))} · ${ai.searches} lượt tìm web · khoảng ${(ai.vnd || 0).toLocaleString("vi-VN")} đ</span></div><div class="panel-b">
      ${ai.brief.summary ? `<p style="margin:0 0 14px">${h(ai.brief.summary)}</p>` : ""}
      ${ai.brief.hot_chi.length ? `<div class="field"><div class="lab">Con giáp đang hot</div><div class="chips">${ai.brief.hot_chi.map((c) => `<span class="chip">Tuổi ${h(c)}</span>`).join("")}</div></div>` : ""}
      ${ai.brief.topics.length ? `<div class="field"><div class="lab">Chủ đề nên làm</div><ul class="headlines">${ai.brief.topics.map((t) => `<li><b>${h(t.title)}</b>${t.why ? ` – ${h(t.why)}` : ""}${t.angle ? `<br><span class="small muted">Gợi ý: ${h(t.angle)}</span>` : ""}</li>`).join("")}</ul></div>` : ""}
      ${ai.brief.hooks.length ? `<div class="field"><div class="lab">Câu mở đầu gợi ý</div><ul class="headlines">${ai.brief.hooks.map((x) => `<li>${h(x)}</li>`).join("")}</ul></div>` : ""}
      ${ai.brief.hashtags.length ? `<div class="field" style="margin:0"><div class="lab">Hashtag</div><div class="chips">${ai.brief.hashtags.map((x) => `<span class="chip">${h(x)}</span>`).join("")}</div></div>` : ""}
    </div></section>`
    : (r.has_key ? "" : `<section class="panel" style="margin-bottom:16px"><div class="panel-b"><p class="muted" style="margin:0">Muốn Claude tìm trend: vào <a href="#/settings">Cài đặt</a>, mục AI chọn Anthropic Claude, dán API key, rồi bật Agent AI Claude.</p></div></section>`);
  if (r.empty) {
    v.innerHTML = head + aiPanel + `<div class="panel empty"><h3>Chưa quét lần nào</h3><p>Bấm Quét miễn phí để xem chủ đề tử vi đang hot hôm nay. Mất khoảng 10–20 giây.</p></div>`;
  } else {
    const max = Math.max(1, ...r.chi_rank.map((x) => x.count));
    v.innerHTML = head + aiPanel + `<div class="grid2">
      <section class="panel"><div class="panel-h"><h2>Con giáp được nhắc nhiều</h2><span class="sub">Quét ${h(fmtWhen(r.scanned_at))}</span></div><div class="panel-b">
        ${r.chi_rank.length ? `<div class="bars">${r.chi_rank.map((x) => `<div class="bar"><img src="/assets/emoji/${x.emoji}.png" alt=""><b>Tuổi ${h(x.chi)}</b><div class="tr"><i style="width:${(x.count / max * 100).toFixed(0)}%"></i></div><span class="n">${x.count}</span></div>`).join("")}</div>` : `<p class="muted">Không thấy con giáp nào nổi bật. Phần mềm sẽ xoay vòng 12 con giáp.</p>`}
        ${r.suggestions.length ? `<div class="field" style="margin:20px 0 0"><div class="lab">Người dùng đang tìm</div><div class="chips">${r.suggestions.map((s) => `<span class="chip">${h(s)}</span>`).join("")}</div></div>` : ""}
      </div></section>
      <section class="panel"><div class="panel-h"><h2>Tiêu đề bài viết mới</h2><span class="sub">${r.titles.length} bài</span></div>
        ${r.titles.length ? `<ul class="headlines">${r.titles.slice(0, 25).map((t) => `<li>${h(t)}</li>`).join("")}</ul>` : `<div class="empty"><p>Không lấy được tin tức. Kiểm tra kết nối Internet.</p></div>`}</section></div>`;
  }
  $("#scan").onclick = async () => { const job = await api("/api/trends/scan", { method: "POST" }); watchJob(job, () => route.reload()); route.reload(); };
  $("#scanAi").onclick = async () => {
    try { const job = await api("/api/trends/ai", { method: "POST" }); watchJob(job, () => route.reload()); toast("Claude đang tìm trend, mất khoảng 20–60 giây"); route.reload(); }
    catch (e) { toast(e.message, "err"); }
  };
}

// ================================================================== CÀI ĐẶT
async function pageSettings(v) {
  const { settings: s, report_last: repLast, phone_state: phSt, voices, llm_models: llmModels, agent: ag, agent_usage: agU, agent_script_models: agSM, agent_trend_models: agTM } = await api("/api/settings");
  const o = JSON.parse(JSON.stringify(s));
  ["video", "tts", "llm", "trends", "schedule", "tiktok", "cta", "storage", "telegram", "phone"].forEach((k) => o[k] = o[k] || {});
  const sw = (id, on, label) => `<label class="switch"><input type="checkbox" id="${id}" ${on ? "checked" : ""}><span class="tr"></span><span>${label}</span></label>`;
  const row = (title, help, ctl) => `<div class="srow"><div class="lab"><b>${title}</b><span>${help}</span></div><div>${ctl}</div></div>`;
  const vopts = voices.map((x) => `<option value="${h(x.id)}" ${x.id === o.tts.voice ? "selected" : ""}>${h(x.id)} – ${h(x.desc)}</option>`).join("");
  const [sys, upd] = await Promise.all([api("/api/system"), api("/api/update")]);
  const ver = upd.version || {};
  const verText = ver.short ? `${ver.short}${ver.date ? ", " + fmtWhen(ver.date) : ""}${ver.subject ? ": " + ver.subject : ""}` : "Không rõ";
  const secs = [["voice", "Giọng đọc"], ["video", "Video"], ["cta", "Kêu gọi cuối video"], ["schedule", "Lịch chạy"], ["tiktok", "Đăng TikTok"], ["agent", "Agent AI Claude"], ["telegram", "Báo cáo Telegram"], ["phone", "Điện thoại Android"], ["ai", "AI viết lại câu chữ"], ["trend", "Nguồn xu hướng"], ["system", "Hệ thống"]];
  v.innerHTML = `<div class="settings"><nav class="toc">${secs.map(([k, l]) => `<a href="#/settings" data-to="${k}">${l}</a>`).join("")}</nav><div>
    <section class="panel sec" id="s-voice"><div class="panel-h"><h2>Giọng đọc</h2></div>
      ${row("Bộ đọc", "VieNeu-TTS chạy ngay trên máy, không cần Internet sau lần tải đầu.", `<select class="input" id="tEngine"><option value="vieneu">VieNeu-TTS</option><option value="silent">Không giọng (chỉ để thử)</option></select>`)}
      ${row("Chất lượng", "Bản nhẹ dành cho máy yếu, đọc nhanh hơn nhưng kém tự nhiên hơn.", `<div class="seg" id="tMode"><button data-v="v3turbo">Chuẩn</button><button data-v="v3nano">Nhẹ</button></div>`)}
      ${row("Giọng mặc định", "Dùng khi tài khoản không chọn giọng riêng.", `<select class="input" id="tVoice">${vopts}</select>`)}
    </section>
    <section class="panel sec" id="s-video"><div class="panel-h"><h2>Video</h2></div>
      ${row("Kiểu video mặc định", "Từng tài khoản có thể chọn kiểu riêng.", `<div class="seg" id="vStyle"><button data-v="thay">Thầy tử vi</button><button data-v="cosmic">Vũ trụ</button></div>`)}
      ${row("Âm lượng nhạc nền", "So với giọng đọc. Nhạc tự nhỏ lại khi thầy nói.", `<div class="range"><input type="range" id="vMusic" min="0" max="0.6" step="0.05" value="${o.video.music_gain ?? 0.25}"><output></output></div>`)}
      ${row("Hiệu ứng âm thanh", "Tiếng chuông khi sang mục, tiếng vút khi đổi câu, tiếng trống ở câu mở đầu.", `${sw("vSfx", o.video.sfx !== false, "Bật")}<div class="range" style="margin-top:10px"><input type="range" id="vSfxGain" min="0" max="1" step="0.05" value="${o.video.sfx_gain ?? 0.5}"><output></output></div>`)}
      ${row("Số luồng dựng hình", "0 là tự động theo số nhân CPU. Giảm nếu máy bị chậm khi đang làm video.", `<input type="number" class="input" id="vWorkers" min="0" max="16" value="${o.video.workers || 0}" style="max-width:120px">`)}
      ${row("Tên kênh mặc định", "Hiện trên thẻ theo dõi cuối video khi tài khoản chưa đặt tên kênh.", `<input class="input" id="cName" value="${h(o.channel_name || "")}">`)}
    </section>
    <section class="panel sec" id="s-cta"><div class="panel-h"><h2>Kêu gọi cuối video</h2></div>
      ${row("Kêu gọi theo dõi", "Cuối mỗi video, thầy nhắc người xem thả tim, chia sẻ và theo dõi kênh. Màn hình hiện thẻ kênh có nút theo dõi.", sw("cOn", o.cta.enabled !== false, "Bật"))}
      ${row("Câu thầy đọc", "Mỗi dòng một câu, mỗi video chọn ngẫu nhiên một câu để đỡ lặp. Viết {lich} để phần mềm tự thay bằng “mỗi ngày” hoặc “mỗi tháng”. Từng tài khoản có thể đặt câu riêng.", `<textarea class="input" id="cLines" rows="5">${h((o.cta.lines || []).join("\n"))}</textarea>`)}
      ${row("Chữ trên nút", "Nút đỏ trên thẻ kênh. Sau khi thầy nói, nút tự đổi thành “Đã …”.", `<input class="input" id="cBtn" maxlength="16" value="${h(o.cta.button || "THEO DÕI")}" style="max-width:220px">`)}
    </section>
    <section class="panel sec" id="s-schedule"><div class="panel-h"><h2>Lịch chạy</h2></div>
      ${row("Giờ làm video mỗi ngày", "Phần mềm tìm chủ đề hot và làm video cho mọi tài khoản vào giờ này.", `<input type="time" class="input" id="pAt" value="${h(o.schedule.produce_at || "04:30")}" style="max-width:160px">`)}
      ${row("Bỏ qua nếu trễ quá", "Máy bật muộn hơn giờ đăng bao nhiêu phút thì bỏ khung giờ đó.", `<div class="row"><input type="number" class="input" id="pWin" min="5" max="240" value="${o.schedule.window_minutes || 45}" style="max-width:110px"><span class="muted">phút</span></div>`)}
      ${row("Giờ đăng gợi ý", "Điền sẵn khi thêm tài khoản mới, cách nhau bằng dấu phẩy.", `<input class="input" id="pHours" value="${h((o.schedule.golden_hours || []).join(", "))}">`)}
    </section>
    <section class="panel sec" id="s-tiktok"><div class="panel-h"><h2>Đăng TikTok</h2></div>
      ${row("Cho phép đăng", "Tắt nếu chỉ muốn phần mềm làm video, bạn tự đăng tay.", sw("kOn", o.tiktok.enabled !== false, "Bật"))}
      ${row("Hiện cửa sổ Chrome khi đăng", "Nên bật. TikTok dễ chặn khi Chrome chạy ẩn.", sw("kShow", !o.tiktok.headless, "Bật"))}
      ${row("Gắn nhãn nội dung AI", "Video dùng giọng AI nên gắn nhãn theo quy định của TikTok.", sw("kAi", o.tiktok.ai_label !== false, "Bật"))}
      ${row("Tự xóa video đã đăng", "Cho nhẹ ổ đĩa. Chỉ xóa file video đã đăng thành công, sau số giờ bên dưới. Video chờ đăng hoặc đăng lỗi luôn được giữ. Lịch sử đăng vẫn còn.", `${sw("gDel", o.storage.delete_posted !== false, "Bật")}<div class="row" style="margin-top:10px"><span class="muted">Xóa sau</span><input type="number" class="input" id="gHours" min="0" max="720" value="${o.storage.delete_after_hours ?? 24}" style="max-width:110px"><span class="muted">giờ (0 = xóa ngay)</span></div>`)}
    </section>
    <section class="panel sec" id="s-agent"><div class="panel-h"><h2>Agent AI Claude</h2><span class="sub">Tìm trend + viết kịch bản</span></div>
      ${row("Bật agent", "Claude tự tìm trend tử vi trên web mỗi sáng rồi viết kịch bản bắt trend cho từng video. Ngày tháng, can chi vẫn do phần mềm tính, Claude chỉ viết lời. Dùng API key Claude ở mục “AI viết lại câu chữ” bên dưới.", sw("aOn", ag.enabled, "Bật") + `<div class="help" id="aKeyWarn"></div>`)}
      ${row("Model viết kịch bản", "Model càng cao viết càng hay nhưng càng đắt. Phần mềm đã tắt chế độ suy nghĩ và dùng bộ nhớ đệm (cache) để giảm tiền.", `<div class="tiles" id="aScript">${agSM.map((m) => `<button class="tile" data-m="${h(m.id)}"><em class="tag">${h(m.tag)}</em><b>${h(m.name)}</b><span>${h(m.desc)}</span></button>`).join("")}</div>`)}
      ${row("Model tìm trend", "Tìm và tóm tắt trend là việc nhẹ, nên dùng Haiku cho rẻ.", `<div class="tiles" id="aTrend">${agTM.map((m) => `<button class="tile" data-m="${h(m.id)}"><em class="tag">${h(m.tag)}</em><b>${h(m.name)}</b><span>${h(m.desc)}</span></button>`).join("")}</div>`)}
      ${row("Cho Claude tìm trên web", "Mỗi lượt tìm tốn 0,01 USD (khoảng 260 đồng). Tắt thì Claude chỉ phân tích tin tức phần mềm lấy miễn phí.", `${sw("aWeb", ag.web_search !== false, "Bật")}<div class="row" style="margin-top:10px"><span class="muted">Tối đa</span><input type="number" class="input" id="aMax" min="0" max="10" value="${ag.max_searches ?? 3}" style="max-width:90px"><span class="muted">lượt mỗi lần tìm</span></div>`)}
      ${row("Dùng lại kết quả trend", "Trong khoảng thời gian này phần mềm dùng lại trend đã tìm, không gọi Claude lại.", `<div class="row"><input type="number" class="input" id="aCache" min="1" max="72" value="${ag.trend_cache_hours ?? 12}" style="max-width:90px"><span class="muted">giờ</span></div>`)}
      ${row("Ngân sách mỗi tháng", "Tiêu tới mức này thì phần mềm tự ngừng gọi Claude và dùng kịch bản gốc, video vẫn làm bình thường. Đặt 0 nếu không muốn giới hạn.", `<div class="row"><input type="number" class="input" id="aBudget" min="0" step="0.5" value="${ag.monthly_budget_usd ?? 5}" style="max-width:110px"><span class="muted">USD</span></div>`)}
      ${row("Chi phí tháng này", "Tính từ số token thật Claude báo về.", `<div><b>${(agU.vnd || 0).toLocaleString("vi-VN")} đ</b> <span class="muted">(${String(agU.usd || 0).replace(".", ",")} USD)</span><div class="small muted">${agU.scripts || 0} kịch bản · ${agU.trends || 0} lần tìm trend · ${agU.searches || 0} lượt tìm web</div><div class="row" style="margin-top:8px"><button class="btn sm" id="aTest">${ic("refresh")}Thử API key Claude</button></div><div class="help" id="aTestR"></div></div>`)}
    </section>
    <section class="panel sec" id="s-telegram"><div class="panel-h"><h2>Báo cáo Telegram</h2><span class="sub">Báo cáo công việc mỗi ngày + tăng trưởng từng kênh</span></div>
      ${row("Cách cài (làm 1 lần)", "Mất khoảng 2 phút, không tốn tiền.", `<ol class="small" style="margin:0;padding-left:18px;line-height:1.7"><li>Mở Telegram, tìm <b>@BotFather</b>, gõ <b>/newbot</b>, đặt tên cho bot, rồi chép mã bot nó gửi lại.</li><li>Dán mã vào ô “Mã bot” bên dưới.</li><li>Mở bot vừa tạo, bấm <b>Start</b> (hoặc nhắn một tin bất kỳ).</li><li>Bấm “Tìm chat ID”, rồi “Gửi thử”, bật “Gửi báo cáo hằng ngày” và bấm Lưu cài đặt.</li></ol>`)}
      ${row("Mã bot (token)", "Chỉ lưu trên máy này, trong thư mục data, không bị đẩy lên GitHub.", `<input class="input" id="gTok" type="password" autocomplete="off" value="${h(o.telegram.bot_token || "")}" placeholder="Ví dụ 123456789:AAH...">`)}
      ${row("Chat ID", "Nơi nhận báo cáo: chính bạn, hoặc một nhóm có thêm bot vào.", `<div class="row"><input class="input" id="gChat" value="${h(o.telegram.chat_id || "")}" style="max-width:220px"><button class="btn sm" id="gFind">${ic("refresh")}Tìm chat ID</button><button class="btn sm" id="gTest">${ic("send")}Gửi thử</button></div><div class="help" id="gR"></div>`)}
      ${row("Gửi báo cáo hằng ngày", "Nội dung: số video đã làm và đã đăng của từng tài khoản, chi phí AI, lỗi cần xử lý, follower, lượt thích, lượt xem của từng kênh và tiến độ tới mục tiêu.", sw("gOn", o.telegram.enabled, "Bật"))}
      ${row("Giờ gửi", "Nên đặt sau giờ đăng cuối cùng trong ngày. Phần mềm phải đang mở thì mới gửi được.", `<input type="time" class="input" id="gAt" value="${h(o.telegram.report_at || "22:30")}" style="max-width:160px">`)}
      ${row("Cập nhật số liệu kênh trước khi gửi", "Phần mềm mở Chrome ẩn của từng tài khoản để đọc số follower mới (mỗi kênh khoảng 20 giây). Tắt thì dùng số liệu lần gần nhất.", sw("gRef", o.telegram.refresh_stats !== false, "Bật"))}
      ${row("Báo lỗi ngay", "Đăng video lỗi hoặc hết phiên đăng nhập thì nhắn ngay, không chờ tới giờ báo cáo.", sw("gErr", o.telegram.notify_errors !== false, "Bật"))}
      ${row("Mục tiêu follower mỗi kênh", "Báo cáo cho biết mỗi kênh đã đạt bao nhiêu phần trăm và còn khoảng bao nhiêu ngày nữa. Đặt 0 để ẩn.", `<input type="number" class="input" id="gGoal" min="0" step="100" value="${o.telegram.follower_goal ?? 1000}" style="max-width:130px">`)}
      ${row("Gửi ngay", repLast ? `Lần gửi gần nhất: ${h(fmtWhen(repLast))}.` : "Chưa gửi lần nào. Lưu cài đặt trước rồi bấm gửi.", `<div class="row"><button class="btn sm" id="gPrev">Xem trước</button><button class="btn sm primary" id="gNow">${ic("send")}Gửi báo cáo ngay</button></div><pre class="help" id="gPre" hidden style="white-space:pre-wrap;font:inherit;font-size:12.5px"></pre>`)}
    </section>
    <section class="panel sec" id="s-phone"><div class="panel-h"><h2>Điện thoại Android</h2><span class="sub">Điện thoại tự đăng TikTok, nói chuyện với máy tính qua Telegram</span></div>
      ${row("Cách cài (làm 1 lần)", "Cần một điện thoại Android 10 trở lên, cắm sạc và có mạng.", `<ol class="small" style="margin:0;padding-left:18px;line-height:1.7"><li>Cài bot Telegram của máy tính ở mục “Báo cáo Telegram” phía trên trước.</li><li>Trong <b>@BotFather</b>, tạo thêm một bot MỚI cho điện thoại (<b>/newbot</b>). Sau đó vào <b>/mybots</b>, chọn từng bot, <b>Bot Settings</b>, bật <b>Bot-to-Bot Communication</b> cho CẢ HAI bot.</li><li>Trên điện thoại, tải và cài app <a href="https://github.com/alohabeauty36-bot/tuvi/releases/download/android-latest/AppTuViPhone.apk" target="_blank" rel="noopener">AppTuViPhone.apk</a>. Mở app, dán mã bot điện thoại và tên bot máy tính, bật Trợ năng, rồi nhắn mã ghép đôi cho bot điện thoại.</li><li>Đăng nhập các tài khoản TikTok trong app TikTok trên điện thoại.</li><li>Nhập tên bot điện thoại bên dưới, bật lên, Lưu cài đặt, bấm “Gửi thử”. Sau đó sửa từng tài khoản: chọn “Đăng bằng: Điện thoại Android”.</li></ol>`)}
      ${row("Đăng bằng điện thoại", "Bật thì các tài khoản chọn “Điện thoại Android” sẽ được gửi video sang điện thoại khi tới giờ vàng.", sw("phOn", o.phone.enabled, "Bật"))}
      ${row("Tên bot của điện thoại", "Tên bot (không cần @) bạn tạo cho điện thoại, khác bot của máy tính.", `<div class="row"><input class="input" id="phBot" value="${h(o.phone.bot_username || "")}" placeholder="vd. AppTuViPhoneBot" style="max-width:260px"><button class="btn sm" id="phPing">${ic("send")}Gửi thử</button><button class="btn sm" id="phStats">${ic("refresh")}Đọc số liệu kênh</button></div><div class="help" id="phR"></div>`)}
      ${row("Tình trạng điện thoại", "Điện thoại báo về mỗi 30 phút.", `<div id="phState">${phSt.last_seen ? `Liên lạc lần cuối ${h(fmtWhen(phSt.last_seen))}${phSt.queue != null ? ` · ${phSt.queue} video đang chờ` : ""}${phSt.paused ? " · <b>đang tạm dừng</b>" : ""}${phSt.ai_usd != null ? ` · AI tháng này ${(+phSt.ai_usd).toFixed(3).replace(".", ",")} USD` : ""}` : `<span class="muted">Chưa nhận được tin nào từ điện thoại.</span>`}</div>`)}
    </section>
    <section class="panel sec" id="s-ai"><div class="panel-h"><h2>AI viết lại câu chữ</h2><span class="sub">Không bắt buộc</span></div>
      ${row("Nhà cung cấp", "AI viết lại lời thoại cho đa dạng, đỡ bị coi là nội dung lặp. Ngày tháng và can chi vẫn do phần mềm tính.", `<select class="input" id="lProv"><option value="none">Không dùng</option><option value="gemini">Google Gemini</option><option value="openai">OpenAI</option><option value="anthropic">Anthropic Claude</option></select>`)}
      <div class="srow" id="lModelRow"><div class="lab"><b>Model</b><span id="lModelHelp"></span></div><div id="lModelBox"></div></div>
      <div class="srow" id="lKeyRow"><div class="lab"><b>API key</b><span>Khóa chỉ lưu trên máy này, trong thư mục data, không bị đẩy lên GitHub.<span id="lKeyHelp"></span></span></div><div><input class="input" id="lKey" type="password" autocomplete="off" value="${h(o.llm.api_key || "")}" placeholder="Dán API key">
        <div class="row" style="margin-top:8px"><button class="btn sm" id="lTest">${ic("refresh")}Thử kết nối</button></div><div class="help" id="lTestR"></div></div></div>
    </section>
    <section class="panel sec" id="s-trend"><div class="panel-h"><h2>Nguồn xu hướng</h2></div>
      ${row("Quét chủ đề hot", "Đọc tin tức và gợi ý tìm kiếm để chọn con giáp làm video.", sw("rOn", o.trends.enabled !== false, "Bật"))}
      ${row("Từ khóa theo dõi", "Cách nhau bằng dấu phẩy.", `<input class="input" id="rQ" value="${h((o.trends.queries || []).join(", "))}">`)}
    </section>
    <section class="panel sec" id="s-system"><div class="panel-h"><h2>Hệ thống</h2></div>
      ${row("Tự chạy khi mở máy", sys.windows ? "Phần mềm tự mở và bật chế độ tự động mỗi khi bạn bật máy tính." : "Chỉ dùng được trên Windows.", `<label class="switch"><input type="checkbox" id="xAuto" ${sys.autostart ? "checked" : ""} ${sys.windows ? "" : "disabled"}><span class="tr"></span><span>Bật</span></label>`)}
      ${row("Phiên bản", ver.method === "git" ? "Cài bằng git, cập nhật bằng git pull." : "Cài từ file zip, cập nhật bằng cách tải bản mới từ GitHub.", `<span class="small">${h(verText)}</span>`)}
      ${row("Cập nhật", "Lấy bản mới nhất trên GitHub. Cài đặt, tài khoản, video và phiên đăng nhập được giữ nguyên.", `<div id="updBox"></div>`)}
      ${row("Tự động cập nhật", "Vài giờ kiểm tra một lần. Có bản mới thì tự tải về và khởi động lại lúc phần mềm đang rảnh. Nếu bạn tự git pull, phần mềm cũng tự chạy code mới.", `<label class="switch"><input type="checkbox" id="xUpd" ${upd.settings.auto ? "checked" : ""}><span class="tr"></span><span>Bật</span></label>`)}
      ${row("Thư mục phần mềm", "Video, nhật ký và dữ liệu nằm trong thư mục này.", `<span class="small">${h(sys.root)}</span>`)}
      ${row("Khởi động lại", "Chạy lại phần mềm với code mới nhất trong thư mục. Nếu đang làm video, đang đăng hoặc đang mở Chrome, phần mềm chờ xong việc rồi mới khởi động lại.", `<button class="btn" id="xRe">${ic("refresh")}Khởi động lại</button>`)}
      ${row("Tắt phần mềm", "Ngừng mọi việc đang chạy, kể cả chế độ tự động. Mở lại bằng file AppTuVi.bat.", `<button class="btn danger" id="xOff">${ic("power")}Tắt phần mềm</button>`)}
    </section>
    <div class="savebar" id="saveBar" hidden><span>Bạn có thay đổi chưa lưu.</span><div class="right"><button class="btn" id="sUndo">Hoàn tác</button><button class="btn primary" id="sSave">Lưu cài đặt</button></div></div>
  </div></div>`;
  const segSet = (id, val) => $$(`#${id} button`).forEach((b) => b.classList.toggle("on", b.dataset.v === val));
  $("#tEngine").value = o.tts.engine || "vieneu";
  $("#lProv").value = o.llm.provider || "none";
  const CLAUDE = llmModels || [];
  let llmModel = o.llm.model || "";
  const drawModel = () => {
    const prov = $("#lProv").value;
    $("#lModelRow").hidden = $("#lKeyRow").hidden = prov === "none";
    if (prov === "anthropic") {
      if (!CLAUDE.some((m) => m.id === llmModel)) llmModel = CLAUDE[0]?.id || "";
      $("#lModelHelp").textContent = "Viết lại lời thoại là việc nhẹ, phần mềm gọi Claude ở mức suy nghĩ thấp nên nhanh và tiết kiệm. Mỗi video tốn khoảng 1–2 xu Mỹ với Sonnet 5.5.";
      $("#lKeyHelp").innerHTML = ` Lấy key tại <a href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener">console.anthropic.com</a>.`;
      $("#lModelBox").innerHTML = `<div class="tiles" id="lModels">${CLAUDE.map((m) => `<button class="tile ${m.id === llmModel ? "on" : ""}" data-m="${h(m.id)}"><em class="tag">${h(m.tag)}</em><b>${h(m.name)}</b><span>${h(m.desc)}</span></button>`).join("")}</div>`;
      $$("#lModels .tile").forEach((b) => b.onclick = () => { llmModel = b.dataset.m; drawModel(); dirty(); });
    } else {
      if (CLAUDE.some((m) => m.id === llmModel)) llmModel = "";
      $("#lModelHelp").textContent = "Để trống để dùng model mặc định của nhà cung cấp.";
      $("#lKeyHelp").textContent = "";
      $("#lModelBox").innerHTML = `<input class="input" id="lModel" value="${h(llmModel)}">`;
      $("#lModel").oninput = (e) => { llmModel = e.target.value.trim(); dirty(); };
    }
  };
  $("#lProv").addEventListener("change", drawModel);
  $("#lTest").onclick = async () => {
    const out = $("#lTestR"); $("#lTest").disabled = true; out.textContent = "Đang gửi thử một câu ngắn...";
    try {
      const r = await api("/api/llm/test", { method: "POST", body: { provider: $("#lProv").value, model: llmModel, api_key: $("#lKey").value } });
      out.innerHTML = r.ok ? `<span style="color:var(--jade);font-weight:600">Kết nối được.</span> ${h(r.model)} trả lời sau ${String(r.seconds).replace(".", ",")} giây: “${h(r.sample)}”`
        : `<span style="color:var(--red);font-weight:600">Chưa dùng được.</span> ${h(r.error)}`;
    } catch (e) { out.innerHTML = `<span style="color:var(--red)">${h(e.message)}</span>`; }
    $("#lTest").disabled = false;
  };
  let agScript = ag.script_model, agTrend = ag.trend_model;
  const drawAg = () => {
    $$("#aScript .tile").forEach((b) => b.classList.toggle("on", b.dataset.m === agScript));
    $$("#aTrend .tile").forEach((b) => b.classList.toggle("on", b.dataset.m === agTrend));
    $("#aKeyWarn").innerHTML = $("#aOn").checked && $("#lProv").value !== "anthropic" ? `<span style="color:var(--red)">Agent cần API key Claude: ở mục bên dưới chọn “Anthropic Claude” rồi dán key.</span>` : "";
  };
  $$("#aScript .tile").forEach((b) => b.onclick = () => { agScript = b.dataset.m; drawAg(); dirty(); });
  $$("#aTrend .tile").forEach((b) => b.onclick = () => { agTrend = b.dataset.m; drawAg(); dirty(); });
  $("#aOn").addEventListener("change", () => { if ($("#aOn").checked && $("#lProv").value === "none") { $("#lProv").value = "anthropic"; drawModel(); } drawAg(); });
  $("#lProv").addEventListener("change", drawAg);
  $("#aTest").onclick = async () => {
    const out = $("#aTestR"); $("#aTest").disabled = true; out.textContent = "Đang gửi thử (dùng key đã lưu)...";
    try {
      const r = await api("/api/agent/test", { method: "POST" });
      out.innerHTML = r.ok ? `<span style="color:var(--jade);font-weight:600">Kết nối được.</span> Claude trả lời sau ${String(r.seconds).replace(".", ",")} giây: “${h(r.sample)}”`
        : `<span style="color:var(--red);font-weight:600">Chưa dùng được.</span> ${h(r.error)}`;
    } catch (e) { out.innerHTML = `<span style="color:var(--red)">${h(e.message)}</span>`; }
    $("#aTest").disabled = false;
  };
  const gOut = (ok, msg) => { $("#gR").innerHTML = ok ? `<span style="color:var(--jade);font-weight:600">${msg}</span>` : `<span style="color:var(--red);font-weight:600">Chưa được.</span> ${h(msg)}`; };
  $("#gFind").onclick = async () => {
    $("#gFind").disabled = true; $("#gR").textContent = "Đang hỏi Telegram...";
    try {
      const r = await api("/api/telegram/find-chat", { method: "POST", body: { bot_token: $("#gTok").value } });
      if (!r.ok) gOut(false, r.error);
      else if (!r.chats.length) gOut(false, `Bot ${r.bot} chưa nhận được tin nào. Mở Telegram, tìm ${r.bot}, bấm Start hoặc nhắn một tin, rồi bấm lại.`);
      else {
        $("#gChat").value = r.chats[0].id; dirty();
        $("#gR").innerHTML = `<span style="color:var(--jade);font-weight:600">Đã điền chat ID của ${h(r.chats[0].name || r.chats[0].id)}.</span>` + (r.chats.length > 1 ? ` Chọn nơi khác: ${r.chats.map((c) => `<a href="#/settings" data-cid="${h(c.id)}">${h(c.name || c.id)}</a>`).join(", ")}` : "");
        $$("#gR a[data-cid]").forEach((a) => a.onclick = (e) => { e.preventDefault(); $("#gChat").value = a.dataset.cid; dirty(); });
      }
    } catch (e) { gOut(false, e.message); }
    $("#gFind").disabled = false;
  };
  $("#gTest").onclick = async () => {
    $("#gTest").disabled = true; $("#gR").textContent = "Đang gửi...";
    try { const r = await api("/api/telegram/test", { method: "POST", body: { bot_token: $("#gTok").value, chat_id: $("#gChat").value } }); r.ok ? gOut(true, `Đã gửi. Mở Telegram xem tin từ ${h(r.bot)}.`) : gOut(false, r.error); }
    catch (e) { gOut(false, e.message); }
    $("#gTest").disabled = false;
  };
  const phOut = (ok, msg) => { $("#phR").innerHTML = ok ? `<span style="color:var(--jade);font-weight:600">${msg}</span>` : `<span style="color:var(--red);font-weight:600">Chưa được.</span> ${h(msg)}`; };
  $("#phPing").onclick = async () => {
    if ($("#saveBar").dataset.dirty) return toast("Hãy bấm Lưu cài đặt trước.", "err");
    $("#phPing").disabled = true; $("#phR").textContent = "Đang gửi sang điện thoại...";
    try {
      const r = await api("/api/phone/ping", { method: "POST" });
      r.ok ? phOut(true, `Đã gửi từ bot máy tính ${h(r.pc_bot)} (nhập tên này vào app điện thoại) kèm ${r.accounts.length} tài khoản đăng bằng điện thoại. Nếu điện thoại đang chạy, ô “Tình trạng” sẽ cập nhật trong vài giây.`) : phOut(false, r.error);
      setTimeout(async () => { try { const p = await api("/api/phone/status"); if (p.state.last_seen) $("#phState").textContent = `Liên lạc lần cuối ${fmtWhen(p.state.last_seen)}${p.state.queue != null ? ` · ${p.state.queue} video đang chờ` : ""}`; } catch (_) {} }, 8000);
    } catch (e) { phOut(false, e.message); }
    $("#phPing").disabled = false;
  };
  $("#phStats").onclick = async () => {
    try { const r = await api("/api/phone/stats", { method: "POST" }); r.ok ? phOut(true, "Đã nhờ điện thoại đọc số liệu các kênh. Mỗi kênh mất khoảng 30 giây.") : phOut(false, r.error); }
    catch (e) { phOut(false, e.message); }
  };
  $("#gPrev").onclick = async () => {
    const pre = $("#gPre"); pre.hidden = false; pre.textContent = "Đang dựng báo cáo...";
    try { const r = await api("/api/report/preview"); pre.textContent = r.text.replace(/<[^>]+>/g, ""); } catch (e) { pre.textContent = e.message; }
  };
  $("#gNow").onclick = async () => {
    if ($("#saveBar").dataset.dirty) return toast("Hãy bấm Lưu cài đặt trước.", "err");
    try { const j = await api("/api/telegram/report", { method: "POST", body: {} }); watchJob(j, () => {}); toast("Đang gửi báo cáo..."); }
    catch (e) { toast(e.message, "err"); }
  };
  segSet("tMode", o.tts.mode || "v3turbo");
  segSet("vStyle", o.video.style || "thay");
  const dirty = (e) => { if (e && e.target && e.target.id === "xAuto") return; $("#saveBar").hidden = false; $("#saveBar").dataset.dirty = "1"; };
  drawModel();
  drawAg();
  $$(".seg", v).forEach((sg) => $$("button", sg).forEach((b) => b.onclick = () => { segSet(sg.id, b.dataset.v); dirty(); }));
  $$("input,select,textarea", v).forEach((el) => { if (el.id === "xAuto" || el.id === "xUpd") return; el.addEventListener("input", dirty); el.addEventListener("change", dirty); });
  $$(".range", v).forEach((r) => { const i = $("input", r), out = $("output", r); const upd = () => out.textContent = Math.round(i.value * 100) + "%"; i.addEventListener("input", upd); upd(); });
  $$(".toc a", v).forEach((a) => a.onclick = (e) => { e.preventDefault(); $("#s-" + a.dataset.to).scrollIntoView({ behavior: "smooth" }); });
  const sec = qparam("sec");
  if (sec && $("#s-" + sec)) setTimeout(() => $("#s-" + sec).scrollIntoView(), 50);
  const segVal = (id) => $(`#${id} button.on`)?.dataset.v;
  $("#xAuto").onchange = async (e) => {
    e.stopPropagation();
    try { const r = await api("/api/system/autostart", { method: "POST", body: { enabled: e.target.checked } }); toast(r.autostart ? "Đã bật tự chạy khi mở máy" : "Đã tắt tự chạy khi mở máy"); }
    catch (err) { toast(err.message, "err"); e.target.checked = !e.target.checked; }
    $("#saveBar").hidden = !$("#saveBar").dataset.dirty;
  };
  const drawUpd = (st, msg) => {
    const box = $("#updBox");
    if (!box) return;
    const commits = st.commits || [];
    box.innerHTML = (st.behind ? `<p style="margin:0 0 8px"><b>Có ${st.behind} bản cập nhật mới</b></p><ul class="small" style="margin:0 0 10px;padding-left:18px">${commits.slice(0, 8).map((c) => `<li>${h(c.subject)} <span class="muted">(${h(fmtWhen(c.date))})</span></li>`).join("")}</ul>`
      : `<p class="small muted" style="margin:0 0 8px">${h(msg || (st.checked_at ? `Đang là bản mới nhất. Kiểm tra lần cuối ${fmtWhen(st.checked_at)}.` : "Chưa kiểm tra lần nào."))}</p>`)
      + (st.error ? `<p class="small" style="color:var(--red);margin:0 0 8px">${h(st.error)}</p>` : "")
      + `<div class="row"><button class="btn sm" id="updCheck">${ic("refresh")}Kiểm tra ngay</button>${st.behind ? `<button class="btn sm primary" id="updApply">${ic("upload")}Cập nhật ngay</button>` : ""}</div>`;
    $("#updCheck").onclick = async () => { $("#updCheck").disabled = true; drawUpd(await api("/api/update/check", { method: "POST" })); };
    if ($("#updApply")) $("#updApply").onclick = () => updateFlow();
  };
  drawUpd(upd.state || {});
  $("#xUpd").onchange = async (e) => { await api("/api/update/settings", { method: "PUT", body: { auto: e.target.checked } }); toast(e.target.checked ? "Đã bật tự động cập nhật" : "Đã tắt tự động cập nhật"); };
  $("#xRe").onclick = async () => {
    try { await api("/api/system/restart", { method: "POST" }); } catch (e) { return toast(e.message, "err"); }
    modal(`<div class="spinner"></div><h2>Đang khởi động lại</h2><p>Nếu phần mềm đang làm dở việc gì, nó sẽ làm xong rồi mới khởi động lại. Trang sẽ tự tải lại khi xong.</p>`);
    let down = false; const t0 = Date.now();
    const iv = setInterval(async () => {
      try { await fetch("/api/status", { cache: "no-store" }).then((r) => { if (!r.ok) throw 0; }); if (down || Date.now() - t0 > 900000) { clearInterval(iv); location.reload(); } }
      catch (_) { down = true; }
    }, 2000);
  };
  $("#xOff").onclick = async () => {
    if (!await confirmBox("Tắt phần mềm?", "Chế độ tự động và mọi việc đang làm sẽ dừng. Mở lại bằng file AppTuVi.bat.", "Tắt phần mềm", true)) return;
    await api("/api/system/shutdown", { method: "POST" });
    document.body.innerHTML = `<div class="empty" style="padding-top:20vh"><h3>AppTuVi đã tắt</h3><p>Bấm đúp file AppTuVi.bat để mở lại.</p></div>`;
  };
  $("#sUndo").onclick = () => route.reload();
  $("#sSave").onclick = async () => {
    const list = (x) => x.split(",").map((y) => y.trim()).filter(Boolean);
    const body = {
      channel_name: $("#cName").value,
      tts: { engine: $("#tEngine").value, mode: segVal("tMode"), voice: $("#tVoice").value },
      video: { style: segVal("vStyle"), music_gain: +$("#vMusic").value, sfx: $("#vSfx").checked, sfx_gain: +$("#vSfxGain").value, workers: +$("#vWorkers").value },
      schedule: { produce_at: $("#pAt").value, window_minutes: +$("#pWin").value, golden_hours: list($("#pHours").value) },
      tiktok: { enabled: $("#kOn").checked, headless: !$("#kShow").checked, ai_label: $("#kAi").checked },
      storage: { delete_posted: $("#gDel").checked, delete_after_hours: +$("#gHours").value },
      llm: { provider: $("#lProv").value, model: llmModel, api_key: $("#lKey").value },
      trends: { enabled: $("#rOn").checked, queries: list($("#rQ").value) },
      agent: { enabled: $("#aOn").checked, script_model: agScript, trend_model: agTrend, web_search: $("#aWeb").checked, max_searches: +$("#aMax").value, trend_cache_hours: +$("#aCache").value, monthly_budget_usd: +$("#aBudget").value },
      telegram: { enabled: $("#gOn").checked, bot_token: $("#gTok").value.trim(), chat_id: $("#gChat").value.trim(), report_at: $("#gAt").value, refresh_stats: $("#gRef").checked, notify_errors: $("#gErr").checked, follower_goal: +$("#gGoal").value },
      phone: { enabled: $("#phOn").checked, bot_username: $("#phBot").value.trim() },
      cta: { enabled: $("#cOn").checked, button: $("#cBtn").value.trim(), lines: $("#cLines").value.split("\n").map((x) => x.trim()).filter(Boolean) },
    };
    try { await api("/api/settings", { method: "PUT", body }); toast("Đã lưu cài đặt"); $("#saveBar").hidden = true; delete $("#saveBar").dataset.dirty; refreshStatus(); }
    catch (e) { toast(e.message, "err"); }
  };
}

async function updateFlow() {
  if (!await confirmBox("Cập nhật phần mềm?", "Phần mềm sẽ tải bản mới rồi tự khởi động lại. Nếu đang làm video hoặc đang đăng, nó sẽ chờ xong rồi mới cập nhật. Cài đặt và dữ liệu của bạn được giữ nguyên.", "Cập nhật ngay")) return;
  try { await api("/api/update/apply", { method: "POST" }); } catch (e) { return toast(e.message, "err"); }
  modal(`<div class="spinner"></div><h2>Đang cập nhật</h2><p>Phần mềm đang tải bản mới và khởi động lại. Nếu có thư viện mới cần cài, việc này có thể mất vài phút. Trang sẽ tự tải lại khi xong.</p>`);
  let down = false;
  const t0 = Date.now();
  const iv = setInterval(async () => {
    try { await fetch("/api/status", { cache: "no-store" }).then((r) => { if (!r.ok) throw 0; }); if (down || Date.now() - t0 > 600000) { clearInterval(iv); location.reload(); } }
    catch (_) { down = true; }
  }, 2000);
}

// ================================================================== NHẬT KÝ
async function pageLogs(v) {
  let level = "", q = "", auto = true;
  v.innerHTML = `<div class="toolbar"><div class="seg" id="lv"><button data-v="" class="on">Tất cả</button><button data-v="WARNING">Cảnh báo</button><button data-v="ERROR">Lỗi</button></div>
    <input class="input sm" id="lq" placeholder="Tìm trong nhật ký" style="width:260px">
    <div class="right"><label class="switch"><input type="checkbox" id="la" checked><span class="tr"></span><span>Tự cập nhật</span></label></div></div>
    <div class="logbox" id="lb"></div>`;
  const load = async () => {
    const r = await api(`/api/logs?lines=500&level=${level}`);
    const lines = r.lines.filter((l) => !q || l.msg.toLowerCase().includes(q));
    const lb = $("#lb");
    if (!lb) return;
    const atBottom = lb.scrollHeight - lb.scrollTop - lb.clientHeight < 40;
    lb.innerHTML = lines.length ? lines.map((l) => `<div><time>${h(l.time)}</time><span class="${l.level}">${{ INFO: "Thông tin", WARNING: "Cảnh báo", ERROR: "Lỗi" }[l.level]}</span><span class="${l.level === "INFO" ? "" : l.level}">${h(l.msg)}</span></div>`).join("") : `<div><span></span><span></span><span>Không có dòng nào.</span></div>`;
    if (atBottom) lb.scrollTop = lb.scrollHeight;
  };
  $$("#lv button").forEach((b) => b.onclick = () => { level = b.dataset.v; $$("#lv button").forEach((x) => x.classList.toggle("on", x === b)); load(); });
  $("#lq").oninput = (e) => { q = e.target.value.toLowerCase(); load(); };
  $("#la").onchange = (e) => auto = e.target.checked;
  await load();
  $("#lb").scrollTop = 1e9;
  S.pageTimer = setInterval(() => auto && load(), 4000);
}

// ------------------------------------------------------------------ khởi động
(function seal() {
  const g = $("#ticks");
  let s = "";
  for (let i = 0; i < 12; i++) {
    const a = (i * 30 - 90) * Math.PI / 180;
    s += `<line x1="${20 + 11 * Math.cos(a)}" y1="${20 + 11 * Math.sin(a)}" x2="${20 + 15 * Math.cos(a)}" y2="${20 + 15 * Math.sin(a)}" stroke="currentColor" stroke-width="${i % 3 ? 1 : 2}"/>`;
  }
  g.innerHTML = s;
})();
refreshStatus().then(route.go);
refreshJobs();
setInterval(refreshStatus, 10000);
