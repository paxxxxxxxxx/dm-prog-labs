import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(<App />);

// 注册 Service Worker（放在入口文件，保证所有页面都会注册）
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").then((reg) => {
      console.log("[pwa] SW registered", reg.scope);
    }).catch((e) => console.error("[pwa] SW register failed", e));
  });
}
