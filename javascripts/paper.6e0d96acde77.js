/* Small enhancements; article lists and navigation work without JavaScript. */
(() => {
  // Only mark a post during its first seven calendar days in the blog timezone.
  const fresh = document.querySelector(".paper-latest");
  if (fresh) {
    const published = Date.parse(fresh.parentElement.querySelector("time").dateTime);
    const day = 86400000;
    const age = Math.floor((Date.now() + 8 * 3600000 - published) / day);
    fresh.hidden = age < 0 || age >= 7;
  }

  // A moved article can be suggested even if the search index is offline.
  const recovered = document.querySelector(".paper-recovered");
  if (recovered) {
    const root = new URL(recovered.dataset.siteRoot, location.href).pathname;
    if (location.pathname.startsWith(root)) {
      try {
        const path = "/" + decodeURIComponent(location.pathname.slice(root.length))
          .replace(/(?:\/index\.html|\/)?$/, "/");
        for (const link of recovered.querySelectorAll("[data-old-path]")) {
          if (link.dataset.oldPath !== path) continue;
          link.hidden = recovered.hidden = false;
          break;
        }
      } catch { /* A malformed URL still has the normal recovery links. */ }
    }
  }

  // Filter the rendered archive, without downloading the full-text search index.
  const filters = document.querySelector(".paper-filters");
  if (filters) {
    const { year, month, topic, keyword } = filters.elements;
    const reset = filters.querySelector('[type="reset"]');
    const summary = filters.querySelector('[role="status"]');
    const empty = document.querySelector("[data-archive-empty]");
    const normalize = value => value.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
    const years = Array.from(document.querySelectorAll(".paper-year"), section => ({
      section,
      year: section.dataset.year,
      count: section.querySelector("[data-year-count]"),
      rows: Array.from(section.querySelectorAll(".paper-post-row"), link => ({
        link,
        month: link.querySelector("time").dateTime.slice(5, 7),
        topic: link.dataset.topic,
        text: [link.querySelector(".paper-post-title").textContent, link.dataset.series, link.dataset.category].map(normalize)
      }))
    }));
    function months() {
      month.options.length = 1;
      const group = years.find(group => group.year === year.value);
      const values = new Set(group?.rows.map(row => row.month));
      for (const value of values) month.add(new Option(Number(value) + " 月", value));
      month.hidden = values.size < 2;
      month.value = "";
    }
    function filter() {
      let total = 0;
      const terms = keyword.value.trim().split(/\s+/).filter(Boolean).map(normalize);
      for (const group of years) {
        let matches = 0;
        for (const row of group.rows) {
          row.link.hidden = Boolean(
            (year.value && year.value !== group.year) ||
            (month.value && month.value !== row.month) ||
            (topic.value && topic.value !== row.topic) ||
            !terms.every(term => row.text.some(text => text.includes(term)))
          );
          if (!row.link.hidden) matches++;
        }
        group.section.hidden = !matches;
        group.count.textContent = matches + " 篇";
        total += matches;
      }
      empty.hidden = total !== 0;
      reset.hidden = !terms.length && !year.value && !topic.value;
      summary.textContent = (reset.hidden ? "共 " : "找到 ") + total + " 篇";
    }
    function restore() {
      const params = new URLSearchParams(location.search);
      keyword.value = (params.get("keyword") || "").slice(0, keyword.maxLength);
      for (const select of [year, topic, month]) {
        if (select === month) months();
        select.value = params.get(select.name) || "";
        if (select.selectedIndex < 0 || select.hidden) select.value = "";
      }
      filter();
    }
    function update() {
      filter();
      const url = new URL(location.href);
      for (const input of [year, month, topic, keyword]) {
        const value = input.value.trim();
        if (value) url.searchParams.set(input.name, value);
        else url.searchParams.delete(input.name);
      }
      if (url.hash.startsWith("#year-")) url.hash = "";
      history.replaceState(history.state, "", url);
    }
    filters.addEventListener("input", event => {
      if (event.isComposing) return;
      if (event.target === year) months();
      update();
    });
    keyword.addEventListener("compositionend", update);
    filters.addEventListener("submit", event => {
      event.preventDefault();
      update();
      keyword.blur();
    });
    filters.addEventListener("reset", event => {
      event.preventDefault();
      year.value = topic.value = keyword.value = "";
      months();
      update();
      keyword.focus({ preventScroll: true });
    });
    window.addEventListener("pageshow", restore);
    window.addEventListener("popstate", restore);
    restore();
    document.querySelector("[data-archive-years]").hidden = true;
    filters.hidden = false;
  }

  // Material derives code IDs from the nearest ancestor ID. Our article anchor
  // is shared by every block, so repair only collisions after the theme mounts.
  function repairCodeCopyTargets() {
    document.querySelectorAll(".paper-body pre").forEach((pre, index) => {
      const buttons = (pre.closest('.highlight') || pre).querySelectorAll('[data-md-type="copy"][data-clipboard-target]');
      if (!buttons.length) return;
      if (!pre.id || document.getElementById(pre.id) !== pre) {
        let id = `__paper_code_${index + 1}`;
        while (document.getElementById(id)) id += "_";
        pre.id = id;
      }
      buttons.forEach(button => { button.dataset.clipboardTarget = `#${CSS.escape(pre.id)} > code`; });
    });
  }
  if (typeof document$ !== "undefined") {
    document$.subscribe(() => requestAnimationFrame(repairCodeCopyTargets));
  } else {
    requestAnimationFrame(repairCodeCopyTargets);
  }

  // A retired emoji CDN should leave a readable original shortcode.
  for (const image of document.querySelectorAll("img.paper-legacy-emoji")) {
    const fallback = () => image.replaceWith(document.createTextNode(image.alt));
    if (image.complete && !image.naturalWidth) fallback();
    else image.addEventListener("error", fallback, { once: true });
  }

  // The archive is plain HTML. A bookmarked reply may be inside a closed
  // disclosure, including on visits through Back/Forward.
  const archive = document.querySelector("details#legacy-comments");
  if (archive) {
    function showArchivedComment() {
      const target = document.getElementById(location.hash.slice(1));
      if (!target || !archive.contains(target)) return;
      archive.open = true;
      target.scrollIntoView({ block: "start" });
    }
    // Also reopen when a reader follows the same fragment twice.
    document.querySelector(".paper-archive-jump")?.addEventListener("click", () => { archive.open = true; });
    showArchivedComment();
    window.addEventListener("hashchange", showArchivedComment);
  }

  const comments = document.querySelector("[data-paper-comments]");
  if (comments) {
    const button = comments.querySelector("[data-load-discussion]");
    const status = comments.querySelector("[role=status]");
    const container = comments.querySelector(".giscus");
    const theme = () => document.body.dataset.mdColorScheme === "slate" ? "transparent_dark" : "light";
    const frame = () => container.querySelector("iframe.giscus-frame");
    const origin = "https://giscus.app";
    let loading = false;
    let timeout;

    function syncTheme() {
      frame()?.contentWindow?.postMessage({ giscus: { setConfig: { theme: theme() } } }, origin);
    }
    function finish(loaded) {
      if (!loading) return;
      loading = false;
      clearTimeout(timeout);
      container.removeAttribute("aria-busy");
      if (!loaded) container.replaceChildren();
      button.disabled = false;
      button.setAttribute("aria-expanded", String(loaded));
      button.textContent = loaded ? "收起讨论" : "重新加载";
      status.textContent = loaded ? "" : "暂时无法加载讨论，可以重试或前往 GitHub。";
      if (loaded) syncTheme();
    }

    // A successful client.js response does not mean the embedded discussion
    // loaded. Wait for the frame's first size message before reporting success.
    window.addEventListener("message", event => {
      if (!loading || event.origin !== origin || !event.source || event.source !== frame()?.contentWindow) return;
      if (event.data?.giscus?.resizeHeight > 0) finish(true);
    });
    button.hidden = false;
    button.addEventListener("click", () => {
      if (loading) return;
      if (frame()) {
        container.hidden = !container.hidden;
        button.setAttribute("aria-expanded", String(!container.hidden));
        button.textContent = container.hidden ? "重新展开" : "收起讨论";
        if (!container.hidden) syncTheme();
        return;
      }
      try {
        window.localStorage.getItem("giscus-session");
      } catch {
        status.textContent = "浏览器已限制本地存储，请直接前往 GitHub 讨论区。";
        return;
      }
      loading = true;
      container.setAttribute("aria-busy", "true");
      button.disabled = true;
      button.textContent = "加载中…";
      status.textContent = "正在连接 GitHub 讨论区…";
      const script = document.createElement("script");
      script.src = origin + "/client.js";
      script.async = true;
      script.crossOrigin = "anonymous";
      const attributes = {
        repo: "scandishoper/shoper-docs", "repo-id": "R_kgDORRSjbg", category: "General",
        "category-id": "DIC_kwDORRSjbs4C2iWN", mapping: "pathname", strict: "0",
        "reactions-enabled": "1", "emit-metadata": "0", "input-position": "top",
        theme: theme(), lang: "zh-CN"
      };
      Object.entries(attributes).forEach(([key, value]) => script.setAttribute("data-" + key, value));
      script.addEventListener("error", () => { if (container.contains(script)) finish(false); });
      timeout = setTimeout(() => finish(false), 20000);
      container.appendChild(script);
    });
    new MutationObserver(syncTheme).observe(document.body, { attributes: true, attributeFilter: ["data-md-color-scheme"] });
  }
})();
