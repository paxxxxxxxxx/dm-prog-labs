/* 自由问答组件（src/components/FreeChat.jsx）
 *
 * 对应实验 5.2 的四条要求：
 *   · 回车发送；发送中禁用按钮并显示「思考中…」
 *   · 消息列表区分用户 / 助手，自动滚到底部
 *   · 失败时展示 error.message，并提供「重试」
 *   · 助手消息旁标注来源：大模型显示模型名，规则模式显示「规则引擎」
 *
 * 另外把三个加分题的开关也放在这个面板里：
 *   A 流式输出（SSE 逐字渲染）  B 多轮上下文（保留最近 6 条）  C 观测（耗时/来源/失败次数）  D 供应商切换
 */
(function () {
const { useState, useRef, useEffect } = React;

const MAX_HISTORY = 6;          // 加分题 B：只带最近 6 条给后端

function FreeChat({ onClose }) {
  const [messages, setMessages] = useState([]);      // {role, content, source, model, ms, error}
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");            // 当前这轮的错误信息
  const [lastAsk, setLastAsk] = useState("");        // 重试用的原始问题
  const [status, setStatus] = useState(null);        // /api/llm/status
  const [providers, setProviders] = useState([]);
  const [streaming, setStreaming] = useState(false); // 加分题 A
  const [stats, setStats] = useState({ calls: 0, fails: 0, lastMs: null });
  const listRef = useRef(null);
  const abortRef = useRef(null);

  // 打开面板先读网关状态与供应商列表
  useEffect(() => {
    window.api("/api/llm/status").then(setStatus).catch(() => setStatus({ enabled: false }));
    window.api("/api/llm/providers")
      .then((d) => setProviders(d.providers || []))
      .catch(() => setProviders([]));
  }, []);

  // 自动滚到底部
  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages, sending]);

  const history = () => messages
    .filter((m) => !m.error)
    .slice(-MAX_HISTORY)
    .map((m) => ({ role: m.role, content: m.content }));

  async function send(text, isRetry = false) {
    const msg = (text || "").trim();
    if (!msg || sending) return;

    setError("");
    setLastAsk(msg);
    setSending(true);
    if (!isRetry) {
      setMessages((prev) => [...prev, { role: "user", content: msg }]);
      setInput("");
    }

    const t0 = performance.now();
    try {
      if (streaming) {
        // 加分题 A：先把助手气泡建出来，再逐块填字
        setMessages((prev) => [...prev, { role: "assistant", content: "", streaming: true, source: "llm" }]);
        const ctrl = new AbortController();
        abortRef.current = ctrl;
        let acc = "";
        await window.apiStream("/api/chat/stream", { message: msg, history: history() },
          (meta) => setMessages((prev) => {
            const next = [...prev];
            next[next.length - 1] = { ...next[next.length - 1], source: meta.source, model: meta.model };
            return next;
          }),
          (delta) => {
            acc += delta;
            setMessages((prev) => {
              const next = [...prev];
              next[next.length - 1] = { ...next[next.length - 1], content: acc };
              return next;
            });
          },
          ctrl.signal);
        const ms = Math.round(performance.now() - t0);
        setMessages((prev) => {
          const next = [...prev];
          next[next.length - 1] = { ...next[next.length - 1], streaming: false, ms };
          return next;
        });
        setStats((s) => ({ ...s, calls: s.calls + 1, lastMs: ms }));
      } else {
        const data = await window.api("/api/chat", "POST", { message: msg, history: history() });
        const ms = Math.round(performance.now() - t0);
        setMessages((prev) => [...prev, {
          role: "assistant", content: data.reply, source: data.source,
          model: data.model, ms: data.latency_ms || ms,
        }]);
        setStats((s) => ({ ...s, calls: s.calls + 1, lastMs: data.latency_ms || ms }));
      }
    } catch (e) {
      // 失败：展示 error.message，并给出重试
      setError(e.message || "请求失败");
      setStats((s) => ({ ...s, calls: s.calls + 1, fails: s.fails + 1 }));
      setMessages((prev) => [...prev, { role: "assistant", content: "", error: true }]);
    } finally {
      setSending(false);
      abortRef.current = null;
    }
  }

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send(input);
    }
  }

  async function switchProvider(id) {
    try {
      const d = await window.api("/api/llm/provider", "POST", { provider: id });
      setStatus((s) => ({ ...s, ...d }));
    } catch (e) {
      setError(e.message);
    }
  }

  const online = status && status.enabled;
  const badge = online
    ? { text: `● 已接入 ${status.model || "模型"}`, cls: "ok" }
    : { text: "● 离线规则模式", cls: "warn" };

  return (
    <div className="chat-panel">
      <div className="chat-head">
        <div>
          <div className="chat-title">自由问答</div>
          <div className={"badge " + badge.cls}>{badge.text}</div>
        </div>
        <button className="icon-btn" onClick={onClose} title="关闭">×</button>
      </div>

      <div className="chat-toolbar">
        <label className="switch" title="加分题 A：SSE 逐字渲染">
          <input type="checkbox" checked={streaming} onChange={(e) => setStreaming(e.target.checked)} />
          流式输出
        </label>
        <select value={(status && status.provider) || ""} onChange={(e) => switchProvider(e.target.value)}
                title="加分题 D：切换供应商，立即生效">
          <option value="" disabled>切换供应商</option>
          {providers.map((p) => (
            <option key={p.id} value={p.id}>{p.label}</option>
          ))}
        </select>
        <span className="stats" title="加分题 C：观测">
          调用 {stats.calls} · 失败 {stats.fails}
          {stats.lastMs ? ` · ${Math.round(stats.lastMs)} ms` : ""}
        </span>
      </div>

      <div className="chat-list" ref={listRef}>
        {messages.length === 0 && (
          <div className="empty">
            <p>问点什么吧，比如：</p>
            <button className="chip" onClick={() => send("用生活例子解释什么是收敛。")}>
              用生活例子解释什么是收敛。
            </button>
            <button className="chip" onClick={() => send("怎么规划一周的复习？")}>
              怎么规划一周的复习？
            </button>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={"msg " + m.role}>
            <div className="bubble">
              {m.error ? (
                <div className="err">
                  <div>⚠ {error}</div>
                  <button className="retry" onClick={() => send(lastAsk, true)}>重试</button>
                </div>
              ) : (
                <>
                  <div className="text">{m.content || (m.streaming ? "思考中…" : "")}</div>
                  {m.role === "assistant" && (
                    <div className="meta">
                      <span className={"src " + (m.source === "llm" ? "llm" : "rule")}>
                        {m.source === "llm" ? `来源：${m.model}` : "来源：规则引擎"}
                      </span>
                      {m.ms ? <span className="ms">{Math.round(m.ms)} ms</span> : null}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        ))}
        {sending && !streaming && <div className="thinking">思考中…</div>}
      </div>

      <div className="chat-input">
        <textarea
          value={input}
          placeholder="输入问题，Enter 发送，Shift+Enter 换行"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          rows={2}
        />
        <button onClick={() => send(input)} disabled={sending || !input.trim()}>
          {sending ? "思考中…" : "发送"}
        </button>
      </div>
      <div className="hint">
        {online
          ? "当前由大模型生成；失败会自动降级到规则引擎，不会报错。"
          : "当前没有可用的模型 Key：回答由规则引擎生成，功能可用但不具备开放生成能力。"}
      </div>
    </div>
  );
}

window.FreeChat = FreeChat;
})();
