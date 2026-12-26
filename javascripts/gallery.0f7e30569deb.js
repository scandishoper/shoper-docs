/* Progressive enhancement: linked figures retain their original destinations. */
(() => {
  const images = [...document.querySelectorAll(".paper-body img")].filter(image =>
    image.alt && !image.closest("a, button, picture, pre, .twemoji") && !image.classList.contains("twemoji")
  );
  for (const image of document.querySelectorAll(".paper-body img[srcset]")) {
    // A stale CDN or a missing derivative should not hide the original.
    const fallback = () => image.removeAttribute("srcset");
    if (image.complete && !image.naturalWidth) fallback();
    else image.addEventListener("error", fallback, { once: true });
  }
  if (!images.length || !window.HTMLDialogElement?.prototype.showModal) return;

  const dialog = document.createElement("dialog");
  dialog.className = "paper-photo";
  dialog.setAttribute("aria-label", "查看大图");
  dialog.innerHTML = '<div class="paper-photo-tools">' +
    '<button type="button" data-prev aria-label="上一张">←</button>' +
    '<span data-count></span>' +
    '<button type="button" data-next aria-label="下一张">→</button>' +
    '<button type="button" data-size>实际大小</button>' +
    '<a target="_blank" rel="noopener" aria-label="在新标签页打开原图">原图 ↗</a>' +
    '<button type="button" data-close aria-label="关闭大图" autofocus>×</button></div>' +
    '<div class="paper-photo-stage" tabindex="0" role="region" aria-label="图片，可滚动查看放大的部分"><img alt=""></div>' +
    '<p id="photo-caption" aria-live="polite"></p>';
  document.body.append(dialog);
  const stage = dialog.querySelector(".paper-photo-stage");
  const photo = stage.querySelector("img");
  const caption = dialog.querySelector("p");
  const prev = dialog.querySelector("[data-prev]");
  const next = dialog.querySelector("[data-next]");
  const size = dialog.querySelector("[data-size]");
  const count = dialog.querySelector("[data-count]");
  let index = 0;
  function zoom(actual) {
    stage.classList.toggle("is-large", actual);
    size.textContent = actual ? "适应屏幕" : "实际大小";
    if (actual) stage.focus({ preventScroll: true });
    stage.scrollTo(0, 0);
  }
  function show(position) {
    if (position < 0 || position >= images.length) return;
    index = position;
    const image = images[index];
    zoom(false);
    size.disabled = false;
    photo.alt = caption.textContent = image.alt;
    photo.src = dialog.querySelector("a").href = image.src;
    count.textContent = (index + 1) + " / " + images.length;
    prev.disabled = index === 0;
    next.disabled = index === images.length - 1;
    if (!dialog.open) dialog.showModal();
  }
  function toggle() { zoom(!stage.classList.contains("is-large")); }
  for (const [i, image] of images.entries()) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "paper-photo-open";
    button.setAttribute("aria-haspopup", "dialog");
    button.setAttribute("aria-label", "查看大图，" + image.alt);
    image.replaceWith(button);
    button.appendChild(image);
    button.addEventListener("click", () => show(i));
  }
  prev.addEventListener("click", () => show(index - 1));
  next.addEventListener("click", () => show(index + 1));
  size.addEventListener("click", toggle);
  photo.addEventListener("click", () => { if (!size.disabled) toggle(); });
  photo.addEventListener("error", () => {
    if (!dialog.open || !photo.hasAttribute("src")) return;
    size.disabled = true;
    caption.textContent = "原图暂时无法加载。" + photo.alt;
  });
  dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("keydown", event => {
    if (stage.classList.contains("is-large") || event.altKey || event.metaKey || event.ctrlKey) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    show(index + (event.key === "ArrowLeft" ? -1 : 1));
  });
  dialog.addEventListener("click", event => {
    if (event.target === stage || event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", () => { photo.removeAttribute("src"); });
})();
