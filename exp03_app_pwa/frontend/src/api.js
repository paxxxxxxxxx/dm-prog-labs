/* 接口调用（src/api.js）—— 统一 fetch + 中文错误 + 状态码带出，供离线队列判断 4xx/5xx */
export async function api(path, method = "GET", body) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined && body !== null) opts.body = JSON.stringify(body);
  const r = await fetch(path, opts);
  const text = await r.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch (e) { data = { detail: text }; }
  if (!r.ok) {
    const msg = (data && (data.detail || data.error)) || `请求失败（HTTP ${r.status}）`;
    const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    err.status = r.status;
    throw err;
  }
  return data;
}
