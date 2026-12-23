# Python

| Job | Default | Reason |
| --- | --- | --- |
| Environments, dependencies, running scripts | uv | One fast tool replaces pip, venv, and pipx. `uv run` needs no activated venv. |
| Project metadata | `pyproject.toml` | The standard file, and uv reads it. No `requirements.txt`. |
| Lint and format | ruff | One tool for both jobs, and fast enough to run on every save. |
| Notebooks | marimo | Notebooks are plain `.py` files that diff well, and cells rerun when their inputs change. |

## Scripts

A script is one `.py` file with inline script metadata (PEP 723), not a project. Follow the [uv scripts guide](https://docs.astral.sh/uv/guides/scripts/).

1. Create it with `uv init --script example.py --python 3.12`.
2. Add each dependency with `uv add --script example.py 'requests<3' rich`. uv writes and updates the block.
3. Run it with `uv run example.py`. uv builds the environment from the block and ignores any project around the script.

The result looks like this. The `dependencies` field must be there, even when it is empty:

```python
#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "requests<3",
#   "rich",
# ]
#
# [tool.uv]
# exclude-newer = "2026-12-23T00:00:00Z"
# ///

import requests
```

Keep every dependency in the block rather than in `--with` flags, so the script runs the same way every time.

Some scripts are commands that Marvin or an agent runs directly, or ship with a repo or a skill. Give those the full setup:

1. **Shebang and executable bit.** `#!/usr/bin/env -S uv run --quiet --script` and `chmod +x`. `--quiet` keeps uv's install messages out of the script's output.
2. **`exclude-newer`** in the `[tool.uv]` table, set to the date you last updated the dependencies. uv then ignores packages released later.
3. **Lockfile.** Run `uv lock --script example.py` and commit `example.py.lock`. `uv run`, `uv add --script` and `uv tree --script` reuse it. Run `uv lock --script` again after you change the block.

For a command-line interface with subcommands, use typer. Give a script that an agent calls a `--json` flag, so the agent parses data instead of text.
