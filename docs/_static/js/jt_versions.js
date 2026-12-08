// Version menu: reads versions.json at the site root, written by
// docs/build_site.py. The root is the folder above this script's _static/.
(() => {
  const script = document.currentScript;
  const site = new URL('../../', script.src).href;
  const root = new URL(script.dataset.root || './', location.href).href;

  const css = document.createElement('link');
  css.rel = 'stylesheet';
  css.href = new URL('../css/jt_versions.css', script.src).href;
  document.head.append(css);

  // the same page in the other build when it exists, else its home
  const go = (base) => {
    const page = (location.origin + location.pathname).slice(root.length);
    const target = new URL(page, base).href;
    fetch(target, { method: 'HEAD' })
      .then((r) => { location.href = r.ok ? target : base; })
      .catch(() => { location.href = base; });
  };

  const menu = (name, entries, selected, base) => {
    const label = document.createElement('label');
    label.textContent = name;
    const select = document.createElement('select');
    for (const e of entries) {
      select.add(new Option(e.label, e.path, e === selected, e === selected));
    }
    select.addEventListener('change', () => go(new URL(select.value, base).href));
    label.append(select);
    return label;
  };

  fetch(new URL('versions.json', site))
    .then((r) => r.json())
    .then(({ versions }) => {
      const here = root.slice(site.length);
      // the longest prefix: the root version's path '' matches everything
      const current = versions
        .filter((v) => here.startsWith(v.path))
        .sort((a, b) => b.path.length - a.path.length)[0];
      if (!current) return;
      const sub = here.slice(current.path.length);
      const box = document.createElement('div');
      box.className = 'jt-versions';
      const juturna = versions.map((v) => ({ label: v.version, path: v.path }));
      box.append(menu('Juturna', juturna, juturna[versions.indexOf(current)], site));
      const versionRoot = new URL(current.path, site).href;
      for (const [name, list] of [['juturna-nodes', current.nodes], ['juturna-browser', current.browser]]) {
        if (list.length < 2) continue;
        const selected = list.find((e) => e.path && e.path === sub) || list[0];
        box.append(menu(name, list, selected, versionRoot));
      }
      const brand = document.querySelector('.sidebar-brand');
      if (brand) brand.after(box);
      else (document.querySelector('.sidebar-sticky') || document.body).prepend(box);
    })
    .catch(() => {});
})();
