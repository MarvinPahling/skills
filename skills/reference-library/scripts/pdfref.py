#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "platformdirs>=4.3",
#   "pymupdf>=1.26",
#   "rapidfuzz>=3.13",
#   "typer>=0.16",
# ]
#
# [tool.uv]
# exclude-newer = "2026-12-23T00:00:00Z"
# ///
"""Search reference PDFs, resolve PDF pages to printed page numbers, render pages as images.

The first run on a PDF parses every page and caches the result. Later runs read
the cache until the file changes. Add --json for machine-readable output.

Exit codes: 0 success, 1 nothing found, 2 quote found but not on the cited page,
3 unreadable file or wrong usage.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from functools import cache
from itertools import zip_longest
from pathlib import Path
from typing import Annotated, Any, NoReturn

# Third-party imports resolve in the environment that uv builds from the block above.
import typer  # pyright: ignore[reportMissingImports]
from platformdirs import user_cache_dir  # pyright: ignore[reportMissingImports]
from rapidfuzz import fuzz  # pyright: ignore[reportMissingImports]

# Bump when the parse output changes, so old cache entries are ignored.
CACHE_VERSION = 4
CACHE_DIR = Path(os.environ.get("PDFREF_CACHE") or user_cache_dir("pdfref"))

# Marks a line-break hyphen that may be either a syllable split ("Re-|dundancy")
# or a real hyphen ("Start-|of-Frame"); the search pattern accepts both readings.
SHY = "\u00ad"

DOI_RX = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+[^\s\"<>.,;)\]])")
ISBN_RX = re.compile(r"\bISBN(?:-1[03])?:?\s*((?:97[89][-\s]?)?(?:\d[-\s]?){9}[\dXx])")

# Page number sources that a person should confirm.
INFERRED = ("label?", "header?", "offset", "none")

# The reading orders of a page, in the order in which a search tries them.
#   body: the order in the file, which keeps the columns of a paper apart
#   flow: body without footnotes, captions and headings, so that a sentence
#         continues over a page break or around a figure
#   rows: strictly top to bottom, for files whose own order is scrambled
READINGS = ("body", "flow", "rows")


@dataclass
class Page:
    index: int  # 1-based PDF page
    printed: str | None  # printed page number, None if unknown
    source: str  # "label", "label?", "header", "header?", "offset" or "none"
    body: str  # page text without running header and footer
    flow: str = ""
    rows: str = ""
    norm: dict[str, str] = field(default_factory=dict)  # reading -> normalized text


@dataclass
class Doc:
    path: str
    pages: list[Page]
    toc: list[tuple[int, str, int]]  # (level, title, 1-based PDF page)
    metadata: dict[str, str]
    labels_ignored: bool = False  # the PDF page labels contradict the printed numbers

    def printed(self, index: int) -> str:
        pg = self.pages[index - 1] if 1 <= index <= len(self.pages) else None
        return (pg.printed or f"PDF{index}") if pg else f"PDF{index}"


# --------------------------------------------------------------- page numbering


@dataclass
class Line:
    x: float
    y: float  # vertical centre
    height: float
    size: float  # dominant font size
    block: int
    text: str


Row = list[Line]


@dataclass(frozen=True)
class Candidate:
    """A number in the header or footer zone that may be the page number."""

    row: int
    prefix: str  # "L 216/" in "L 216/22", else empty
    kind: str  # "arabic", "roman" or "ROMAN"
    value: int
    alone: bool  # nothing else stands in its line

    def key(self, index: int) -> tuple[str, str, int]:
        return self.prefix, self.kind, self.value - index


ROMAN_RX = re.compile(r"m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})")
PREFIXED_RX = re.compile(r"((?:[A-Z]{1,3}|\d{1,3})[-/.])(\d{1,4})")
ROMAN_DIGITS = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc")] + [
    (50, "l"),
    (40, "xl"),
    (10, "x"),
    (9, "ix"),
    (5, "v"),
    (4, "iv"),
    (1, "i"),
]


def _to_roman(n: int) -> str:
    out = ""
    for value, digits in ROMAN_DIGITS:
        while n >= value:
            out += digits
            n -= value
    return out


def _from_roman(s: str) -> int:
    values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    nums = [values[c] for c in s]
    return sum(-a if a < b else a for a, b in zip(nums, nums[1:] + [0], strict=True))


def _number(prefix: str, kind: str, value: int) -> str:
    if kind == "arabic":
        return f"{prefix}{value}"
    roman = _to_roman(value)
    return prefix + (roman.upper() if kind == "ROMAN" else roman)


def _rows(lines: list[Line]) -> list[Row]:
    """Group lines that stand next to each other, top to bottom."""
    rows: list[Row] = []
    for line in sorted(lines, key=lambda ln: ln.y):
        if rows and line.y - rows[-1][0].y < 0.4 * min(line.height, rows[-1][0].height):
            rows[-1].append(line)
        else:
            rows.append([line])
    return [sorted(r, key=lambda ln: ln.x) for r in rows]


def _margin(rows: list[Row], height: float) -> tuple[list[int], list[int]]:
    """Rows that can belong to the running header and footer."""
    top = [i for i in range(min(5, len(rows))) if rows[i][0].y < 0.14 * height]
    bottom = [i for i in range(max(0, len(rows) - 4), len(rows)) if rows[i][0].y > 0.86 * height]
    return top, bottom


def _candidates(rows: list[Row], margin: list[int]) -> Iterator[Candidate]:
    for i in margin:
        words = " ".join(line.text for line in rows[i]).split()
        tokens = [w.strip("-–—|·•()[]") for w in words]
        lone = {line.text.strip().strip("-–—|·•()[] ") for line in rows[i]}
        for k, tok in enumerate(tokens):
            if re.fullmatch(r"\d{1,4}", tok):
                yield Candidate(i, "", "arabic", int(tok), tok in lone)
            elif m := PREFIXED_RX.fullmatch(tok):
                # The Official Journal of the EU prints "L 216/22".
                series = f"{tokens[k - 1]} " if k and re.fullmatch(r"[A-Z]", tokens[k - 1]) else ""
                yield Candidate(i, series + m.group(1), "arabic", int(m.group(2)), series + tok in lone)
            elif tok and tok in (tok.lower(), tok.upper()) and ROMAN_RX.fullmatch(tok.lower()):
                yield Candidate(i, "", "roman" if tok.islower() else "ROMAN", _from_roman(tok.lower()), tok in lone)


def _number_pages(found: list[list[Candidate]]) -> list[Candidate | None]:
    """Pick the page number of each page.

    A page number is the one number in the margin that counts up with the pages.
    A year, a volume number or a date does not, so it never forms a run."""
    where: defaultdict[tuple[str, str, int], list[int]] = defaultdict(list)
    for index, cands in enumerate(found, 1):
        for key in {c.key(index) for c in cands}:
            where[key].append(index)
    support: dict[tuple[tuple[str, str, int], int], int] = {}
    for key, idxs in where.items():
        run: list[int] = []
        for index in [*idxs, None]:
            if run and (index is None or index - run[-1] > 15):
                support |= {(key, i): len(run) for i in run}
                run = []
            if index is not None:
                run.append(index)
    picks: list[Candidate | None] = []
    for index, cands in enumerate(found, 1):
        # Two pages are weak evidence, so then the number must stand alone.
        ok = [c for c in cands if support[c.key(index), index] >= (2 if c.alone else 3)]
        picks.append(max(ok, key=lambda c: (support[c.key(index), index], c.alone), default=None))
    return picks


def _fill(picks: list[Candidate | None]) -> list[tuple[str | None, str]]:
    """Number each page; pages without a number of their own continue a neighbour's run."""
    out: list[tuple[str | None, str]] = []
    known = [i for i, c in enumerate(picks) if c]
    size = Counter(c.key(i) for i, c in enumerate(picks) if c)
    for i, pick in enumerate(picks):
        if pick:
            weak = size[pick.key(i)] < 3
            out.append((_number(pick.prefix, pick.kind, pick.value), "header?" if weak else "header"))
            continue
        k = bisect_right(known, i)
        before, after = known[k - 1] if k else None, known[k] if k < len(known) else None
        options = []
        for j in (after, before):
            c = picks[j] if j is not None else None
            if c and j is not None and c.value + i - j > 0:
                options.append((c, c.value + i - j))
        if not options:
            out.append((None, "none"))
            continue
        # Between two runs, a page belongs to the next one only if it can be its opening page.
        c, value = options[0] if len(options) == 1 or options[0][1] <= 2 else options[1]
        out.append((_number(c.prefix, c.kind, value), "offset"))
    return out


def _numeric(label: str) -> str:
    m = re.search(r"(\d+|[ivxlcdm]+)$", label.lower())
    return m.group(1) if m else label.lower()


# --------------------------------------------------------------------- parsing

# TeX fonts store "ü" as a separate dieresis: "f¨ur", sometimes with a space.
SPACING_ACCENTS = {"¨": "\u0308", "´": "\u0301", "`": "\u0300", "ˆ": "\u0302", "˜": "\u0303", "ˇ": "\u030c"}
ACCENT_RX = re.compile(r"([¨´`ˆ˜ˇ])[ \n]?([A-Za-zı])")


# The breve follows its letter instead: "Fitera˘u" is "Fiterău".
BREVE_RX = re.compile(r"([AaGg])˘")
CAPTION_RX = re.compile(r"(?:Bild|Abb(?:ildung|\.)|Tab(?:elle|le|\.)|Fig(?:ure|\.)|Listing|Algorithm(?:us)?)\s*[A-Z]?\d", re.IGNORECASE)


def _is_flow(lines: list[Line], text_size: float) -> bool:
    """Whether a block is running text, not a footnote, heading, caption or figure label."""
    chars = sum(len(line.text) for line in lines)
    main = sum(len(line.text) for line in lines if abs(line.size - text_size) <= 0.6)
    text = lines[0].text.strip()
    prose = chars / len(lines) >= 28 or lines[-1].text.rstrip().endswith((".", "!", "?", ":", ";"))
    return main >= chars / 2 and prose and not CAPTION_RX.match(text)


def _clean(text: str) -> str:
    def compose(m: re.Match[str]) -> str:
        letter = "i" if m.group(2) == "ı" else m.group(2)
        char = unicodedata.normalize("NFC", letter + SPACING_ACCENTS[m.group(1)])
        return char if len(char) == 1 else m.group(0)

    text = BREVE_RX.sub(lambda m: unicodedata.normalize("NFC", m.group(1) + "\u0306"), text)
    return unicodedata.normalize("NFC", ACCENT_RX.sub(compose, text).replace("\x00", ""))


def _lines(page: Any, flags: int) -> list[Line]:
    out = []
    for b, block in enumerate(page.get_text("dict", flags=flags)["blocks"]):
        for line in block.get("lines", ()):
            text = "".join(s["text"] for s in line["spans"])
            if not text.strip():
                continue
            sizes: Counter[float] = Counter()
            for s in line["spans"]:
                sizes[round(s["size"], 1)] += len(s["text"].strip())
            _, y0, _, y1 = line["bbox"]
            out.append(Line(line["bbox"][0], (y0 + y1) / 2, y1 - y0, sizes.most_common(1)[0][0], b, text.rstrip()))
    return out


def _join(lines: list[Line]) -> str:
    """Join lines in the given order. Pieces of one printed line stay on one line."""
    out = ""
    prev: Line | None = None
    for line in lines:
        if prev:
            same = prev.block == line.block and abs(prev.y - line.y) < 0.4 * min(prev.height, line.height) and line.x > prev.x
            out += " " if same else "\n" if prev.block == line.block else "\n\n"
        out += line.text
        prev = line
    return _clean(out)


def _parse(path: Path) -> Doc:
    import pymupdf  # pyright: ignore[reportMissingImports]  (a cache hit never needs it)

    pymupdf.TOOLS.mupdf_display_errors(False)
    with path.open("rb") as f:
        if f.read(40).startswith(b"version https://git-lfs"):
            raise Unreadable(f"{path}: Git LFS pointer, not a PDF; run `git lfs pull`")
    try:
        doc = pymupdf.open(path, filetype="pdf")
    except Exception as e:  # pymupdf raises several unrelated types for a damaged file
        raise Unreadable(f"{path}: not a readable PDF ({e})") from e
    if doc.needs_pass:
        raise Unreadable(f"{path}: the PDF needs a password")

    flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    page_lines, page_rows, margins, labels = [], [], [], []
    sizes: Counter[float] = Counter()
    for p in doc:
        lines = _lines(p, flags)
        rows = _rows(lines)
        page_lines.append(lines)
        page_rows.append(rows)
        margins.append(_margin(rows, p.rect.height))
        labels.append(p.get_label() or "")
        for line in lines:
            sizes[line.size] += len(line.text)
    text_size = sizes.most_common(1)[0][0] if sizes else 0.0

    found = [list(_candidates(rows, top + bottom)) for rows, (top, bottom) in zip(page_rows, margins, strict=True)]
    picks = _number_pages(found)
    numbers = _fill(picks)

    # Embedded labels also cover pages that print no number, but some publishers
    # leave them at 1, 2, 3 … in an article that is printed as 317, 318, 319 …
    checks = [_numeric(label) == _numeric(str(num)) for label, (num, src) in zip(labels, numbers, strict=True) if label and src == "header"]
    ignore_labels = len(checks) >= 3 and sum(checks) < len(checks) / 2
    unproven = not any(checks) and all(label == str(i) for i, label in enumerate(labels, 1))
    if any(labels) and not ignore_labels:
        for i, label in enumerate(labels):
            if label:
                numbers[i] = (label, "label?" if unproven else "label")

    # A running title repeats at the same height, apart from the numbers in it.
    def signature(row: Row) -> tuple[str, int]:
        return re.sub(r"\d+", "#", " ".join(line.text for line in row)).strip(), round(row[0].y / 4)

    repeats = Counter(
        sig for rows, (top, bottom) in zip(page_rows, margins, strict=True) for sig in {signature(rows[i]) for i in top + bottom}
    )
    pages = []
    for i, (lines, rows, (top, bottom), pick) in enumerate(zip(page_lines, page_rows, margins, picks, strict=True)):
        drop = {r for r in top + bottom if repeats[signature(rows[r])] >= 3}
        if pick:
            # The row with the number, and everything between it and the paper edge.
            drop |= {r for r in top if r <= pick.row} if pick.row in top else {r for r in bottom if r >= pick.row}
        gone = {id(line) for r in drop for line in rows[r]}
        kept = [line for line in lines if id(line) not in gone]
        blocks: defaultdict[int, list[Line]] = defaultdict(list)
        for line in kept:
            blocks[line.block].append(line)
        main = {b for b, block in blocks.items() if _is_flow(block, text_size)}
        pg = Page(i + 1, *numbers[i], body=_join(kept))
        pg.flow = _join([line for line in kept if line.block in main])
        pg.rows = _clean("\n".join("   ".join(ln.text for ln in row if id(ln) not in gone) for r, row in enumerate(rows) if r not in drop))
        pg.norm = {name: _norm(getattr(pg, name) + "\n")[0] for name in READINGS}
        pages.append(pg)

    toc = [(lvl, title.strip(), idx) for lvl, title, idx in doc.get_toc()]
    metadata = {k: v for k, v in (doc.metadata or {}).items() if v}
    return Doc(str(path), pages, toc, metadata, ignore_labels)


class Unreadable(Exception):
    """The file is missing, damaged, encrypted or an LFS pointer."""


def _load(path: Path) -> Doc:
    p = path.resolve()
    if not p.is_file():
        raise Unreadable(f"no such file: {path}")
    st = p.stat()
    key = hashlib.sha256(f"{CACHE_VERSION}|{p}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:32]
    entry = CACHE_DIR / f"{key}.json"
    if state.cache and entry.is_file():
        try:
            d = json.loads(entry.read_text(encoding="utf-8"))
            d["pages"] = [Page(**pg) for pg in d["pages"]]
            d["toc"] = [tuple(t) for t in d["toc"]]
            return Doc(**d)
        except (ValueError, KeyError, TypeError):
            pass  # corrupt or old entry: parse again
    doc = _parse(p)
    if state.cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=CACHE_DIR, delete=False, suffix=".tmp", encoding="utf-8") as f:
            json.dump(asdict(doc), f, ensure_ascii=False)
        os.replace(f.name, entry)
    return doc


def load(path: Path) -> Doc:
    try:
        return _load(path)
    except Unreadable as e:
        fail(str(e), 3)


def pdfs_in(target: Path) -> list[Path]:
    if target.is_dir():
        found = sorted(p for p in target.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file())
        if not found:
            fail(f"no PDF under {target}", 3)
        return found
    return [target]


# -------------------------------------------------------------------- matching

# Typographic variants that a retyped quotation may lose without a change of wording.
VARIANTS = str.maketrans({**dict.fromkeys("‐‑‒–—―−", "-"), **dict.fromkeys("„“”‟«»″", '"'), **dict.fromkeys("‚‘’‛‹›′´`", "'"), "∗": "*"})


def _fold(char: str) -> str:
    # NFKC resolves ligatures ("ﬁ" -> "fi", "ﬃ" -> "ffi") that PDFs often contain
    return unicodedata.normalize("NFKC", char.translate(VARIANTS)).lower()


def _norm(text: str) -> tuple[str, list[int]]:
    """Lowercase, unify typography, collapse whitespace, mark line-break hyphens with SHY.
    Returns the normalized text and a map normalized index -> original index."""
    out: list[str] = []
    idx: list[int] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "-‐" + SHY:
            j = i + 1
            while j < n and text[j] in " \t":
                j += 1
            if j < n and text[j] == "\n" and out and out[-1].isalpha():
                while j < n and text[j].isspace():
                    j += 1
                out.append(SHY)
                idx.append(i)
                i = j
                continue
            if c == SHY:  # an unused break point inside a word
                i += 1
                continue
        if c.isspace():
            if out and out[-1] != " ":
                out.append(" ")
                idx.append(i)
            i += 1
            continue
        for d in _fold(c):
            out.append(d)
            idx.append(i)
        i += 1
    return "".join(out), idx


def _pattern(query: str, spaces: bool) -> re.Pattern[str]:
    """Without `spaces`, the pattern is for text from which all spaces were removed."""
    q = re.sub(r"\s+", " " if spaces else "", _fold(unicodedata.normalize("NFC", query).replace(SHY, "")).strip())
    parts = []
    for k, ch in enumerate(q):
        nxt = q[k + 1] if k + 1 < len(q) else ""
        if ch == "-":
            parts.append(f"[-{SHY}]")  # real hyphen, possibly at a line break
        elif ch == " " and k and q[k - 1] == "-":
            parts.append(f"(?: |(?<={SHY}))")  # "Sende- und" broken after the hyphen
        else:
            parts.append(re.escape(ch))
            if ch.isalpha() and nxt.isalpha():
                parts.append(f"{SHY}?")  # syllable split at a line break
    return re.compile("".join(parts))


@dataclass
class Hit:
    file: str
    printed: str
    pdf_pages: list[int]
    inferred: bool
    context: str
    text: str = ""  # the passage as the PDF prints it
    score: float = 100.0  # 100 for a verbatim match, rapidfuzz score for a fuzzy one


# A position in the source: (page number in the list, offset in the text of the reading).
Pos = tuple[int, int]


def _tidy(text: str) -> str:
    text = re.sub(rf"(?<=[^\W\d_])[-‐{SHY}][ \t]*\n\s*(?=[a-zß-ÿ])", "", text)
    return re.sub(r"\s+", " ", text.replace(SHY, "")).strip()


def _slice(doc: Doc, reading: str, a: Pos, b: Pos) -> str:
    """Source text from a to b, b excluded."""
    texts = [getattr(doc.pages[i], reading) for i in range(a[0], b[0] + 1)]
    texts[-1] = texts[-1][: b[1]]
    texts[0] = texts[0][a[1] :]
    return "\n".join(texts)


def _hit(doc: Doc, reading: str, a: Pos, b: Pos, context: int, score: float = 100.0) -> Hit:
    pa, pb = doc.pages[a[0]], doc.pages[b[0]]
    before = getattr(pa, reading)[max(0, a[1] - context) : a[1]]
    after = getattr(pb, reading)[b[1] : b[1] + context]
    raw = _slice(doc, reading, a, b)
    return Hit(
        file=doc.path,
        printed=_cite(pa, pb),
        pdf_pages=list(range(pa.index, pb.index + 1)),
        inferred=_inferred(pa, pb),
        context=_tidy(before + raw + after),
        text=_tidy(raw),
        score=score,
    )


def _cite(a: Page, b: Page) -> str:
    """Printed page or range ("92", "92–93"). The caller adds "S.", "p." etc."""
    pa, pb = a.printed or f"PDF{a.index}", b.printed or f"PDF{b.index}"
    return pa if pa == pb else f"{pa}–{pb}"


def _inferred(*pgs: Page) -> bool:
    return any(pg.source in INFERRED for pg in pgs)


def _matches(doc: Doc, query: str, reading: str, spaces: bool) -> Iterator[tuple[Pos, Pos]]:
    texts = [pg.norm[reading] if spaces else pg.norm[reading].replace(" ", "") for pg in doc.pages]
    starts, total = [], 0
    for t in texts:
        starts.append(total)
        total += len(t)

    @cache
    def index_map(page: int) -> list[int]:
        norm, idx = _norm(getattr(doc.pages[page], reading) + "\n")
        return idx if spaces else [i for c, i in zip(norm, idx, strict=True) if c != " "]

    def source(pos: int) -> Pos:
        page = bisect_right(starts, pos) - 1  # the last of several equal starts is the page with text
        return page, index_map(page)[pos - starts[page]]

    for m in _pattern(query, spaces).finditer("".join(texts)):
        a, (page, last) = source(m.start()), source(m.end() - 1)
        yield a, (page, last + 1)


def exact_spans(doc: Doc, query: str) -> tuple[str, list[tuple[Pos, Pos]]]:
    """Matches in the first reading order that has any.

    PDFs often lose or add spaces around formulas and accents. So a longer query
    that does not match as typed is compared without spaces."""
    for spaces in (True, False) if len(query) >= 12 else (True,):
        for reading in READINGS:
            if spans := list(_matches(doc, query, reading, spaces)):
                return reading, spans
    return READINGS[0], []


def exact_hits(doc: Doc, query: str, context: int) -> list[Hit]:
    reading, spans = exact_spans(doc, query)
    return [_hit(doc, reading, a, b, context) for a, b in spans]


OMISSION_RX = re.compile(r"\s*[\[(]\s*(?:…|\.\s?\.\s?\.)\s*[\])]\s*")


def quote_hits(doc: Doc, quote: str) -> list[Hit]:
    """Like exact_hits, but the quote may leave out text as "[…]" and change the
    case of a letter as "[D]ie". The parts must follow each other closely."""
    # A quote can stand inside one page and also run over the break of another one,
    # which only "flow" shows. So all readings count here, not only the first with a match.
    for spaces in (True, False) if len(quote) >= 12 else (True,):
        by_pages: dict[tuple[int, ...], Hit] = {}
        for reading in READINGS:
            for a, b in _matches(doc, quote, reading, spaces):
                hit = _hit(doc, reading, a, b, 0)
                by_pages.setdefault(tuple(hit.pdf_pages), hit)
        if by_pages:
            return [by_pages[k] for k in sorted(by_pages)]
    quote = re.sub(r"\[(\w)\]", r"\1", quote)
    parts = [p for p in OMISSION_RX.split(quote) if p.strip()]
    if len(parts) < 2:
        return exact_hits(doc, quote, 0)
    for reading in READINGS:
        for spaces in (True, False):
            found = [list(_matches(doc, p, reading, spaces)) for p in parts]
            hits = []
            for first in found[0]:
                end: Pos | None = first[1]
                for spans in found[1:]:
                    # The next part starts after the last one, at most one page later.
                    end = next((b for a, b in spans if end and end <= a and a[0] <= end[0] + 1), None)
                if end:
                    hits.append(_hit(doc, reading, first[0], end, 0))
            if hits:
                return hits
    return []


def fuzzy_hits(doc: Doc, query: str, context: int, cutoff: float) -> list[Hit]:
    """Best approximate match per page, for quotes with typos or OCR noise.
    Each window is one page plus the start of the next, so a passage that
    crosses a page break still scores."""
    q = _norm(query)[0].replace(SHY, "").strip()
    norms = [pg.norm["body"].replace(SHY, "") for pg in doc.pages]

    def source(page: int, pos: int) -> int:
        norm, idx = _norm(doc.pages[page].body + "\n")
        return [i for c, i in zip(norm, idx, strict=True) if c != SHY][pos]

    hits = []
    for i, cur in enumerate(norms):
        window = cur + (norms[i + 1][: len(q) * 2] if i + 1 < len(norms) else "")
        # partial_ratio looks for the shorter text in the longer one. On a page with
        # less text than the query, that would find the page in the query.
        if not cur or len(window) < len(q):
            continue
        al = fuzz.partial_ratio_alignment(q, window, score_cutoff=cutoff)
        if al is None or al.dest_start >= len(cur) or al.dest_end <= al.dest_start:
            continue  # a match entirely on the next page is found there
        start = window.rfind(" ", 0, al.dest_start + 1) + 1
        end = window.find(" ", al.dest_end - 1)
        end = len(window) if end < 0 else end
        a = (i, source(i, start))
        last = end - 1
        b = (i, source(i, last) + 1) if last < len(cur) else (i + 1, source(i + 1, last - len(cur)) + 1)
        hits.append(_hit(doc, "body", a, b, context, min(99.9, round(al.score, 1))))
    # A match near a page end shows up for both pages: keep the better one.
    hits.sort(key=lambda h: -h.score)
    seen: set[int] = set()
    unique = []
    for h in hits:
        if seen.isdisjoint(h.pdf_pages):
            unique.append(h)
            seen.update(h.pdf_pages)
    return unique


def _differences(quote: str, source: str) -> list[dict[str, str]]:
    """Word differences between a quote and the closest passage."""
    a, b = quote.split(), source.split()

    def fold(words: list[str]) -> list[str]:
        return [_fold(w) for w in words]

    ops = difflib.SequenceMatcher(None, fold(a), fold(b), autojunk=False).get_opcodes()
    return [{"quote": " ".join(a[i:j]), "source": " ".join(b[k:m])} for op, i, j, k, m in ops if op != "equal"]


# ---------------------------------------------------------------------- output


class State:
    json = False
    cache = True
    mismatch = False


state = State()


def emit(data: Any, text: Callable[[], object]) -> None:
    if state.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        text()


def fail(msg: str, code: int = 1) -> NoReturn:
    if state.json:
        print(json.dumps({"error": msg}))
    else:
        print(msg, file=sys.stderr)
    raise typer.Exit(code)


def _note(inferred: bool) -> str:
    return "  (page number inferred, check with `page`)" if inferred else ""


def _warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


def _print_hit(h: Hit, show_file: bool) -> None:
    span = f"PDF {h.pdf_pages[0]}" + (f"–{h.pdf_pages[-1]}" if len(h.pdf_pages) > 1 else "")
    where = f"{h.file}  " if show_file else ""
    score = f"  score {h.score:g}" if h.score < 100 else ""
    print(f"{where}[printed {h.printed}]  {span}{score}{_note(h.inferred)}")
    print(f"  …{h.context}…\n")


# -------------------------------------------------------------------- commands

app = typer.Typer(
    help=__doc__,
    add_completion=False,
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)

PdfArg = Annotated[Path, typer.Argument(help="PDF file", show_default=False)]


@app.callback()
def options(
    json_: Annotated[bool, typer.Option("--json", help="print JSON instead of text")] = False,
    no_cache: Annotated[bool, typer.Option("--no-cache", help="parse the PDF again, skip the cache")] = False,
) -> None:
    state.json, state.cache = json_, not no_cache


@app.command("map")
def cmd_map(pdf: PdfArg) -> None:
    """Show how PDF pages map to printed page numbers."""
    pages = load(pdf).pages
    emit(
        [{"pdf": pg.index, "printed": pg.printed, "source": pg.source} for pg in pages],
        lambda: [print(f"PDF {pg.index:>4}  ->  printed {pg.printed or '?':>5}  ({pg.source})") for pg in pages],
    )


@app.command("search")
def cmd_search(
    target: Annotated[Path, typer.Argument(help="PDF file, or a directory to search every PDF under it", show_default=False)],
    query: Annotated[str, typer.Argument(show_default=False)],
    context: Annotated[int, typer.Option("-C", "--context", help="characters of context")] = 200,
    max_hits: Annotated[int, typer.Option("--max", help="stop after this many hits")] = 20,
    fuzzy: Annotated[bool, typer.Option("--fuzzy", help="also find approximate matches (typos, OCR noise)")] = False,
    cutoff: Annotated[float, typer.Option(help="minimum fuzzy score, 0-100")] = 80.0,
) -> None:
    """Find text. Ignores case, line breaks, hyphenation, ligatures and quote or dash styles."""
    if not query.strip():
        fail("empty query", 3)
    files = pdfs_in(target)
    per_file: list[list[Hit]] = []
    skipped: list[str] = []
    for f in files:
        try:
            doc = _load(f)
        except Unreadable as e:
            skipped.append(str(e))
            continue
        doc.path = str(f)  # report the path as given, not resolved
        found = exact_hits(doc, query, context)
        if fuzzy:
            exact_pages = {p for h in found for p in h.pdf_pages}
            found += [h for h in fuzzy_hits(doc, query, context, cutoff) if exact_pages.isdisjoint(h.pdf_pages)]
        per_file.append(found)
    if len(skipped) == len(files):
        fail("\n".join(skipped), 3)
    for msg in skipped:
        _warn(msg)
    total = sum(map(len, per_file))
    if not total:
        fail("no match")
    # Deal the hits out one per file and round, so that the first book does not use up --max.
    dealt = [(k, h) for rnd in zip_longest(*per_file) for k, h in enumerate(rnd) if h][:max_hits]
    hits = [h for _, h in sorted(dealt, key=lambda kh: kh[0])]
    counts = {found[0].file: len(found) for found in per_file if found}

    def text() -> None:
        for h in hits:
            _print_hit(h, len(files) > 1)
        if total > len(hits):
            detail = ": " + ", ".join(f"{k} ({v})" for k, v in counts.items()) if len(files) > 1 else ""
            print(f"{len(hits)} of {total} hits shown, raise --max for more{detail}")

    emit({"total": total, "per_file": counts, "skipped": skipped, "hits": [asdict(h) for h in hits]}, text)


def _want(page: str) -> str:
    """Accept "92", "92-93", "92--93", "S. 92 f.", "p. 92", "pp. 92–93", "Part B - page 35"."""
    page = re.sub(r"^.*?(?:\bS\.|\bSeiten?\b|\bpp?\.|\bpages?\b)\s*", "", page.strip())
    page = re.sub(r"\s*[-–—]+\s*", "–", page)
    if m := re.fullmatch(r"(\d+)\s*f\.?", page):
        page = f"{m.group(1)}–{int(m.group(1)) + 1}"
    return page


def _same_page(want: str, pg: Page) -> bool:
    """Compare a cited page with a page; "22" also names the page "L 216/22"."""
    if want == f"PDF{pg.index}":
        return True
    printed = re.sub(r"[-–—]", "–", pg.printed or "")
    return want == printed or (want.isdigit() and re.fullmatch(rf".*\D{want}", printed) is not None)


def _cited(want: str, first: Page, last: Page) -> bool:
    if first is last:
        return _same_page(want, first)
    cuts = [i for i, c in enumerate(want) if c == "–"]
    return any(_same_page(want[:i], first) and _same_page(want[i + 1 :], last) for i in cuts)


@app.command("verify")
def cmd_verify(
    pdf: PdfArg,
    quote: Annotated[str, typer.Argument(show_default=False)],
    page: Annotated[str | None, typer.Option(help='expected printed page(s): "91", "92-93", "S. 91", "p. 91"')] = None,
) -> None:
    """Locate a verbatim quote and check the cited page(s).

    The quote may contain omissions as […]. Exit 0: found (on the cited page).
    Exit 1: not verbatim in the PDF; the closest passage and the differing words
    are shown. Exit 2: found, but only on another page. Exit 3: unreadable PDF.
    """
    if not re.search(r"\w", quote):
        fail("empty quote", 3)
    doc = load(pdf)
    found = quote_hits(doc, quote)
    if not found:
        near = fuzzy_hits(doc, quote, 0, 60.0)[:3]
        closest = [{**asdict(h), "differences": _differences(quote, h.text)} for h in near]

        def text() -> None:
            print("NOT FOUND: quote is not verbatim in the PDF")
            for h, c in zip(near, closest, strict=True):
                print(f"  closest, score {h.score:g}: printed {h.printed}{_note(h.inferred)}\n    {h.text}")
                if h.score >= 80:
                    for d in c["differences"]:
                        print(f"    quote has “{d['quote']}”, source has “{d['source']}”")

        emit({"found": False, "closest": closest}, text)
        raise typer.Exit(1)
    want = _want(page) if page else None

    def on_page(h: Hit) -> bool:
        return want is None or _cited(want, doc.pages[h.pdf_pages[0] - 1], doc.pages[h.pdf_pages[-1] - 1])

    results = [{**asdict(h), "ok": on_page(h)} for h in found]
    ok = any(r["ok"] for r in results)

    def text() -> None:
        for r in results:
            status = "" if want is None else "OK: " if r["ok"] else "also on: " if ok else f"MISMATCH (cited {want}): "
            print(f"{status}{r['printed']}{_note(r['inferred'])}")

    emit({"found": True, "cited": want, "ok": ok, "matches": results}, text)
    if not ok:
        state.mismatch = True
        raise typer.Exit(2)


def find_page(doc: Doc, printed: str) -> tuple[Page | None, list[int]]:
    """The page with a printed number, and the PDF pages that carry the same number."""
    want = _want(printed)
    found = [p for p in doc.pages if _same_page(want, p)]
    if not found:
        return None, []
    # A number read from the page beats a computed one.
    pg = min(found, key=lambda p: p.source in INFERRED)
    others = [p.index for p in found if p is not pg]
    if others:
        _warn(f"printed {printed} is PDF page {pg.index}, but also {', '.join(map(str, others))}; use PDF<n> to pick one")
    return pg, others


def find_pages(doc: Doc, spec: str) -> list[Page]:
    """Resolve "92", "92-95", "PDF3-PDF7", "PDF3-7" or a comma-separated list of these."""
    out: dict[int, Page] = {}
    for part in filter(None, (p.strip() for p in spec.split(","))):
        want = _want(part)
        cuts = [i for i, c in enumerate(want) if c == "–"]
        # A label may contain a dash itself ("A-3"), so try the part as one page first.
        if not cuts or any(_same_page(want, p) for p in doc.pages):
            ends = [(want, want)]
        else:
            ends = [(want[:i], want[i + 1 :]) for i in cuts]
        for start, stop in ends:
            if re.fullmatch(r"PDF\d+", start) and stop.isdigit():
                stop = f"PDF{stop}"
            first = find_page(doc, start)[0]
            last = first if start == stop else find_page(doc, stop)[0]
            if first and last:
                break
        else:
            fail(f"printed page not found: {part}")
        if first.index > last.index:
            fail(f"page range runs backwards: {part}", 3)
        out |= {i: doc.pages[i - 1] for i in range(first.index, last.index + 1)}
    if not out:
        fail("no page given", 3)
    return [out[i] for i in sorted(out)]


class ImageFormat(StrEnum):
    png = "png"
    jpg = "jpg"


@app.command("render")
def cmd_render(
    pdf: PdfArg,
    pages: Annotated[str, typer.Argument(help='printed pages: "92", "92-95", "3,7-9"; PDF pages: "PDF3", "PDF3-7"', show_default=False)],
    out: Annotated[Path, typer.Option("-o", "--out", help="directory for the images, created if missing")] = Path(),
    fmt: Annotated[
        ImageFormat, typer.Option("-f", "--format", help="png is lossless, jpg is smaller for photos and scans")
    ] = ImageFormat.png,
    dpi: Annotated[int, typer.Option(min=20, max=1200, help="resolution")] = 200,
    quality: Annotated[int, typer.Option(min=1, max=100, help="JPEG quality")] = 90,
) -> None:
    """Save pages as PNG or JPEG images, one file per page.

    The files are named <pdf name>_pdf<n>_p<printed page>.<format>. An existing
    file with that name is overwritten.
    """
    import pymupdf  # pyright: ignore[reportMissingImports]

    selected = find_pages(load(pdf), pages)
    written = []
    try:
        out.mkdir(parents=True, exist_ok=True)
        with pymupdf.open(pdf, filetype="pdf") as doc:
            for pg in selected:
                label = f"_p{re.sub(r'[^\w-]+', '-', pg.printed)}" if pg.printed else ""
                target = out / f"{pdf.stem}_pdf{pg.index:04}{label}.{fmt.value}"
                pix = doc[pg.index - 1].get_pixmap(dpi=dpi)
                if fmt is ImageFormat.jpg:
                    pix.save(target, output="jpg", jpg_quality=quality)
                else:
                    pix.save(target, output="png")
                size = {"width": pix.width, "height": pix.height}
                written.append({"file": str(target), "pdf": pg.index, "printed": pg.printed, "inferred": _inferred(pg), **size})
    except OSError as e:
        fail(f"cannot write the image: {e}", 3)
    emit(written, lambda: [print(f"{w['file']}  {w['width']}x{w['height']}{_note(w['inferred'])}") for w in written])


@app.command("page")
def cmd_page(
    pdf: PdfArg,
    printed: Annotated[str, typer.Argument(help="printed page number or label, or PDF<n> for PDF page n", show_default=False)],
    layout: Annotated[bool, typer.Option("--layout", help="keep table rows together instead of columns")] = False,
) -> None:
    """Print the body text of one printed page."""
    doc = load(pdf)
    pg, others = find_page(doc, printed)
    if pg is None:
        fail(f"printed page not found: {printed}")
    body = pg.rows if layout else pg.body
    data = {"index": pg.index, "printed": pg.printed, "source": pg.source, "also_pdf": others, "body": body}
    emit(data, lambda: print(f"--- printed {pg.printed or '?'} = PDF {pg.index} ({pg.source}) ---\n{body}"))


@app.command("toc")
def cmd_toc(
    pdf: PdfArg,
    depth: Annotated[int, typer.Option(help="outline levels to print")] = 2,
) -> None:
    """Print the outline with printed page ranges."""
    doc = load(pdf)
    if not doc.toc:
        fail(
            "no outline: this PDF has no bookmarks. Read the printed table of\n"
            "contents instead (`page <roman>`) or `search` a chapter title."
        )
    entries = [t for t in doc.toc if t[0] <= depth]
    rows = []
    # An entry ends where the next entry at the same or a higher level begins,
    # so each line carries the span that a notes table needs.
    for k, (lvl, title, idx) in enumerate(entries):
        end = len(doc.pages)
        for nxt_lvl, _, nxt_idx in entries[k + 1 :]:
            if nxt_lvl <= lvl and nxt_idx > idx:
                end = nxt_idx - 1
                break
        first, last = doc.printed(idx), doc.printed(max(idx, end))
        rows.append({"level": lvl, "title": title, "printed": first if first == last else f"{first}-{last}", "pdf": idx})
    emit(rows, lambda: [print(f"{'  ' * (r['level'] - 1)}{r['title']}  [{r['printed']}]  PDF {r['pdf']}") for r in rows])


@app.command("meta")
def cmd_meta(pdf: PdfArg) -> None:
    """Print title, author, DOI/ISBN, page counts and text-layer state."""
    doc = load(pdf)
    pages = doc.pages
    empty = sum(1 for pg in pages if not pg.body.strip())
    # The main numbering is digits, or one shared prefix as in "L 216/22".
    split = [re.fullmatch(r"(.*?)(\d+)", pg.printed or "") for pg in pages]
    prefix = Counter(m.group(1) for m in split if m).most_common(1)[0][0] if any(split) else ""
    body = [int(m.group(2)) for m in split if m and m.group(1) == prefix]
    other = [pg.printed for pg, m in zip(pages, split, strict=True) if pg.printed and not (m and m.group(1) == prefix)]
    front = "\n".join(pg.body for pg in pages[:8])
    doi = DOI_RX.search(front)
    isbns = list(dict.fromkeys(re.sub(r"[\s]", "-", m.group(1)) for m in ISBN_RX.finditer(front)))
    data = {
        "title": doc.metadata.get("title"),
        "author": doc.metadata.get("author"),
        "doi": doi.group(1) if doi else None,
        "isbn": isbns,
        "pdf_pages": len(pages),
        "printed_pages": (f"{min(body)}-{max(body)}" if not prefix else f"{prefix}{min(body)} - {prefix}{max(body)}") if body else None,
        "printed_count": len(body),
        "other_labels": other,
        "labels_ignored": doc.labels_ignored,
        "sources": dict(Counter(pg.source for pg in pages).most_common()),
        "outline_entries": len(doc.toc),
        "no_text_pages": empty,
        "scan": empty > len(pages) / 2,
    }

    def text() -> None:
        print(f"title:     {data['title'] or '-'}")
        print(f"author:    {data['author'] or '-'}")
        print(f"doi:       {data['doi'] or '-'}")
        print(f"isbn:      {', '.join(isbns) or '-'}")
        print(f"pdf-pages: {len(pages)}")
        if body:
            print(f"printed:   {data['printed_pages']} on {len(body)} pages")
        else:
            print("printed:   - (no page numbers found; cite PDF pages)")
        if other:
            print(f"other:     {len(other)} pages labelled {', '.join(other[:4])} …")
        if doc.labels_ignored:
            print("labels:    ignored, the PDF page labels contradict the printed numbers")
        print("source:    " + ", ".join(f"{k}={v}" for k, v in data["sources"].items()))
        print(f"outline:   {len(doc.toc)} entries")
        print(f"no-text:   {empty} of {len(pages)} pages{'  (scan? OCR needed)' if data['scan'] else ''}")

    emit(data, text)


def main() -> None:
    # Accept --json and --no-cache in any position, not only before the subcommand.
    args = sys.argv[1:]
    end = args.index("--") if "--" in args else len(args)
    flags = [a for a in args[:end] if a in ("--json", "--no-cache")]
    try:
        app(flags + [a for a in args[:end] if a not in flags] + args[end:])
    except SystemExit as e:
        # typer exits with 2 on wrong usage, but here 2 means "quote is on another page".
        raise SystemExit(3 if e.code == 2 and not state.mismatch else e.code) from None


if __name__ == "__main__":
    main()
