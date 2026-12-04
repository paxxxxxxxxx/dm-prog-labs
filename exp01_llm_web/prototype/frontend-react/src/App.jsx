/* 应用外壳（src/App.jsx）
 *
 * 布局：顶栏（品牌 + 模型状态）+ 左侧知识点列表 + 右侧导师对话区
 * 「自由问答」入口挂在顶栏右上角，点开是右侧抽屉（<FreeChat />）——对应 5.2 的挂载要求。
 */
(function () {
const { useState, useEffect, useRef } = React;
const FreeChat = window.FreeChat;

function App() {
  const [nodes, setNodes] = useState([]);
  const [active, setActive] = useState(null);
  const [learnMsgs, setLearnMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [openChat, setOpenChat] = useState(false);
  const [status, setStatus] = useState(null);
  const listRef = useRef(null);

  useEffect(() => {
    window.api("/api/knowledge").then((d) => {
      setNodes(d.nodes || []);
      if ((d.nodes || []).length) setActive(d.nodes[0].node_id);
    }).catch(() => {});
    window.api("/api/llm/status").then(setStatus).catch(() => setStatus({ enabled: false }));
  }, []);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [learnMsgs, sending]);

  async function askLearn() {
    const msg = input.trim();
    if (!msg || !active || sending) return;
    setLearnMsgs((p) => [...p, { role: "user", content: msg }]);
    setInput("");
    setSending(true);
    try {
      const d = await window.api("/api/learn", "POST", { node_id: active, message: msg });
      setLearnMsgs((p) => [...p, { role: "assistant", content: d.reply, source: d.source, model: d.model }]);
    } catch (e) {
      setLearnMsgs((p) => [...p, { role: "assistant", content: "⚠ " + e.message, error: true }]);
    } finally {
      setSending(false);
    }
  }

  const online = status && status.enabled;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">启</span>
          <div>
            <div className="name">启思学习助手</div>
            <div className="sub">多供应商 LLM 网关 · 知识点导师 + 自由问答</div>
          </div>
        </div>
        <div className="right">
          <span className={"badge " + (online ? "ok" : "warn")}>
            {online ? `● ${status.model}` : "● 离线规则模式"}
          </span>
          <button className="primary" onClick={() => setOpenChat(true)}>自由问答</button>
        </div>
      </header>

      <div className="body">
        <aside className="sidebar">
          <div className="side-title">知识点</div>
          {nodes.map((n) => (
            <button key={n.node_id}
                    className={"node " + (active === n.node_id ? "active" : "")}
                    onClick={() => { setActive(n.node_id); setLearnMsgs([]); }}>
              {n.title}
            </button>
          ))}
          <div className="side-note">
            选择知识点后，导师对话会带上该知识点的上下文（/api/learn）。
          </div>
        </aside>

        <main className="main">
          <div className="main-head">
            <h1>导师对话</h1>
            <p>围绕左侧知识点提问；没有模型时由规则引擎兜底。</p>
          </div>
          <div className="learn-list" ref={listRef}>
            {learnMsgs.length === 0 && (
              <div className="empty-learn">选一个知识点，问一句试试，比如「举个例子」。</div>
            )}
            {learnMsgs.map((m, i) => (
              <div key={i} className={"msg " + m.role}>
                <div className="bubble">
                  <div className="text">{m.content}</div>
                  {m.role === "assistant" && !m.error && (
                    <div className="meta">
                      <span className={"src " + (m.source === "llm" ? "llm" : "rule")}>
                        {m.source === "llm" ? `来源：${m.model}` : "来源：规则引擎"}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {sending && <div className="thinking">思考中…</div>}
          </div>
          <div className="learn-input">
            <input value={input} placeholder="问这个知识点……"
                   onChange={(e) => setInput(e.target.value)}
                   onKeyDown={(e) => e.key === "Enter" && askLearn()} />
            <button onClick={askLearn} disabled={sending || !input.trim()}>发送</button>
          </div>
        </main>
      </div>

      {openChat && <FreeChat onClose={() => setOpenChat(false)} />}
    </div>
  );
}

window.App = App;
})();
