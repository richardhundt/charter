"""MkDocs hooks for Agent Interaction Language documentation.

1. Includes root-level ``PRINCIPLES.md`` as ``principles.md`` and
   ``paper/charter.pdf`` as ``paper/charter.pdf`` without duplicating them
   inside ``docs/``.
2. Rewrites relative markdown links targeting files outside ``docs/`` (such as
   ``src/``, ``tests/``, ``examples/``, ``paper/*.tex``, and ``LICENSE``) into
   GitHub blob/tree links so both local repository browsing and published Pages
   resolve every link cleanly.
"""

from __future__ import annotations

import os
import posixpath
import re
from pathlib import Path
from typing import Any

from mkdocs.structure.files import File, Files

REPO_BLOB = "https://github.com/richardhundt/charter/blob/main/"
REPO_TREE = "https://github.com/richardhundt/charter/tree/main/"
ROOT = Path(__file__).resolve().parent
DOCS_DIR = ROOT / "docs"

# Matches inline links [text](target) and reference definitions [id]: target
_INLINE_LINK = re.compile(r"(!?\[[^\]]*\]\()([^)\s]+)([^)]*\))")
_REF_LINK = re.compile(r"^(\[[^\]]+\]:\s*)(\S+)(.*)$", re.MULTILINE)


def on_files(files: Files, config: dict[str, Any]) -> Files:
    """Expose root PRINCIPLES.md and paper/charter.pdf as docs site assets."""
    principles = ROOT / "PRINCIPLES.md"
    if principles.exists():
        files.append(
            File(
                path="principles.md",
                src_dir=str(ROOT),
                dest_dir=config["site_dir"],
                use_directory_urls=config["use_directory_urls"],
            )
        )
        # Override src_path to point at PRINCIPLES.md at repo root.
        f = files.get_file_from_path("principles.md")
        if f is not None:
            f.abs_src_path = str(principles)
            f.src_uri = "principles.md"

    paper_pdf = ROOT / "paper" / "charter.pdf"
    if paper_pdf.exists():
        files.append(
            File(
                path="paper/charter.pdf",
                src_dir=str(ROOT),
                dest_dir=config["site_dir"],
                use_directory_urls=config["use_directory_urls"],
            )
        )
    return files


def _rewrite_target(target: str, page_src_uri: str) -> str:
    stripped = target.strip("<>")
    if stripped.startswith(("http://", "https://", "mailto:", "#")):
        return target

    path_part, sep, frag = stripped.partition("#")
    if not path_part:
        return target

    # Virtual page principles.md lives at repo root, not inside docs/
    if page_src_uri == "principles.md":
        base_dir = Path("")
    else:
        base_dir = Path("docs") / Path(page_src_uri).parent

    norm = posixpath.normpath(posixpath.join(base_dir.as_posix(), path_part))
    if norm.startswith(".."):
        return target

    # Link pointing to PRINCIPLES.md resolves to the virtual docs page
    if norm == "PRINCIPLES.md":
        if page_src_uri == "principles.md":
            return f"#{frag}" if frag else "principles.md"
        depth = len(Path(page_src_uri).parent.parts)
        rel = posixpath.join(*([".."] * depth), "principles.md") if depth else "principles.md"
        return f"{rel}#{frag}" if frag else rel

    # Link pointing to paper/charter.pdf resolves to the hosted Pages PDF asset
    if norm == "paper/charter.pdf":
        depth = 0 if page_src_uri == "principles.md" else len(Path(page_src_uri).parent.parts)
        rel = posixpath.join(*([".."] * depth), "paper/charter.pdf") if depth else "paper/charter.pdf"
        return f"{rel}#{frag}" if frag else rel

    # Links inside docs/ stay local MkDocs links
    if norm == "docs" or norm.startswith("docs/"):
        if page_src_uri == "principles.md":
            rel = norm.removeprefix("docs/")
            return f"{rel}#{frag}" if frag else rel
        return target

    # Links outside docs/ (src/, tests/, examples/, LICENSE) -> GitHub
    disk_path = ROOT / norm
    if disk_path.exists():
        base = REPO_TREE if disk_path.is_dir() else REPO_BLOB
        return f"{base}{norm}{sep}{frag}"

    return target


def on_page_markdown(markdown: str, page: Any, config: dict[str, Any], files: Files) -> str:
    src_uri = page.file.src_uri

    def repl_inline(m: re.Match[str]) -> str:
        prefix, target, suffix = m.group(1), m.group(2), m.group(3)
        return f"{prefix}{_rewrite_target(target, src_uri)}{suffix}"

    def repl_ref(m: re.Match[str]) -> str:
        prefix, target, suffix = m.group(1), m.group(2), m.group(3)
        return f"{prefix}{_rewrite_target(target, src_uri)}{suffix}"

    markdown = _INLINE_LINK.sub(repl_inline, markdown)
    markdown = _REF_LINK.sub(repl_ref, markdown)
    return markdown


_RST_ROLE = re.compile(r":(?:class|mod|func|meth|data|attr|exc|obj|const):<code>~?([^<]+)</code>")
_RST_DOUBLE_COLON = re.compile(r"::</p>")


def on_page_content(html: str, page: Any, config: dict[str, Any], files: Files) -> str:
    """Clean up Sphinx-style inline role prefixes in mkdocstrings-rendered API pages."""
    if not page.file.src_uri.startswith("api/"):
        return html
    html = _RST_ROLE.sub(r"<code>\1</code>", html)
    html = _RST_DOUBLE_COLON.sub(":</p>", html)
    return html
