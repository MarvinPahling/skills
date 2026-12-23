#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Benchmark pdfref.py on a directory of real PDFs.

The quotes come from Poppler (`pdftotext`), which shares no code with the PyMuPDF
extraction in pdfref.py. For each PDF the script samples sentences and asks
`pdfref verify` about four variants:

  quote     the sentence as a person types it (straight quotes, joined hyphens)
  crossing  a sentence that runs over a page break
  altered   one word replaced or removed; pdfref must reject it
  wrongpage the sentence with the next page cited; pdfref must not say OK

--truth FILE is a JSON object {"<pdf name>": [[first pdf page, last pdf page,
"printed prefix", first printed number], ...]}. With it, `pages` compares the
printed number of every listed PDF page with the output of `pdfref map`.
Pass --script twice to compare two versions.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORD = r"[A-Za-zÄÖÜäöüß]"


def poppler(pdf: Path) -> list[str]:
    out = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    pages = [p.split("\n") for p in out.split("\f")[:-1]]

    # Running titles and page numbers are not part of a sentence that crosses the page break.
    def shape(line: str) -> str:
        return re.sub(r"\d+", "#", line).strip()

    seen = Counter(sh for lines in pages for sh in {shape(line) for line in lines if line.strip()})
    drop = re.compile(r"\s*-?\s*\d+\s*-?\s*")
    return ["\n".join("" if seen[shape(ln)] >= max(3, len(pages) / 4) or drop.fullmatch(ln) else ln for ln in lines) for lines in pages]


def typed(text: str) -> str:
    """The text as somebody retypes it from the page."""
    text = re.sub(rf"({WORD})[-\u00ad‐]\n([a-zäöüß])", r"\1\2", text)
    text = unicodedata.normalize("NFKC", re.sub(r"\s+", " ", text)).strip()
    return text.translate(str.maketrans({"„": '"', "“": '"', "”": '"', "’": "'", "‘": "'", "–": "-"}))


def is_prose(s: str) -> bool:
    words = s.split()
    plain = sum(bool(re.fullmatch(rf"[\"'(]*{WORD}[{WORD[1:-1]}'-]*[\"'),;:.]*", w)) for w in words)
    return 8 <= len(words) <= 40 and plain >= 0.9 * len(words) and sum(len(w) > 2 for w in words) > len(words) / 2


def sentences(page: str) -> list[str]:
    out = []
    for para in re.split(r"\n\s*\n", page):
        for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ])", para):
            if re.match(r"[A-ZÄÖÜ]", s) and s.rstrip().endswith((".", "!", "?")) and is_prose(typed(s)):
                out.append(typed(s))
    return out


def crossings(pages: list[str]) -> list[tuple[int, str]]:
    """(1-based page, sentence) for sentences that end on the next page.
    The first and last paragraphs are found by shape, so a few of them are not real."""
    out = []
    for i in range(len(pages) - 1):
        a = [p for p in re.split(r"\n\s*\n", pages[i]) if len(p.split()) >= 12]
        b = [p for p in re.split(r"\n\s*\n", pages[i + 1]) if len(p.split()) >= 12]
        if not a or not b or a[-1].rstrip().endswith((".", "!", "?", ":")) or not re.match(r"[a-zäöüß]", b[0].lstrip()):
            continue
        s = typed(re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ])", a[-1])[-1].rstrip() + "\n" + re.split(r"(?<=[.!?])\s", b[0].lstrip())[0])
        if is_prose(s) and s.endswith((".", "!", "?")):
            out.append((i + 1, s))
    return out


def altered(s: str, rng: random.Random) -> str:
    words = s.split()
    k = rng.choice([i for i in range(1, len(words) - 1) if len(words[i]) > 2])
    if rng.random() < 0.5:
        del words[k]
    else:
        words[k] = rng.choice(["always", "never", "zusätzlich", "kaum"])
    return " ".join(words)


class Tool:
    def __init__(self, script: Path, cache: str) -> None:
        self.script = script.resolve()
        self.env = {**os.environ, "PDFREF_CACHE": cache}

    def __call__(self, *args: str) -> tuple[int, dict | list | None]:
        r = subprocess.run([self.script, "--json", *args], capture_output=True, text=True, env=self.env, check=False)
        try:
            return r.returncode, json.loads(r.stdout)
        except ValueError:
            return r.returncode, None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("library", type=Path)
    ap.add_argument("--script", type=Path, action="append", help="pdfref.py to test (repeatable)")
    ap.add_argument("--truth", type=Path)
    ap.add_argument("-n", type=int, default=25, help="sentences per PDF")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--failures", type=int, default=0, help="print this many failures per kind")
    a = ap.parse_args()
    truth = json.loads(a.truth.read_text()) if a.truth else {}
    pdfs = sorted(a.library.rglob("*.pdf")) if a.library.is_dir() else [a.library]
    cases = {}
    for pdf in pdfs:
        rng = random.Random(f"{a.seed}{pdf.name}")
        pages = poppler(pdf)
        # A sentence that occurs twice has no single right page.
        flat = " ".join(typed(p) for p in pages)
        pool = [(i, s) for i, p in enumerate(pages, 1) for s in sentences(p) if flat.count(s) == 1]
        quotes = rng.sample(pool, min(a.n, len(pool)))
        cross = crossings(pages)
        cases[pdf] = {
            "quote": quotes,
            "crossing": rng.sample(cross, min(a.n, len(cross))),
            "altered": [(i, altered(s, rng)) for i, s in quotes],
            "wrongpage": [(i, s) for i, s in quotes if i < len(pages)],
        }

    for script in a.script or [Path(__file__).parent.parent / "scripts/pdfref.py"]:
        with tempfile.TemporaryDirectory() as cache:
            tool = Tool(script, cache)
            tool("meta", str(pdfs[0]))  # let uv build the environment before the clock runs
            score: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0])
            failures: defaultdict[str, list[str]] = defaultdict(list)
            print(f"\n{script}\n{'pdf':44} {'pages':>9} {'quote':>7} {'crossing':>8} {'altered':>7} {'wrongpage':>9} {'parse s':>7}")
            for pdf in pdfs:
                t = time.perf_counter()
                _, mapping = tool("--no-cache", "map", str(pdf))
                parse = time.perf_counter() - t
                tool("meta", str(pdf))
                assert isinstance(mapping, list)
                printed = {m["pdf"]: m["printed"] for m in mapping}
                row: dict[str, list[int]] = {k: [0, 0] for k in ("pages", *cases[pdf])}
                for first, last, prefix, number in truth.get(pdf.name, []):
                    for i in range(first, last + 1):
                        good = printed[i] == f"{prefix}{number + i - first}"
                        row["pages"][0] += good
                        row["pages"][1] += 1
                        if not good:
                            failures["pages"].append(f"{pdf.name} PDF {i}: got {printed[i]}")

                def check(case: tuple[str, int, str], tool: Tool = tool, pdf: Path = pdf, printed: dict = printed) -> tuple[str, bool, str]:
                    kind, i, s = case
                    extra = ["--page", printed[i + 1] or f"PDF{i + 1}"] if kind == "wrongpage" else []
                    code, out = tool("verify", str(pdf), s, *extra)
                    if kind == "altered":
                        good = code == 1
                    elif kind == "wrongpage":
                        good = code == 2
                    else:
                        want = [i, i + 1] if kind == "crossing" else [i]
                        good = isinstance(out, dict) and any(m["pdf_pages"] == want for m in out.get("matches", []))
                    return kind, good, f"{pdf.name} PDF {i}: {s}"

                todo = [(kind, i, s) for kind, items in cases[pdf].items() for i, s in items]
                with ThreadPoolExecutor(8) as pool:
                    for kind, good, info in pool.map(check, todo):
                        row[kind][0] += good
                        row[kind][1] += 1
                        if not good:
                            failures[kind].append(info)
                for k, (x, y) in row.items():
                    score[k][0] += x
                    score[k][1] += y
                cells = {k: f"{x}/{y}" if y else "-" for k, (x, y) in row.items()}
                print(
                    f"{pdf.name[:44]:44} {cells['pages']:>9} {cells['quote']:>7} {cells['crossing']:>8} "
                    f"{cells['altered']:>7} {cells['wrongpage']:>9} {parse:7.1f}"
                )
            t = time.perf_counter()
            tool("search", str(a.library), "model")
            print("total: " + ", ".join(f"{k} {x}/{y} ({x / y:.1%})" for k, (x, y) in score.items() if y))
            print(f"cached search over all PDFs: {time.perf_counter() - t:.1f} s")
            for kind, items in failures.items():
                for f in items[: a.failures]:
                    print(f"  FAIL {kind}: {f}")


if __name__ == "__main__":
    sys.exit(main())
