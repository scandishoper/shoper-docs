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

  // Add a language caption outside <code>, so copied source remains unchanged.
  document.querySelectorAll(".paper-body .highlight").forEach(block => {
    const language = Array.from(block.classList).find(name => name.startsWith("language-"))?.slice(9);
    if (!language || block.querySelector(".filename") || !block.querySelector("pre")) return;
    const label = document.createElement("div");
    label.className = "paper-code-label";
    label.textContent = language;
    label.setAttribute("aria-hidden", "true");
    block.prepend(label);
  });

  // Keep long lines scrollable without sliding text under the copy button.
  if ("ResizeObserver" in window) {
    const blockObserver = new ResizeObserver(entries => {
      for (const { target: code } of entries) {
        const pre = code.closest("pre");
        const label = pre.parentElement.querySelector(".paper-code-label");
        const range = document.createRange();
        range.selectNodeContents(code.querySelector(':scope > [id^="__span"]') || code);
        const room = code.clientWidth - (label?.offsetWidth || 0) - 76;
        pre.classList.toggle("paper-code-wide", range.getBoundingClientRect().width > room);
      }
    });
    document.querySelectorAll(".paper-body pre > code").forEach(code => blockObserver.observe(code));
  }

  // Material derives code IDs from the nearest ancestor ID. Our article anchor
  // is shared by every block, so repair only collisions after the theme mounts.
  function repairCodeCopyTargets() {
    document.querySelectorAll(".paper-body pre").forEach((pre, index) => {
      const buttons = pre.querySelectorAll('[data-md-type="copy"][data-clipboard-target]');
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

  // The same native disclosure holds the outline on desktop and mobile.
  const tools = document.querySelector(".paper-header--reading");
  const article = document.querySelector(".paper-article");
  if (tools && article) {
    const settings = tools.querySelector(".paper-font");
    const controls = settings.querySelectorAll("input[type=radio]");
    const apply = input => { article.dataset[input.name] = input.value; };
    for (const input of controls) {
      try {
        if (localStorage.getItem("paper:" + input.name) === input.value) input.checked = true;
      } catch { /* The current tab still works without storage. */ }
      if (input.checked) apply(input);
      input.addEventListener("change", () => {
        apply(input);
        try { localStorage.setItem("paper:" + input.name, input.value); } catch {}
      });
    }
    settings.hidden = false;

    function closeTools(restoreFocus, except) {
      for (const panel of tools.querySelectorAll('details[name="reader-tool"][open]')) {
        if (panel === except) continue;
        panel.open = false;
        if (restoreFocus) panel.querySelector("summary").focus({ preventScroll: true });
      }
    }
    document.addEventListener("click", event => {
      closeTools(false, event.target.closest("a") ? null : event.target.closest("details"));
    });
    document.addEventListener("focusin", event => {
      closeTools(false, event.target.closest("details"));
    });
    document.addEventListener("keydown", event => {
      if (event.key === "Escape") closeTools(true);
    });
    matchMedia("(max-width: 600px)").addEventListener("change", () => closeTools(false));
  }

  const toc = document.querySelector(".paper-toc");
  if (toc && article) {
    const links = Array.from(toc.querySelectorAll('.paper-toc-list a[href^="#"]'));
    const targets = new Map();
    for (const link of links) {
      const heading = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      if (heading) targets.set(heading, link);
    }
    let current;
    let positions = [];
    let scrollPending = false;
    let measurePending = false;
    function select(heading) {
      if (current === heading) return;
      targets.get(current)?.removeAttribute("aria-current");
      current = heading;
      targets.get(heading)?.setAttribute("aria-current", "location");
    }
    toc.addEventListener("toggle", () => {
      if (!toc.open) return;
      const link = targets.get(current);
      const menu = toc.querySelector(".paper-menu");
      if (link && menu) menu.scrollTop = link.offsetTop - menu.clientHeight / 3;
    });
    function update() {
      scrollPending = false;
      // Keep the current section selected through long paragraphs and when
      // scrolling back upward. Geometry is measured only after layout changes.
      const readingLine = window.scrollY + Math.min(128, window.innerHeight * .2);
      let active = positions[0]?.heading;
      for (const item of positions) {
        if (item.top > readingLine) break;
        active = item.heading;
      }
      if (active) select(active);
    }
    function measure() {
      measurePending = false;
      positions = Array.from(targets.keys(), heading => ({ heading, top: heading.getBoundingClientRect().top + window.scrollY }));
      update();
    }
    function scheduleMeasure() {
      if (measurePending) return;
      measurePending = true;
      requestAnimationFrame(measure);
    }
    window.addEventListener("scroll", () => {
      if (scrollPending) return;
      scrollPending = true;
      requestAnimationFrame(update);
    }, { passive: true });
    window.addEventListener("resize", scheduleMeasure);
    window.addEventListener("load", scheduleMeasure);
    article.addEventListener("load", scheduleMeasure, true);
    article.querySelectorAll("details").forEach(detail => detail.addEventListener("toggle", scheduleMeasure));
    if ("ResizeObserver" in window) new ResizeObserver(scheduleMeasure).observe(article);
    document.fonts?.ready.then(scheduleMeasure);
    measure();
  }

  const comments = document.querySelector("[data-paper-comments]");
  if (comments) {
    const button = comments.querySelector("button");
    const status = comments.querySelector("[role=status]");
    const container = comments.querySelector(".giscus");
    const theme = () => document.body.dataset.mdColorScheme === "slate" ? "transparent_dark" : "light";
    button.addEventListener("click", () => {
      if (container.querySelector("script")) return;
      button.disabled = true;
      button.textContent = "正在加载评论…";
      const script = document.createElement("script");
      script.src = "https://giscus.app/client.js";
      script.async = true;
      script.crossOrigin = "anonymous";
      const attributes = { repo: "scandishoper/shoper-docs", "repo-id": "R_kgDORRSjbg", category: "General", "category-id": "DIC_kwDORRSjbs4C2iWN", mapping: "pathname", strict: "0", "reactions-enabled": "1", "emit-metadata": "0", "input-position": "bottom", theme: theme(), lang: "zh-CN" };
      Object.entries(attributes).forEach(([key, value]) => script.setAttribute(`data-${key}`, value));
      script.addEventListener("load", () => { button.hidden = true; status.textContent = "评论由 GitHub Discussions 提供。"; });
      script.addEventListener("error", () => { script.remove(); button.disabled = false; button.textContent = "重试加载评论"; status.textContent = "评论暂时无法加载，也可以通过下方链接前往 GitHub 交流。"; });
      container.appendChild(script);
    });
    new MutationObserver(() => {
      const frame = container.querySelector("iframe.giscus-frame");
      frame?.contentWindow?.postMessage({ giscus: { setConfig: { theme: theme() } } }, "https://giscus.app");
    }).observe(document.body, { attributes: true, attributeFilter: ["data-md-color-scheme"] });
  }
})();
