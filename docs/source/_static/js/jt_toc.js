// "On this page" highlights a section once its heading reaches the top of the
// window, or the last one at the bottom of the page: short sections at the end
// never reach the top, so they were skipped. Pad the article just enough for
// the last heading to get there.
(() => {
  function pad() {
    const article = document.querySelector('article[role="main"]');
    const links = document.querySelectorAll('.toc-tree a[href^="#"]');
    if (!article || links.length < 2) return;
    const last = document.getElementById(
      decodeURIComponent(links[links.length - 1].hash.slice(1)),
    );
    if (!last) return;

    article.style.paddingBottom = '';
    const root = document.documentElement;
    // a little above the activation line of Furo's scroll spy
    const header = document.querySelector('header');
    const line =
      (header ? header.getBoundingClientRect().bottom : 0) +
      2.5 * parseFloat(getComputedStyle(root).fontSize) -
      8;
    // the page has a minimum height: padding first fills it, so measure again
    let padding = 0;
    for (let i = 0; i < 3; i++) {
      const top = last.getBoundingClientRect().top + scrollY;
      const missing = top - line - (root.scrollHeight - innerHeight);
      if (missing <= 0) break;
      padding += Math.ceil(missing);
      article.style.paddingBottom = `${padding}px`;
    }
  }

  addEventListener('load', pad);
  addEventListener('resize', pad);
})();
