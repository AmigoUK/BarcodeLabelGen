"""Line layout for rich text blocks (units are whatever `measure` returns).

Mirrored by ``frontend/src/lib/richLayout.ts`` (without auto-fit); both are
pinned to the ``layout`` section of ``docs/fixtures/rich-text-vectors.json``.

Rules: heading lines are ``HEADING_RATIO`` × font size and bold; words are
split on single spaces (like the plain-text ``_wrap_lines``) and may span
styled runs; greedy wrap when ``width`` is set; the first word of a line is
always placed; ``align`` only applies with a width; consecutive pieces of the
same style merge into one drawable segment.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field

from app.services.rich_text import Line, Run

HEADING_RATIO = 1.4
LINE_HEIGHT = 1.2

Measure = Callable[[str, bool, bool, float], float]  # text, bold, italic, size


@dataclass
class Segment:
    x: float
    text: str
    bold: bool
    italic: bool
    underline: bool
    width: float


@dataclass
class LaidLine:
    top: float
    size: float
    height: float
    width: float
    segments: list[Segment] = field(default_factory=list)


@dataclass
class Layout:
    font_size: float
    lines: list[LaidLine]
    fits: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


# A word is a list of styled pieces; `spaces[k]` is the run style of the
# space that precedes word k (k >= 1).
_Word = list[Run]


def _split_words(runs: Sequence[Run], force_bold: bool) -> tuple[list[_Word], list[Run]]:
    words: list[_Word] = [[]]
    spaces: list[Run] = []
    for run in runs:
        style = Run("", bold=run.bold or force_bold, italic=run.italic, underline=run.underline)
        parts = run.text.split(" ")
        for k, part in enumerate(parts):
            if k > 0:
                spaces.append(Run(" ", style.bold, style.italic, style.underline))
                words.append([])
            if part:
                words[-1].append(Run(part, style.bold, style.italic, style.underline))
    return words, spaces


def _pieces_width(pieces: Sequence[Run], size: float, measure: Measure) -> float:
    return sum(measure(p.text, p.bold, p.italic, size) for p in pieces)


def _merge(pieces: Sequence[Run]) -> list[Run]:
    out: list[Run] = []
    for p in pieces:
        if out and out[-1].same_style(p):
            out[-1] = Run(out[-1].text + p.text, p.bold, p.italic, p.underline)
        elif p.text:
            out.append(p)
    return out


def _layout_at(
    lines: Sequence[Line],
    font_size: float,
    width: float | None,
    align: str,
    measure: Measure,
) -> list[LaidLine]:
    laid: list[LaidLine] = []
    top = 0.0
    for line in lines:
        size = font_size * (HEADING_RATIO if line.heading else 1.0)
        height = size * LINE_HEIGHT
        words, spaces = _split_words(line.runs, force_bold=line.heading)

        rows: list[list[Run]] = []
        current: list[Run] = list(words[0])
        current_w = _pieces_width(current, size, measure)
        for k in range(1, len(words)):
            space = spaces[k - 1]
            word = words[k]
            space_w = measure(space.text, space.bold, space.italic, size)
            word_w = _pieces_width(word, size, measure)
            if width is not None and current_w + space_w + word_w > width:
                rows.append(current)
                current, current_w = list(word), word_w
            else:
                current += [space, *word]
                current_w += space_w + word_w
        rows.append(current)

        for row in rows:
            merged = _merge(row)
            seg_widths = [measure(p.text, p.bold, p.italic, size) for p in merged]
            row_w = sum(seg_widths)
            x = 0.0
            if width is not None and align == "center":
                x = (width - row_w) / 2
            elif width is not None and align == "right":
                x = width - row_w
            segments: list[Segment] = []
            for piece, w in zip(merged, seg_widths, strict=True):
                segments.append(
                    Segment(x, piece.text, piece.bold, piece.italic, piece.underline, w)
                )
                x += w
            laid.append(LaidLine(top=top, size=size, height=height, width=row_w, segments=segments))
            top += height
    return laid


def _fits(laid: Sequence[LaidLine], width: float | None, height: float | None) -> bool:
    if width is not None and any(ln.width > width + 1e-9 for ln in laid):
        return False
    return not (height is not None and sum(ln.height for ln in laid) > height + 1e-9)


def layout_rich(
    lines: Sequence[Line],
    *,
    font_size: float,
    width: float | None,
    height: float | None,
    align: str,
    measure: Measure,
    auto_fit: tuple[float, float, float] | None = None,
) -> Layout:
    if auto_fit is not None:
        lo, hi, step = auto_fit
        lo, hi = min(lo, hi), max(lo, hi)
        size = hi
        while size >= lo - 1e-9:
            laid = _layout_at(lines, size, width, align, measure)
            if _fits(laid, width, height):
                return Layout(font_size=size, lines=laid, fits=True)
            size -= step
        laid = _layout_at(lines, lo, width, align, measure)
        return Layout(font_size=lo, lines=laid, fits=False)
    laid = _layout_at(lines, font_size, width, align, measure)
    return Layout(font_size=font_size, lines=laid, fits=_fits(laid, width, height))
