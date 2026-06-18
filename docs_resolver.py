"""
docs_resolver.py

Generalized version: works for ANY *.readthedocs.io project, not just ones
we've manually registered.

How: ReadTheDocs' public API (no auth needed for public projects) maps a
project's slug -- the bit before ".readthedocs.io" -- straight to its
GitHub repo. Once we have the repo, we don't know in advance whether it's
built with mkdocs or Sphinx, so we try both:
  - mkdocs: look for mkdocs.yml (a few common locations, plus whatever
    .readthedocs.yaml explicitly points at), parse its `nav:` tree.
  - Sphinx: look for docs/index.rst (a few common locations), recursively
    follow its `.. toctree::` directives to map every page.
Either way we end up with {url_slug: path_in_repo}, then just fetch that
file from raw.githubusercontent.com -- never touching the WAF-protected
*.readthedocs.io domain itself.

We never call GitHub's API to find the default branch (it's rate-limited
to 60 unauthenticated requests/hour and would get exhausted fast). Instead
we just try "main" then "master" directly against raw.githubusercontent.com
and cache whichever one responds.

For custom domains that AREN'T *.readthedocs.io (e.g. fastapi.tiangolo.com,
which is self-hosted and not behind the same WAF), there's no universal
slug-to-repo mapping, so those rely on the OVERRIDES registry below if you
want the fast GitHub-direct path, or just fall through to the generic
scraper fallback otherwise (which works fine for most non-RTD sites).
"""

import re
import requests
import yaml
from urllib.parse import urlparse

RTD_API = "https://readthedocs.org/api/v3/projects/{slug}/"
CANDIDATE_BRANCHES = ("main", "master")

# Optional: register a custom (non-readthedocs.io) domain here if you want
# the fast GitHub-direct path for it. Not required for *.readthedocs.io
# projects -- those are discovered automatically.
OVERRIDES = {
    "fastapi.tiangolo.com": {
        "repo": "fastapi/fastapi",
        "engine": "mkdocs",
        "mkdocs_path": "docs/en/mkdocs.yml",
    },
}

_repo_cache = {}     # slug/domain -> "org/repo"
_branch_cache = {}   # "org/repo" -> working branch
_lookup_cache = {}   # "org/repo" -> {slug: path_in_repo}


class _LenientLoader(yaml.SafeLoader):
    """mkdocs.yml files use custom tags (!ENV, !!python/name:...) for
    plugins. We only need the `nav:` section, so we swallow anything we
    don't recognize instead of erroring out."""
    pass


def _ignore_unknown(loader, tag_suffix, node):
    return None


_LenientLoader.add_multi_constructor("!", _ignore_unknown)
_LenientLoader.add_multi_constructor("tag:yaml.org,2002:python/", _ignore_unknown)


def _raw_url(repo: str, branch: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{path.lstrip('/')}"


def _fetch(repo: str, branch: str, path: str):
    try:
        r = requests.get(_raw_url(repo, branch, path), timeout=10)
        if r.status_code == 200:
            return r.text
    except requests.RequestException:
        pass
    return None


def _fetch_any_branch(repo: str, path: str):
    """Try the cached working branch first, then fall back to discovering one."""
    branch = _branch_cache.get(repo)
    if branch:
        text = _fetch(repo, branch, path)
        if text is not None:
            return branch, text

    for candidate in CANDIDATE_BRANCHES:
        text = _fetch(repo, candidate, path)
        if text is not None:
            _branch_cache[repo] = candidate
            return candidate, text
    return None, None


def _discover_repo(slug: str):
    """Look up a ReadTheDocs project's GitHub repo via their public API."""
    if slug in _repo_cache:
        return _repo_cache[slug]
    try:
        resp = requests.get(RTD_API.format(slug=slug), timeout=10)
        resp.raise_for_status()
        data = resp.json()
        repo_url = (data.get("repository") or {}).get("url", "")
        m = re.search(r"github\.com[/:]([^/]+/[^/.]+)", repo_url)
        if not m:
            return None
        repo = m.group(1).rstrip("/")
        _repo_cache[slug] = repo
        return repo
    except Exception as e:
        print(f"  -> Warning: could not look up ReadTheDocs project '{slug}': {e}")
        return None


def _flatten_mkdocs_nav(nav):
    paths = []
    if isinstance(nav, list):
        for item in nav:
            paths += _flatten_mkdocs_nav(item)
    elif isinstance(nav, dict):
        for value in nav.values():
            paths += _flatten_mkdocs_nav(value)
    elif isinstance(nav, str):
        paths.append(nav)
    return paths


def _slug_for(file_path: str, ext: str) -> str:
    slug = re.sub(rf"\.{ext}$", "", file_path)
    if slug.endswith("/index"):
        slug = slug[: -len("/index")]
    if slug == "index":
        slug = ""
    return slug.strip("/")


def _try_mkdocs(repo: str, forced_path: str = None):
    """Try to find and parse an mkdocs.yml for this repo. Returns the
    {slug: path} lookup, or None if this doesn't look like an mkdocs site."""
    candidates = [forced_path] if forced_path else []
    candidates += ["mkdocs.yml", "mkdocs.yaml", "docs/mkdocs.yml"]

    # .readthedocs.yaml can explicitly point at a non-default mkdocs.yml.
    if not forced_path:
        rtd_cfg = _fetch_any_branch(repo, ".readthedocs.yaml")[1] or _fetch_any_branch(repo, ".readthedocs.yml")[1]
        if rtd_cfg:
            try:
                explicit = yaml.load(rtd_cfg, Loader=_LenientLoader).get("mkdocs", {}).get("configuration")
                if explicit:
                    candidates.insert(0, explicit)
            except Exception:
                pass

    for path in candidates:
        branch, text = _fetch_any_branch(repo, path)
        if not text:
            continue
        try:
            config = yaml.load(text, Loader=_LenientLoader)
            files = _flatten_mkdocs_nav(config.get("nav", []))
            if not files:
                continue
            base_dir = path.rsplit("/", 1)[0] if "/" in path else ""
            docs_dir = config.get("docs_dir", "docs")
            docs_root = f"{base_dir}/{docs_dir}".strip("/") if base_dir else docs_dir

            lookup = {}
            for f in files:
                lookup[_slug_for(f, "md")] = f"{docs_root}/{f}"
            return lookup
        except Exception:
            continue
    return None


def _try_sphinx(repo: str):
    """Try to find docs/index.rst (or similar) and recursively follow its
    toctree directives. Returns {slug: path}, or None if not Sphinx."""
    roots = ["docs/index.rst", "doc/index.rst", "docs/source/index.rst", "index.rst"]
    start, text = None, None
    for r in roots:
        _, t = _fetch_any_branch(repo, r)
        if t:
            start, text = r, t
            break
    if not start:
        return None

    base_dir = start.rsplit("/", 1)[0] if "/" in start else ""
    lookup = {}
    visited = set()

    def visit(rel_path, content):
        if rel_path in visited:
            return
        visited.add(rel_path)
        lookup[_slug_for(rel_path, "rst")] = f"{base_dir}/{rel_path}".strip("/") if base_dir else rel_path

        for block in re.findall(r"\.\.\s+toctree::.*?(?=\n\S|\Z)", content, re.S):
            for line in block.splitlines()[1:]:
                entry = line.strip()
                if not entry or entry.startswith(":"):
                    continue
                child_rel = entry if entry.endswith(".rst") else entry + ".rst"
                full = f"{base_dir}/{child_rel}".strip("/") if base_dir else child_rel
                _, child_text = _fetch_any_branch(repo, full)
                if child_text:
                    visit(child_rel, child_text)

    visit(start.split("/", 1)[1] if "/" in start else start, text)
    return lookup or None


def _get_lookup(repo: str, forced_engine: str = None, forced_path: str = None):
    if repo in _lookup_cache:
        return _lookup_cache[repo]

    lookup = None
    if forced_engine == "mkdocs":
        lookup = _try_mkdocs(repo, forced_path)
    elif forced_engine == "sphinx":
        lookup = _try_sphinx(repo)
    else:
        lookup = _try_mkdocs(repo) or _try_sphinx(repo)

    _lookup_cache[repo] = lookup
    return lookup


def _normalize_path(path: str) -> str:
    """ReadTheDocs URLs look like /en/stable/user-guide/sync-options/ --
    strip the language/version prefix to get the bare page slug."""
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 2 and parts[0] == "en":
        parts = parts[2:]
    return "/".join(parts)


def resolve_to_raw_source(url: str) -> str | None:
    """Given a doc page URL, return its raw GitHub source URL, or None if
    we can't figure it out (caller should fall back to generic scraping)."""
    parsed = urlparse(url)
    page_slug = _normalize_path(parsed.path)

    if parsed.netloc in OVERRIDES:
        cfg = OVERRIDES[parsed.netloc]
        repo = cfg["repo"]
        lookup = _get_lookup(repo, forced_engine=cfg.get("engine"), forced_path=cfg.get("mkdocs_path"))
    elif parsed.netloc.endswith(".readthedocs.io"):
        slug = parsed.netloc[: -len(".readthedocs.io")]
        repo = _discover_repo(slug)
        if not repo:
            return None
        lookup = _get_lookup(repo)
    else:
        return None

    if not lookup or page_slug not in lookup:
        return None

    branch = _branch_cache.get(repo, CANDIDATE_BRANCHES[0])
    return _raw_url(repo, branch, lookup[page_slug])


if __name__ == "__main__":
    test_urls = [
        "https://argo-cd.readthedocs.io/en/stable/getting_started/",
        "https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/",
        "https://requests.readthedocs.io/en/latest/user/quickstart/",
        "https://requests.readthedocs.io/en/latest/user/install/",
        "https://fastapi.tiangolo.com/tutorial/body/",
    ]
    for u in test_urls:
        print(f"{u}\n  -> {resolve_to_raw_source(u)}\n")