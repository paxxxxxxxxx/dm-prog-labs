import { useEffect, useState } from "react";
import { api } from "./api.js";
import { enqueue, flushQueue, loadQueue, pendingCount, uuid } from "./queue.js";

const LEARNER = "u_1001";
const NODES = [
  { id: "series_convergence", name: "级数收敛" },
  { id: "harmonic_series", name: "调和级数" },
  { id: "linear_system", name: "线性方程组" },
];

export default function App() {
  const [nodeId, setNodeId] = useState(NODES[0].id);
  const [items, setItems] = useState([]);
  const [answers, setAnswers] = useState({});
  const [online, setOnline] = useState(navigator.onLine);
  const [pending, setPending] = useState(pendingCount());
  const [toast, setToast] = useState("");
  const [report, setReport] = useState(null);
  const [swInfo, setSwInfo] = useState({ state: "注册中…", cache: "-" });
  const [installEvt, setInstallEvt] = useState(null);

  async function refreshReport() {
    try { setReport(await api(`/api/report/${LEARNER}`)); } catch (e) { /* 离线时不显示 */ }
  }

  async function loadQuestions(id) {
    const cacheKey = "qisi.questions.v1." + id;
    try {
      const d = await api("/api/questions/" + id);
      setItems(d.items || []);
      setAnswers({});
      // 题干不属于 SW 的接口缓存；由页面显式缓存最近一次，供离线答题使用
      localStorage.setItem(cacheKey, JSON.stringify(d.items || []));
    } catch (e) {
      let cached = [];
      try { cached = JSON.parse(localStorage.getItem(cacheKey) || "[]"); } catch (err) { cached = []; }
      setItems(cached);
      setAnswers({});
      setToast(cached.length
        ? "离线：使用上次缓存的题目，提交会进入待同步队列"
        : "题目加载失败（离线且本地没有缓存过题目）");
    }
  }

  async function sync() {
    const r = await flushQueue(api, (ev) => {
      if (ev.type === "conflict") setToast(`服务端已有更晚的作答（保留服务端答案 ${ev.r.server_answer}）`);
    });
    setPending(pendingCount());
    if (r.ok || r.duplicate || r.conflict) {
      setToast(`同步完成：成功 ${r.ok} 条，重复 ${r.duplicate} 条，冲突 ${r.conflict} 条`);
    }
    refreshReport();
  }

  useEffect(() => {
    loadQuestions(nodeId);
    refreshReport();
    const on = () => { setOnline(true); sync(); };
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, [nodeId]);

  // 页面加载时：有队列且在线 → 自动同步
  useEffect(() => {
    if (navigator.onLine) sync();
    const t = setInterval(() => setPending(pendingCount()), 1500);
    return () => clearInterval(t);
  }, []);

  // SW 状态：让「离线可用」有据可查
  useEffect(() => {
    if (!("serviceWorker" in navigator)) { setSwInfo({ state: "不支持", cache: "-" }); return; }
    navigator.serviceWorker.ready.then(async (reg) => {
      const state = reg.active ? reg.active.state : "installing";
      let cache = "-";
      if (window.caches) {
        const keys = await caches.keys();
        cache = keys.join(", ") || "-";
      }
      setSwInfo({ state, cache });
    }).catch(() => setSwInfo({ state: "注册失败", cache: "-" }));
  }, []);

  // 安装入口
  useEffect(() => {
    const h = (e) => { e.preventDefault(); setInstallEvt(e); };
    window.addEventListener("beforeinstallprompt", h);
    return () => window.removeEventListener("beforeinstallprompt", h);
  }, []);

  async function submit(index) {
    const a = answers[index];
    if (a === undefined) { setToast("先选一个选项"); return; }
    const item = {
      client_id: uuid(), learner_id: LEARNER, node_id: nodeId, index,
      answer: a, ts: Date.now(),
    };
    if (!navigator.onLine) {
      enqueue(item);
      setPending(pendingCount());
      setToast("已离线保存，等网络恢复后自动同步");
      return;
    }
    try {
      const r = await api("/api/answer", "POST", item);
      if (r.duplicate) setToast("重复提交（幂等：只记一次）");
      else if (r.conflict) setToast(`服务端已有更晚的作答，保留服务端答案 ${r.server_answer}`);
      else setToast("已提交并同步");
      refreshReport();
    } catch (e) {
      // 网络抖动：入队，稍后重放
      enqueue(item);
      setPending(pendingCount());
      setToast("提交失败，已放入待同步队列");
    }
  }

  async function doInstall() {
    if (!installEvt) { setToast("当前浏览器未触发安装提示（需 HTTPS 或 localhost，且首次访问后）"); return; }
    installEvt.prompt();
    await installEvt.userChoice;
    setInstallEvt(null);
  }

  return (
    <div className="pwa">
      <header className="top">
        <div className="brand">
          <span className="logo">启</span>
          <div>
            <div className="name">启思学习助手</div>
            <div className="sub">PWA · 可安装 · 可离线 · 断网答题</div>
          </div>
        </div>
        <div className="right">
          <span className={"pill " + (online ? "on" : "off")}>{online ? "● 在线" : "● 离线"}</span>
          <button className={"sync " + (pending ? "has" : "")} onClick={sync} data-testid="sync">
            待同步 {pending} 条
          </button>
          <button className="install" onClick={doInstall} data-testid="install">安装</button>
        </div>
      </header>

      {toast && <div className="toast" data-testid="toast">{toast}</div>}

      <main>
        <div className="tabs">
          {NODES.map((n) => (
            <button key={n.id} className={"tab " + (nodeId === n.id ? "active" : "")}
                    onClick={() => setNodeId(n.id)}>{n.name}</button>
          ))}
        </div>

        <div className="cards">
          {items.map((it, i) => (
            <div className="card" key={i} data-testid={"q" + i}>
              <div className="q">{i + 1}. {it.q}</div>
              <div className="opts">
                {it.options.map((o, j) => (
                  <button key={j} className={"opt " + (answers[i] === j ? "sel" : "")}
                          onClick={() => setAnswers({ ...answers, [i]: j })}>
                    {String.fromCharCode(65 + j)}. {o}
                  </button>
                ))}
              </div>
              <button className="submit" onClick={() => submit(i)} data-testid={"submit" + i}>提交答案</button>
            </div>
          ))}
          {items.length === 0 && <div className="empty">没有拿到题目（接口不在应用壳缓存里，离线时属正常）</div>}
        </div>

        <div className="panel">
          <div className="panel-title">学习报告</div>
          {report ? (
            <div className="report" data-testid="report">
              共记录 <b>{report.total}</b> 条作答；
              {Object.entries(report.count_by_node).map(([k, v]) => (
                <span key={k} className="chip">{k} × {v}</span>
              ))}
            </div>
          ) : <div className="muted">离线时不显示（接口不缓存）</div>}
        </div>

        <div className="panel">
          <div className="panel-title">运行状态</div>
          <div className="status">
            <span>Service Worker：<b data-testid="swstate">{swInfo.state}</b></span>
            <span>Cache Storage：<b data-testid="cachename">{swInfo.cache}</b></span>
            <span>队列长度：<b>{loadQueue().length}</b></span>
          </div>
        </div>
      </main>
    </div>
  );
}
