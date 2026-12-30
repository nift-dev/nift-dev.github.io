#!/usr/bin/env python3
"""Validate tracked transformation routes, canonical mirrors and shared navigation.

Canonical transformation fixtures are owned by Nift core. This check identifies
the Nift release documented by the website, reads the fixtures from that
release tag in an explicit Nift Git checkout (never from an arbitrary checkout's
working tree), compares the public mirrors and source mirrors, verifies the
rendered canonical blocks and checks the shared documentation ordering.
"""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import argparse
import difflib
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from check_canonical_display import check, CANONICAL_PAGES

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'public'
FIXTURE_NAMES = ('HANDOVER', 'MIGRATION', 'REWRITE', 'REDESIGN')
SOURCE_MIRRORS = ('MIGRATION', 'REWRITE', 'REDESIGN')
EXPECTED_SECTIONS = [
    'Start here',
    'Core reference',
    'Scripting & runtime',
    'Tasks',
    'Project files',
    'Workflows & patterns',
    'Deployment',
    'Design & internals',
    'Evaluation & quality',
]
RELEASE_RE = re.compile(r'https://github\.com/nift-dev/nift/releases/tag/(v\d+\.\d+\.\d+)')


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []
        self.navs = []
        self.in_nav = False
        self.current = None
        self.metadata = {}
        self.description_count = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ('href', 'src'):
            if key in a:
                self.references.append(a[key])
        if tag == 'nav' and a.get('aria-label') == 'Documentation navigation':
            self.in_nav = True
            self.navs.append([])
        if tag == 'a' and self.in_nav:
            self.current = [a.get('href', ''), '']
            self.navs[-1].append(self.current)
        if tag == 'meta' and 'name' in a:
            self.metadata[a['name']] = a.get('content', '')
            if a['name'] == 'description':
                self.description_count += 1

    def handle_data(self, data):
        if self.current is not None:
            self.current[1] += data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.current = None
        if tag == 'nav':
            self.in_nav = False


def git_capture(repo, args, text=False):
    return subprocess.run(
        ['git', '-C', str(repo), *args], capture_output=True, text=text
    )


def documented_release():
    install = (ROOT / 'content' / 'docs' / 'installing.html').read_text(encoding='utf-8')
    match = RELEASE_RE.search(install)
    if not match:
        raise SystemExit(
            'FAIL: could not identify the documented Nift release from '
            'content/docs/installing.html'
        )
    return match.group(1)


def resolve_reference(release, explicit_repo):
    env_repo = os.environ.get('NIFT_REFERENCE_REPO')
    if explicit_repo:
        candidates = [Path(explicit_repo).expanduser()]
        source = '--reference-repo'
    elif env_repo:
        candidates = [Path(env_repo).expanduser()]
        source = 'NIFT_REFERENCE_REPO'
    else:
        # Explicit checkouts known to this workspace. The release tag, not the
        # checkout HEAD, remains the authoritative revision.
        candidates = [ROOT.parent / 'v425-work' / 'dev', ROOT.parent / 'nift']
        source = 'default reference checkout list'
    tried = []
    for repo in candidates:
        if not repo.exists():
            tried.append(f'{repo}: checkout not found')
            continue
        result = git_capture(repo, ['rev-parse', '--verify', f'refs/tags/{release}^{{commit}}'], text=True)
        if result.returncode != 0:
            tried.append(f'{repo}: tag {release} unavailable ({result.stderr.strip() or "git error"})')
            continue
        commit = result.stdout.strip()
        tag_result = git_capture(repo, ['rev-parse', f'refs/tags/{release}'], text=True)
        tag_object = tag_result.stdout.strip() if tag_result.returncode == 0 else commit
        return repo, commit, tag_object
    detail = '\n'.join(f'  - {item}' for item in tried)
    raise SystemExit(
        f'FAIL: cannot resolve authoritative fixtures for documented release {release} '
        f'via {source}:\n{detail}\n'
        f'Provide a Nift Git checkout containing tag {release} with '
        '--reference-repo PATH or NIFT_REFERENCE_REPO=PATH. '
        'Fixture reference is never read from an arbitrary checkout working tree.'
    )


def fixture_bytes(repo, commit, name):
    result = git_capture(
        repo, ['show', f'{commit}:tests/fixtures/{name}.md']
    )
    if result.returncode != 0:
        raise SystemExit(
            f'FAIL: authoritative fixture {name}.md unavailable at {repo}@{commit}: '
            f'{result.stderr.decode("utf-8", "replace").strip()}'
        )
    return result.stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compare_fixture(label, expected, actual, expected_desc, actual_desc, refresh_hint):
    if expected == actual:
        print(f'PASS {label}: {actual_desc} matches {expected_desc} ({digest(actual)})')
        return True
    print(f'FAIL {label}: {actual_desc} differs from {expected_desc}')
    print(f'  expected sha256 {digest(expected)} ({len(expected)} bytes)')
    print(f'  actual   sha256 {digest(actual)} ({len(actual)} bytes)')
    expected_text = expected.decode('utf-8', 'replace').splitlines(keepends=True)
    actual_text = actual.decode('utf-8', 'replace').splitlines(keepends=True)
    diff = list(difflib.unified_diff(
        expected_text, actual_text,
        fromfile=expected_desc, tofile=actual_desc, n=3,
    ))
    if diff:
        sys.stdout.writelines(diff)
        if diff[-1] and not diff[-1].endswith('\n'):
            print()
    else:
        print('  binary or line-ending-only difference (no text diff available)')
    print(f'  {refresh_hint}')
    return False


def documentation_sidebar_summaries(text):
    navs = re.findall(
        r'<nav aria-label="Documentation navigation">(.*?)</nav>', text, flags=re.S
    )
    return [
        [html.unescape(item.strip()) for item in re.findall(r'<summary>(.*?)</summary>', nav, flags=re.S)]
        for nav in navs
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--reference-repo',
        help='Nift Git checkout containing the documented release tag '
             '(overrides NIFT_REFERENCE_REPO). The release tag, not checkout HEAD, is read.',
    )
    args = parser.parse_args()

    release = documented_release()
    repo, commit, tag_object = resolve_reference(release, args.reference_repo)
    print(f'Documented Nift release: {release}')
    print(
        f'Authoritative fixture reference: {repo} tag {release} '
        f'(tag object {tag_object}) -> commit {commit}'
    )

    ok = True
    references = {}
    for name in FIXTURE_NAMES:
        expected = fixture_bytes(repo, commit, name)
        references[name] = expected
        actual = (PUBLIC / f'{name}.md').read_bytes()
        refresh = (
            f'Refresh public/{name}.md from '
            f'{repo}@{commit}:tests/fixtures/{name}.md after updating the website source.'
        )
        if not compare_fixture(
            f'public download {name}.md', expected, actual,
            f'{repo}@{commit}:tests/fixtures/{name}.md',
            f'public/{name}.md', refresh,
        ):
            ok = False

    for name in SOURCE_MIRRORS:
        source_path = ROOT / f'{name}.md'
        if not source_path.exists():
            continue
        refresh = (
            f'Synchronise {name}.md from {repo}@{commit}:tests/fixtures/{name}.md.'
        )
        if not compare_fixture(
            f'website source mirror {name}.md', references[name], source_path.read_bytes(),
            f'{repo}@{commit}:tests/fixtures/{name}.md',
            f'{name}.md (website source)', refresh,
        ):
            ok = False
    if not ok:
        return 1

    routes = json.loads((ROOT / '.nift' / 'tracked.json').read_text())['tracked']
    names = {r['name'] for r in routes}
    expected = ['Migrations', 'Rewrites', 'Redesigns']
    slugs = ['existing-sites', 'rewrites', 'redesigns']
    metadata = []
    for slug in slugs:
        assert 'docs/' + slug in names, slug
        p = Page()
        p.feed((PUBLIC / 'docs' / (slug + '.html')).read_text())
        assert len(p.navs) == 2, 'desktop/mobile shared navigation missing'
        for nav in p.navs:
            labels = [a[1] for a in nav]
            start = labels.index('Migrations')
            assert labels[start:start + 3] == expected
            assert [a[0] for a in nav[start:start + 3]] == ['./' + s + '.html' for s in slugs]
        assert p.description_count == 1, 'duplicate description tags'
        description = p.metadata['description']
        assert description.startswith((
            'Faithfully move' if slug == 'existing-sites'
            else 'Rebuild the same' if slug == 'rewrites'
            else 'Use existing requirements'
        )), description
        metadata.append(description)
    assert len(set(metadata)) == 3, 'duplicate mode descriptions'

    script = (PUBLIC / 'assets/js/script.js').read_text()
    assert "link.setAttribute('aria-current', 'page')" in script
    assert 'if (path === currentPath)' in script
    assert "event.key === 'Escape'" in script
    assert all(check(CANONICAL_PAGES[name], name) for name in CANONICAL_PAGES)

    # Shared documentation sidebar ordering on every documentation page.
    docs_pages = 0
    for route in routes:
        if route.get('output-ext', '.html') != '.html':
            continue
        name = route['name']
        path = PUBLIC / ('index.html' if name == '/' else name + '.html')
        if not path.exists():
            continue
        text = path.read_text()
        if 'aria-label="Documentation navigation"' not in text:
            continue
        nav_summaries = documentation_sidebar_summaries(text)
        assert len(nav_summaries) == 2, f'expected desktop/mobile documentation navigation on {name}'
        for summaries in nav_summaries:
            assert summaries == EXPECTED_SECTIONS, (
                f'documentation section order mismatch on {name}: {summaries!r}; '
                f'expected {EXPECTED_SECTIONS!r}'
            )
        docs_pages += 1
    assert docs_pages > 0, 'no documentation sidebar pages found'

    # Entire tracked publication: concrete internal targets must resolve. External
    # URLs and dynamic query/fragment semantics are outside this filesystem check.
    broken = []
    count = 0
    for route in routes:
        ext = route.get('output-ext', '.html')
        if ext != '.html':
            continue
        name = route['name']
        path = PUBLIC / ('index.html' if name == '/' else name + '.html')
        if not path.exists():
            continue
        source = path.read_text()
        head = source.split('</head>', 1)[0]
        assert '@else' not in head and '@if(name' not in head, 'unevaluated head directive'
        p = Page()
        p.feed(source)
        if '<meta name="application-name"' in head:
            assert p.description_count == 1, f'duplicate page metadata: {path} ({p.description_count})'
        for ref in p.references:
            u = urlsplit(ref)
            if u.scheme or u.netloc or not u.path:
                continue
            target = (
                (PUBLIC / unquote(u.path.lstrip('/')))
                if u.path.startswith('/')
                else path.parent / unquote(u.path)
            )
            if target.is_dir():
                target = target / 'index.html'
            count += 1
            if not target.exists():
                broken.append((str(path.relative_to(PUBLIC)), ref))
    assert not broken, broken
    print(
        f'PASS: transformation routes, metadata, two menus, sidebar order, '
        f'canonical identity, fixture reference {release}@{commit}, '
        f'{docs_pages} docs pages and {count} local references'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
