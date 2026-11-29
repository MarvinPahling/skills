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
#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "requests<3",
#   "rich",
# ]
# ///

import requests
```

Add the shebang line and `chmod +x` when the script is a command that Marvin runs directly. Keep every dependency in the block rather than in `--with` flags, so the script runs the same way every time.
