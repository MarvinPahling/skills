---
name: reference-library
description: Keep a repo-local library of the sources of a scientific work under references/, with one notes file per source, PDFs in Git LFS, and a record of every cited passage. Use when you add a source or a PDF, add a bibliography entry, check the library, or must find what a source contains or where it covers a topic.
---

# Reference library

`references/` is the project's memory about its sources. A later agent must find the right passage without opening a PDF. So every source gets a notes file, and every cited passage leaves a row in it.

The skill works for any scientific work (thesis, paper, report) and any markup (LaTeX, Typst, Markdown/Pandoc, Word). If the project already has a source library with another layout, keep that layout and apply the rules below to it.

## Layout

```text
references/
  README.md              index: one row per source
  <key>/
    README.md            notes about this source
    <original-name>.pdf  if a PDF exists
```

`<key>` is the source's key in the project's bibliography file, so a citation of `key` resolves to `references/<key>/` without a lookup. Find the bibliography file with `fd -e bib -e yml -e yaml -e json` or from the build setup (BibTeX/BibLaTeX `.bib`, Typst Hayagriva `.yml`, CSL JSON). A PDF keeps the file name it arrived with.

Every cited source has a directory, with or without a PDF. Every PDF under `references/` has a directory, also when nothing cites it yet.

Write the notes in the language of the work. The notes are part of the repository: follow the project's rules on confidential material in them too.

## PDFs in Git LFS

Commit every PDF through Git LFS, so that the repository history stays small and clones stay fast.

1. **Check the setup.** Run `git lfs version` and `git check-attr filter -- references/x.pdf`. The setup is done when the second command prints `filter: lfs`.
2. **Set it up if needed.** Ask before you install Git LFS on the machine (`brew install git-lfs` or the system package manager). Then:

   ```sh
   git lfs install --local      # hooks for this repository only
   git lfs track "*.pdf"        # writes the rule to .gitattributes
   git add .gitattributes
   ```

   Track other binary sources the same way (`*.png`, `*.jpg`, `*.epub`). Keep text formats (SVG, HTML, Markdown) in normal Git.
3. **Check each new PDF after `git add`.** `git lfs ls-files` must list it. If a PDF is already in the history as a normal Git blob, `git lfs migrate import --include="*.pdf"` moves it, but it rewrites history. Ask the user before you run it, and never run it on a shared branch without their approval.

**Copyright.** A public repository publishes every PDF in it. Before you commit a PDF to a public repository, check that its license allows redistribution (open access, CC license, public specification). If it does not, or if you cannot tell, ask the user. A PDF that must stay private goes into `.gitignore`, and its notes file says so in the `file` field: `file: <name>.pdf (local only, not in Git)`.

## The notes file

Front matter, then these sections in this order:

```markdown
---
key: rausch2022
file: rausch-2022-kommunikationssysteme.pdf
pdf-pages: 336
printed-pages: 1-317
page-labels: PDF page labels match the printed pages
checked: 2026-12-05
---

# <Title of the source>

<Author (year), publisher or venue. DOI or URL. Key `rausch2022`.>

## Summary

<Two to five sentences: what the source is and what it covers.>

## Relevance

<One to three sentences: what the work uses it for.>

## Structure

| Chapter | Pages | Content |
| --- | --- | --- |

## Cited passages

| Pages | Chapter | Content | Used in |
| --- | --- | --- | --- |
```

Front matter fields:

| Field | Value |
| --- | --- |
| `key` | the bibliography key, equal to the directory name |
| `file` | file name of the PDF in the directory |
| `url` | instead of `file` or in addition to it, when the source is online |
| `doi` | DOI, if one exists |
| `retrieved` | date of the last retrieval of the URL, or `no (<reason>)` |
| `available: no` | when there is neither a PDF nor a URL |
| `pdf-pages`, `printed-pages` | from `pdfref meta` |
| `page-labels` | how the printed page relates to the PDF page, when this is not obvious |
| `checked` | date when the notes were last checked against the source, or `no` |

`Structure` lists each main chapter with its page range. Split the chapters that the work cites into their subchapters. A chapter without relevance gets `not used` as its content.

A source without printed pages (web page, repository, standard without page numbers) uses a `Location` column instead of `Pages` in both tables. Write the section, heading or figure there (`Sec. 4.1`, `Fig. 3`, `README`).

An open point is its own line that starts with `TODO:`. It says what is missing and what to do.

## The index

`references/README.md` has one row per directory, sorted by key:

```markdown
| Key | Title | Author | Year | Directory | Topic |
| --- | --- | --- | --- | --- | --- |
| `rausch2022` | Kommunikationssysteme im Automobil | Rausch | 2022 | `rausch2022/` (PDF) | textbook on vehicle bus systems |
```

Below the table, a section `Not yet cited` lists the bibliography keys without a directory.

## PDF tool

`scripts/pdfref.py` in this skill's directory does all PDF work. Resolve the path against the directory of this `SKILL.md`. The script is executable and needs only `uv` on the PATH: its `uv run --script` shebang installs the locked dependencies (`pdfref.py.lock`) on the first run. If the file lost its executable bit, call it as `uv run --script $P …`.

```sh
P=<skill-dir>/scripts/pdfref.py
$P meta   references/<key>/<file>.pdf            # DOI, ISBN, page count, printed pages, text layer
$P toc    references/<key>/<file>.pdf --depth 2  # outline with printed page ranges
$P map    references/<key>/<file>.pdf            # PDF page -> printed page
$P page   references/<key>/<file>.pdf 91         # text of printed page 91 (PDF12 = PDF page 12)
$P search references/<key>/<file>.pdf "term"     # --fuzzy also finds near matches
$P search references/ "term"                     # every PDF in the library
$P verify references/<key>/<file>.pdf "quote" --page 92-93
$P render references/<key>/<file>.pdf 92-93 -o <dir>  # pages as PNG images
```

Add `--json` for output that you parse. The exit code is 0 on success, 1 when nothing was found, 2 when `verify` finds the quote only on another page, and 3 for an unreadable file or wrong usage. A search over a directory skips unreadable PDFs with a warning. For a Git LFS pointer the warning says to run `git lfs pull`.

`page` keeps the columns of a paper apart. Add `--layout` to read a table, so that each table row stays on one line.

The first call on a PDF parses every page, which takes about 5 seconds for a 500-page book. The script caches the result until the file changes, so later calls take under a second. `--no-cache` forces a new parse.

Matching ignores case, line breaks, hyphenation at line ends, ligatures and the style of quotation marks and dashes. A longer query that has no match is compared without spaces, because PDFs lose spaces around formulas and accents. A changed, missing or added word never matches.

Printed page numbers come from the PDF page labels. Without labels, or when the labels contradict the printed numbers, they come from the number in the header or footer that counts up with the pages. Pages without a number continue the count of their neighbours. Confirm a result tagged `page number inferred` with `page` or `render` before you use it. A document with its own prefix keeps it (`L 216/22`), and `22` finds that page too.

### Pages as images

`render` saves pages as image files, one per page. Use it to look at a figure, a formula, a table or a scan that the text layer does not show correctly.

```sh
$P render <file>.pdf 92 -o <dir>                    # one printed page
$P render <file>.pdf 92-95 -o <dir>                 # a range of printed pages
$P render <file>.pdf IV,92-95 -o <dir>              # a list of pages and ranges
$P render <file>.pdf PDF3-7 -o <dir>                # PDF pages instead of printed pages
$P render <file>.pdf 92 -f jpg --quality 85 -o <dir>  # JPEG instead of PNG
$P render <file>.pdf 92 --dpi 300 -o <dir>          # default: 200 dpi
```

The files are named `<pdf name>_pdf<n>_p<printed page>.png`, and the command prints each path. Without `-o`, they go to the current directory. PNG is lossless and fits text and line drawings. JPEG is smaller for photos and scans. Use a temporary directory for images that you only look at. The copyright rules above also apply to an image of a page, so do not commit one to a public repository without a check.

If `meta` reports `no-text` for most pages, the PDF is a scan. Write that into `page-labels` instead of guessing an outline. Ask before you install OCR (`brew install ocrmypdf`). Then run `ocrmypdf -l deu+eng in.pdf /tmp/out.pdf` and work on the copy.

## Add a source

1. **Bibliography entry.** Add the entry to the project's bibliography file in its existing format. Use the data from the title page or the publisher's record, not from memory. Done when the key exists.
2. **Directory.** Create `references/<key>/` and move the PDF into it. Check the PDF in Git LFS as described above.
3. **Analyse.** Run `meta` and `toc` for a PDF. Use the DOI or ISBN that `meta` finds to check the bibliography entry. Retrieve a web source and summarise it from the retrieved text. If the retrieval fails, write `retrieved: no (<reason>)`, `checked: no` and a `TODO:` line. Mark a summary from your own prior knowledge as such.
4. **Notes file.** Write all sections of the schema. `Structure` comes from `toc`, from the printed table of contents (`page` on its roman pages) or from the headings of the web page. Done when every section exists.
5. **Index.** Add the row to `references/README.md`.

## Record a cited passage

After each citation that you insert into the work or check:

1. **Make sure the directory exists.** If `references/<key>/` is missing, create it as in "Add a source".
2. **Add a row.** One row in `Cited passages` with the pages, the chapter of the source (from `toc`), the content of the passage and the part of the work that uses it. If a row covers the same pages, add the part of the work to that row instead of a second row.
3. **Update the structure.** If the chapter of the passage is not in `Structure`, add it with its page range.

Done when every passage that the work cites has a row.

## Check the library

A run without further instructions checks the whole library and fixes every gap. It never changes the text of the work.

1. **Take stock.** Read the bibliography file, the directories under `references/` and all citations in the work. Use the pattern for the project's markup:

   | Markup | Pattern for `rg -o` |
   | --- | --- |
   | LaTeX | `\\[a-zA-Z]*cite[a-zA-Z]*\*?(\[[^]]*\])*\{[^}]+\}` |
   | Typst | `@[a-zA-Z][a-zA-Z0-9_:-]*(\[[^]]*\])?` |
   | Pandoc Markdown | `\[[^]]*@[a-zA-Z][^]]*\]` |

   A Typst `@` match is a citation only if the key is in the bibliography file. Other matches are labels. Done when you know for each key: cited or not, PDF or not, directory or not.
2. **Create the structure.** Create a directory for each cited key and for each PDF. Move a PDF that lies directly in `references/` into its directory. Check each PDF in Git LFS.
3. **Complete each notes file.** Add missing sections. Set the front matter from `meta`. Fill `Structure` from `toc` or from the retrieved URL. Write `Summary` and `Relevance`. Done when every notes file has all sections of the schema.
4. **Record the passages.** For each citation in the work, check or add its row in `Cited passages`. Done when every citation of the work has a row.
5. **Align the index.** One row per directory in `references/README.md`. List the keys without a directory under `Not yet cited`.
6. **Report.** List the new directories, the changed notes files, PDFs outside Git LFS and every open `TODO:` line.
