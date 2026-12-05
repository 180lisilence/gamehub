/**
 * arcade-app.js — 本地优先静态前端。
 * 读 catalog.json，浏览器本地完成检索/筛选/排序/相似/收藏/最近/最高分/评分/状态/存档/统计。
 * 不调用任何后端接口；数据只存本机。
 */
import {
  filterGames,
  collectCategories,
  collectTags,
  similarGames,
  recommendNext,
  summarizeStats,
  paginate,
  parseGameMessage,
  planUpdate,
  checkIntegrity,
  createStore,
  browserStorage,
  STATUS,
  PER_PAGE,
} from "./arcade-core.js";

/** 本机当前版本；更新清单版本高于它才提示更新。 */
const APP_VERSION = "1.0.0";
/** 更新清单地址（唯一允许的联网项；仅在手动检查更新时拉取）。 */
const UPDATE_MANIFEST_URL = "./latest.json";
/** Service Worker 注册路径。 */
const SW_URL = "./sw.js";
/** 导出备份文件名。 */
const BACKUP_FILE_NAME = "terminal-arcade-backup.json";

/** 更新暂存 IndexedDB 库名 / 仓库名 / 记录键。 */
const UPDATE_DB_NAME = "arcade_local";
const UPDATE_STORE = "updates";
const UPDATE_KEY = "pending";

/** 桌面壳 JS 桥等待：重试次数与每次间隔（毫秒）。 */
const BRIDGE_POLL_RETRIES = 15;
const BRIDGE_POLL_INTERVAL_MS = 100;
/** 搜索输入防抖时长（毫秒）。 */
const SEARCH_DEBOUNCE_MS = 180;

// 资源路径按模块位置推导，便于子路径部署与纯静态打包。
const SCRIPT_DIR = new URL(".", import.meta.url);
const STATIC_DIR = new URL("../", SCRIPT_DIR);
const ROOT_DIR = new URL("../../", SCRIPT_DIR);
const CATALOG_URL = new URL("catalog.json", STATIC_DIR).pathname;

const STATUS_LABEL = {
  [STATUS.TODO]: "待玩",
  [STATUS.PLAYING]: "在玩",
  [STATUS.CLEARED]: "通关",
  [STATUS.DROPPED]: "弃坑",
};

const state = {
  games: [],
  category: null,
  tag: null,
  search: "",
  sort: "",
  page: 1,
  favOnly: false,
  status: "",
};

const store = createStore(browserStorage());
const root = document.getElementById("view-root");

// 当前详情会话（事件桥接与时长统计用）。
let currentGameId = null;
let sessionStart = 0;
let sessionCompleted = false;

// 待应用的更新清单（更新通道唯一联网项）。
let pendingUpdate = null;

/** 暂存更新包走 IndexedDB，刷新/重启后仍保留；整包解压替换由桌面安装器承接。 */
const STAGED_DB = {
  db: null,
  open() {
    return new Promise((resolve, reject) => {
      if (!("indexedDB" in window)) return reject(new Error("IndexedDB 不可用"));
      const req = indexedDB.open(UPDATE_DB_NAME, 1);
      req.onupgradeneeded = () => {
        if (!req.result.objectStoreNames.contains(UPDATE_STORE)) {
          req.result.createObjectStore(UPDATE_STORE);
        }
      };
      req.onsuccess = () => { STAGED_DB.db = req.result; resolve(req.result); };
      req.onerror = () => reject(req.error);
    });
  },
  async put(value) {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(UPDATE_STORE, "readwrite");
      tx.objectStore(UPDATE_STORE).put(value, UPDATE_KEY);
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error);
    });
  },
  async get() {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const r = db.transaction(UPDATE_STORE).objectStore(UPDATE_STORE).get(UPDATE_KEY);
      r.onsuccess = () => resolve(r.result || null);
      r.onerror = () => reject(r.error);
    });
  },
  async clear() {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(UPDATE_STORE, "readwrite");
      tx.objectStore(UPDATE_STORE).delete(UPDATE_KEY);
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error);
    });
  },
};

/** 桌面壳 JS 桥可能晚于页面就绪注入；短轮询等待，仍无桥再按浏览器环境降级。 */
async function getBridgeApi() {
  if (window.pywebview && window.pywebview.api) return window.pywebview.api;
  for (let i = 0; i < BRIDGE_POLL_RETRIES; i += 1) {
    await new Promise((r) => setTimeout(r, BRIDGE_POLL_INTERVAL_MS));
    if (window.pywebview && window.pywebview.api) return window.pywebview.api;
  }
  return null;
}

const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));

/** 防抖：搜索输入等高频事件合并到一次渲染。 */
function debounce(fn, waitMs = SEARCH_DEBOUNCE_MS) {
  let timer = null;
  return (...args) => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => fn(...args), waitMs);
  };
}

const gameUrl = (g) => new URL(`games/${encodeURIComponent(g.folder)}/${g.entry}`, ROOT_DIR).pathname;

function currentRecent() {
  const map = {};
  for (const rec of store.recentEntries()) map[rec.id] = rec;
  return map;
}

function filteredGames() {
  let list = filterGames(state.games, {
    category: state.category,
    tag: state.tag,
    search: state.search,
    sort: state.sort,
    recent: currentRecent(),
  });
  if (state.favOnly) list = list.filter((g) => store.isFav(g.id));
  if (state.status) list = list.filter((g) => store.getStatus(g.id) === state.status);
  return list;
}

function formatDuration(ms) {
  const minutes = Math.round(ms / 60000);
  return minutes >= 60 ? `${Math.floor(minutes / 60)}h ${minutes % 60}m` : `${minutes}m`;
}

function formatSize(bytes) {
  const n = Number(bytes) || 0;
  if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

/** 计算 ArrayBuffer 的 SHA-256 小写十六进制摘要（更新包完整性校验）。 */
async function sha256Hex(buffer) {
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/* ------------------------------ 列表视图 ------------------------------ */

function renderList() {
  const all = state.games;
  const categories = collectCategories(all);
  const tags = collectTags(all);

  const list = filteredGames();
  const page = paginate(list, state.page, PER_PAGE);
  const recent = store.recentEntries();
  const recentById = Object.fromEntries(recent.map((r) => [r.id, r]));
  const summary = summarizeStats(store.snapshot());
  const nextUp = recommendNext(all, store.snapshot(), 6);
  const achievements = store.evaluateAchievements();
  const unlockedCount = achievements.filter((a) => a.unlocked).length;

  const catBar = categories
    .map((c) => `<button type="button" class="filter-tag ${state.category === c ? "active" : ""}"
      data-category="${esc(c)}">${esc(c)}</button>`)
    .join("");

  const tagBar = tags
    .map((t) => `<button type="button" class="filter-tag tag ${state.tag === t ? "active" : ""}"
      data-tag="${esc(t)}"># ${esc(t)}</button>`)
    .join("");

  const statusOptions = ["", ...Object.values(STATUS)]
    .map((s) => `<option value="${s}" ${state.status === s ? "selected" : ""}>${s ? STATUS_LABEL[s] : "全部状态"}</option>`)
    .join("");

  const featured = all.filter((g) => g.featured);
  const featuredHtml = featured.length
    ? `<section class="section"><h2 class="section-title">// FEATURED — 推荐游戏</h2>
      <div class="game-grid">${featured.map(cardHtml).join("")}</div></section>`
    : "";

  const rows = page.items
    .map((g, i) => {
      const rec = recentById[g.id];
      const fav = store.isFav(g.id);
      const best = store.highScore(g.id);
      const status = store.getStatus(g.id);
      return `<div class="list-row">
        <span class="row-num">[${String(i + (page.page - 1) * PER_PAGE + 1).padStart(2, "0")}]</span>
        <a href="#/play/${esc(g.id)}" class="row-link">${esc(g.title)}${g.type === "exe" ? ' <span style="color:#ffb000;">[EXE]</span>' : ""}${g.placeholder ? ' <span style="color:#888;">[占位演示]</span>' : ""}</a>
        <button type="button" class="fav-btn ${fav ? "on" : ""}" data-fav="${esc(g.id)}" aria-label="收藏 ${esc(g.title)}" title="收藏">${fav ? "★" : "☆"}</button>
        <span class="row-plays">▶ ${rec ? rec.plays : 0}</span>
        ${best.score > 0 ? `<span class="row-rating">🏆 ${best.score}</span>` : `<span class="row-rating">★ ${g.rating}</span>`}
        <span class="row-age">[${esc(STATUS_LABEL[status])}]</span>
        <span class="row-cats">${(g.categories || []).map((c) => `<span class="cat">${esc(c)}</span>`).join("")}</span>
      </div>`;
    })
    .join("");

  const recentChips = recent.length
    ? `<nav class="filter-bar"><span class="filter-label">[RECENT]</span>${recent
        .map((r) => {
          const g = all.find((x) => x.id === r.id);
          return g ? `<a href="#/play/${esc(g.id)}" class="filter-tag"># ${esc(g.title)}</a>` : "";
        })
        .join("")}</nav>`
    : "";

  const nextUpHtml = nextUp.length
    ? `<section class="section"><h2 class="section-title">// NEXT UP — 下一款玩什么</h2>
      <div class="game-grid">${nextUp.map(cardHtml).join("")}</div></section>`
    : "";

  const statsHtml = `<section class="section text-block">
    <h2 class="section-title">// LOCAL STATS — 本机统计</h2>
    <p>已玩 ${summary.gamesPlayed} 款 · ${summary.sessions} 场 · 累计 ${formatDuration(summary.durationMs)} · 通关 ${summary.completed} · 收藏 ${summary.favorites}</p>
    <p>成就 ${unlockedCount}/${achievements.length}：${achievements.map((a) => `<span class="cat ${a.unlocked ? "" : "dim"}">${a.unlocked ? "✓" : "☆"} ${esc(a.name)}</span>`).join(" · ")}</p>
    <p>
      <button type="button" class="search-btn" id="export-btn">导出备份 JSON</button>
      <button type="button" class="search-btn" id="import-btn">导入备份</button>
      <input type="file" id="import-file" accept="application/json" hidden>
    </p>
    <p class="update-row">
      <button type="button" class="search-btn" id="check-update">检查更新</button>
      <button type="button" class="search-btn" id="apply-update" hidden>下载并暂存</button>
      <span id="update-status" class="cat">当前版本 ${esc(APP_VERSION)} · 未检查</span>
    </p>
  </section>`;

  const pagination = page.totalPages > 1
    ? `<nav class="pagination">${Array.from({ length: page.totalPages }, (_, n) => n + 1)
        .map((p) => `<button type="button" class="pg ${p === page.page ? "active" : ""}" data-page="${p}">${p}</button>`)
        .join("")}</nav>`
    : "";

  root.innerHTML = `
    <section class="boot">
      <p class="boot-line">$ INITIALIZING TERMINAL ARCADE ... OK</p>
      <p class="boot-line">$ LOADING ${all.length} GAMES ... OK</p>
    </section>

    <nav class="filter-bar">
      <span class="filter-label">[CATEGORY]</span>
      <button type="button" class="filter-tag ${!state.category ? "active" : ""}" data-category="">ALL (${all.length})</button>
      ${catBar}
    </nav>
    ${tags.length ? `<nav class="filter-bar tag-bar"><span class="filter-label">[TAG]</span>${tagBar}</nav>` : ""}

    <form class="search-form" id="search-form">
      <label class="search-label">$ SEARCH:</label>
      <input type="text" id="search-input" class="search-input" value="${esc(state.search)}" placeholder="输入游戏名..." aria-label="搜索游戏">
      <select id="sort-select" class="search-input sort-select" aria-label="排序方式">
        <option value="" ${state.sort === "" ? "selected" : ""}>默认排序</option>
        <option value="popular" ${state.sort === "popular" ? "selected" : ""}>最热</option>
        <option value="recent" ${state.sort === "recent" ? "selected" : ""}>最近游玩</option>
      </select>
      <select id="status-select" class="search-input sort-select" aria-label="按状态筛选">${statusOptions}</select>
      <label class="search-label"><input type="checkbox" id="fav-only" ${state.favOnly ? "checked" : ""}> 只看收藏</label>
      <button type="submit" class="search-btn">RUN</button>
    </form>

    ${recentChips}
    ${featuredHtml}
    ${nextUpHtml}

    <section class="section">
      <h2 class="section-title">// GAME LIST</h2>
      ${rows ? `<div class="game-list">${rows}</div>${pagination}` : '<p class="empty">-- NO GAMES FOUND. TRY ANOTHER FILTER. --</p>'}
    </section>
    ${statsHtml}`;

  bindListEvents();
}

function cardHtml(g) {
  const thumb = g.has_thumbnail
    ? `<img class="card-thumb" src="${new URL(`games/${encodeURIComponent(g.folder)}/${esc(g.thumbnail)}`, ROOT_DIR).pathname}" alt="${esc(g.title)}" loading="lazy" decoding="async">`
    : g.cover
      ? `<img class="card-thumb" src="${new URL(g.cover, STATIC_DIR).pathname}" alt="${esc(g.title)}" loading="lazy" decoding="async">`
      : `<div class="card-thumb thumb-placeholder">[ ${esc(g.title.slice(0, 8))} ]</div>`;
  return `<a href="#/play/${esc(g.id)}" class="game-card featured">
    ${thumb}
    <div class="card-line">$ RUN ${esc(g.id)}</div>
    <div class="card-title">${esc(g.title)}</div>
    <div class="card-meta">
      <span class="rating">★ ${g.rating}</span>
      <span class="age">[${esc(g.age_rating)}]</span>
    </div>
    <div class="card-desc">${esc(g.description)}</div>
  </a>`;
}

function bindListEvents() {
  const searchInput = document.getElementById("search-input");
  const syncFilters = () => {
    state.search = searchInput.value.trim();
    state.sort = document.getElementById("sort-select").value;
    state.status = document.getElementById("status-select").value;
    state.favOnly = document.getElementById("fav-only").checked;
    state.page = 1;
  };

  document.getElementById("search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    syncFilters();
    renderList();
  });

  // 搜索输入防抖即时过滤；重渲染后把焦点还给输入框并维持光标末尾。
  searchInput.addEventListener("input", debounce(() => {
    syncFilters();
    renderList();
    const next = document.getElementById("search-input");
    if (next) {
      next.focus();
      next.setSelectionRange(next.value.length, next.value.length);
    }
  }));
  document.getElementById("sort-select").addEventListener("change", () => { syncFilters(); renderList(); });
  document.getElementById("status-select").addEventListener("change", () => { syncFilters(); renderList(); });
  document.getElementById("fav-only").addEventListener("change", () => { syncFilters(); renderList(); });

  root.querySelectorAll("[data-category]").forEach((btn) =>
    btn.addEventListener("click", () => { state.category = btn.dataset.category || null; state.page = 1; renderList(); })
  );
  root.querySelectorAll("[data-tag]").forEach((btn) =>
    btn.addEventListener("click", () => { state.tag = btn.dataset.tag || null; state.page = 1; renderList(); })
  );
  root.querySelectorAll("[data-page]").forEach((btn) =>
    btn.addEventListener("click", () => { state.page = Number(btn.dataset.page); renderList(); })
  );
  root.querySelectorAll("[data-fav]").forEach((btn) =>
    btn.addEventListener("click", () => { store.toggleFav(btn.dataset.fav); renderList(); })
  );

  document.getElementById("export-btn").addEventListener("click", exportBackup);
  document.getElementById("import-btn").addEventListener("click", () => document.getElementById("import-file").click());
  document.getElementById("import-file").addEventListener("change", importBackup);
  document.getElementById("check-update").addEventListener("click", checkForUpdate);
  document.getElementById("apply-update").addEventListener("click", applyUpdate);
}

/* ------------------------------ 更新通道 ------------------------------ */

async function checkForUpdate() {
  const statusEl = document.getElementById("update-status");
  const applyBtn = document.getElementById("apply-update");
  if (!statusEl) return;
  statusEl.textContent = "检查中...";
  applyBtn.hidden = true;

  let manifest;
  try {
    const res = await fetch(UPDATE_MANIFEST_URL, { cache: "no-cache" });
    if (!res.ok) throw new Error(`清单 ${res.status}`);
    manifest = await res.json();
  } catch (err) {
    statusEl.textContent = "无更新清单（离线或未配置）";
    return;
  }

  const plan = planUpdate(APP_VERSION, manifest);
  if (plan.status === "invalid") {
    statusEl.textContent = "更新清单非法：" + plan.errors.join("；");
    return;
  }
  if (plan.status === "up-to-date") {
    statusEl.textContent = `已是最新 ${APP_VERSION}`;
    return;
  }
  pendingUpdate = plan.manifest;
  const notes = pendingUpdate.notes ? ` · ${esc(pendingUpdate.notes)}` : "";
  statusEl.innerHTML = `发现新版本 ${esc(pendingUpdate.version)}（${formatSize(pendingUpdate.size)}）${notes}`;
  applyBtn.hidden = false;
}

async function applyUpdate() {
  if (!pendingUpdate) return;
  const statusEl = document.getElementById("update-status");
  const applyBtn = document.getElementById("apply-update");
  applyBtn.hidden = true;
  statusEl.textContent = "下载并校验中...";
  try {
    const res = await fetch(pendingUpdate.url);
    if (!res.ok) throw new Error(`下载 ${res.status}`);
    const buf = await res.arrayBuffer();
    const actualHash = await sha256Hex(buf);
    const integrity = checkIntegrity(pendingUpdate, { size: buf.byteLength, sha256Hex: actualHash });
    if (!integrity.ok) {
      pendingUpdate = null;
      statusEl.textContent = "完整性校验失败，已丢弃更新：" + integrity.errors.join("；");
      return;
    }
    // 校验通过后持久化暂存到 IndexedDB，刷新/重启不丢；整包解压替换由桌面安装器承接，
    // 旧版壳缓存由 Service Worker 保留用于回滚。浏览器沙箱不就地替换自身资源。
    await STAGED_DB.put({ manifest: pendingUpdate, blob: buf, at: Date.now() });
    statusEl.textContent = `更新 v${esc(pendingUpdate.version)} 已校验暂存，等待安装器落地；旧版本保留可回滚`;
  } catch (err) {
    statusEl.textContent = "下载失败：" + esc(err.message);
    applyBtn.hidden = false;
  }
}

function exportBackup() {
  const payload = store.exportData();
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = BACKUP_FILE_NAME;
  a.click();
  URL.revokeObjectURL(url);
}

async function importBackup(e) {
  const file = e.target.files && e.target.files[0];
  if (!file) return;
  try {
    const payload = JSON.parse(await file.text());
    if (store.importData(payload)) renderList();
    else alert("备份文件版本不匹配，未导入。");
  } catch {
    alert("备份文件解析失败，未导入。");
  }
  e.target.value = "";
}

/* ------------------------------ 详情视图 ------------------------------ */

/** 把虚拟按键转发到游戏 iframe（同源壳内），触发游戏内 keydown/keyup。 */
function dispatchGameKey(frame, key, type) {
  if (!frame || !frame.contentWindow) return;
  const code = key === " " ? "Space" : key;
  const ev = new KeyboardEvent(type, { key, code, bubbles: true, cancelable: true });
  frame.contentWindow.dispatchEvent(ev);
}

/** 离开/关页/切后台前，向游戏索要最新存档再结算当前场次。幂等。 */
function finalizeSession() {
  if (!currentGameId) return;
  const frame = document.getElementById("game-frame");
  if (frame && frame.contentWindow) {
    frame.contentWindow.postMessage({ type: "arcade:save-request", gameId: currentGameId }, window.location.origin);
  }
  if (!sessionCompleted) {
    store.recordSession(currentGameId, {
      durationMs: Math.max(0, Date.now() - sessionStart),
      completed: false,
    });
  }
  currentGameId = null;
}

function renderDetail(id) {
  const game = state.games.find((g) => g.id === id);
  if (!game) {
    root.innerHTML = `<p class="empty">-- GAME NOT FOUND. -- <a href="#/" class="cmd">返回列表</a></p>`;
    return;
  }

  finalizeSession();
  store.recordPlay(id);
  currentGameId = id;
  sessionStart = Date.now();
  sessionCompleted = false;

  const best = store.highScore(id);
  const myRating = store.getRating(id);
  const status = store.getStatus(id);
  const similar = similarGames(game, state.games, 6);
  const save = store.getSave(id);

  let body;
  if (game.type === "exe") {
    const launchable = !game.placeholder;
    body = `<div class="game-frame-wrap" style="display:flex;align-items:center;justify-content:center;min-height:420px;">
      <div style="text-align:center;color:#5a9a5a;font-family:monospace;padding:40px;">
        <p>$ 该游戏为本地 EXE 程序，需在桌面客户端中启动。</p>
        ${game.placeholder ? "<p style='margin-top:10px;'>!! 占位演示：未附带可执行文件。</p>" : ""}
        <button type="button" id="launch-exe" class="search-btn" ${launchable ? "" : "disabled"} aria-label="启动本地 EXE 游戏">▶ 启动 EXE</button>
      </div></div>`;
  } else {
    body = `<div class="game-frame-wrap">
      <iframe id="game-frame" class="game-frame" allowfullscreen
        sandbox="allow-scripts allow-same-origin allow-pointer-lock" title="${esc(game.title)}"></iframe>
      <div class="dpad" role="group" aria-label="虚拟方向键与动作键">
        <button type="button" class="dpad-btn dpad-up" data-key="ArrowUp" aria-label="方向上">↑</button>
        <button type="button" class="dpad-btn dpad-left" data-key="ArrowLeft" aria-label="方向左">←</button>
        <button type="button" class="dpad-btn dpad-down" data-key="ArrowDown" aria-label="方向下">↓</button>
        <button type="button" class="dpad-btn dpad-right" data-key="ArrowRight" aria-label="方向右">→</button>
        <button type="button" class="dpad-btn dpad-action" data-key="Enter" aria-label="确认">A</button>
        <button type="button" class="dpad-btn dpad-action" data-key=" " aria-label="跳跃">B</button>
      </div>
    </div>`;
  }

  const ratingStars = [1, 2, 3, 4, 5]
    .map((n) => `<button type="button" class="fav-btn ${n <= myRating ? "on" : ""}" data-rate="${n}" aria-label="评 ${n} 星">${n <= myRating ? "★" : "☆"}</button>`)
    .join("");

  const statusSelect = `<select id="status-select" class="search-input sort-select" aria-label="游戏状态">
    ${Object.entries(STATUS_LABEL).map(([v, label]) => `<option value="${v}" ${status === v ? "selected" : ""}>${label}</option>`).join("")}
  </select>`;

  const similarHtml = similar.length
    ? `<section class="section"><h2 class="section-title">// SIMILAR — 相似游戏</h2>
      <div class="game-grid">${similar.map(cardHtml).join("")}</div></section>`
    : "";

  root.innerHTML = `
    <div class="play-header">
      <p class="prompt-line"><span class="user">root@terminal</span>:<span class="path">~/arcade</span>$ <span class="cmd">RUN ${esc(game.id)}</span></p>
      <h1 class="play-title">${esc(game.title)}</h1>
      <p class="play-meta">
        <span class="rating">★ ${game.rating}</span>
        <span class="age">[${esc(game.age_rating)}]</span>
        <span class="plays">▶ ${store.getRecord(id).plays} 次本机游玩</span>
        ${best.score > 0 ? `<span class="rating">🏆 本机最佳 ${best.score}</span>` : ""}
        ${(game.categories || []).map((c) => `<span class="cat">${esc(c)}</span>`).join("")}
      </p>
      <p class="play-desc">${esc(game.description)}</p>
      <p class="play-meta">
        <span>我的评分：</span>${ratingStars}
        <span>状态：</span>${statusSelect}
        ${save ? `<span class="cat">已存进度</span>` : ""}
      </p>
      <button type="button" class="back-btn" id="back-btn">← EXIT / 返回列表</button>
    </div>
    ${body}
    ${similarHtml}
    <p class="play-back"><a href="#/" class="cmd">← EXIT / 返回列表</a></p>`;

  document.getElementById("back-btn").addEventListener("click", () => { location.hash = "#/"; });
  root.querySelectorAll("[data-rate]").forEach((btn) =>
    btn.addEventListener("click", () => { store.setRating(id, Number(btn.dataset.rate)); renderDetail(id); })
  );
  document.getElementById("status-select").addEventListener("change", (e) => {
    store.setStatus(id, e.target.value);
  });

  // 桌面壳 EXE 拉起：经 pywebview JS 桥调用本机能力；浏览器环境无桥则提示。
  const launchBtn = document.getElementById("launch-exe");
  if (launchBtn) {
    launchBtn.addEventListener("click", async () => {
      const api = await getBridgeApi();
      if (!api || typeof api.launch_exe !== "function") {
        alert("请在桌面客户端中启动该游戏。");
        return;
      }
      try {
        const res = await api.launch_exe(game.folder, game.exe);
        if (res && res.status !== "ok") alert(res.detail || "启动失败");
      } catch (err) {
        alert("启动失败：" + esc(err.message || err));
      }
    });
  }

  // 先挂加载监听再设 src，避免 iframe 已加载完才监听、错过存档恢复时机。
  const frame = document.getElementById("game-frame");
  if (frame) {
    const sendLoad = () => {
      if (save) {
        frame.contentWindow.postMessage({ type: "arcade:load", gameId: id, state: save.state }, window.location.origin);
      }
    };
    if (frame.contentDocument && frame.contentDocument.readyState === "complete") sendLoad();
    else frame.addEventListener("load", sendLoad);
    frame.src = gameUrl(game);
  }

  // 虚拟方向键 / 动作键转发到 iframe。
  root.querySelectorAll(".dpad-btn").forEach((btn) => {
    const key = btn.dataset.key;
    const down = (e) => { e.preventDefault(); dispatchGameKey(frame, key, "keydown"); };
    const up = (e) => { e.preventDefault(); dispatchGameKey(frame, key, "keyup"); };
    btn.addEventListener("pointerdown", down);
    btn.addEventListener("pointerup", up);
    btn.addEventListener("pointerleave", up);
    btn.addEventListener("click", (e) => e.preventDefault());
  });
}

/* ------------------------------ 事件桥接 ------------------------------ */

window.addEventListener("message", (event) => {
  // 仅接受同源游戏 iframe 的消息，拒绝任意嵌入方 / 第三方页面伪造的 postMessage。
  if (event.origin !== window.location.origin) return;
  if (!currentGameId) return;
  const msg = parseGameMessage(event.data, currentGameId);
  if (!msg) return;

  if (msg.type === "arcade:score") {
    store.recordScore(currentGameId, msg.score, msg.won);
  } else if (msg.type === "arcade:gameover") {
    store.recordScore(currentGameId, msg.score, msg.won);
    store.recordSession(currentGameId, {
      durationMs: Math.max(0, Date.now() - sessionStart),
      completed: msg.won,
    });
    sessionCompleted = true;
  } else if (msg.type === "arcade:save") {
    store.setSave(currentGameId, msg.state);
    event.source?.postMessage({ type: "arcade:save-ok", gameId: currentGameId }, window.location.origin);
  }
});

/* ------------------------------ 路由与启动 ------------------------------ */

function route() {
  const hash = location.hash || "#/";
  const match = hash.match(/^#\/play\/([^/]+)/);
  if (match) renderDetail(decodeURIComponent(match[1]));
  else { finalizeSession(); renderList(); }
}

async function boot() {
  try {
    const res = await fetch(CATALOG_URL, { cache: "no-cache" });
    if (!res.ok) throw new Error(`catalog ${res.status}`);
    const catalog = await res.json();
    state.games = catalog.games || [];
  } catch (err) {
    root.innerHTML = `<p class="empty">-- 目录清单加载失败：${esc(err.message)} --</p>`;
    return;
  }
  route();
  window.addEventListener("hashchange", route);

  // 关页/刷新/切后台时兜底结算当前场次，避免中途退出的场次丢失。
  window.addEventListener("pagehide", finalizeSession);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") finalizeSession();
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register(SW_URL).catch(() => {});
  }

  // 申请本机持久化，降低收藏/最高分/存档被浏览器回收的概率（尽力而为）。
  if (navigator.storage && typeof navigator.storage.persist === "function") {
    navigator.storage.persist().catch(() => {});
  }

  refreshStagedUpdateStatus();
}

/** 启动后回显已暂存、待安装器落地的更新包。 */
async function refreshStagedUpdateStatus() {
  const statusEl = document.getElementById("update-status");
  if (!statusEl) return;
  try {
    const staged = await STAGED_DB.get();
    if (staged && staged.manifest) {
      statusEl.textContent = `已有待安装更新 v${esc(staged.manifest.version)}（已校验暂存）`;
    }
  } catch {
    /* 持久存储不可用时保持默认文案 */
  }
}

boot();
