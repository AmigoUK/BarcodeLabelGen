"""Rich-text core: the tiny markup used by `rich` text objects.

Grammar (anything else is literal text):
  * inline ``<b>``, ``<i>``, ``<u>`` — nestable in any order;
  * a line (text between ``\\n``) starting with ``<h>`` is a heading; a
    trailing ``</h>`` on that line is dropped;
  * entities ``&lt;`` ``&gt;`` ``&amp;``.

The parser is lenient and never raises: unclosed tags close at the end of
the line, stray closing tags are dropped, unknown tags stay literal.

Mirrored 1:1 by ``frontend/src/lib/richText.ts``; both are pinned to
``docs/fixtures/rich-text-vectors.json``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

_TOKEN_RE = re.compile(r"<(/?)([biu])>|&(lt|gt|amp);")
_ENTITIES = {"lt": "<", "gt": ">", "amp": "&"}
_HEADING_OPEN = "<h>"
_HEADING_CLOSE = "</h>"


@dataclass(frozen=True)
class Run:
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False

    def same_style(self, other: Run) -> bool:
        return (self.bold, self.italic, self.underline) == (
            other.bold,
            other.italic,
            other.underline,
        )


@dataclass(frozen=True)
class Line:
    heading: bool
    runs: tuple[Run, ...]

    @property
    def plain(self) -> str:
        return "".join(r.text for r in self.runs)


def _normalize_runs(runs: Iterable[Run]) -> tuple[Run, ...]:
    """Drop empty runs and merge neighbours that share a style."""
    out: list[Run] = []
    for run in runs:
        if not run.text:
            continue
        if out and out[-1].same_style(run):
            out[-1] = replace(out[-1], text=out[-1].text + run.text)
        else:
            out.append(run)
    return tuple(out)


def _parse_line(raw: str) -> Line:
    heading = raw.startswith(_HEADING_OPEN)
    content = raw
    if heading:
        content = raw[len(_HEADING_OPEN) :]
        if content.endswith(_HEADING_CLOSE):
            content = content[: -len(_HEADING_CLOSE)]

    depth = {"b": 0, "i": 0, "u": 0}
    runs: list[Run] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            runs.append(
                Run(
                    "".join(buf),
                    bold=depth["b"] > 0,
                    italic=depth["i"] > 0,
                    underline=depth["u"] > 0,
                )
            )
            buf.clear()

    pos = 0
    for m in _TOKEN_RE.finditer(content):
        buf.append(content[pos : m.start()])
        pos = m.end()
        closing, tag, entity = m.group(1), m.group(2), m.group(3)
        if entity:
            buf.append(_ENTITIES[entity])
            continue
        flush()
        if closing:
            if depth[tag] > 0:
                depth[tag] -= 1
        else:
            depth[tag] += 1
    buf.append(content[pos:])
    flush()
    return Line(heading=heading, runs=_normalize_runs(runs))


def parse(markup: str) -> list[Line]:
    return [_parse_line(raw) for raw in markup.split("\n")]


def escape_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _serialize_run(run: Run) -> str:
    s = escape_text(run.text)
    if run.underline:
        s = f"<u>{s}</u>"
    if run.italic:
        s = f"<i>{s}</i>"
    if run.bold:
        s = f"<b>{s}</b>"
    return s


def serialize(lines: Sequence[Line]) -> str:
    out: list[str] = []
    for line in lines:
        body = "".join(_serialize_run(r) for r in _normalize_runs(line.runs))
        out.append(f"{_HEADING_OPEN}{body}{_HEADING_CLOSE}" if line.heading else body)
    return "\n".join(out)


def strip_to_plain(markup: str) -> str:
    return "\n".join(line.plain for line in parse(markup))


def compile_terms(forms: Iterable[str]) -> re.Pattern[str] | None:
    """One case-insensitive alternation over all forms, longest first, that
    only matches whole words (no letter/digit on either side)."""
    cleaned = sorted({f.strip().lower() for f in forms if f.strip()}, key=len, reverse=True)
    if not cleaned:
        return None
    alts = [r"\s+".join(re.escape(part) for part in form.split()) for form in cleaned]
    return re.compile(r"(?<![^\W_])(?:" + "|".join(alts) + r")(?![^\W_])", re.IGNORECASE)


def apply_emphasis(lines: Sequence[Line], pattern: re.Pattern[str] | None) -> list[Line]:
    """Bold every match of `pattern`; never removes bold. Matching runs on a
    line's plain text, so a term split across styled runs still matches."""
    if pattern is None:
        return list(lines)
    out: list[Line] = []
    for line in lines:
        plain = line.plain
        mask = [False] * len(plain)
        for m in pattern.finditer(plain):
            for k in range(m.start(), m.end()):
                mask[k] = True
        if not any(mask):
            out.append(line)
            continue
        pieces: list[Run] = []
        offset = 0
        for run in line.runs:
            start = 0
            for k in range(1, len(run.text) + 1):
                at_end = k == len(run.text)
                if at_end or mask[offset + k] != mask[offset + start]:
                    chunk = run.text[start:k]
                    bold = run.bold or mask[offset + start]
                    pieces.append(replace(run, text=chunk, bold=bold))
                    start = k
            offset += len(run.text)
        out.append(Line(heading=line.heading, runs=_normalize_runs(pieces)))
    return out


def rich_text_printer_warning(language: str) -> str:
    """Warning for printer languages that can't render inline styles yet."""
    return (
        "text formatting (bold/italic/underline/heading) is not printed in "
        f"{language} yet; printed as plain text"
    )


# --- placeholders inside rich markup ---------------------------------------
# A user can format part of a {{field}} (double-click selects the bare word),
# and a column name with & / < / > is stored escaped. Neither belongs to the
# column name; the formatting should apply to the substituted value.
_PLACEHOLDER_TAG_RE = re.compile(r"(</?[biuh]>)")
_ENTITY_RE = re.compile(r"&(lt|gt|amp);")


def placeholder_key(raw: str, *, rich: bool) -> str:
    """Column / date key of a {{...}} body. Rich bodies drop tags and decode
    entities; plain bodies are taken literally."""
    if not rich:
        return raw.strip()
    text = "".join(
        t for t in _PLACEHOLDER_TAG_RE.split(raw) if not _PLACEHOLDER_TAG_RE.fullmatch(t)
    )
    return _ENTITY_RE.sub(lambda m: _ENTITIES[m.group(1)], text).strip()


def fill_placeholder(raw: str, escaped_value: str) -> str:
    """Rebuild a rich {{...}} body with its value: every tag is kept (so the
    markup stays balanced), the value takes the place of the first text."""
    out: list[str] = []
    placed = False
    for tok in _PLACEHOLDER_TAG_RE.split(raw):
        if _PLACEHOLDER_TAG_RE.fullmatch(tok):
            out.append(tok)
        elif tok.strip() and not placed:
            out.append(escaped_value)
            placed = True
    if not placed:
        out.append(escaped_value)
    return "".join(out)
