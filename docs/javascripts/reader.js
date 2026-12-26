/* Reading controls enhance the existing document and its native links. */
(() => {
  const article = document.querySelector(".paper-article");
  const body = article?.querySelector(".paper-body");
  if (!body) return;

  function preference(name) {
    try { return localStorage.getItem("paper:" + name); } catch { return null; }
  }
  function save(name, value) {
    try {
      if (value === null) localStorage.removeItem("paper:" + name);
      else localStorage.setItem("paper:" + name, value);
    } catch { /* A blocked storage area should not disable this tab. */ }
  }

  const header = document.querySelector(".paper-header--reading");
  const settings = header?.querySelector(".paper-font");
  const toc = header?.querySelector(".paper-toc");
  const readingLine = () => Math.max(100, (header?.getBoundingClientRect().bottom || 0) + 35);

  function closePopups(restore, except) {
    for (const panel of document.querySelectorAll('.paper-header details[name="reader-tool"][open]')) {
      if (panel === except) continue;
      panel.open = false;
      if (restore) panel.querySelector("summary").focus({ preventScroll: true });
    }
  }
  document.addEventListener("click", event => {
    if (event.target.closest(".paper-series-open")) return;
    closePopups(false, event.target.closest("a") ? null : event.target.closest("details"));
  });
  document.addEventListener("focusin", event => closePopups(false, event.target.closest("details")));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.defaultPrevented && !event.isComposing) closePopups(true);
  });
  matchMedia("(max-width: 600px)").addEventListener("change", () => closePopups(false));

  function setupOutline() {
    const tabs = Array.from(toc.querySelectorAll('[role="tab"]'));
    const sections = toc.querySelector("#paper-sections");
    const series = toc.querySelector("#paper-series");
    const input = toc.querySelector("input[type=search]");
    const expand = toc.querySelector("[data-expand]");
    const empty = toc.querySelector(".paper-outline-empty");
    const rail = matchMedia("(min-width: 1280px) and (min-height: 560px)");
    const close = toc.querySelector(".paper-outline-close");
    const opener = article.querySelector(".paper-series-open");
    const summary = toc.querySelector("summary");
    const entries = [];
    const branches = [];
    let active;
    let query = "";
    let expandAll = false;
    let side = false;

    for (const link of toc.querySelectorAll(".paper-toc-list a")) {
      const heading = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      if (!heading) continue;
      const row = link.parentElement;
      const nested = row.querySelector(":scope > ul");
      const item = { row, link, heading, nested, label: normalize(link.textContent) };
      entries.push(item);
      if (!nested) continue;
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "paper-branch";
      toggle.setAttribute("aria-label", link.textContent.trim() + " 的子目录");
      toggle.setAttribute("aria-controls", nested.id = "__paper_branch_" + entries.length);
      toggle.addEventListener("click", () => {
        item.open = nested.hidden;
        fold(item, item.open);
        updateAction();
      });
      row.insertBefore(toggle, link);
      item.toggle = toggle;
      branches.push(item);
    }

    function normalize(value) {
      return value.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
    }
    function fold(item, open) {
      item.nested.hidden = !open;
      item.toggle.setAttribute("aria-expanded", String(open));
    }
    function updateAction() {
      if (!expand) return;
      expand.textContent = branches.every(item => !item.nested.hidden) ? "全部收起" : "全部展开";
    }
    function display() {
      // Start with the main sections. Follow the current branch unless the
      // reader has explicitly opened or closed it in this view.
      for (const item of branches) {
        const current = !!active && item.row.contains(active.link);
        fold(item, item.open ?? (expandAll || current));
      }
      updateAction();
    }
    function bringIntoView(link, center = false) {
      if (!toc.open || !link?.getClientRects().length) return;
      const scroller = link.closest(".paper-outline-scroll");
      const item = link.getBoundingClientRect();
      const bounds = scroller.getBoundingClientRect();
      if (center || item.top < bounds.top || item.bottom > bounds.bottom) {
        scroller.scrollTop += item.top - bounds.top - bounds.height * .28;
      }
    }
    function reveal() {
      if (query) return;
      const link = series && !series.hidden ? series.querySelector("[aria-current]") : active?.link;
      bringIntoView(link, true);
    }
    function switchPage(tab) {
      for (const button of tabs) {
        const selected = button === tab;
        button.setAttribute("aria-selected", String(selected));
        button.tabIndex = selected ? 0 : -1;
        document.getElementById(button.getAttribute("aria-controls")).hidden = !selected;
      }
      reveal();
    }
    if (tabs.length) {
      toc.querySelector('[role="tablist"]').hidden = false;
      for (const tab of tabs) {
        const panel = document.getElementById(tab.getAttribute("aria-controls"));
        panel.setAttribute("role", "tabpanel");
        panel.setAttribute("aria-labelledby", tab.id);
        tab.addEventListener("click", () => switchPage(tab));
        tab.addEventListener("keydown", event => {
          if (!["Home", "End", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
          event.preventDefault();
          const next = event.key === "Home" ? tabs[0] : event.key === "End" ? tabs[1] : tabs.find(t => t !== tab);
          next.focus();
          switchPage(next);
        });
      }
      switchPage(tabs[0]);
    }

    function filter() {
      query = normalize(input.value);
      if (query) {
        // Visit children before parents so each result keeps its context.
        for (let i = entries.length - 1; i >= 0; i--) {
          const item = entries[i];
          const descendant = item.nested?.querySelector(":scope > li:not([hidden])");
          item.row.hidden = !item.label.includes(query) && !descendant;
          if (item.nested) fold(item, !!descendant);
        }
      } else {
        entries.forEach(item => { item.row.hidden = false; });
        display();
      }
      empty.hidden = !query || entries.some(item => !item.row.hidden);
      expand.hidden = !!query || !branches.length;
      toc.classList.toggle("is-filtering", !!query);
      sections.querySelector(".paper-outline-scroll").scrollTop = 0;
    }
    if (sections) {
      toc.querySelector(".paper-outline-tools").hidden = !branches.length && entries.length < 10;
      input.hidden = entries.length < 10;
      expand.hidden = !branches.length;
      input.addEventListener("input", filter);
      input.addEventListener("keydown", event => {
        if (event.isComposing) return;
        if (event.key === "Escape" && input.value) {
          event.preventDefault();
          input.value = "";
          filter();
          reveal();
        }
        if (event.key === "Enter" && query) {
          event.preventDefault();
          entries.find(item => item.label.includes(query))?.link.click();
        }
      });
      expand.addEventListener("click", () => {
        expandAll = branches.some(item => item.nested.hidden);
        for (const item of branches) item.open = expandAll;
        display();
        if (!expandAll) sections.querySelector(".paper-outline-scroll").scrollTop = 0;
      });
      sections.addEventListener("click", event => {
        const link = event.target.closest("a");
        if (!link) return;
        if (query) {
          input.value = "";
          filter();
        }
        const heading = document.getElementById(decodeURIComponent(link.hash.slice(1)));
        if (heading) {
          heading.tabIndex = -1;
          heading.focus({ preventScroll: true });
        }
      });
      display();
    }
    function updateLayout() {
      side = rail.matches && toc.hasAttribute("data-dockable");
      toc.toggleAttribute("data-side", side);
      if (side) toc.removeAttribute("name");
      else toc.setAttribute("name", "reader-tool");
      toc.open = side && preference("outline") !== "closed";
      if (toc.open) reveal();
    }
    toc.addEventListener("toggle", () => {
      if (side) save("outline", toc.open ? "open" : "closed");
      if (toc.open) reveal();
    });
    close.hidden = false;
    close.addEventListener("click", () => {
      toc.open = false;
      summary.focus({ preventScroll: true });
    });
    if (opener) {
      opener.hidden = false;
      opener.addEventListener("click", () => {
        closePopups(false, toc);
        toc.open = true;
        if (tabs.length) switchPage(tabs[1]);
        (tabs[1] || series.querySelector("[aria-current]")).focus({ preventScroll: true });
        reveal();
      });
    }
    toc.dataset.ready = "";
    updateLayout();
    rail.addEventListener("change", updateLayout);

    if (!entries.length) return;
    let needsMeasure = true;
    let pending = false;
    function update() {
      pending = false;
      if (needsMeasure) {
        for (const item of entries) item.top = item.heading.getBoundingClientRect().top + scrollY;
        needsMeasure = false;
      }
      const line = scrollY + readingLine();
      let next = null;
      for (const item of entries) {
        if (item.top > line) break;
        next = item;
      }
      if (active === next) return;
      active?.link.removeAttribute("aria-current");
      active = next;
      active?.link.setAttribute("aria-current", "location");
      if (query) return;
      if (!active) {
        display();
        return;
      }
      for (const item of branches) {
        if (item.row.contains(active.link)) item.open = undefined;
      }
      display();
      if (!sections.hidden && !sections.matches(":focus-within, :hover")) bringIntoView(active.link);
    }
    function queue(measure = false) {
      needsMeasure ||= measure;
      if (!pending) requestAnimationFrame(update);
      pending = true;
    }
    window.addEventListener("scroll", () => queue(), { passive: true });
    window.addEventListener("resize", () => queue(true));
    article.addEventListener("load", () => queue(true), true);
    body.addEventListener("toggle", () => queue(true), true);
    document.fonts?.ready.then(() => queue(true));
    if ("ResizeObserver" in window) new ResizeObserver(() => queue(true)).observe(article);
    update();
  }

  // Measure a character at the reading line, not the article's height ratio.
  // The same character survives reflow in a long paragraph or block of code.
  function preservePosition(change) {
    const line = readingLine();
    if (scrollY < 8 || body.getBoundingClientRect().top > line) return change();
    const rect = body.getBoundingClientRect();
    // Prefer an aligned chapter heading, even if the settings popover
    // covers the text on a narrow screen.
    let anchor = Array.from(body.querySelectorAll("h2,h3,h4,h5,h6")).find(heading =>
      Math.abs(heading.getBoundingClientRect().top - line) <= 14);
    for (const ratio of [.22, .48, .78]) {
      if (anchor) break;
      const x = rect.left + rect.width * ratio;
      const element = document.elementFromPoint(x, line);
      if (!body.contains(element)) continue;
      const pos = document.caretPositionFromPoint?.(x, line);
      const range = pos ? new Range() : document.caretRangeFromPoint?.(x, line);
      if (pos) range.setStart(pos.offsetNode, pos.offset);
      if (range && body.contains(range.startContainer) && range.startContainer.nodeType === Node.TEXT_NODE) {
        range.collapse(true);
        const box = range.getBoundingClientRect();
        if (box.height && Math.abs(box.top - line) < 42) {
          anchor = range;
          break;
        }
      }
    }
    if (!anchor) {
      anchor = Array.from(body.children).find(child => child.getBoundingClientRect().bottom > line);
    }
    if (!anchor) return change();
    const before = anchor.getBoundingClientRect().top;
    change();
    const delta = anchor.getBoundingClientRect().top - before;
    if (Math.abs(delta) > .5) window.scrollBy({ top: delta, behavior: "instant" });
  }

  const programs = [];
  const languageNames = {
    "c++": "C++", cpp: "C++", cxx: "C++", c: "C", sh: "Bash", bash: "Bash",
    shell: "Bash", console: "Shell", cmake: "CMake", sql: "SQL", asm: "ASM",
    gas: "ASM", nasm: "ASM", powershell: "PowerShell", hcl: "HCL",
    javascript: "JavaScript", js: "JavaScript", python: "Python"
  };

  function iconButton(label, path) {
    const button = document.createElement("button");
    button.type = "button";
    button.title = label;
    button.setAttribute("aria-label", label);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const shape = document.createElementNS(svg.namespaceURI, "path");
    shape.setAttribute("d", path);
    svg.append(shape);
    button.append(svg);
    return button;
  }

  // Material copies through a temporary field under <body>. A modal dialog
  // makes that field inert, so keep the selection inside the visible dialog.
  async function copyInDialog(code, status) {
    const text = code.textContent.replace(/\n$/, "");
    let copied = false;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        copied = true;
      } catch { /* Fall back to selecting the original code below. */ }
    }
    if (!copied) {
      const selection = window.getSelection();
      selection.selectAllChildren(code);
      try { copied = document.execCommand("copy"); } catch { /* Keep text selected. */ }
      if (copied) selection.removeAllRanges();
    }
    status.textContent = copied ? "已复制" : "请手动复制";
  }

  function openCode(item) {
    const { block, code, zoom } = item;
    const dialog = document.createElement("dialog");
    dialog.className = "paper-code-view";
    dialog.setAttribute("aria-label", "展开阅读代码");
    // Move the real block. There is still only one set of line anchors and
    // one copy target, including in a very long listing.
    const placeholder = document.createElement("div");
    placeholder.style.height = block.getBoundingClientRect().height + "px";
    placeholder.style.marginBlock = getComputedStyle(block).marginBlock;
    const saved = [code.scrollLeft, code.scrollTop];
    block.replaceWith(placeholder);
    body.append(dialog);
    dialog.append(block);
    const status = document.createElement("span");
    status.setAttribute("role", "status");
    item.wrap.before(status);
    zoom.title = "退出展开";
    zoom.setAttribute("aria-label", zoom.title);
    zoom.setAttribute("autofocus", "");
    dialog.addEventListener("close", () => {
      status.remove();
      placeholder.replaceWith(block);
      dialog.remove();
      code.scrollTo(...saved);
      zoom.title = "展开阅读";
      zoom.setAttribute("aria-label", zoom.title);
      zoom.removeAttribute("autofocus");
      zoom.focus({ preventScroll: true });
    });
    dialog.addEventListener("click", event => {
      if (event.target.closest('[data-md-type="copy"]')) {
        event.stopPropagation();
        copyInDialog(code, status);
      } else if (event.target === dialog) dialog.close();
    });
    dialog.showModal();
    code.scrollTop = 0;
  }

  function setWrap(item, wrap) {
    item.code.classList.toggle("paper-wrap", wrap);
    item.wrap.setAttribute("aria-pressed", String(wrap));
    if (wrap) item.code.scrollLeft = 0;
  }
  function setFold(item, fold) {
    if (!item.fold) return;
    item.block.classList.toggle("paper-folded", fold);
    item.fold.setAttribute("aria-expanded", String(!fold));
    item.fold.textContent = fold ? "展开全部 " + item.lines + " 行" : "收起代码";
    if (fold) item.code.scrollTop = 0;
  }
  // Read all line boxes together, then apply layout changes. ResizeObserver
  // alone runs too late to preserve a paragraph when a font size changes.
  function layoutSnippets() {
    const layout = [];
    for (const { code, block, lines } of programs) {
      if (lines !== 1 || block.closest("dialog")) continue;
      const range = document.createRange();
      range.selectNodeContents(code.querySelector(':scope > [id^="__span"]') || code);
      const bounds = range.getBoundingClientRect();
      const room = code.clientWidth - block.querySelector(".paper-code-label").offsetWidth - 94;
      layout.push([block, bounds.width <= room &&
        bounds.height <= parseFloat(getComputedStyle(code).lineHeight) * 1.2]);
    }
    for (const [block, compact] of layout) block.classList.toggle("paper-compact", compact);
  }

  function setupCode() {
    for (const code of body.querySelectorAll(".highlight pre > code")) {
      const block = code.closest(".highlight");
      if (block.querySelector(".paper-code-tools")) continue;
      const lang = (Array.from(block.classList).find(c => c.startsWith("language-"))?.slice(9) || "").toLowerCase();
      const plain = ["", "text", "plaintext", "plain", "output"].includes(lang);
      const tools = document.createElement("div");
      tools.className = "paper-code-tools";
      const label = document.createElement("span");
      label.className = "paper-code-label";
      label.textContent = plain ? "" : languageNames[lang] || lang;
      const lines = code.textContent.replace(/\n$/, "").split("\n").length;
      const wrap = iconButton("自动换行", "M3 6h18M3 11h13a4 4 0 1 1 0 8h-5m3-3-3 3 3 3M3 16h4");
      const zoom = iconButton("展开阅读", "M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5");
      zoom.setAttribute("aria-haspopup", "dialog");
      wrap.className = "paper-code-wrap";
      zoom.className = "paper-code-zoom";
      tools.append(label, wrap, zoom);
      block.insertBefore(tools, code.parentElement);
      // Diagrams use the same text fences as prose, but depend on alignment.
      const diagram = plain && /[─│├└┌┐┬┘↓]|->| {3,}→/u.test(code.textContent);
      const item = { block, code, wrap, zoom, prose: plain && !diagram, lines };
      programs.push(item);
      wrap.addEventListener("click", () => setWrap(item, !code.classList.contains("paper-wrap")));
      zoom.addEventListener("click", () => {
        const view = block.closest("dialog");
        if (view) view.close();
        else openCode(item);
      });
      if (lines > 36) {
        const fold = document.createElement("button");
        fold.type = "button";
        fold.className = "paper-code-fold";
        if (!code.id) code.id = "__paper_source_" + programs.length;
        fold.setAttribute("aria-controls", code.id);
        fold.addEventListener("click", () => {
          const collapse = !block.classList.contains("paper-folded");
          setFold(item, collapse);
          if (collapse && block.getBoundingClientRect().top < readingLine()) {
            block.scrollIntoView({ block: "start", behavior: "instant" });
          }
        });
        block.append(fold);
        item.fold = fold;
      }
    }
    for (const { block } of programs) {
      const nav = block.querySelector("pre .md-code__nav");
      if (nav) block.querySelector(".paper-code-tools").append(nav);
    }
  }

  function revealAnchor(initial = false) {
    if (!location.hash) return;
    let id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; }
    const target = document.getElementById(id);
    const item = programs.find(item => item.block.contains(target));
    if (item && item.block.classList.contains("paper-folded")) setFold(item, false);
    if ((item || initial) && target && body.contains(target)) {
      target.scrollIntoView({ block: "start", behavior: "instant" });
    }
  }

  function setupSettings() {
    const radios = settings.querySelectorAll('input[type="radio"]');
    const wrap = settings.querySelector('[name="wrap"]');
    const fold = settings.querySelector('[name="fold"]');
    if (fold) fold.closest("label").hidden = !programs.some(item => item.fold);
    function apply(name) {
      for (const input of radios) {
        if (input.checked) article.dataset[input.name] = input.value;
      }
      for (const item of programs) {
        if (!name || name === "wrap") setWrap(item, item.prose || !!wrap?.checked);
        if (!name || name === "fold") setFold(item, !!fold?.checked && !item.code.querySelector(".paper-hit"));
      }
      layoutSnippets();
      updateTables();
    }
    for (const input of settings.querySelectorAll("input")) {
      const value = preference(input.name);
      if (input.type === "checkbox") {
        if (value !== null) input.checked = value === "true";
      } else if (input.value === value) input.checked = true;
      input.addEventListener("change", () => {
        preservePosition(() => apply(input.name));
        save(input.name, input.type === "checkbox" ? String(input.checked) : input.value);
      });
    }
    settings.querySelector(".paper-restore").addEventListener("click", () => {
      for (const name of ["size", "face", "wrap", "fold"]) save(name, null);
      for (const input of settings.querySelectorAll("input")) input.checked = input.defaultChecked;
      preservePosition(() => apply());
    });
    apply();
    settings.hidden = false;
  }

  const tableRegions = [];
  function updateTables() {
    const layout = tableRegions.map(({ scroll }) => ({
      wide: scroll.scrollWidth > scroll.clientWidth + 1,
      tall: scroll.scrollHeight > scroll.clientHeight + 1
    }));
    tableRegions.forEach(({ name, scroll }, i) => {
      const { wide, tall } = layout[i];
      scroll.classList.toggle("paper-table-wide", wide);
      if (wide || tall) {
        scroll.tabIndex = 0;
        scroll.setAttribute("role", "region");
        scroll.setAttribute("aria-label", name + (wide && tall ? "，可上下左右滚动" : wide ? "，可左右滚动" : "，可上下滚动"));
      } else {
        scroll.removeAttribute("role");
        scroll.removeAttribute("tabindex");
        scroll.removeAttribute("aria-label");
      }
    });
  }

  function setupTables() {
    const observer = "ResizeObserver" in window && new ResizeObserver(updateTables);
    for (const table of body.querySelectorAll("table")) {
      let scroll = table.closest(".paper-table-scroll, .md-typeset__scrollwrap");
      if (!scroll) {
        scroll = document.createElement("div");
        scroll.className = "paper-table-scroll";
        table.replaceWith(scroll);
        scroll.append(table);
      }
      scroll.classList.toggle("paper-table-long", table.rows.length > 12);
      const name = table.caption?.textContent || scroll.getAttribute("aria-label")?.split("，")[0] || "表格";
      tableRegions.push({ name, scroll });
      if (observer) {
        observer.observe(table);
        observer.observe(scroll);
      }
    }
  }

  function start() {
    setupCode();
    setupTables();
    if (settings) setupSettings();
    else {
      layoutSnippets();
      updateTables();
    }
    if (toc) setupOutline();
    requestAnimationFrame(() => revealAnchor(true));
    window.addEventListener("resize", layoutSnippets);
    window.addEventListener("hashchange", () => revealAnchor());
  }

  // Wait for Material to wrap tables and install copy controls. Wrapping
  // before DOMContentLoaded would leave two competing scroll containers.
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start, { once: true });
  else start();
})();
