window.MathJax = {
  tex: { inlineMath: [["\\(", "\\)"]], displayMath: [["\\[", "\\]"]], processEscapes: true },
  options: { ignoreHtmlClass: ".*|", processHtmlClass: "arithmatex" },
  startup: {
    ready: () => {
      // Older notes use single-line $$...$$ within lists. Arithmatex can
      // wrap those as inline math with one extra dollar on either side.
      document.querySelectorAll(".arithmatex").forEach(element => {
        const source = element.textContent.trim();
        if (source.startsWith("\\($") && source.endsWith("$\\)")) {
          element.textContent = "\\[" + source.slice(3, -3) + "\\]";
        }
      });
      MathJax.startup.defaultReady();
    },
    pageReady: async () => {
      await MathJax.startup.defaultPageReady();
      await document.fonts.ready;
      if (!window.ResizeObserver) return;
      const observer = new ResizeObserver(entries => {
        for (const { target } of entries) {
          if (target.scrollWidth > target.clientWidth + 2) {
            target.tabIndex = 0;
            target.setAttribute("role", "region");
            target.setAttribute("aria-label", "长公式，可左右滚动");
          } else {
            target.removeAttribute("tabindex");
            target.removeAttribute("role");
            target.removeAttribute("aria-label");
          }
        }
      });
      document.querySelectorAll(".paper-body .arithmatex").forEach(box => observer.observe(box));
    }
  }
};
