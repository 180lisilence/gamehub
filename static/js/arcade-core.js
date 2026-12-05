/**
 * arcade-core.js — 本地优先纯内核（浏览器 / Node 共用，无 DOM 依赖）。
 *
 * 与 Python 端 `core/kernel.py` 保持同一套规则：分类/标签/关键字过滤、
 * 默认/最热/最近排序、分类与标签聚合、标签分类重合度相似推荐、分页切片。
 * 收藏、最近游玩、最高分、评分、状态、存档、成就、场次统计全部通过可注入的
 * 存储后端持久化（浏览器 localStorage，测试用内存后端）；不依赖任何后端接口。
 */

/** 排序白名单；未识别值走原始顺序。 */
export const SORT_POPULAR = "popular";
export const SORT_RECENT = "recent";

/** 每页默认条数；前端分页与 Python 内核保持同一默认值。 */
export const PER_PAGE = 12;

/** 本地数据导出/导入的 schema 版本；不兼容升级时整体换键并做迁移。 */
export const DATA_SCHEMA = "arcade-local/v1";

/** 游戏状态枚举。 */
export const STATUS = {
  TODO: "todo",
  PLAYING: "playing",
  CLEARED: "cleared",
  DROPPED: "dropped",
};
const STATUSES = new Set(Object.values(STATUS));

/** 本地存储键名（带版本号）。 */
const FAV_KEY = "arcade_fav:v1";
const RECENT_KEY = "arcade_recent:v1";
const HIGH_KEY = "arcade_high:v1";
const RATE_KEY = "arcade_rate:v1";
const STATUS_KEY = "arcade_status:v1";
const SAVE_KEY = "arcade_save:v1";
const SESSION_KEY = "arcade_session:v1";
const ACH_KEY = "arcade_ach:v1";

const STORE_KEYS = [FAV_KEY, RECENT_KEY, HIGH_KEY, RATE_KEY, STATUS_KEY, SAVE_KEY, SESSION_KEY, ACH_KEY];

/** 可识别的游戏事件消息类型（父页面 ↔ iframe 本地闭环，不经服务器）。 */
export const MESSAGE_TYPES = [
  "arcade:ready",
  "arcade:start",
  "arcade:heartbeat",
  "arcade:score",
  "arcade:gameover",
  "arcade:save",
];

/* ------------------------------- 检索内核 ------------------------------- */

function matchesSearch(game, keyword) {
  const kw = String(keyword || "").toLowerCase();
  if (!kw) return true;
  if (game.title && game.title.toLowerCase().includes(kw)) return true;
  if (game.description && game.description.toLowerCase().includes(kw)) return true;
  return (game.tags || []).some((t) => String(t).toLowerCase().includes(kw));
}

/**
 * 按分类 / 标签 / 关键字过滤并排序，返回新数组。
 * @param {Array} games 目录条目
 * @param {{category?:string, tag?:string, search?:string, sort?:string, recent?:Object}} opts
 */
export function filterGames(games, opts = {}) {
  let result = games.slice();
  if (opts.category) result = result.filter((g) => (g.categories || []).includes(opts.category));
  if (opts.tag) result = result.filter((g) => (g.tags || []).includes(opts.tag));
  result = result.filter((g) => matchesSearch(g, opts.search));

  const recent = opts.recent || {};
  if (opts.sort === SORT_POPULAR) {
    result.sort((a, b) => {
      const pa = (recent[a.id] && recent[a.id].plays) || 0;
      const pb = (recent[b.id] && recent[b.id].plays) || 0;
      if (pb !== pa) return pb - pa;
      if (b.rating !== a.rating) return b.rating - a.rating;
      return a.title.localeCompare(b.title, "zh-Hans-CN");
    });
  } else if (opts.sort === SORT_RECENT) {
    result.sort((a, b) => {
      const ta = (recent[a.id] && recent[a.id].at) || 0;
      const tb = (recent[b.id] && recent[b.id].at) || 0;
      return tb - ta;
    });
  }
  return result;
}

/** 聚合分类，按出现次数降序、同名升序。 */
export function collectCategories(games) {
  return collectCounts(games, "categories");
}

/** 聚合标签，按出现次数降序、同名升序。 */
export function collectTags(games) {
  return collectCounts(games, "tags");
}

function collectCounts(games, field) {
  const counts = new Map();
  for (const g of games) {
    for (const item of g[field] || []) {
      counts.set(item, (counts.get(item) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .sort((a, b) => (b[1] - a[1]) || a[0].localeCompare(b[0], "zh-Hans-CN"))
    .map(([name]) => name);
}

/** 标签/分类重合度：分类重合权重 2，标签重合权重 1；排除自身与占位演示。 */
function similarityScore(target, other) {
  const cats = new Set(target.categories || []);
  const tags = new Set(target.tags || []);
  let score = 0;
  for (const c of other.categories || []) if (cats.has(c)) score += 2;
  for (const t of other.tags || []) if (tags.has(t)) score += 1;
  return score;
}

/** 推荐相似游戏。 */
export function similarGames(target, games, limit = 6) {
  return games
    .filter((g) => g.id !== target.id && !g.placeholder)
    .map((g) => ({ score: similarityScore(target, g), game: g }))
    .filter((x) => x.score > 0)
    .sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      if (b.game.rating !== a.game.rating) return b.game.rating - a.game.rating;
      return a.game.title.localeCompare(b.game.title, "zh-Hans-CN");
    })
    .slice(0, limit)
    .map((x) => x.game);
}

/** 分页切片；页码越界收敛到合法区间。 */
export function paginate(items, page, perPage = PER_PAGE) {
  const total = items.length;
  const totalPages = total > 0 ? Math.ceil(total / perPage) : 1;
  let clamped = Number(page) || 1;
  clamped = Math.max(1, Math.min(clamped, totalPages));
  const start = (clamped - 1) * perPage;
  return { items: items.slice(start, start + perPage), total, totalPages, page: clamped };
}

/* ------------------------------ 事件桥接解析 ------------------------------ */

/**
 * 解析并校验游戏 iframe 发来的 postMessage。
 * 校验：类型在白名单内、gameId 与当前游戏一致、分数为有限数。
 * @returns {{type:string, gameId:string, score:number, won:boolean} | null}
 */
export function parseGameMessage(raw, expectedGameId) {
  if (!raw || typeof raw !== "object") return null;
  const type = raw.type;
  if (!MESSAGE_TYPES.includes(type)) return null;
  if (raw.gameId && expectedGameId && raw.gameId !== expectedGameId) return null;

  let score = 0;
  if (type === "arcade:score" || type === "arcade:gameover") {
    score = Number(raw.score);
    if (!Number.isFinite(score)) return null;
  }
  const result = { type, gameId: expectedGameId, score, won: Boolean(raw.won) };
  if (type === "arcade:save") result.state = raw.state;
  return result;
}

/* ------------------------------ 成就定义 ------------------------------ */

/** 内置成就定义；进度由本机场次/最高分聚合，不做云端徽章墙。 */
export const ACHIEVEMENT_DEFS = [
  { id: "first_run", name: "初次启动", desc: "完成 1 次游玩" },
  { id: "five_runs", name: "老玩家", desc: "累计 5 次游玩" },
  { id: "first_clear", name: "首次通关", desc: "通关任意游戏" },
  { id: "score_keeper", name: "分数猎手", desc: "任一游戏取得有效最高分" },
];

function totalPlays(snapshot) {
  return Object.values(snapshot.recent || {}).reduce((sum, r) => sum + (r.plays || 0), 0);
}

function totalCompleted(snapshot) {
  return Object.values(snapshot.session || {}).reduce((sum, s) => sum + (s.completed || 0), 0);
}

function hasHighScore(snapshot) {
  return Object.values(snapshot.high || {}).some((h) => (h.score || 0) > 0);
}

/** 依据快照评估成就解锁状态。 */
export function evaluateAchievements(snapshot) {
  const checks = {
    first_run: () => totalPlays(snapshot) >= 1,
    five_runs: () => totalPlays(snapshot) >= 5,
    first_clear: () => totalCompleted(snapshot) >= 1,
    score_keeper: () => hasHighScore(snapshot),
  };
  return ACHIEVEMENT_DEFS.map((def) => ({
    ...def,
    unlocked: Boolean(checks[def.id] && checks[def.id]()),
  }));
}

/* --------------------------- 本地画像 / 推荐 --------------------------- */

/**
 * 基于本机行为加权推荐「下一款玩什么」。
 * 权重：收藏 +3、在玩 +2、通关 +1、本机次数 +1/次、个人评分 ×1.5；冷启动退回评分兜底。
 */
export function recommendNext(games, snapshot, limit = 6) {
  const favs = new Set(snapshot.favorites || []);
  const recent = snapshot.recent || {};
  const ratings = snapshot.rating || {};
  const statuses = snapshot.status || {};

  const scored = games
    .filter((g) => !g.placeholder)
    .map((g) => {
      let score = 0;
      if (favs.has(g.id)) score += 3;
      const rec = recent[g.id];
      if (rec) score += rec.plays || 0;
      const r = Number(ratings[g.id]) || 0;
      score += r * 1.5;
      const st = statuses[g.id];
      if (st === STATUS.PLAYING) score += 2;
      if (st === STATUS.CLEARED) score += 1;
      return { score, game: g };
    });

  const hasSignal = scored.some((x) => x.score > 0);
  if (!hasSignal) {
    return games
      .filter((g) => !g.placeholder)
      .slice()
      .sort((a, b) => b.rating - a.rating || a.title.localeCompare(b.title, "zh-Hans-CN"))
      .slice(0, limit);
  }
  return scored
    .sort((a, b) => b.score - a.score || b.game.rating - a.game.rating)
    .slice(0, limit)
    .map((x) => x.game);
}

/** 汇总本机统计（场次、时长、通关、在玩数量）。 */
export function summarizeStats(snapshot) {
  const session = snapshot.session || {};
  let sessions = 0;
  let durationMs = 0;
  let completed = 0;
  for (const s of Object.values(session)) {
    sessions += s.sessions || 0;
    durationMs += s.durationMs || 0;
    completed += s.completed || 0;
  }
  const played = new Set([...Object.keys(snapshot.recent || {}), ...Object.keys(session)]);
  return {
    gamesPlayed: played.size,
    favorites: (snapshot.favorites || []).length,
    sessions,
    durationMs,
    completed,
  };
}

/* ------------------------------ 更新清单校验 ------------------------------ */

const SHA256_RE = /^[a-f0-9]{64}$/i;

/** 语义化版本比较：a>b 返回 1，a<b 返回 -1，相等 0。非数字段按 0 处理。 */
export function compareVersion(a, b) {
  const pa = String(a || "0").split(".").map((n) => Number(n) || 0);
  const pb = String(b || "0").split(".").map((n) => Number(n) || 0);
  const len = Math.max(pa.length, pb.length);
  for (let i = 0; i < len; i++) {
    if ((pa[i] || 0) !== (pb[i] || 0)) return (pa[i] || 0) > (pb[i] || 0) ? 1 : -1;
  }
  return 0;
}

/**
 * 校验更新清单（latest.json）字段完整性与类型。
 * @returns {{valid:boolean, errors:string[]}}
 */
export function validateUpdateManifest(json) {
  const errors = [];
  if (!json || typeof json !== "object") return { valid: false, errors: ["清单不是 JSON 对象"] };
  if (!json.version || typeof json.version !== "string") errors.push("缺少 version");
  if (json.build != null && (!Number.isFinite(Number(json.build)) || Number(json.build) < 0)) {
    errors.push("build 需为非负数字");
  }
  if (!json.url || typeof json.url !== "string") errors.push("缺少更新包 url");
  if (json.sha256 != null && !SHA256_RE.test(json.sha256)) errors.push("sha256 非法（需 64 位十六进制）");
  if (json.size != null && (!Number.isFinite(Number(json.size)) || Number(json.size) < 0)) {
    errors.push("size 需为非负数字");
  }
  return { valid: errors.length === 0, errors };
}

/**
 * 比对本机版本与清单版本，给出更新决策。
 * @returns {{status:"available"|"up-to-date"|"invalid", manifest?:Object, errors?:string[]}}
 */
export function planUpdate(currentVersion, manifest) {
  const { valid, errors } = validateUpdateManifest(manifest);
  if (!valid) return { status: "invalid", errors };
  const cmp = compareVersion(manifest.version, currentVersion);
  if (cmp <= 0) return { status: "up-to-date", manifest };
  // 有可用更新时必须带字节数与哈希，下载后才能做完整性校验；缺一项即判非法清单。
  const integrityErrors = [];
  if (manifest.size == null) integrityErrors.push("缺少更新包 size");
  if (!manifest.sha256) integrityErrors.push("缺少更新包 sha256");
  if (integrityErrors.length) return { status: "invalid", errors: integrityErrors };
  return { status: "available", manifest };
}

/**
 * 下载产物完整性校验：比对字节数与 SHA-256（小写十六进制）。
 * @param {{size?:number, sha256?:string}} expected 清单声明值
 * @param {{size:number, sha256Hex:string}} actual 实测值
 * @returns {{ok:boolean, errors:string[]}}
 */
export function checkIntegrity(expected, actual) {
  const errors = [];
  if (expected && expected.size != null) {
    if (!Number.isFinite(Number(actual.size)) || Number(actual.size) !== Number(expected.size)) {
      errors.push("size 不匹配");
    }
  }
  if (expected && expected.sha256) {
    if (!actual.sha256Hex || actual.sha256Hex.toLowerCase() !== String(expected.sha256).toLowerCase()) {
      errors.push("sha256 校验失败");
    }
  }
  return { ok: errors.length === 0, errors };
}

/* ------------------------------ 存储适配器 ------------------------------ */

function readJSON(storage, key, fallback) {
  try {
    const raw = storage.getItem(key);
    if (raw == null) return fallback;
    return JSON.parse(raw);
  } catch {
    return fallback;
  }
}

function writeJSON(storage, key, value) {
  try {
    storage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

function clampRating(value) {
  const n = Number(value);
  if (!Number.isFinite(n) || n <= 0) return 0;
  return Math.min(5, Math.round(n * 2) / 2);
}

/**
 * 本地数据存储适配器。
 * @param {{getItem:Function, setItem:Function, removeItem:Function}} storage
 */
export function createStore(storage) {
  const backend = storage || memoryStorage();

  function readMap(key) {
    const map = readJSON(backend, key, {});
    return map && typeof map === "object" && !Array.isArray(map) ? map : {};
  }

  /* 收藏 */
  function favorites() {
    const list = readJSON(backend, FAV_KEY, []);
    return Array.isArray(list) ? list.filter(Boolean) : [];
  }
  function isFav(id) { return favorites().includes(id); }
  function toggleFav(id) {
    const list = favorites();
    const idx = list.indexOf(id);
    if (idx >= 0) {
      list.splice(idx, 1);
      writeJSON(backend, FAV_KEY, list);
      return false;
    }
    list.push(id);
    writeJSON(backend, FAV_KEY, list);
    return true;
  }

  /* 最近游玩（次数 + 时间戳） */
  function recentMap() { return readMap(RECENT_KEY); }
  function recordPlay(id) {
    const map = recentMap();
    const prev = map[id] || { at: 0, plays: 0 };
    const next = { at: Date.now(), plays: prev.plays + 1 };
    map[id] = next;
    writeJSON(backend, RECENT_KEY, map);
    return next;
  }
  function recentEntries() {
    return Object.entries(recentMap())
      .map(([id, rec]) => ({ id, at: rec.at || 0, plays: rec.plays || 0 }))
      .sort((a, b) => b.at - a.at);
  }
  function getRecord(id) { return recentMap()[id] || { at: 0, plays: 0 }; }

  /* 本机最高分 */
  function highMap() { return readMap(HIGH_KEY); }
  function highScore(id) { return highMap()[id] || { score: 0, at: 0, won: false }; }
  /** 记录一次分数；超过历史最佳才覆盖。返回 {best, improved}。 */
  function recordScore(id, score, won = false) {
    const map = highMap();
    const prev = map[id] || { score: 0, at: 0, won: false };
    const next = Number(score) > prev.score
      ? { score: Number(score), at: Date.now(), won: Boolean(won) || prev.won }
      : prev;
    map[id] = next;
    writeJSON(backend, HIGH_KEY, map);
    return { best: next, improved: Number(score) > prev.score };
  }

  /* 个人评分 */
  function ratingMap() { return readMap(RATE_KEY); }
  function getRating(id) { return ratingMap()[id] || 0; }
  function setRating(id, rating) {
    const map = ratingMap();
    const value = clampRating(rating);
    if (value <= 0) delete map[id];
    else map[id] = value;
    writeJSON(backend, RATE_KEY, map);
    return value;
  }

  /* 游戏状态机 */
  function statusMap() { return readMap(STATUS_KEY); }
  function getStatus(id) { return statusMap()[id] || STATUS.TODO; }
  function setStatus(id, status) {
    if (!STATUSES.has(status)) return getStatus(id);
    const map = statusMap();
    map[id] = status;
    writeJSON(backend, STATUS_KEY, map);
    return status;
  }

  /* 存档槽（结构化快照，带版本号） */
  function saveMap() { return readMap(SAVE_KEY); }
  function getSave(id) { return saveMap()[id] || null; }
  function setSave(id, state) {
    const map = saveMap();
    map[id] = { state, at: Date.now(), version: 1 };
    writeJSON(backend, SAVE_KEY, map);
    return map[id];
  }

  /* 场次统计 */
  function sessionMap() { return readMap(SESSION_KEY); }
  function getSession(id) { return sessionMap()[id] || { sessions: 0, durationMs: 0, completed: 0, lastAt: 0 }; }
  function recordSession(id, { durationMs = 0, completed = false } = {}) {
    const map = sessionMap();
    const prev = map[id] || { sessions: 0, durationMs: 0, completed: 0, lastAt: 0 };
    const next = {
      sessions: prev.sessions + 1,
      durationMs: prev.durationMs + Math.max(0, Number(durationMs) || 0),
      completed: prev.completed + (completed ? 1 : 0),
      lastAt: Date.now(),
    };
    map[id] = next;
    writeJSON(backend, SESSION_KEY, map);
    return next;
  }

  /* 成就（解锁标记持久化；定义来自 ACHIEVEMENT_DEFS） */
  function achMap() { return readMap(ACH_KEY); }
  function evaluateAchievementsPersisted() {
    const snapshot = snapshot();
    const unlocked = achMap();
    return evaluateAchievements(snapshot).map((def) => {
      const prev = unlocked[def.id] || { unlocked: false, at: 0 };
      const next = { unlocked: def.unlocked, at: def.unlocked ? (prev.at || Date.now()) : 0 };
      unlocked[def.id] = next;
      return { ...def, at: next.at };
    });
  }

  /** 全量本机数据快照（供统计/推荐/成就评估使用）。 */
  function snapshot() {
    return {
      favorites: favorites(),
      recent: recentMap(),
      high: highMap(),
      rating: ratingMap(),
      status: statusMap(),
      save: saveMap(),
      session: sessionMap(),
      ach: achMap(),
    };
  }

  /** 导出全部本机数据（JSON 可序列化），用于备份。 */
  function exportData() {
    return { schema: DATA_SCHEMA, exportedAt: Date.now(), data: snapshot() };
  }

  /** 导入备份；校验 schema，仅恢复已知域，损坏数据回退不覆盖。 */
  function importData(payload) {
    if (!payload || payload.schema !== DATA_SCHEMA) return false;
    const data = payload.data || {};
    const mapping = {
      favorites: FAV_KEY, recent: RECENT_KEY, high: HIGH_KEY, rating: RATE_KEY,
      status: STATUS_KEY, save: SAVE_KEY, session: SESSION_KEY, ach: ACH_KEY,
    };
    for (const [field, key] of Object.entries(mapping)) {
      if (data[field] != null) writeJSON(backend, key, data[field]);
    }
    return true;
  }

  function clear() {
    for (const key of STORE_KEYS) backend.removeItem(key);
  }

  return {
    favorites, isFav, toggleFav,
    recordPlay, recentEntries, getRecord,
    highScore, recordScore,
    getRating, setRating,
    getStatus, setStatus,
    getSave, setSave,
    getSession, recordSession,
    evaluateAchievements: evaluateAchievementsPersisted,
    snapshot, exportData, importData, clear,
  };
}

/** 测试用内存存储后端。 */
export function memoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  };
}

/** 浏览器端默认后端：缺 localStorage 时退回内存。 */
export function browserStorage() {
  if (typeof localStorage !== "undefined") return localStorage;
  return memoryStorage();
}
