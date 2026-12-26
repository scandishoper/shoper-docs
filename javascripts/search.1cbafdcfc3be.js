/* Search the public MkDocs index by page. Keep a Chinese word intact, require
 * every term, and keep punctuation in technical names such as C++ and g++. */
(() => {
  const dialog = document.querySelector("#paper-search");
  const triggers = document.querySelectorAll("[data-paper-search]");
  if (!dialog || !triggers.length) return;
  let opener;

  const form = dialog.querySelector("form");
  const query = form.elements.query;
  const clear = form.querySelector('[type="reset"]');
  const status = dialog.querySelector('[role="status"]');
  const retry = dialog.querySelector("[data-paper-search-retry]");
  const list = dialog.querySelector("ol");
  const base = new URL(dialog.dataset.base + "/", location.href);
  const params = new URLSearchParams(location.search);

  function patterns(value) {
    const words = value.normalize("NFKC").trim().toLowerCase()
      .replace(/([a-z])\s+(?=\d)/g, "$1").split(/\s+/).filter(Boolean);
    return Array.from(new Set(words), word => {
      const literal = word.replace(/[.*+?^{}$()|[\]\\]/g, "\\$&");
      return new RegExp(literal.replace(/([a-z])(?=\d)/g, "$1\\s*"), "iu");
    });
  }

  // Decode the markup in Material's index in an inert template. Only plain
  // text is ever inserted into the result list.
  function indexPages(docs) {
    const pages = new Map();
    const template = document.createElement("template");
    function plain(html) {
      template.innerHTML = html;
      return template.content.textContent.replace(/\u200b/g, "").replace(/\s+/g, " ").trim();
    }
    for (const entry of docs) {
      const path = entry.location.split("#")[0];
      const title = plain(entry.title);
      if (!pages.has(path)) pages.set(path, { path, sections: [] });
      const page = pages.get(path);
      if (entry.location === path) {
        const { article = {} } = entry;
        page.title = article.title || title;
        page.date = article.date || "";
        page.group = [article.category, article.series].filter(Boolean).join(" / ");
        page.labels = [page.group, article.topic, ...(entry.tags || [])].filter(Boolean);
        page.languages = (article.languages || []).map(lang => {
          if (/^(?:cpp|cxx|c\+\+)$/i.test(lang)) return "C++ cpp cxx";
          if (/^(?:asm|gas|nasm)$/i.test(lang)) return "ASM " + lang;
          if (/^(?:bash|sh|shell)$/i.test(lang)) return "Bash sh shell";
          return lang;
        });
      }
      page.sections.push({ location: entry.location, title, text: plain(entry.text) });
    }
    return Array.from(pages.values()).filter(page => page.title);
  }

  function match(page, terms) {
    let score = 0;
    for (const term of terms) {
      if (term.test(page.title)) score += 100;
      else if (page.labels.some(label => term.test(label))) score += 60;
      else if (page.sections.some(section => term.test(section.title))) score += 35;
      else if (page.languages.some(lang => term.test(lang))) score += 15;
      else if (page.sections.some(section => term.test(section.text))) score += 1;
      else return null;
    }

    const hits = [];
    for (const section of page.sections) {
      let relevance = 0;
      for (const term of terms) {
        if (term.test(section.title)) relevance += 3;
        if (term.test(section.text)) relevance++;
      }
      if (relevance) hits.push({ ...section, relevance });
    }
    hits.sort((a, b) => b.relevance - a.relevance);
    return { page, score, hits };
  }

  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }

  function result({ page, hits }, terms, needle, highlightPattern) {
    const row = element("li", "");
    const first = hits[0] || page.sections[0];
    const titleMatch = terms.every(term => term.test(page.title));
    const link = (section, text) => {
      const a = element("a", text);
      const url = new URL(section.location, base);
      url.searchParams.set("h", needle);
      a.href = url.href;
      return a;
    };
    const main = link(titleMatch ? page.sections[0] : first, "");
    main.append(element("strong", page.title));
    const meta = [page.group, page.date].filter(Boolean).join(" · ");
    if (meta) main.append(element("small", meta));
    if (first.location !== page.path && !titleMatch) main.append(element("p", first.title));
    const position = first.text.search(highlightPattern);
    const start = Math.max(0, position - 26);
    const excerpt = first.text.slice(start, start + 105);
    if (excerpt) main.append(element("p", (start ? "…" : "") + excerpt +
      (start + excerpt.length < first.text.length ? "…" : "")));
    row.append(main);

    const other = hits.filter(hit => hit.location !== page.path && (titleMatch || hit !== first));
    if (other.length) {
      const details = element("details", "");
      details.append(element("summary", "另有 " + other.length + " 个匹配章节"));
      for (const hit of other) details.append(link(hit, hit.title));
      row.append(details);
    }
    return row;
  }

  // Highlight text nodes only. The search string is never parsed as HTML.
  function highlight(root, re) {
    if (!root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const matches = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.parentElement.closest("script, style, .arithmatex, mark")) continue;
      if (node.data.search(re) >= 0) matches.push(node);
    }
    for (const node of matches) {
      const fragment = document.createDocumentFragment();
      let last = 0;
      for (const hit of node.data.matchAll(re)) {
        const mark = element("mark", hit[0]);
        mark.className = "paper-hit";
        fragment.append(node.data.slice(last, hit.index), mark);
        last = hit.index + hit[0].length;
      }
      fragment.append(node.data.slice(last));
      node.replaceWith(fragment);
    }
  }

  let pages, loading;
  function update() {
    const needle = query.value.trim();
    clear.hidden = !query.value;
    retry.hidden = true;
    list.replaceChildren();
    list.scrollTop = 0;
    if (!needle) {
      status.textContent = "输入关键词搜索文章";
      return;
    }
    if (!pages) {
      status.textContent = "正在加载搜索索引…";
      if (loading) return;
      loading = fetch(dialog.dataset.index)
        .then(response => {
          if (!response.ok) throw new Error(response.statusText);
          return response.json();
        })
        .then(index => { pages = indexPages(index.docs); update(); })
        .catch(() => {
          if (!query.value.trim()) return;
          status.textContent = "暂时无法加载搜索索引";
          retry.hidden = false;
        })
        .finally(() => { loading = null; });
      return;
    }

    const terms = patterns(needle);
    if (!terms.length) return;
    const results = pages.map(page => match(page, terms)).filter(Boolean)
      .sort((a, b) => b.score - a.score || b.page.date.localeCompare(a.page.date));
    status.textContent = results.length ? "找到 " + results.length + " 个结果" : "没有找到符合条件的结果";
    const re = new RegExp(terms.map(t => t.source).join("|"), "giu");
    for (const item of results) list.append(result(item, terms, needle, re));
    highlight(list, re);
  }

  function open(trigger) {
    opener = trigger || (document.activeElement === document.body ? triggers[0] : document.activeElement);
    dialog.showModal();
    query.focus({ preventScroll: true });
    query.select();
    update();
  }

  const recovery = document.querySelector(".paper-recovery-search");
  if (recovery) {
    recovery.hidden = false;
    const input = recovery.elements.q;
    recovery.addEventListener("submit", event => {
      event.preventDefault();
      query.value = input.value.trim();
      open(input);
    });
  }
  for (const trigger of triggers) {
    trigger.hidden = false;
    trigger.addEventListener("click", () => open(trigger));
  }
  dialog.querySelector("[data-paper-search-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => {
    if (event.target === dialog || event.target.closest("a")) dialog.close();
  });
  dialog.addEventListener("close", () => {
    (opener?.getClientRects().length ? opener : triggers[0]).focus({ preventScroll: true });
    if (params.has("q")) {
      const url = new URL(location.href);
      url.searchParams.delete("q");
      history.replaceState(history.state, "", url);
    }
  });
  query.addEventListener("input", event => { if (!event.isComposing) update(); });
  query.addEventListener("compositionend", update);
  form.addEventListener("reset", event => {
    event.preventDefault();
    query.value = "";
    query.focus();
    update();
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    list.querySelector("a")?.click();
  });
  retry.addEventListener("click", () => { query.focus(); update(); });

  document.addEventListener("keydown", event => {
    if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey ||
        document.querySelector(".paper-code-view[open], .paper-privacy[open], .paper-photo[open]")) return;
    if (!dialog.open) {
      if (!["/", "s", "f"].includes(event.key) ||
          event.target.isContentEditable || event.target.matches("textarea, select, input:not([type=radio], [type=checkbox])")) return;
      event.preventDefault();
      open();
      return;
    }
    if (!["Tab", "ArrowUp", "ArrowDown"].includes(event.key)) return;
    // Closed <details> children may still report non-empty layout rectangles.
    const links = "li > a, details[open] a";
    const selector = event.key === "Tab" ? "input, button:not([hidden]), summary, " + links : "input, " + links;
    const controls = Array.from(dialog.querySelectorAll(selector));
    const current = Math.max(0, controls.indexOf(document.activeElement));
    const step = event.shiftKey || event.key === "ArrowUp" ? -1 : 1;
    event.preventDefault();
    controls[(current + step + controls.length) % controls.length].focus();
  });

  if (params.has("h")) {
    const terms = patterns(params.get("h").slice(0, 160));
    if (terms.length) highlight(document.querySelector(".paper-body, .paper-course"), new RegExp(terms.map(t => t.source).join("|"), "giu"));
  }
  if (params.has("q") && !document.querySelector(".paper-privacy[open]")) {
    query.value = params.get("q").slice(0, 160);
    open();
  }
})();
