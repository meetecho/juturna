"""
Build the documentation site: the current version, the archived ones listed
in docs/versions.toml and the version menu.

Usage: python docs/build_site.py OUT_DIR

Run from the root of the juturna checkout, with the Sphinx dependencies
installed (``pip install ".[doc]"``) and JUTURNA_NODES_DIR and
JUTURNA_BROWSER_DIR set to git checkouts of the default juturna-nodes and
juturna-browser refs of the current version. OUT_DIR is the site root.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path


REPO = Path.cwd()
# under build/: ignored by git, and pytest does not collect the old tests
WORK = REPO / 'docs' / 'build' / '_work'

# root-only files, not to be served by an archived or extra build
_ROOT_ONLY = ('sitemap.xml', 'robots.txt', 'llms.txt')

_CANONICAL = re.compile(r'<link rel="canonical"[^>]*>\s*')
_MENU_SRC = re.compile(r'src="[^"]*_static/js/jt_versions\.js"')


def _run(*cmd, **kwargs):
    print('+', *cmd, file=sys.stderr, flush=True)
    return subprocess.run(cmd, check=True, **kwargs)


def _git(repo: Path, *args) -> str:
    out = _run('git', '-C', str(repo), *args, stdout=subprocess.PIPE, text=True)
    return out.stdout.strip()


def _commit(repo: Path, ref: str) -> str:
    try:
        return _git(repo, 'rev-parse', '--verify', '-q', f'{ref}^{{commit}}')
    except subprocess.CalledProcessError:
        # CI checkouts are shallow, without tags
        _git(repo, 'fetch', '--depth', '1', 'origin', ref)
        return _git(repo, 'rev-parse', 'FETCH_HEAD^{commit}')


def _tree(repo: Path, ref: str, name: str) -> Path:
    """Return a tree of ``repo`` at ``ref``: the checkout itself if at ref."""
    commit = _commit(repo, ref)
    if commit == _git(repo, 'rev-parse', 'HEAD'):
        return repo

    target = WORK / 'src' / f'{name}-{commit[:12]}'
    if not target.is_dir():
        target.mkdir(parents=True)
        archive = subprocess.Popen(
            ['git', '-C', str(repo), 'archive', commit],
            stdout=subprocess.PIPE,
        )
        _run('tar', '-x', '-C', str(target), stdin=archive.stdout)
        if archive.wait():
            raise RuntimeError(f'git archive {ref} failed in {repo}')

    return target


def _sub_trees(entries: list, variable: str, name: str) -> list:
    repo = Path(os.environ[variable]).resolve()
    return [(e['label'], _tree(repo, e['ref'], name)) for e in entries]


def _venv(tree: Path) -> str:
    # an archived version gets the Sphinx and theme its own pins ask for
    venv = WORK / f'venv-{tree.name}'
    python = venv / 'bin' / 'python'
    if not python.exists():
        _run(sys.executable, '-m', 'venv', str(venv))
    # quick when already installed, and repairs an interrupted install
    _run(str(python), '-m', 'pip', 'install', '-q', f'{tree}[doc]')

    return str(python)


def _sphinx(python: str, tree: Path, html: Path, nodes, browser):
    env = dict(os.environ)
    env.pop('JUTURNA_NODES_DIR', None)
    env.pop('JUTURNA_BROWSER_DIR', None)
    if nodes:
        env['JUTURNA_NODES_DIR'] = str(nodes)
    if browser:
        env['JUTURNA_BROWSER_DIR'] = str(browser)

    # python -m puts the cwd first on sys.path: autodoc imports this tree
    source = tree / 'docs' / 'source'
    _run(
        python,
        '-m',
        'sphinx.ext.apidoc',
        '-f',
        '-o',
        str(source / 'apis'),
        '--no-toc',
        str(tree / 'juturna'),
        env=env,
        cwd=tree,
    )
    doctrees = html.with_name(html.name + '.doctrees')
    shutil.rmtree(html, ignore_errors=True)
    shutil.rmtree(doctrees, ignore_errors=True)
    _run(
        python,
        '-m',
        'sphinx',
        '-q',
        '-b',
        'html',
        '-d',
        str(doctrees),
        str(source),
        str(html),
        env=env,
        cwd=tree,
    )


def _builds(label: str, path: str, spec: dict, tree: Path, python: str):
    """Build one juturna version and its extra sub-versions."""
    nodes = _sub_trees(spec.get('nodes', []), 'JUTURNA_NODES_DIR', 'nodes')
    browser = _sub_trees(
        spec.get('browser', []), 'JUTURNA_BROWSER_DIR', 'browser'
    )
    node0 = nodes[0][1] if nodes else None
    browser0 = browser[0][1] if browser else None

    # the default goes last: the shared source tree keeps its pages
    combos = [(f'nodes-{lbl}/', n, browser0) for lbl, n in nodes[1:]]
    combos += [(f'browser-{lbl}/', node0, b) for lbl, b in browser[1:]]
    combos.append(('', node0, browser0))

    built = []
    for sub, n, b in combos:
        html = WORK / 'html' / ((path + sub).replace('/', '_') or 'root')
        _sphinx(python, tree, html, n, b)
        built.append((path + sub, html))

    entry = {
        'version': label,
        'path': path,
        'nodes': [
            {'label': lbl, 'path': f'nodes-{lbl}/' if i else ''}
            for i, (lbl, _) in enumerate(nodes)
        ],
        'browser': [
            {'label': lbl, 'path': f'browser-{lbl}/' if i else ''}
            for i, (lbl, _) in enumerate(browser)
        ],
    }

    return entry, built


def _inject(
    out: Path, path: str, base_url: str, archived: str | None, nested: list
):
    """Point an archived or extra build to the root: menu, canonical, notice."""
    build = out / path
    for name in _ROOT_ONLY:
        (build / name).unlink(missing_ok=True)

    up = '../' * path.count('/')
    for page in build.rglob('*.html'):
        rel = page.relative_to(build).as_posix()
        # pages of an extra build nested in this one are injected by it
        if any(rel.startswith(n) for n in nested):
            continue
        prefix = '../' * rel.count('/')
        site = prefix + up
        # the same page in the current version, else its home
        target = rel if (out / rel).is_file() else 'index.html'

        text = _CANONICAL.sub('', page.read_text())
        # the demos are served only at the root
        text = text.replace(f'"{prefix}demos/', f'"{site}demos/')
        head = f'<link rel="canonical" href="{base_url}{target}" />\n'
        menu = f'src="{site}_static/js/jt_versions.js"'
        if _MENU_SRC.search(text):
            text = _MENU_SRC.sub(menu, text)
        else:
            head += (
                f'<script defer {menu} data-root="{prefix or "./"}"></script>\n'
            )
        text = text.replace('</head>', head + '</head>', 1)

        if archived:
            notice = (
                '<div class="jt-old-version">You are reading the '
                f'documentation of Juturna {archived}, an older version. '
                f'<a href="{site}{target}">Read the current version</a>.'
                '</div>'
            )
            text = re.sub(r'(<body[^>]*>)', rf'\1{notice}', text, count=1)

        page.write_text(text)


def main():
    """Build the site into the folder given on the command line."""
    out = Path(sys.argv[1]).resolve()
    # OUT_DIR is deleted: never a folder that is not a previous site
    site = out / 'versions.json'
    if out.is_dir() and any(out.iterdir()) and not site.is_file():
        raise SystemExit(f'{out} is not empty and holds no site')
    manifest = tomllib.loads((REPO / 'docs' / 'versions.toml').read_text())
    pyproject = tomllib.loads((REPO / 'pyproject.toml').read_text())
    current = '.'.join(pyproject['project']['version'].split('.')[:2])
    conf = (REPO / 'docs' / 'source' / 'conf.py').read_text()
    base_url = re.search(r"html_baseurl = '([^']+)'", conf).group(1)

    entry, built = _builds(
        current, '', manifest['current'], REPO, sys.executable
    )
    versions = [entry]
    archived = {}
    for spec in manifest.get('archive', []):
        tree = _tree(REPO, spec['ref'], f'juturna-{spec["version"]}')
        path = f'v/{spec["version"]}/'
        entry, more = _builds(spec['version'], path, spec, tree, _venv(tree))
        versions.append(entry)
        built += more
        archived.update(dict.fromkeys((p for p, _ in more), spec['version']))

    # the demos only exist in the current version
    _run(
        'docs/build_demos.sh',
        os.environ['JUTURNA_BROWSER_DIR'],
        os.environ['JUTURNA_NODES_DIR'],
        str(WORK / 'html' / 'root' / 'demos'),
    )

    shutil.rmtree(out, ignore_errors=True)
    for path, html in built:
        shutil.copytree(html, out / path, dirs_exist_ok=True)
    (out / '.nojekyll').touch()
    (out / 'versions.json').write_text(json.dumps({'versions': versions}))

    paths = [p for p, _ in built]
    for path in paths:
        if path:
            nested = [
                p[len(path) :]
                for p in paths
                if p != path and p.startswith(path)
            ]
            _inject(out, path, base_url, archived.get(path), nested)


if __name__ == '__main__':
    main()
