#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26", "pytest>=8"]
# ///
"""Regression tests for pdfref.py on generated PDFs. Run this file directly."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pymupdf
import pytest

SCRIPT = Path(__file__).parent.parent / "scripts/pdfref.py"
Item = tuple[float, float, str]


@pytest.fixture
def run(tmp_path):
    def _run(*args) -> tuple[int, object]:
        env = {**os.environ, "PDFREF_CACHE": str(tmp_path / "cache")}
        r = subprocess.run([SCRIPT, *map(str, args), "--json"], capture_output=True, text=True, env=env, check=False)
        assert "Traceback" not in r.stderr, r.stderr
        return r.returncode, json.loads(r.stdout) if r.stdout else None

    return _run


@pytest.fixture
def make(tmp_path):
    def _make(name: str, pages: list[list[Item]], labels: list[dict] | None = None) -> Path:
        doc = pymupdf.open()
        for items in pages:
            page = doc.new_page()
            for x, y, text in items:
                page.insert_text((x, y), text, fontsize=10)
        if labels:
            doc.set_page_labels(labels)
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        doc.save(path)
        return path

    return _make


def numbered(texts: list[str], first: int = 1, form: str = "{}") -> list[list[Item]]:
    return [[(300, 810, form.format(first + i)), (72, 300, t)] for i, t in enumerate(texts)]


FILL = [f"Plain filler sentence {w} stands here." for w in ("one", "two", "three", "four", "five")]


def test_repeated_quote_is_ok_when_one_place_is_cited(make, run):
    pdf = make("a.pdf", numbered(["The bus is idle.", FILL[0], "The bus is idle.", FILL[1]]))
    assert run("verify", pdf, "The bus is idle.", "--page", "3")[0] == 0
    assert run("verify", pdf, "The bus is idle.", "--page", "2")[0] == 2


def test_columns_are_not_interleaved(make, run):
    left = ["The left column holds a sentence", "that continues on the second line", "and ends on the third one."]
    right = ["Next to it stands another column", "with some completely different text", "that has nothing to do with it."]
    page = [(72, 200 + 14 * k, t) for k, t in enumerate(left)] + [(320, 200 + 14 * k, t) for k, t in enumerate(right)]
    assert run("verify", make("a.pdf", [page]), " ".join(left))[0] == 0


def test_quote_over_page_break_with_running_title(make, run):
    pages = [[(72, 40, "Chapter Title"), (500, 52, str(10 + i)), (72, 300, t)] for i, t in enumerate(FILL)]
    pages[1].append((72, 700, "A sentence that starts here"))
    pages[2].insert(2, (72, 80, "continues over the page break."))
    pdf = make("a.pdf", pages)
    quote = "A sentence that starts here continues over the page break."
    for page in ("11-12", "11--12", "S. 11–12", "S. 11 f."):
        assert run("verify", pdf, quote, "--page", page)[0] == 0, page


def test_page_labels_that_contradict_the_printed_numbers(make, run):
    pdf = make("a.pdf", numbered(FILL, 317), [{"startpage": 0, "prefix": "", "style": "D", "firstpagenum": 1}])
    assert run("verify", pdf, FILL[1], "--page", "318")[0] == 0
    assert run("meta", pdf)[1]["labels_ignored"]


def test_number_in_body_or_date_is_no_page_number(make, run):
    pages = [[(72, 40, "Edition 2023"), *p] for p in numbered(FILL)]
    pages[2] = [(72, 40, "2000    volts were applied to the line.")]
    pdf = make("a.pdf", pages)
    assert [p["printed"] for p in run("map", pdf)[1]] == ["1", "2", "3", "4", "5"]
    assert run("verify", pdf, "2000 volts were applied to the line.", "--page", "3")[0] == 0


def test_decorated_and_prefixed_numbers(make, run):
    assert run("map", make("a.pdf", numbered(FILL, 7, "- {} -")))[1][0]["printed"] == "7"
    pdf = make("b.pdf", numbered(FILL, 21, "L 216/{}"))
    assert run("page", pdf, "22")[1]["printed"] == "L 216/22"
    assert run("verify", pdf, FILL[1], "--page", "L 216/22")[0] == 0


def test_typography_does_not_matter_but_words_do(make, run):
    pdf = make("a.pdf", [[(72, 200, "Das Signal f¨ur den «Bus» ist nicht st¨orend, sagt Bosch.")]])
    assert run("verify", pdf, 'Das Signal für den "Bus" ist nicht störend')[0] == 0
    code, out = run("verify", pdf, 'Das Signal für den "Bus" ist störend, sagt Bosch.')
    assert code == 1
    assert {"quote": "", "source": "nicht"} in out["closest"][0]["differences"]


def test_omission(make, run):
    pdf = make("a.pdf", [[(72, 200, "The quick brown fox jumps over the lazy dog.")]])
    assert run("verify", pdf, "The quick […] jumps over [...] dog.")[0] == 0
    assert run("verify", pdf, "The lazy […] brown fox")[0] == 1


def test_unreadable_files_exit_3_and_do_not_stop_a_search(make, run, tmp_path):
    make("lib/good.pdf", [[(72, 200, "A useful sentence.")]])
    lfs = tmp_path / "lib/a.pdf"
    lfs.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 1\n")
    locked = pymupdf.open()
    locked.new_page()
    locked.save(tmp_path / "lib/b.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    (tmp_path / "lib/c.pdf").write_text("junk")
    for name in ("a", "b", "c", "missing"):
        assert run("verify", tmp_path / f"lib/{name}.pdf", "x")[0] == 3
    code, out = run("search", tmp_path / "lib", "useful")
    assert (code, out["total"], len(out["skipped"])) == (0, 1, 3)
    assert run("search", tmp_path / "lib", " ")[0] == 3
    assert run("search", "--wrong-option")[0] == 3


def test_search_reports_the_total_and_shares_max_between_files(make, run, tmp_path):
    for name in ("lib/a.pdf", "lib/b.pdf"):
        make(name, [[(72, 200 + 20 * k, "needle")] for k in range(5)])
    _, out = run("search", tmp_path / "lib", "needle", "--max", "4")
    assert out["total"] == 10
    assert len({h["file"] for h in out["hits"]}) == 2


@pytest.mark.parametrize(
    ("spec", "pdf_pages"),
    [("12", [2]), ("12-14", [2, 3, 4]), ("11,13-14", [1, 3, 4]), ("PDF2-3", [2, 3]), ("PDF2-PDF3", [2, 3])],
)
def test_render_page_selection(make, run, tmp_path, spec, pdf_pages):
    code, out = run("render", make("a.pdf", numbered(FILL, 11)), spec, "-o", tmp_path / "img", "--dpi", 72)
    assert code == 0
    assert [w["pdf"] for w in out] == pdf_pages
    for w in out:
        pix = pymupdf.Pixmap(w["file"])
        assert (pix.width, pix.height) == (w["width"], w["height"]) == (595, 842)


def test_render_formats_and_errors(make, run, tmp_path):
    pdf = make("a.pdf", numbered(FILL))
    _, png = run("render", pdf, "2", "-o", tmp_path)
    _, jpg = run("render", pdf, "2", "-f", "jpg", "-o", tmp_path)
    assert Path(png[0]["file"]).read_bytes().startswith(b"\x89PNG")
    assert Path(jpg[0]["file"]).read_bytes().startswith(b"\xff\xd8\xff")
    assert run("render", pdf, "99", "-o", tmp_path)[0] == 1
    assert run("render", pdf, "3-2", "-o", tmp_path)[0] == 3
    assert run("render", pdf, "2", "-f", "gif", "-o", tmp_path)[0] == 3
    assert run("render", pdf, "2", "-o", pdf)[0] == 3


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
