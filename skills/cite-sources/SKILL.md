---
name: cite-sources
description: Find passages in source PDFs, insert them into a scientific work as verbatim quotations with the printed page number, and verify existing citations. Use when the user asks for a quote or literature reference with a page number, or asks to check that a citation, quote or page is correct.
---

# Cite sources

Every quotation is **verbatim** and carries the **printed** page number, not the PDF page index. Every citation is checked against the PDF before you report it.

This skill builds on the `reference-library` skill. That skill defines the source library (`references/<key>/` with the PDF and a notes file) and ships the PDF tool `scripts/pdfref.py`. Read its `SKILL.md` before the first run. Find it next to this skill's directory (`../reference-library/`) or in the agent's skill list. If the project has no library yet, create the directory for each source that you cite, as `reference-library` describes.

Read `references/<key>/README.md` before you open a PDF. A passage found earlier is already recorded there with its page and chapter.

```sh
P=<reference-library-dir>/scripts/pdfref.py
$P search references/<key>/<file>.pdf "term" [-C 300] [--max 20] [--fuzzy]
$P search references/ "term"                     # every PDF in the library
$P page   references/<key>/<file>.pdf 91         # text of printed page 91
$P verify references/<key>/<file>.pdf "verbatim quote" --page 92-93
$P toc    references/<key>/<file>.pdf --depth 2  # outline with printed page ranges
$P map    references/<key>/<file>.pdf            # PDF page -> printed page
$P render references/<key>/<file>.pdf 92-93 -o <dir>  # pages as PNG images (-f jpg for JPEG)
```

`verify` exits 0 when the quote is on the cited page. It exits 2 when the quote is only on another page, 1 when it is not verbatim in the PDF, and 3 when the PDF is not readable. On exit 1 it shows the closest passages with a similarity score and the words that differ. Read that page with `page`, copy the exact wording, and run `verify` again.

## Steps

1. **Map the source to its key.** The key is the directory name under `references/` and the entry in the bibliography file. If the source has no entry, add one in the file's existing format, with data from the title page.
2. **Locate.** Start in the notes file: `Cited passages` and `Structure` often name the chapter. Then use `toc`, then `search` with the terms of the source's language. Read the surrounding pages with `page`, so that the excerpt is the passage that defines the concept and not a forward reference or a summary. Done when you read the full page of each passage.
3. **Insert.** Use the project's quotation markup. Look at existing quotations in the work first. If there are none, use the standard markup:

   | Markup | Short quotation | Block quotation |
   | --- | --- | --- |
   | LaTeX (csquotes, biblatex) | `\enquote{…} \autocite[92]{key}` | `\blockquote[{\autocite[92--93]{key}}]{…}` |
   | Typst | `"…" @key[S. 92]` | `#quote(block: true, attribution: [@key[S. 92–93]])[…]` |
   | Pandoc Markdown | `"…" [@key, S. 92]` | `> …` followed by `[@key, S. 92–93]` |

   Write the page prefix of the work's citation style and language (`S.` in German, `p.` or `pp.` in English). Place the quotation directly under the heading or claim it supports.

   - Copy the text exactly, also the typos of the source. Mark omissions with `[…]` and insertions with square brackets.
   - A passage across a page break gets a page range with an en dash: `92–93`.
   - Separate passages get separate quotations, each with its own page.
   - Keep excerpts short: the sentences the author needs, not whole sections.
   - Insert the quotation as a draft excerpt if the user wants to paraphrase it later. Use the project's marker for draft content if it has one, and tell the user that the author must still rewrite the passage. A quotation that the author did not review is not final text.
   - A paraphrase also needs a citation with the page. Read the page and check that it supports the claim as stated.
4. **Verify.** Run `verify` with `--page` for every quotation that you inserted or that the user asked you to check. A quotation may contain `[…]`: `verify` then checks that the fragments follow each other. Done when every quotation prints `OK`. `MISMATCH` means: fix the page. `NOT FOUND` means: fix the wording. A result tagged `page number inferred` needs a check with `page`.
5. **Record.** Add each passage to `references/<key>/README.md` as `reference-library` describes under "Record a cited passage". Done when every quotation of this run has its row.
6. **Build.** Run the project's build command (for example `latexmk`, `typst compile`, `pandoc`) and check that it succeeds and that each new key resolves.

Report a table to the user: heading or claim, content, key, page. Name every omission and every typo that you kept verbatim.

## Sources without a PDF

For a web page, a repository or a standard without page numbers, cite the section, heading or figure instead of a page (`Sec. 4.1`, `Fig. 3`). Retrieve the source and check the quotation against the retrieved text. Note the retrieval date in the notes file.

## Scanned PDFs

If `search` finds nothing and `page` prints empty text, the PDF has no text layer. Ask before you install OCR (`brew install ocrmypdf`, which installs tesseract). Run `ocrmypdf -l deu+eng in.pdf /tmp/out.pdf` and search the copy. The page labels survive OCR. Check every OCR quotation against the page image from `render`, because OCR changes characters.
