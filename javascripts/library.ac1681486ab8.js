/* Local-only reading history. A bookmark has an independent lifetime. */
(() => {
  const key = "paper:reading:v1";
  const article = document.querySelector("[data-article-key]");
  const library = document.querySelector("[data-library]");
  const home = document.querySelector(".paper-continue");
  const course = document.querySelector("[data-course]");
  if (!article && !library && !home && !course) return;

  function read() {
    try {
      const data = JSON.parse(localStorage.getItem(key) || "{}") || {};
      return {
        paused: data.paused === true,
        saved: { ...data.saved },
        recent: { ...data.recent }
      };
    } catch { return null; }
  }
  function change(edit) {
    const data = read();
    if (!data) return false;
    edit(data);
    try {
      localStorage.setItem(key, JSON.stringify(data));
      return true;
    } catch { return false; }
  }
  const percent = record => Math.min(100, Math.max(0, Number(record?.percent) || 0));
  const ongoing = record => percent(record) > 0 && percent(record) < 100;
  const label = record => percent(record) === 100 ? "已读完" :
    (ongoing(record) ? "继续阅读 · " + percent(record) + "%" : "");
  const resumeURL = href => {
    const url = new URL(href, location.href);
    url.searchParams.set("resume", "1");
    return url.href;
  };
  let refresh;

  if (home) {
    const available = new Set(JSON.parse(home.dataset.paths));
    const base = new URL(home.dataset.base + "/", location.href);
    refresh = () => {
      const candidates = Object.entries(read()?.recent || {})
        .filter(([path, record]) => available.has(path) && ongoing(record))
        .sort((a, b) => b[1].at - a[1].at);
      home.hidden = !candidates.length;
      if (home.hidden) return;
      const [path, record] = candidates[0];
      home.querySelector("a").href = resumeURL(new URL(path, base));
      home.querySelector("strong").textContent = record.title;
      home.querySelector("small").textContent = percent(record) + "% →";
    };
  }

  if (course) {
    const entries = [...course.querySelectorAll("[data-entry]")];
    refresh = () => {
      const data = read();
      let completed = 0;
      for (const item of entries) {
        const record = data?.recent[item.dataset.entry];
        if (percent(record) === 100) completed++;
        const note = item.querySelector("[data-read-label]");
        note.textContent = label(record);
        note.hidden = !note.textContent;
        const link = item.querySelector("a");
        const url = new URL(link.href);
        url.searchParams.delete("resume");
        link.href = ongoing(record) ? resumeURL(url) : url;
      }
      course.querySelector("[data-course-summary]").textContent = data && !data.paused
        ? "已读完 " + completed + " / " + entries.length + " 篇" : entries.length + " 篇笔记";
    };
  }

  if (library) {
    const tools = library.querySelector("[data-library-tools]");
    const error = library.querySelector("[data-storage-error]");
    const remember = library.querySelector("[data-remember]");
    const clear = library.querySelector("[data-clear]");
    const entries = library.querySelector("#paper-catalog").content;
    const catalog = new Map([...entries.querySelectorAll("li")].map(el => [el.dataset.entry, el]));
    const list = library.querySelector("ol");
    const tabs = [...library.querySelectorAll("[data-view]")];
    const message = library.querySelector(".paper-library-message");
    const undo = message.querySelector("button");
    const empty = library.querySelector("[data-empty]");
    let restore;
    const view = () => location.hash === "#saved" ? "saved" : "recent";

    function notice(text, edit) {
      restore = edit;
      undo.hidden = !restore;
      message.querySelector("span").textContent = text;
      message.hidden = false;
    }
    function update(edit) {
      if (!change(edit)) {
        notice("无法保存修改，请检查浏览器存储设置。");
        refresh();
        return false;
      }
      refresh();
      return true;
    }
    refresh = () => {
      const data = read();
      error.hidden = !!data;
      tools.hidden = !data;
      if (!data) return;
      const current = view();
      const saved = current === "saved";
      const keys = group => Object.keys(data[group]).filter(path => catalog.has(path) && data[group][path]);
      for (const tab of tabs) {
        tab.setAttribute("aria-pressed", String(tab.dataset.view === current));
        tab.querySelector("span").textContent = keys(tab.dataset.view).length;
      }
      remember.checked = !data.paused;
      clear.hidden = !keys("recent").length;
      const stamp = path => saved ? data.saved[path] : data.recent[path].at;
      const paths = keys(current).sort((a, b) => stamp(b) - stamp(a));
      empty.hidden = paths.length > 0;
      empty.textContent = saved ? "还没有收藏。打开文章，点标题下方的书签即可收藏。" :
        (data.paused ? "已暂停记录阅读进度。" : "还没有阅读记录。开始阅读后，进度会保存在这里。");
      list.replaceChildren();
      for (const path of paths) {
        const row = catalog.get(path).cloneNode(true);
        const record = data.recent[path];
        const info = [label(record), ongoing(record) && record.section].filter(Boolean).join(" · ");
        row.querySelector("[data-read-label]").textContent = info ? " · " + info : "";
        const link = row.querySelector("a");
        if (ongoing(record)) link.href = resumeURL(link.href);
        const button = row.querySelector("[data-remove]");
        button.textContent = saved ? "取消收藏" : "移除";
        button.setAttribute("aria-label", button.textContent + "《" + row.querySelector(".paper-shelf-title").textContent + "》");
        list.append(row);
      }
    };
    list.addEventListener("click", event => {
      const button = event.target.closest("[data-remove]");
      if (!button) return;
      const path = button.closest("li").dataset.entry;
      const group = view();
      let removed;
      if (!update(data => {
        removed = data[group][path];
        delete data[group][path];
      })) return;
      notice(group === "saved" ? "已取消收藏。" : "已移除这条阅读记录。", data => {
        data[group][path] ??= removed;
      });
      undo.focus({ preventScroll: true });
    });
    undo.addEventListener("click", () => {
      if (!restore || !update(restore)) return;
      notice("已恢复。");
      tabs.find(tab => tab.dataset.view === view()).focus({ preventScroll: true });
    });
    remember.addEventListener("change", () => {
      if (update(data => { data.paused = !remember.checked; })) {
        notice(remember.checked ? "已恢复记录。" : "已暂停记录，仍可收藏文章。");
      }
    });
    clear.addEventListener("click", () => {
      if (!confirm("清空这个浏览器里的全部阅读记录？收藏会保留。")) return;
      if (update(data => { data.recent = {}; })) {
        notice("已清空阅读记录。");
        remember.focus({ preventScroll: true });
      }
    });
    for (const tab of tabs) tab.addEventListener("click", () => {
      history.replaceState(history.state, "", "#" + tab.dataset.view);
      message.hidden = true;
      refresh();
    });
    window.addEventListener("hashchange", refresh);
  }

  if (article) {
    const path = article.dataset.articleKey;
    const body = document.querySelector(".paper-body");
    const header = document.querySelector(".paper-header");
    const mark = article.querySelector(".paper-bookmark");
    const status = document.querySelector(".paper-local-status");
    const prompt = document.querySelector(".paper-resume");
    const progress = document.querySelector(".paper-progress");
    const bar = progress.firstElementChild;
    const url = new URL(location.href);
    const targeted = !!url.hash || url.searchParams.has("h") || url.searchParams.has("giscus");
    const resume = url.searchParams.get("resume") === "1" && !targeted;
    if (url.searchParams.has("resume")) {
      url.searchParams.delete("resume");
      history.replaceState(history.state, "", url);
    }
    let record = read()?.recent[path];
    let offer = ongoing(record) && !targeted && !resume;
    let pending = false;
    let frame, timer;
    const clamp = n => Math.max(0, Math.min(1, n));
    // Use the same line as the chapter outline, including before the header sticks.
    const line = () => Math.max(100, header.offsetHeight + (parseFloat(getComputedStyle(header).top) || 0) + 35);
    const fraction = () => {
      const box = body.getBoundingClientRect();
      const range = box.height + line() - innerHeight;
      if (range <= 0) return box.bottom <= innerHeight + 1 ? 1 : 0;
      return clamp((line() - box.top) / range);
    };
    const failure = () => {
      status.textContent = "无法保存，请检查浏览器的本地存储设置。";
    };
    function paint() {
      frame = 0;
      const value = fraction();
      bar.style.transform = "scaleX(" + value + ")";
      progress.setAttribute("aria-valuenow", String(Math.floor(100 * value)));
    }

    refresh = () => {
      const data = read();
      mark.hidden = !data;
      const saved = !!data?.saved[path];
      const action = saved ? "取消收藏" : "收藏文章";
      mark.title = action;
      mark.setAttribute("aria-label", action);
      mark.setAttribute("aria-pressed", String(saved));
      mark.querySelector("span").textContent = saved ? "已收藏" : "收藏";
      record = data?.recent[path];
      prompt.hidden = !offer || !ongoing(record);
      if (prompt.hidden) return;
      prompt.querySelector("[data-percent]").textContent = percent(record) + "%";
      prompt.querySelector(".paper-resume-section").textContent = record.section || "";
    };
    mark.addEventListener("click", () => {
      status.textContent = "";
      if (!change(data => {
        if (data.saved[path]) delete data.saved[path];
        else data.saved[path] = Date.now();
      })) failure();
      refresh();
    });

    // Save a block relative to its chapter. A pixel coordinate goes stale
    // when fonts or the viewport change between visits.
    function position() {
      const top = line();
      const blocks = body.children;
      let index = 0;
      let end = blocks.length;
      while (end - index > 1) {
        const mid = Math.floor((index + end) / 2);
        if (blocks[mid].getBoundingClientRect().top > top) end = mid;
        else index = mid;
      }
      const block = blocks[index];
      if (!block) return {};
      const box = block.getBoundingClientRect();
      let chapter = index;
      while (chapter >= 0 && !blocks[chapter].matches("h1,h2,h3,h4,h5,h6")) chapter--;
      const heading = blocks[chapter];
      return {
        anchor: heading?.id || "",
        section: heading?.textContent.replace(/¶\s*$/, "").trim().slice(0, 90) || "",
        block: heading?.id ? index - chapter : index,
        offset: clamp((top - box.top) / Math.max(1, box.height))
      };
    }
    function save() {
      if (!pending) return;
      pending = false;
      const data = read();
      if (!data || data.paused) return;
      const value = fraction();
      const previous = data.recent[path];
      if (value === 0 && previous) return;
      const next = {
        title: article.dataset.title, at: Date.now(),
        percent: value ? Math.max(1, Math.floor(value * 100)) : 0,
        ...position()
      };
      if (!change(state => { state.recent[path] = next; })) failure();
    }
    function schedule() {
      pending = true;
      clearTimeout(timer);
      timer = setTimeout(save, 450);
    }
    function jump() {
      if (!ongoing(record)) return;
      offer = false;
      prompt.hidden = true;
      const blocks = Array.from(body.children);
      const start = record.anchor ? blocks.findIndex(el => el.id === record.anchor) : 0;
      const block = start >= 0 && blocks[start + record.block];
      const box = (block || body).getBoundingClientRect();
      const distance = block ? box.height * clamp(record.offset) :
        Math.max(0, box.height + line() - innerHeight) * percent(record) / 100;
      window.scrollBy({top: box.top - line() + distance, behavior: "instant"});
      paint();
    }
    prompt.querySelector("[data-resume]").addEventListener("click", jump);
    prompt.querySelector("[data-restart]").addEventListener("click", () => {
      if (!change(data => { delete data.recent[path]; })) return failure();
      offer = false;
      refresh();
      schedule();
    });

    progress.hidden = false;
    paint();
    let width = innerWidth;
    let reflow = false;
    window.addEventListener("scroll", () => {
      if (!frame) frame = requestAnimationFrame(paint);
      if (!reflow) schedule();
    }, {passive: true});
    window.addEventListener("resize", () => {
      // Chrome may scroll to preserve an anchor while switching layouts.
      // That scroll doesn't represent a newly read paragraph.
      if (width !== innerWidth) {
        width = innerWidth;
        reflow = true;
        pending = false;
        requestAnimationFrame(() => requestAnimationFrame(() => { reflow = false; }));
      }
      paint();
    });
    if ("ResizeObserver" in window) new ResizeObserver(paint).observe(body);
    window.addEventListener("pagehide", save);
    document.addEventListener("visibilitychange", () => { if (document.hidden) save(); });
    if (!record) schedule();
    if (resume && ongoing(record)) {
      // Wait for code folding, typesetting and font metrics before restoring.
      const restore = async () => {
        try { await window.MathJax?.startup?.promise; } catch { /* keep the TeX fallback */ }
        await document.fonts.ready;
        requestAnimationFrame(() => requestAnimationFrame(() => {
          if (scrollY < 2 && !location.hash) jump();
        }));
      };
      if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", restore, {once: true});
      else restore();
    }
  }

  refresh();
  window.addEventListener("storage", event => {
    if (!event.key || event.key === key) refresh();
  });
  window.addEventListener("pageshow", event => { if (event.persisted) refresh(); });
})();
