"""Pure parsing and rendering routines for ReleaseBrief."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Iterable

_HEADER = re.compile(r"^(?P<type>[a-zA-Z][a-zA-Z0-9-]*)(?:\((?P<scope>[^()\r\n]+)\))?(?P<bang>!)?:[ \t]+(?P<description>\S.*)$")
_BREAKING = re.compile(r"^BREAKING(?: |-)CHANGE:[ \t]*(.*)$")
_VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_SECTIONS = {"feat": "Features", "fix": "Fixes", "perf": "Performance", "docs": "Documentation", "refactor": "Refactoring", "test": "Tests", "build": "Build", "ci": "CI", "chore": "Maintenance", "style": "Style", "revert": "Reverts"}
_DEFAULT_TYPES = tuple(_SECTIONS)

@dataclass(frozen=True)
class Commit:
    type: str
    scope: str | None
    description: str
    breaking: bool
    breaking_note: str | None = None

@dataclass(frozen=True)
class Parsed:
    commits: tuple[Commit, ...]
    ignored: int
    duplicates: int


def parse_commit(subject: str, body: str = "") -> Commit | None:
    lines = subject.strip().splitlines()
    if not lines:
        return None
    match = _HEADER.fullmatch(lines[0].strip())
    if not match:
        return None
    note = None
    is_breaking = bool(match["bang"])
    for line in [*lines[1:], *body.splitlines()]:
        breaking = _BREAKING.fullmatch(line.strip())
        if breaking:
            is_breaking = True
            incoming = breaking[1].strip()
            if incoming and incoming not in (note or "").split("\n"):
                note = "\n".join(filter(None, (note, incoming)))
    return Commit(match["type"].lower(), match["scope"], match["description"].strip(), is_breaking, note)


def read_records(text: str, kind: str) -> list[tuple[str, str]]:
    """Read one subject per text line; footer lines belong to prior subject.

    JSON supports a top-level array of strings or objects (subject + optional body).
    A blank text line may separate subjects; arbitrary text is counted as ignored.
    """
    if kind == "json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
        if not isinstance(data, list):
            raise ValueError("JSON input must be an array")
        result = []
        for i, item in enumerate(data, 1):
            if isinstance(item, str):
                result.append((item, ""))
            elif isinstance(item, dict) and isinstance(item.get("subject"), str) and isinstance(item.get("body", ""), str):
                result.append((item["subject"], item.get("body", "")))
            else:
                raise ValueError(f"JSON record {i} must be a string or an object with string subject/body fields")
        return result
    result = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if _BREAKING.fullmatch(line) and result and _HEADER.fullmatch(result[-1][0]):
            subject, body = result[-1]
            result[-1] = (subject, f"{body}\n{line}")
        else:
            result.append((line, ""))
    return result


def parse_records(records: Iterable[tuple[str, str]]) -> Parsed:
    result: list[Commit] = []
    seen: dict[tuple[str, str | None, str], int] = {}
    ignored = duplicates = 0
    for subject, body in records:
        commit = parse_commit(subject, body)
        if commit is None:
            ignored += 1
            continue
        key = (commit.type, commit.scope, commit.description)
        if key in seen:
            duplicates += 1
            # Preserve a breaking qualifier discovered on a duplicate.
            idx = seen[key]
            previous = result[idx]
            notes = list(dict.fromkeys(
                note for value in (previous.breaking_note, commit.breaking_note)
                if value for note in value.split("\n")
            ))
            result[idx] = Commit(previous.type, previous.scope, previous.description,
                                 previous.breaking or commit.breaking,
                                 "\n".join(notes) or None)
            continue
        seen[key] = len(result)
        result.append(commit)
    return Parsed(tuple(result), ignored, duplicates)


def suggest(commits: Iterable[Commit]) -> str:
    items = tuple(commits)
    if any(c.breaking for c in items):
        return "major"
    if any(c.type == "feat" for c in items):
        return "minor"
    if any(c.type in {"fix", "perf", "revert"} for c in items):
        return "patch"
    return "none"


def next_version(current: str, bump: str) -> str:
    match = _VERSION.fullmatch(current)
    if not match:
        raise ValueError("version must be a stable SemVer in MAJOR.MINOR.PATCH form (no leading zeroes)")
    major, minor, patch = map(int, match.groups())
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    if bump == "patch":
        return f"{major}.{minor}.{patch + 1}"
    return current


def build_preview(parsed: Parsed, current: str | None = None, include: Iterable[str] | None = None, exclude: Iterable[str] = ()) -> dict[str, Any]:
    included = set(include) if include is not None else set(_DEFAULT_TYPES)
    excluded = set(exclude)
    selected = [c for c in parsed.commits if c.breaking or (c.type in included and c.type not in excluded)]
    bump = suggest(parsed.commits)  # presentation filters never hide release impact
    groups: dict[str, list[dict[str, Any]]] = {}
    for commit in selected:
        section = "Breaking changes" if commit.breaking else _SECTIONS.get(commit.type, commit.type.title())
        groups.setdefault(section, []).append(asdict(commit))
    order = ["Breaking changes", *_SECTIONS.values()]
    ordered = {key: groups[key] for key in [*order, *sorted(groups.keys() - set(order))] if key in groups}
    return {"bump": bump, "current_version": current, "suggested_version": next_version(current, bump) if current is not None else None, "counts": {"parsed": len(parsed.commits), "included": len(selected), "filtered": len(parsed.commits)-len(selected), "ignored": parsed.ignored, "duplicates": parsed.duplicates}, "sections": ordered}


def _display_text(value: str) -> str:
    """Keep untrusted content from injecting terminal control sequences."""
    return "".join(f"\\u{ord(char):04x}" if ord(char) < 32 or 127 <= ord(char) <= 159 else char for char in value)


def _md_text(value: str) -> str:
    # Neutralize arbitrary Markdown/HTML while retaining visible text.
    value = _display_text(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]#|!~])", r"\\\1", value.replace("\n", " ").replace("\r", " "))


def render_markdown(preview: dict[str, Any], *, release_date: str | None = None) -> str:
    if release_date:
        # Accept only an unambiguous calendar date.
        if date.fromisoformat(release_date).isoformat() != release_date:
            raise ValueError("date must use YYYY-MM-DD")
    title = preview["suggested_version"] or "Unreleased"
    lines = [f"# {title}" + (f" ({release_date})" if release_date else ""), "", f"Draft · suggested bump: **{preview['bump']}**", ""]
    for name, commits in preview["sections"].items():
        lines.extend([f"## {_md_text(name)}", ""])
        for item in commits:
            scope = f"**{_md_text(item['scope'])}:** " if item["scope"] else ""
            lines.append(f"- {scope}{_md_text(item['description'])}")
            if item["breaking_note"]:
                lines.extend(f"  - Breaking: {_md_text(note)}" for note in item["breaking_note"].split("\n"))
        lines.append("")
    if not preview["sections"]:
        lines.extend(["No matching conventional commits.", ""])
    return "\n".join(lines).rstrip() + "\n"


def render_console(preview: dict[str, Any]) -> str:
    c = preview["counts"]
    target = f" → {preview['suggested_version']}" if preview["suggested_version"] is not None else ""
    lines = [f"ReleaseBrief draft | {preview['bump']} bump{target}", f"{c['included']} included · {c['filtered']} filtered · {c['duplicates']} duplicates · {c['ignored']} ignored", ""]
    for heading, items in preview["sections"].items():
        lines.append(heading)
        for item in items:
            prefix = f"[{_display_text(item['scope'])}] " if item["scope"] else ""
            lines.append(f"  • {prefix}{_display_text(item['description'])}")
            if item["breaking_note"]:
                lines.extend(f"    Breaking: {_display_text(note)}" for note in item["breaking_note"].split("\n"))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
