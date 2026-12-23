---
name: ostfalia-thesis-compliance
description: Rules of the Ostfalia Fakultät Informatik for the Bachelor or Master thesis (Abschlussarbeit). Use when you audit a thesis for compliance, answer a question about deadlines, forms, submission or the Kolloquium, or write the Eigenständigkeitserklärung, the KI disclosure, or a Sperrvermerk.
---

# Ostfalia thesis compliance

This skill holds the faculty rules for a thesis at the Ostfalia Fakultät Informatik (Wolfenbüttel) and a checklist to audit a thesis against them. The rules are in German. Quote them in German when you cite them to the user.

## Reference files

The files in `references/` are excerpts of the official sources, each with its source URL and date in the front matter. They are the single source of truth for this skill. Read the file for a topic before you give a verdict on it:

| File | Contents |
| --- | --- |
| [`abschlussarbeit.md`](references/abschlussarbeit.md) | Faculty guide: structure, style, plagiarism, KI in theses, Sperrvermerk, registration, deadlines, extension, submission, Kolloquium, certificate. Table of PO 2018 vs. PO 2025 differences. |
| [`formulare-und-ansprechpartner.md`](references/formulare-und-ansprechpartner.md) | Forms (Zulassung, Verlängerung, Abgabe), their fields, submission checklist, **current wording of the Eigenständigkeitserklärung**, contacts. |
| [`zitieren.md`](references/zitieren.md) | Ostfalia recommendations for quotations, citations and the bibliography, with entry formats per source type. |
| [`ki-leitfaden.md`](references/ki-leitfaden.md) | Ostfalia KI guide (CC BY-SA 4.0), student part: legal limits, how to disclose KI use (Hilfsmittelliste, captions, footnotes), critical review of KI output. |

## Rule weight

Give every rule one of three weights. Report the weight with each finding.

- **Pflicht**: required by the Prüfungsordnung, the forms or the faculty guide. A violation can fail the thesis (deadline, declaration, plagiarism, undisclosed KI use).
- **Absprache**: the guide tells the student to agree on it with the examiners (citation style, page count, prompt disclosure, internet sources, printed copies, live demo). The examiner's decision wins over every recommendation here.
- **Empfehlung**: a recommendation (chapter order, GI/LNI citation style, submit after about 2/3 of the time).

Where the sources conflict, report the conflict and mark it Absprache. Known conflict: `zitieren.md` forbids abbreviated first names in the bibliography, but the recommended GI/LNI style abbreviates them.

## Freshness

The excerpts carry a retrieval date. Rules, form versions and the declaration wording change. Before a verdict that decides a deadline or the declaration text:

1. Compare today's date with the `abgerufen` date of the file.
2. If the file is older than one semester, or the user's submission falls in a later semester, try the source URL. The xWiki pages need an Ostfalia login. If you cannot reach a page, tell the user to compare the rule with the current form or wiki page.

## Audit a thesis

Do these steps in order.

1. **Collect the context.** Find or ask for: degree (Bachelor or Master), PO version (2018 or 2025), single or group work, Sperrvermerk yes or no, KI tools used yes or no, and every agreement with the examiners (citation style, length, prompt disclosure). Ask only for facts that change a verdict. Done when each fact is known or marked "unknown".
2. **Read the submitted form of the thesis.** The examiners grade the PDF, so audit the rendered PDF, not only the source files. Extract its text, for example with `pdftotext -layout thesis.pdf -`. Read the source files too when they explain a finding. Done when you can cite page numbers.
3. **Apply every item of the checklist below.** Give each item one verdict: `ok`, `fehlt` (violation), `prüfen` (needs the author or the examiner), or `n/a`. Record the page and the evidence. Done when every item has a verdict. A checklist with skipped items is not done.
4. **Report.** Write one table per checklist area, violations first. Each row: item, verdict, weight, page, evidence, rule source (file and section). End with the open questions for the examiner. Done when every `fehlt` and `prüfen` row names the rule source.

Report the findings. Change the thesis text only when the user asks. The author writes the thesis, and text that you write is KI use that the author must disclose. When you edit thesis text, tell the user which passages to add to the KI disclosure.

## Checklist

### Structure and title page

- Order of parts as in the table in `abschlussarbeit.md` §10.1.1: Titelblatt, Erklärung, Zusammenfassung (optional), Inhaltsverzeichnis, Verzeichnisse (optional), text, Literaturverzeichnis, Anhang (optional). Empfehlung.
- The text moves from the general context to the specific goal: Einleitung, Grundlagen/Stand der Technik, Hauptteil (Ist-Analyse, Methodik, Ergebnisse, typically more than 50 %), Fazit. Empfehlung.
- The title on the title page matches the registered Thema exactly. The Thema is public: it cannot be under a Sperrvermerk and must contain no confidential company information (§10.1.3). Pflicht.
- The title page carries the data that the Abgabeformular asks for: name, Matrikelnummer, Studiengang, Bachelor or Master, Thema, Erst- and Zweitgutachter\*in. A printout of it goes with the form (§10.3.2). Empfehlung, derived from the form.
- Group work: each part shows who wrote it (§10.3.1). Pflicht if group work.

### Eigenständigkeitserklärung

- The declaration is present (§10.1.1). Pflicht.
- Its text matches the current wording on the Abgabeformular word for word. The wording is in `formulare-und-ansprechpartner.md`, section "Eigenständigkeitserklärung". Diff it sentence by sentence. Typical gaps: an older wording, a missing KI paragraph, "text- oder codegenerierenden" instead of "text-, bild- oder codegenerierenden". Pflicht.
- No template residue (placeholders, "SOFERN ZUTREFFEND", brackets). The group-work paragraph is present only for group work. Pflicht.
- Place, date and a signature line are present. Pflicht.
- Every KI tool that the declaration or the disclosure names appears in the KI disclosure, and the reverse. Pflicht.

### Language and style

- No first person ("ich", "wir" for the author). The thesis reports results, not experiences (§10.1.1). Empfehlung, strong.
- Each abbreviation is written out at its first use, with the abbreviation in parentheses right after it (§10.1.1). Pflicht.
- Consistent terms, no colloquial phrases or empty phrases (Floskeln), no contradictions, every chapter relates to the topic (§10.1.1). Empfehlung.

### Quotations and citations

Read `zitieren.md` for the details.

- Every direct quotation is marked (quotation marks or an indented block) and unchanged. Every change is marked. Pflicht.
- Every quotation and every paraphrase has a source reference right after it that names the work and the page. Pflicht.
- A chapter in an edited volume is cited as the chapter, not as the volume. Pflicht.
- Citation style is consistent throughout and agreed with the examiners. GI/LNI is recommended (§10.1.1). Absprache.
- Internet sources: allowed only as agreed. Each lists author, page title, URL and access date. The student keeps an electronic copy of each (§10.1.1). Absprache for use, Pflicht for the copy.
- Bibliography: every cited work is listed. Sorting and the entry format follow `zitieren.md` or the agreed style. Missing year or place is written "o.J." or "o.O.". Absprache for the format.
- Spot-check that cited sources exist and say what the thesis claims, especially sources that a KI tool suggested (`ki-leitfaden.md` §2.4.4.1). Pflicht.

### KI disclosure

Read `ki-leitfaden.md` §3.3 and `abschlussarbeit.md` §10.1.2.2.

- If KI tools were used, the thesis discloses them in the form that the examiners require. The common form is a Hilfsmittelliste or Hilfsmitteltabelle in the appendix with: tool and model version, type of use, affected parts of the thesis, remarks on the use and the result. Pflicht for the disclosure, Absprache for the form.
- Prompts and outputs are listed if the examiners require them. Absprache.
- A KI-generated figure names the tool, the prompt and the date in its caption or in the list of figures. A KI-generated text passage is marked like a quotation or in a footnote. A KI translation of a quotation says so in the source reference (§3.3.3). Pflicht.
- The disclosure matches the actual use. Undisclosed KI-generated text counts as cheating, and courts accept circumstantial evidence for it (§10.1.2.2). Ask the author if you are not sure. Pflicht.

### Sperrvermerk and confidentiality

- A Sperrvermerk exists only if it was agreed with the examiners before registration. Its text is the exact text in `abschlussarbeit.md` §10.1.3. Pflicht if used.
- The faculty does not guarantee confidentiality. The Zulassungsantrag says so. The title and the FIPS abstract are public. Check that neither contains confidential information. Pflicht.

### Submission and deadlines

Read `abschlussarbeit.md` §10.3 and the checklist in `formulare-und-ansprechpartner.md`.

- Processing time: PO 2025 max. 12 weeks (Bachelor) or 24 weeks (Master). PO 2018 max. 11 weeks (Bachelor). The PAV e-mail states the binding deadline.
- The deadline holds on a Saturday, Sunday or public holiday (current form). A late thesis counts as failed.
- Steps: PDF upload in the portal (this keeps the deadline), FIPS entry, printed copies if the examiners want them, signed Abgabeformular with a printed title page to the Sekretariat, Kolloquium date in FIPS.
- Extension and illness follow different procedures. See the table in `formulare-und-ansprechpartner.md`.

### Kolloquium

- Requirements, duration (talk max. 30 min Bachelor or 45 min Master, plus discussion) and timing are in `abschlussarbeit.md` §10.4. The discussion can cover topics from the whole degree programme.

## Answer a process question

For a question about deadlines, forms, extension, submission, Kolloquium or the certificate:

1. Find the rule in the reference files. State the PO version that it applies to.
2. Quote the rule in German and give the file and section.
3. If the rule needs an agreement with the examiners, or the file is out of date (see Freshness), say so and name the contact from `formulare-und-ansprechpartner.md`.

## Write the declaration, the KI disclosure or a Sperrvermerk

- Declaration and Sperrvermerk: copy the exact wording from the reference file. Fill in only the placeholders. Tell the user to compare it with the current form before submission.
- KI disclosure: use the Hilfsmitteltabelle columns from `ki-leitfaden.md` §3.3.2. Build the rows from the user's records (tool, version, date, purpose, affected chapters, how the result was checked). Ask for missing records. Do not invent a tool, a date or a prompt.
