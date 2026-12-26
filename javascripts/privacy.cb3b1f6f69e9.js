/* Keep the existing Material consent key, including its old {} refusal.
   Only an explicit opt-in can start analytics. Comments are loaded separately. */
(() => {
  const dialog = document.querySelector("dialog.paper-privacy");
  if (!dialog) return;
  const trigger = document.querySelector("[data-paper-privacy]");
  const prompt = document.querySelector(".paper-consent-prompt");
  const status = document.querySelector(".paper-privacy-result");
  const checkbox = dialog.querySelector("[name=analytics]");
  const disable = "ga-disable-" + dialog.dataset.property;
  let started = false;

  function preference() {
    try {
      const saved = __md_get("__consent");
      return saved && typeof saved === "object" ? saved.analytics === true : null;
    } catch { return null; }
  }
  function apply(enabled) {
    window[disable] = !enabled;
    // Keep the Giscus sign-in return URL out of analytics.
    if (!enabled || started || new URLSearchParams(location.search).has("giscus")) return;
    if (typeof window.__md_analytics === "function") {
      started = true;
      window.__md_analytics();
    }
  }
  function refresh() {
    const enabled = preference();
    prompt.hidden = enabled !== null;
    apply(enabled === true);
  }
  function open() {
    if (dialog.open) return;
    status.textContent = "";
    checkbox.checked = preference() === true;
    dialog.showModal();
  }
  function save(enabled) {
    try { __md_set("__consent", { analytics: enabled }); } catch { /* Verify below. */ }
    const stored = preference() === enabled;
    if (stored || !enabled) apply(enabled);
    if (dialog.open) dialog.close();
    prompt.hidden = stored;
    status.textContent = stored
      ? (enabled ? "已允许访问统计。" : "已关闭访问统计。")
      : "浏览器未能保存偏好。请检查本地存储设置。";
    trigger.focus({ preventScroll: true });
  }
  function fromLink() {
    if (location.hash === "#__consent" || location.hash === "#__settings") {
      history.replaceState(history.state, "", location.pathname + location.search);
      open();
    }
  }
  trigger.hidden = false;
  trigger.addEventListener("click", open);
  dialog.querySelector("[data-privacy-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); });
  dialog.querySelector("form").addEventListener("submit", event => {
    event.preventDefault();
    save(checkbox.checked);
  });
  for (const button of document.querySelectorAll("[data-analytics-choice]")) {
    button.addEventListener("click", () => save(button.dataset.analyticsChoice === "yes"));
  }
  window.addEventListener("storage", refresh);
  window.addEventListener("pageshow", refresh);
  window.addEventListener("hashchange", fromLink);
  refresh();
  fromLink();
})();
