/* 统一的接口调用层（src/api.js）
 * 所有请求都从这里出去：统一拼 base、统一解析 JSON、统一把后端的中文 detail 变成 Error.message。
 * 前端组件里不要直接写 fetch。
 */
(function (global) {
  const BASE = "";                         // 与后端同源（由 FastAPI 托管在 /app/）

  async function api(path, method = "GET", body) {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (body !== undefined && body !== null) opts.body = JSON.stringify(body);

    const resp = await fetch(BASE + path, opts);
    const text = await resp.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch (e) {
      data = { detail: text };
    }
    if (!resp.ok) {
      // 后端用 HTTPException(detail=...) 返回中文，这里原样带出去给界面显示
      const msg = (data && (data.detail || data.error)) || `请求失败（HTTP ${resp.status}）`;
      const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  /** SSE：流式问答，逐块回调（加分题 A） */
  async function apiStream(path, body, onMeta, onDelta, signal) {
    const resp = await fetch(BASE + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
    if (!resp.ok) {
      const t = await resp.text();
      let d = null;
      try { d = JSON.parse(t); } catch (e) { /* ignore */ }
      throw new Error((d && d.detail) || `请求失败（HTTP ${resp.status}）`);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const parts = buf.split("\n\n");
      buf = parts.pop();
      for (const part of parts) {
        let event = "message";
        for (const line of part.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) {
            const payload = JSON.parse(line.slice(5).trim());
            if (event === "meta") onMeta && onMeta(payload);
            else if (payload.type === "delta") onDelta && onDelta(payload.text);
            else if (payload.type === "error") throw new Error(payload.message);
          }
        }
      }
    }
  }

  global.api = api;
  global.apiStream = apiStream;
})(window);
