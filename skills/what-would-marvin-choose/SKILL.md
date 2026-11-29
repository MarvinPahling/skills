---
name: what-would-marvin-choose
description: Marvin's default stack and tools for web, desktop, Python, event-driven, and document projects. Use when you start a new project, design services, write a script, or must pick a framework, library, or tool the user did not name.
---

These are Marvin's defaults. They fill gaps. They do not override a project.

## How to apply

1. **The project wins.** If the repo already uses a tool for a job (npm, eslint, Make, Jupyter), keep using it. Do not migrate a repo to a default unless Marvin asks.
2. **New project or open choice:** use the default below. Each entry has a reason. Use the reason to judge an edge case, for example a template that ships its own linter.
3. **Not covered here:** pick the lightest mainstream option and add one line to your reply: `Not in what-would-marvin-choose: picked X for Y.` Marvin uses that line to extend this skill.

The shell-level swaps (rg, fd, podman, bun, uv, pyproject) live in Marvin's system prompt. This skill does not repeat them.

## Every project

- **Task runner: `just`.** One `justfile` per repo. A `check` recipe runs typecheck, tests, and lint in that order. Reason: one command to verify any repo, whatever its language.
- **Containers: a `Containerfile` run with podman.** Reason: rootless, no daemon, and the file name says which tool builds it.
- **Scripts: a short pipeline of shell commands stays shell. A complex script is a Python file run with uv.** Complex means it branches, loops, parses data such as JSON, or needs a third-party package. The script declares its dependencies inline. See [`python.md`](python.md#scripts). Reason: Python is readable and testable where shell is fragile, and inline dependencies keep the script one file with no venv to manage.
- **Interactive picker in shell scripts: fzf.** When a shell script asks Marvin to choose from a list (a file, a branch, a container), pipe the list into `fzf`. Reason: Marvin likes fzf as a picker.
- **Documents: typst.** CVs, reports, papers. Reason: fast compile and readable source, with none of LaTeX's toolchain weight.

## By domain

Read the file for the domain you are working in:

- Web app or TypeScript tool: [`web.md`](web.md)
- Desktop app: [`desktop.md`](desktop.md) (builds on `web.md`, so read both)
- Python script (including any complex script), package, or notebook: [`python.md`](python.md)
- Event-driven services, a message broker, or protobuf schemas: [`event-driven.md`](event-driven.md)
