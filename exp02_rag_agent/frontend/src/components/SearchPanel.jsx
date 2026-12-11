/* 检索实验面板（src/components/SearchPanel.jsx）
 *
 * 对应实验二步骤 1：四模式检索，并把三路召回（BM25 / 向量 / 图）与 RRF 融合的名次
 * 并排展示出来 —— 既方便截图，也方便肉眼对比「哪一路把正确答案顶上来的」。
 */
(function () {
const { useState } = React;

const MODES = [
  { id: "bm25", label: "BM25" },
  { id: "vector", label: "向量" },
  { id: "graph", label: "GraphRAG" },
  { id: "hybrid", label: "混合（RRF）" },
  { id: "no_graph", label: "消融：去图" },
  { id: "no_vector", label: "消融：去向量" },
];

function RankList({ title, items, expect }) {
  return (
    <div className="rank-col">
      <div className="rank-title">{title}</div>
      {items.length === 0 && <div className="rank-empty">（无命中）</div>}
      {items.slice(0, 5).map((s, i) => (
        <div key={i} className={"rank-item " + (expect && s.node_id === expect ? "hit" : "")}>
          <span className="rk">{i + 1}</span>
          <span className="nd">{s.node_id}</span>
          <span className="sc">{s.score}</span>
        </div>
      ))}
    </div>
  );
}

function SearchPanel({ onClose, subjects }) {
  const [query, setQuery] = useState("调和级数为什么发散");
  const [mode, setMode] = useState("hybrid");
  const [rewrite, setRewrite] = useState(false);
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function run(q) {
    const text = (q !== undefined ? q : query).trim();
    if (!text || busy) return;
    setBusy(true);
    setErr("");
    try {
      const d = await window.api("/api/search", "POST",
        { query: text, mode, top_k: 5, rewrite });
      setRes(d);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  const expect = res ? (window.__EXPECT__ || null) : null;

  return (
    <div className="chat-panel wide">
      <div className="chat-head">
        <div>
          <div className="chat-title">检索实验</div>
          <div className="badge warn">三路召回 + RRF 融合</div>
        </div>
        <button className="icon-btn" onClick={onClose} title="关闭">×</button>
      </div>

      <div className="chat-toolbar">
        <select value={mode} onChange={(e) => setMode(e.target.value)}>
          {MODES.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
        </select>
        <label className="switch" title="加分题 A：查询改写">
          <input type="checkbox" checked={rewrite} onChange={(e) => setRewrite(e.target.checked)} />
          查询改写
        </label>
        <span className="stats">{res ? `${res.ms} ms · ${res.sources.length} 条` : "尚未检索"}</span>
      </div>

      <div className="search-bar">
        <input value={query} onChange={(e) => setQuery(e.target.value)}
               onKeyDown={(e) => e.key === "Enter" && run()}
               placeholder="输入问题，回车检索" />
        <button onClick={() => run()} disabled={busy}>{busy ? "检索中…" : "检索"}</button>
      </div>
      <div className="quick">
        {["调和级数为什么发散", "对角化需要什么前提", "查表为什么比一个一个找要快",
          "怎么判断一个界面用起来顺不顺手"].map((q) => (
          <button key={q} className="chip sm" onClick={() => { setQuery(q); run(q); }}>{q}</button>
        ))}
      </div>

      {err && <div className="errbox">⚠ {err}</div>}

      {res && (
        <div className="search-body">
          {res.rewrite && <div className="rewrite">已改写：{res.effective_query}</div>}
          <div className="ranks">
            <RankList title="BM25" items={res.signals.bm25 || []} expect={expect} />
            <RankList title="向量" items={res.signals.vector || []} expect={expect} />
            <RankList title="GraphRAG" items={res.signals.graph || []} expect={expect} />
            <RankList title="RRF 融合" items={res.signals.rrf || []} expect={expect} />
          </div>
          <div className="src-list">
            {res.sources.map((s, i) => (
              <div key={i} className="src-card">
                <div className="src-head">
                  <span className="tag2">{s.node_id}</span>
                  <span className="kind">{s.kind}</span>
                  <span className="score">{s.score}</span>
                </div>
                <div className="src-text">{s.text}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

window.SearchPanel = SearchPanel;
})();
