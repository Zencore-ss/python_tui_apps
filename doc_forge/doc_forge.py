#!/usr/bin/env python3
"""doc_forge: document-to-implementation synchronization audit agent.

Audits a repository (or several) and reports where documentation has drifted
from the implementation:

- readme: checks that the root README's local file references and declared
  CLI entry points match the actual repository contents.
- stale: scans Markdown files for references to files that no longer exist.
- man: checks that every console entry point has a man page and that the
  man page documents the CLI's long options.

The agent is read-only: it reports findings and never modifies the target
repository. Exit status is 1 when any finding is reported, else 0.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

SKIP_DIRS = {".git", ".hg", ".svn", "__pycache__", "node_modules", ".venv", "venv", ".tox", ".mypy_cache"}
SKIP_DIRS_WITH_ARCHIVES = SKIP_DIRS | {"archives"}

MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
PATHY_SPAN_RE = re.compile(r"^[A-Za-z0-9_./~+-]+$")
EXTERNAL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
LONG_OPT_RE = re.compile(r"--[a-zA-Z0-9][a-zA-Z0-9-]*")
ADD_ARGUMENT_RE = re.compile(r"""add_argument\(\s*["'](--[a-zA-Z0-9][a-zA-Z0-9-]*)""")
CLICK_OPTION_RE = re.compile(r"""@\w*click\.option\(\s*["'](--[a-zA-Z0-9][a-zA-Z0-9-]*)""")
TH_RE = re.compile(r"^\.TH\s+(\S+)", re.MULTILINE)
DEF_RE_TEMPLATE = r"^def\s+{name}\s*\("


@dataclass
class Finding:
    check: str
    path: str
    message: str

    def as_dict(self) -> dict:
        return {"check": self.check, "path": self.path, "message": self.message}


@dataclass
class Report:
    root: Path
    findings: list[Finding] = field(default_factory=list)

    def add(self, check: str, path: Path | str, message: str) -> None:
        self.findings.append(Finding(check, str(path), message))


def iter_markdown_files(root: Path, include_archives: bool = False) -> list[Path]:
    skip = SKIP_DIRS if include_archives else SKIP_DIRS_WITH_ARCHIVES
    files = []
    for path in sorted(root.rglob("*.md")):
        if any(part in skip for part in path.parts):
            continue
        files.append(path)
    return files


def _looks_like_repo_path(token: str) -> bool:
    if not PATHY_SPAN_RE.match(token):
        return False
    if " " in token or token.startswith("/") or token.startswith("-"):
        return False
    return "/" in token


def extract_local_refs(md_file: Path, root: Path) -> list[tuple[int, str, Path]]:
    """Yield (line_number, raw_token, resolved_path) for local references.

    Markdown links resolve relative to the Markdown file, per link semantics.
    Code spans are treated as repository-root-relative paths, but only when
    their first segment exists at the root, which filters out package payload
    paths, system paths, and dotted identifiers used as examples.
    """
    refs: list[tuple[int, str, Path]] = []
    try:
        text = md_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return refs
    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in MD_LINK_RE.finditer(line):
            target = match.group(1)
            if EXTERNAL_RE.match(target) or target.startswith("#"):
                continue
            target = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not target or target.startswith("/"):
                continue
            refs.append((lineno, match.group(1), (md_file.parent / target).resolve()))
        for match in CODE_SPAN_RE.finditer(line):
            token = match.group(1).strip()
            if not _looks_like_repo_path(token):
                continue
            first_segment = token.split("/", 1)[0]
            if not (root / first_segment).exists():
                continue
            refs.append((lineno, token, (root / token).resolve()))
    return refs


def load_entry_points(root: Path) -> dict[str, str]:
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return {}
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError):
        return {}
    scripts = data.get("project", {}).get("scripts", {})
    return {str(k): str(v) for k, v in scripts.items()}


def resolve_entry_point(root: Path, target: str) -> tuple[Path | None, str | None]:
    module, _, func = target.partition(":")
    if not func:
        module, _, func = target.rpartition(".")
    module = module.strip()
    func = func.strip()
    if not module or not func:
        return None, None
    candidates = [root / (module.replace(".", "/") + ".py"), root / "src" / (module.replace(".", "/") + ".py")]
    package_init = root / "src" / module.replace(".", "/") / "__init__.py"
    candidates.append(package_init)
    candidates.append(root / module.replace(".", "/") / "__init__.py")
    for candidate in candidates:
        if candidate.is_file():
            return candidate, func
    return None, func


def check_readme(root: Path, report: Report, include_archives: bool = False) -> None:
    readmes = sorted(p for p in root.glob("README*") if p.is_file())
    if not readmes:
        report.add("readme", root, "no root README found")
        return
    readme = readmes[0]
    for lineno, token, resolved in extract_local_refs(readme, root):
        if not resolved.exists():
            report.add("readme", f"{readme}:{lineno}", f"README references missing path `{token}`")
    for name, target in sorted(load_entry_points(root).items()):
        module_file, func = resolve_entry_point(root, target)
        if module_file is None:
            report.add("readme", readme.name, f"entry point `{name} = {target}` has no matching source module")
        elif func:
            try:
                source = module_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                source = ""
            if not re.search(DEF_RE_TEMPLATE.format(name=re.escape(func)), source, re.MULTILINE):
                report.add(
                    "readme",
                    module_file.name,
                    f"entry point `{name} = {target}` function `{func}` not defined in {module_file.relative_to(root)}",
                )


def check_stale(root: Path, report: Report, include_archives: bool = False) -> None:
    for md_file in iter_markdown_files(root, include_archives):
        for lineno, token, resolved in extract_local_refs(md_file, root):
            if not resolved.exists():
                report.add("stale", f"{md_file.relative_to(root)}:{lineno}", f"references missing path `{token}`")


def _man_pages(root: Path) -> dict[str, Path]:
    man_dir = root / "man"
    pages: dict[str, Path] = {}
    if not man_dir.is_dir():
        return pages
    for page in sorted(man_dir.glob("*.[0-9]")):
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        match = TH_RE.search(text)
        if match:
            pages[match.group(1).lower()] = page
    return pages


def _cli_long_options(root: Path) -> set[str]:
    options: set[str] = set()
    sources = [p for p in root.glob("*.py") if p.is_file()]
    src_dir = root / "src"
    if src_dir.is_dir():
        sources.extend(p for p in src_dir.rglob("*.py") if any(part not in SKIP_DIRS for part in p.parts))
    for source in sources:
        try:
            text = source.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        options.update(ADD_ARGUMENT_RE.findall(text))
        options.update(CLICK_OPTION_RE.findall(text))
    return options


def check_man(root: Path, report: Report, include_archives: bool = False) -> None:
    entry_points = load_entry_points(root)
    if not entry_points:
        return
    pages = _man_pages(root)
    documented: dict[Path, set[str]] = {}
    for name, page in pages.items():
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        documented[page] = set(LONG_OPT_RE.findall(text))
    actual_options = _cli_long_options(root)
    for name in sorted(entry_points):
        key = name.lower()
        page = pages.get(key)
        if page is None:
            aliases = [p for n, p in pages.items() if n.replace("_", "-") == key]
            page = aliases[0] if aliases else None
        if page is None:
            report.add("man", root.name, f"entry point `{name}` has no man page in man/")
            continue
        missing = sorted(opt for opt in actual_options if opt not in documented.get(page, set()))
        if missing:
            report.add(
                "man",
                page.relative_to(root),
                f"man page for `{name}` does not document options: {', '.join(missing)}",
            )


CHECKS = {
    "readme": check_readme,
    "stale": check_stale,
    "man": check_man,
}


def run_checks(root: Path, selected: list[str], include_archives: bool = False) -> Report:
    report = Report(root=root)
    for name in selected:
        CHECKS[name](root, report, include_archives)
    return report


def print_report(report: Report, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps({"root": str(report.root), "findings": [f.as_dict() for f in report.findings]}, indent=2))
        return
    print(f"doc_forge audit: {report.root}")
    if not report.findings:
        print("  no findings: documentation matches the implementation")
        return
    for finding in report.findings:
        print(f"  [{finding.check}] {finding.path}: {finding.message}")
    print(f"  {len(report.findings)} finding(s)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doc-forge",
        description="Audit repositories for document-to-implementation drift: README accuracy, stale doc references, and man page coverage.",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--include-archives", action="store_true", help="also scan archives/ directories")
    sub = parser.add_subparsers(dest="command")

    def add_paths(name: str, help_text: str) -> None:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("paths", nargs="*", default=["."], help="repository root(s) to audit (default: current directory)")

    add_paths("check", "run all checks on each repository")
    add_paths("readme", "check root README accuracy only")
    add_paths("stale", "check Markdown files for stale references only")
    add_paths("man", "check man page coverage for CLI entry points only")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command or "check"
    selected = list(CHECKS) if command == "check" else [command]
    findings = 0
    for raw_path in args.paths:
        root = Path(raw_path).resolve()
        if not root.is_dir():
            print(f"doc-forge: not a directory: {root}", file=sys.stderr)
            findings += 1
            continue
        report = run_checks(root, selected, args.include_archives)
        print_report(report, args.json)
        findings += len(report.findings)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
