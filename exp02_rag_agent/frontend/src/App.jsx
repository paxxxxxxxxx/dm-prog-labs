/* 应用外壳（src/App.jsx）——实验二：学科下拉 + 知识点导师 + 检索实验面板 */
(function () {
const { useState, useEffect, useRef } = React;
const SearchPanel = window.SearchPanel;

function App() {
  const [courses, setCourses] = useState([]);
  const [subject, setSubject] = useState("");
  const [node, setNode] = useState(null);
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [openSearch, setOpenSearch] = useState(false);
  const [status, setStatus] = useState(null);
  const listRef = useRef(null);

  useEffect(() => {
    window.api("/api/knowledge").then((d) => {
      const cs = d.courses || [];
      setCourses(cs);
      if (cs.length) {
        setSubject(cs[0].subject);
        setNode(cs[0].nodes[0]);
      }
    }).catch(() => {});
    window.api("/api/llm/status").then(setStatus).catch(() => setStatus({ enabled: false }));
  }, []);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [msgs, sending]);

  async function ask() {
    const msg = input.trim();
    if (!msg || !node || sending) return;
    setMsgs((p) => [...p, { role: "user", content: msg }]);
    setInput("");
    setSending(true);
    try {
      const d = await window.api("/api/learn", "POST", { node_id: node.node_id, message: msg });
      setMsgs((p) => [...p, { role: "assistant", content: d.reply, source: d.source,
                              model: d.model, references: d.references || [] }]);
    } catch (e) {
      setMsgs((p) => [...p, { role: "assistant", content: "⚠ " + e.message, error: true }]);
    } finally {
      setSending(false);
    }
  }

  const course = courses.find((c) => c.subject === subject);
  const online = status && status.enabled;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">启</span>
          <div>
            <div className="name">启思学习助手</div>
            <div className="sub">RAG 智能体 · 三路召回 + RRF 融合 · 五智能体闭环</div>
          </div>
        </div>
        <div className="right">
          <select className="subject" value={subject}
                  onChange={(e) => {
                    setSubject(e.target.value);
                    const c = courses.find((x) => x.subject === e.target.value);
                    setNode(c && c.nodes.length ? c.nodes[0] : null);
                    setMsgs([]);
                  }}>
            {courses.map((c) => <option key={c.subject} value={c.subject}>{c.subject}</option>)}
          </select>
          <span className={"badge " + (online ? "ok" : "warn")}>
            {online ? `● ${status.model}` : "● 离线规则模式"}
          </span>
          <button className="primary" onClick={() => setOpenSearch(true)}>检索实验</button>
        </div>
      </header>

      <div className="body">
        <aside className="sidebar">
          <div className="side-title">知识点</div>
          {course && course.nodes.map((n) => (
            <button key={n.node_id}
                    className={"node " + (node && node.node_id === n.node_id ? "active" : "")}
                    onClick={() => { setNode(n); setMsgs([]); }}>
              {n.title}
            </button>
          ))}
          <div className="side-note">
            学科下拉来自 /api/knowledge；新增课程 kg_mycourse.json 会自动出现在这里。
          </div>
        </aside>

        <main className="main">
          <div className="main-head">
            <h1>导师对话</h1>
            <p>回答会带上检索到的参考片段（RAG），点开「检索实验」可以看到三路召回的名次。</p>
          </div>
          <div className="learn-list" ref={listRef}>
            {msgs.length === 0 && (
              <div className="empty-learn">选一个知识点，问一句试试，比如「为什么通项趋于 0 不一定收敛」。</div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className={"msg " + m.role}>
                <div className="bubble">
                  <div className="text">{m.content}</div>
                  {m.role === "assistant" && !m.error && (
                    <div className="meta">
                      <span className={"src " + (m.source === "llm" ? "llm" : "rule")}>
                        {m.source === "llm" ? `来源：${m.model}` : "来源：规则引擎"}
                      </span>
                      {(m.references || []).map((r, j) => (
                        <span key={j} className="ref">📎 {r.title}</span>
                      ))}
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
                   onKeyDown={(e) => e.key === "Enter" && ask()} />
            <button onClick={ask} disabled={sending || !input.trim()}>发送</button>
          </div>
        </main>
      </div>

      {openSearch && <SearchPanel onClose={() => setOpenSearch(false)} subjects={courses} />}
    </div>
  );
}

window.App = App;
})();
