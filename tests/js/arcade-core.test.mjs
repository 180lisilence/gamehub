/**
 * arcade-core.js 纯逻辑单测（node --test）。
 * 运行：node --test tests/js/
 */
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  filterGames,
  collectCategories,
  collectTags,
  similarGames,
  paginate,
  parseGameMessage,
  evaluateAchievements,
  recommendNext,
  summarizeStats,
  compareVersion,
  validateUpdateManifest,
  planUpdate,
  checkIntegrity,
  createStore,
  memoryStorage,
  STATUS,
  DATA_SCHEMA,
} from "../../static/js/arcade-core.js";

const GAMES = [
  { id: "2048", title: "2048", categories: ["休闲", "解谜"], tags: ["数字", "益智"], rating: 4.5, description: "滑动合并数字" },
  { id: "snake", title: "贪吃蛇", categories: ["休闲", "街机"], tags: ["经典", "反应"], rating: 4.3, description: "方向键控制蛇身" },
  { id: "puzzle", title: "记忆翻牌", categories: ["解谜"], tags: ["益智", "单机"], rating: 4.0, description: "翻牌配对记忆" },
  { id: "demo", title: "占位", categories: [], tags: [], rating: 0, placeholder: true },
];

test("按分类 / 标签 / 关键字过滤", () => {
  assert.deepEqual(filterGames(GAMES, { category: "解谜" }).map((g) => g.id), ["2048", "puzzle"]);
  assert.deepEqual(filterGames(GAMES, { tag: "益智" }).map((g) => g.id), ["2048", "puzzle"]);
  assert.deepEqual(filterGames(GAMES, { search: "蛇" }).map((g) => g.id), ["snake"]);
  assert.deepEqual(filterGames(GAMES, { category: "休闲", tag: "反应" }).map((g) => g.id), ["snake"]);
});

test("最热排序按本机游玩次数，其次评分", () => {
  const recent = { snake: { at: 1, plays: 2 }, "2048": { at: 1, plays: 1 } };
  const popular = filterGames(GAMES, { sort: "popular", recent });
  assert.equal(popular[0].id, "snake");
  assert.equal(popular[1].id, "2048");
});

test("最近排序按时间戳倒序", () => {
  const recent = { "2048": { at: 100, plays: 1 }, puzzle: { at: 500, plays: 1 } };
  const recentSorted = filterGames(GAMES, { sort: "recent", recent });
  assert.equal(recentSorted[0].id, "puzzle");
});

test("分类与标签按出现次数聚合", () => {
  assert.ok(collectCategories(GAMES).indexOf("休闲") < collectCategories(GAMES).indexOf("街机"));
  assert.ok(collectTags(GAMES).includes("益智"));
});

test("相似推荐排除自身与占位演示，按重合度排序", () => {
  const target = GAMES[0];
  const similar = similarGames(target, GAMES, 2);
  assert.equal(similar[0].id, "puzzle");
  assert.ok(!similar.some((g) => g.id === target.id));
  assert.ok(!similar.some((g) => g.placeholder));
});

test("分页收敛越界页码并切片", () => {
  const items = Array.from({ length: 25 }, (_, i) => ({ id: String(i) }));
  const page = paginate(items, 99, 12);
  assert.equal(page.total, 25);
  assert.equal(page.totalPages, 3);
  assert.equal(page.page, 3);
  assert.equal(page.items.length, 1);
});

test("收藏切换与最近游玩记录落本地存储", () => {
  const store = createStore(memoryStorage());

  assert.equal(store.isFav("2048"), false);
  assert.equal(store.toggleFav("2048"), true);
  assert.equal(store.isFav("2048"), true);
  assert.equal(store.toggleFav("2048"), false);
  assert.deepEqual(store.favorites(), []);

  store.recordPlay("snake");
  store.recordPlay("snake");
  store.recordPlay("2048");
  assert.equal(store.getRecord("snake").plays, 2);

  const recent = store.recentEntries();
  assert.equal(recent[0].id, "2048"); // 后记录的时间戳更新，排最前
  assert.equal(recent.length, 2);
});

test("存储损坏时降级为空默认值，不抛异常", () => {
  const storage = memoryStorage();
  storage.setItem("arcade_fav:v1", "{bad json");
  storage.setItem("arcade_recent:v1", "[not an object]");
  const store = createStore(storage);
  assert.deepEqual(store.favorites(), []);
  assert.deepEqual(store.recentEntries(), []);
});

test("事件消息解析：类型/来源/分数校验", () => {
  const ok = parseGameMessage({ type: "arcade:score", gameId: "snake", score: 120, won: false }, "snake");
  assert.deepEqual(ok, { type: "arcade:score", gameId: "snake", score: 120, won: false });

  assert.equal(parseGameMessage({ type: "arcade:cheat" }, "snake"), null);
  assert.equal(parseGameMessage({ type: "arcade:score", gameId: "other", score: 1 }, "snake"), null);
  assert.equal(parseGameMessage({ type: "arcade:score", score: "abc" }, "snake"), null);
  assert.equal(parseGameMessage(null, "snake"), null);
});

test("本机最高分只保留最佳，improved 标记正确", () => {
  const store = createStore(memoryStorage());
  const first = store.recordScore("snake", 80);
  assert.equal(first.best.score, 80);
  assert.equal(first.improved, true);
  const again = store.recordScore("snake", 60, true);
  assert.equal(again.best.score, 80);
  assert.equal(again.improved, false);
  const better = store.recordScore("snake", 120, true);
  assert.equal(better.best.score, 120);
  assert.equal(better.best.won, true);
});

test("个人评分收敛到 0.5 步进，0 视为未评分；非法状态被拒绝", () => {
  const store = createStore(memoryStorage());
  assert.equal(store.setRating("2048", 4.6), 4.5);
  assert.equal(store.getRating("2048"), 4.5);
  store.setRating("2048", 0);
  assert.equal(store.getRating("2048"), 0);

  assert.equal(store.setStatus("snake", STATUS.PLAYING), STATUS.PLAYING);
  assert.equal(store.setStatus("snake", "bogus"), STATUS.PLAYING);
});

test("存档槽可读写并带版本号", () => {
  const store = createStore(memoryStorage());
  store.setSave("2048", { grid: [2, 4] });
  const save = store.getSave("2048");
  assert.deepEqual(save.state, { grid: [2, 4] });
  assert.equal(save.version, 1);
});

test("场次统计聚合时长与通关数", () => {
  const store = createStore(memoryStorage());
  store.recordSession("snake", { durationMs: 30000, completed: true });
  store.recordSession("snake", { durationMs: 20000, completed: false });
  store.recordSession("2048", { durationMs: 10000, completed: false });
  const summary = summarizeStats(store.snapshot());
  assert.equal(summary.sessions, 3);
  assert.equal(summary.completed, 1);
  assert.equal(summary.durationMs, 60000);
  assert.equal(summary.gamesPlayed, 2);
});

test("成就随本机行为解锁", () => {
  const store = createStore(memoryStorage());
  store.recordPlay("snake");
  store.recordScore("snake", 100);
  store.recordSession("snake", { completed: true });
  const achieved = Object.fromEntries(evaluateAchievements(store.snapshot()).map((a) => [a.id, a.unlocked]));
  assert.equal(achieved.first_run, true);
  assert.equal(achieved.first_clear, true);
  assert.equal(achieved.score_keeper, true);
  assert.equal(achieved.five_runs, false);
});

test("画像推荐：有行为信号按加权，冷启动按评分兜底", () => {
  const signal = {
    favorites: ["snake"], recent: { snake: { plays: 3 } }, rating: {}, status: {},
  };
  const rec = recommendNext(GAMES, signal, 2);
  assert.equal(rec[0].id, "snake");

  const cold = recommendNext(GAMES, { favorites: [], recent: {}, rating: {}, status: {} }, 2);
  assert.equal(cold[0].id, "2048"); // 评分最高兜底
});

test("版本比较与更新清单校验", () => {
  assert.equal(compareVersion("1.2.0", "1.10.0"), -1);
  assert.equal(compareVersion("2.0.0", "2.0.0"), 0);
  assert.equal(compareVersion("1.0.1", "1.0.0"), 1);

  const valid = { version: "1.0.0", build: 3, url: "https://cdn/x.zip", sha256: "a".repeat(64), size: 1024 };
  assert.equal(validateUpdateManifest(valid).valid, true);

  const bad = { version: "", url: "", sha256: "xyz", size: -1 };
  const res = validateUpdateManifest(bad);
  assert.equal(res.valid, false);
  assert.ok(res.errors.length >= 3);
});

test("更新决策：有新版本 / 已是最新 / 清单非法", () => {
  const manifest = { version: "1.2.0", build: 4, url: "https://cdn/x.zip", sha256: "a".repeat(64), size: 2048 };
  assert.equal(planUpdate("1.1.0", manifest).status, "available");
  assert.equal(planUpdate("1.2.0", manifest).status, "up-to-date");
  assert.equal(planUpdate("1.3.0", manifest).status, "up-to-date");
  assert.equal(planUpdate("1.0.0", { version: "", url: "" }).status, "invalid");
});

test("有可用更新时必须带 size 与 sha256，缺失判非法；已是最新可豁免完整性字段", () => {
  const noSize = { version: "1.2.0", url: "https://cdn/x.zip", sha256: "a".repeat(64) };
  assert.equal(planUpdate("1.1.0", noSize).status, "invalid");
  const noHash = { version: "1.2.0", url: "https://cdn/x.zip", size: 2048 };
  assert.equal(planUpdate("1.1.0", noHash).status, "invalid");
  // 同版本/旧版本不触发下载，清单缺完整性字段仍算 up-to-date。
  const lean = { version: "1.0.0", url: "https://cdn/x.zip" };
  assert.equal(planUpdate("1.0.0", lean).status, "up-to-date");
});

test("完整性校验：字节数与哈希一致通过，任一不符拒绝", () => {
  const expected = { size: 1024, sha256: "b".repeat(64) };
  assert.equal(checkIntegrity(expected, { size: 1024, sha256Hex: "B".repeat(64) }).ok, true);
  assert.equal(checkIntegrity(expected, { size: 999, sha256Hex: "b".repeat(64) }).ok, false);
  assert.equal(checkIntegrity(expected, { size: 1024, sha256Hex: "c".repeat(64) }).ok, false);
});

test("导出/导入备份闭环，schema 不符拒绝覆盖", () => {
  const store = createStore(memoryStorage());
  store.toggleFav("2048");
  store.recordPlay("snake");
  const payload = store.exportData();
  assert.equal(payload.schema, DATA_SCHEMA);

  const restored = createStore(memoryStorage());
  assert.equal(restored.importData(payload), true);
  assert.deepEqual(restored.favorites(), ["2048"]);

  assert.equal(restored.importData({ schema: "other/v1" }), false);
});
