#!/usr/bin/env python3
"""Markdown documentation checker for NEXUS OS.

Validates every `*.md` file in the repository for:
  1. Relative link targets that do not exist in the workspace.
  2. Internal `#anchor` links (same-file and cross-file) that do not match any
     heading slug under GitHub's heading-slug rules.
  3. Duplicate headings within the same file (which would produce ambiguous
     anchors).

External `http(s)://` / `mailto:` links are intentionally not fetched: this
checker must stay deterministic and offline so it can gate `npm test` and CI.
Exits non-zero on the first run with any finding.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", "build", "dist", "out", "coverage"}
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
HEADING_RE = re.compile(r"^(#{1,6}) (.+)$", re.M)
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "ftp://", "tel:")


def slugify(heading: str) -> str:
    """Approximate GitHub's heading slug algorithm."""
    h = heading.strip().lower().replace("`", "")
    h = re.sub(r"[^\w\- ]", "", h, flags=re.UNICODE)
    return h.replace(" ", "-")


def iter_markdown_files() -> list[Path]:
    files: list[Path] = []
    for path in sorted(ROOT.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        files.append(path.resolve())
    return files


def main() -> int:
    md_files = iter_markdown_files()
    errors: list[str] = []

    slugs_by_file: dict[Path, set[str]] = {}
    for path in md_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        headings = [m.group(2) for m in HEADING_RE.finditer(text)]
        slugs_by_file[path] = {slugify(h) for h in headings}
        seen: dict[str, str] = {}
        for heading in headings:
            s = slugify(heading)
            if s in seen and seen[s] != heading:
                errors.append(
                    f"{path.relative_to(ROOT)}: duplicate heading slug '#{s}' "
                    f"('{seen[s]}' vs '{heading}')"
                )
            seen[s] = heading

    for path in md_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip("<>")
            if target.startswith(EXTERNAL_PREFIXES):
                continue
            if target.startswith("#"):
                anchor = target[1:]
                if anchor and anchor not in slugs_by_file[path]:
                    errors.append(f"{path.relative_to(ROOT)}: broken anchor '#{anchor}'")
                continue
            fragment = ""
            if "#" in target:
                target, fragment = target.split("#", 1)
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{path.relative_to(ROOT)}: missing link target '{target}'")
                continue
            if fragment and resolved.suffix == ".md":
                target_slugs = slugs_by_file.get(resolved)
                if target_slugs is not None and fragment not in target_slugs:
                    errors.append(
                        f"{path.relative_to(ROOT)}: broken anchor '{target}#{fragment}'"
                    )

    if errors:
        print(f"FAIL markdown documentation checks ({len(errors)} issue(s)):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"PASS markdown checks: {len(md_files)} files — links, anchors, duplicate headings OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
