---
name: deslop
description: Make prose read as written by a person. Use when you write or revise text a human judges by its voice (CVs, cover letters, emails, posts, READMEs, PR descriptions) in German or English. Also use when the user says a text sounds like AI or asks to deslop it.
---

# Deslop

Slop is text whose shape shows that a machine wrote it: tidy triads, hedges that nobody asked for, punctuation that a person does not type. Write in the **colleague voice**. That is how a competent person in the genre writes when they know the subject and have little time. Plain, specific, a little uneven.

## Steps

1. **Name the genre and the reader.** Then recall how practiced people in that genre write: how they open, how long they go on, how they close. Examples: an email opens with the point. A commit message is one imperative line. A README opens with what the project does. A cover letter opens with the job and a concrete reason. Use that form. Done when you can state the opening, the length, and the closing that the genre expects.
2. **Write or rewrite** in the colleague voice. Keep every fact of the source and add none. If a specific detail is missing, ask the user for it. Do not invent a number or a claim.
3. **Scan** the text against every row of the table below. Fix each hit with the human move. Keep a hit only for a reason you can state, for example a semicolon in code or a list that the genre requires.
4. **Read as the author.** Take each sentence and ask: would the author say this to a colleague? Rewrite each sentence that they would not say.

Done when every sentence passed the scan and the author check, and the facts are the same as in the source.

## Patterns and the human move

| Slop sign | Human move | Example |
| --- | --- | --- |
| Semicolon between two clauses | Two sentences, or the short form of the genre | "The API is stable; the docs are not" → "The API is stable. The docs are not." |
| Em dash (—) or Gedankenstrich as a clause break | Comma, period, or parentheses. The en dash stays in ranges (2023–2026) | "fast — and reliable" → "fast and reliable" |
| Colon before a list inside a sentence | Write the items as a sentence with verbs | "The fix has three parts: caching, retries, logging" → "The fix adds a cache, retries failed calls, and logs each retry" |
| Intensifiers and totality words (complete, comprehensive, seamless, robust, vollständig, ganzheitlich, nahtlos, maßgeblich) | Delete them. Let the concrete scope carry the weight | "A comprehensive overhaul of the build" → "A rewrite of the build scripts" |
| Same opener in consecutive lines or sentences | Vary the opener. Pick the verb or subject that names what happened | "Added a parser. Added tests. Added docs." → "Added a parser with tests and docs." |
| Hedge or disclaimer sentence | The short marker of the genre, or nothing | "This summary is not exhaustive" → (delete) |
| Groups of three (fast, reliable, and scalable) | Keep the one or two items that are true and specific | "a fast, reliable, and scalable service" → "a service that handles 2,000 requests per second" |
| "Not just X, but Y" / "nicht nur …, sondern auch" | State Y | "not just a tool, but a platform" → "a platform for running tests" |
| Buzzwords (leverage, delve, foster, cutting-edge, passionate, spannend, innovativ, im Bereich) | The plain verb or noun | "leveraged Rust" → "wrote it in Rust" |
| Noun phrase that hides a verb | The verb | "performed an optimization of" → "optimized" |
| Rhetorical opener or closing summary ("In today's fast-paced world", "Overall", "Zusammenfassend") | Start with the point. Stop after the last point | |
| Decoration: bold all through the prose, emojis, Title Case Headings | Plain text and sentence-case headings. Use bold only for a term the reader must find | |
| Gushing or servile tone ("I would be thrilled", "Ich brenne für") | A concrete reason with a fact behind it | "I am passionate about databases" → "I spent two years tuning Postgres at a logistics firm" |
| Uniform rhythm: every sentence has the same length and structure | Mix short and long sentences. Let a short one land | |

## Language notes

- **German:** nominal style ("Entwicklung von …", "Aufbau einer …") is normal in lists and bullets. Keep it there. Use German quotation marks („…“). Use the German term where one is common ("Leiterplatte" in running text, not "PCB"). Keep the anglicisms that the field uses (Scrum, Full-Stack, CI).
- **English:** use British or American spelling, and use the same one in the whole document.
- **Both:** use the term that the industry of the reader uses, not a more elegant synonym. Repeating a technical term is fine. Repeating the shape of a sentence gives the machine away.
- **CVs:** a bullet starts with a past-tense verb (EN) or a noun phrase (DE) and has no subject.
