/* 离线队列（src/queue.js）
 *
 * localStorage 里的两个键：
 *   qisi.queue.v1  —— 待同步队列（数组，按 ts 升序）
 *   qisi.done.v1   —— 已成功的 client_id 列表（前端幂等：同一题重复提交只入队一次）
 *
 * 队列项字段与报告 4.3 一致：
 *   {client_id, learner_id, node_id, index, answer, ts, status, attempts}
 *   status: pending | failed（4xx 永久失败）/ conflict（服务端有更晚的作答）
 */
const QUEUE_KEY = "qisi.queue.v1";
const DONE_KEY = "qisi.done.v1";

export function loadQueue() {
  try { return JSON.parse(localStorage.getItem(QUEUE_KEY) || "[]"); } catch (e) { return []; }
}
export function saveQueue(q) { localStorage.setItem(QUEUE_KEY, JSON.stringify(q)); }

export function doneIds() {
  try { return new Set(JSON.parse(localStorage.getItem(DONE_KEY) || "[]")); } catch (e) { return new Set(); }
}
export function markDone(id) {
  const s = doneIds(); s.add(id);
  localStorage.setItem(DONE_KEY, JSON.stringify([...s].slice(-200)));
}

export function uuid() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return "c-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
}

/** 入队：同 client_id 已在队列或已完成 → 不重复入队 */
export function enqueue(item) {
  const q = loadQueue();
  if (q.some((x) => x.client_id === item.client_id) || doneIds().has(item.client_id)) return q;
  q.push({ ...item, status: "pending", attempts: 0 });
  q.sort((a, b) => a.ts - b.ts);
  saveQueue(q);
  return q;
}

export function pendingCount() {
  return loadQueue().filter((x) => x.status === "pending").length;
}

/**
 * 同步：按 client_id 串行重放，成功/重复/冲突都移出队列；
 * 5xx 与网络错误保留 pending 并 attempts+1；4xx 标 failed（不再自动重试）。
 * 返回本次结果摘要。
 */
export async function flushQueue(post, onEvent) {
  let q = loadQueue();
  const result = { ok: 0, duplicate: 0, conflict: 0, failed: 0, kept: 0 };
  const remain = [];

  for (const item of q) {
    if (item.status === "failed") { remain.push(item); continue; }
    try {
      const r = await post("/api/answer", "POST", {
        client_id: item.client_id, learner_id: item.learner_id, node_id: item.node_id,
        index: item.index, answer: item.answer, ts: item.ts,
      });
      if (r.duplicate) result.duplicate += 1;
      else if (r.conflict) result.conflict += 1;
      else result.ok += 1;
      markDone(item.client_id);
      onEvent && onEvent({ type: r.conflict ? "conflict" : "ok", item, r });
    } catch (e) {
      const status = e && e.status ? e.status : 0;
      if (status >= 400 && status < 500) {
        item.status = "failed";
        item.attempts = (item.attempts || 0) + 1;
        remain.push(item);
        result.failed += 1;
        onEvent && onEvent({ type: "failed", item, e });
      } else {
        item.attempts = (item.attempts || 0) + 1;
        remain.push(item);
        result.kept += 1;
        onEvent && onEvent({ type: "retry", item, e });
      }
    }
  }
  saveQueue(remain);
  return result;
}
