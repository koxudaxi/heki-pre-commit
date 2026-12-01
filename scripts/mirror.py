"""Pin every heki release on PyPI newer than the one this repository pins: for each, set the
version in pyproject.toml and README.md, copy the hook definition of heki's tag into
.pre-commit-hooks.yaml, commit, and tag `v<version>`. Prereleases are skipped.

usage: python3 scripts/mirror.py          (from the repository root; pushing is left to the caller)
       python3 scripts/mirror.py --check  (fail if the hook definition differs from heki's tag of
                                           the pinned version)
"""

import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def current() -> str:
    text = Path("pyproject.toml").read_text()
    return re.search(r'"heki==([0-9.]+)"', text).group(1)


def releases() -> list[str]:
    with urllib.request.urlopen("https://pypi.org/pypi/heki/json", timeout=30) as response:
        data = json.load(response)
    final = [v for v, files in data["releases"].items() if files and re.fullmatch(r"[0-9]+(\.[0-9]+)*", v)]
    return sorted(final, key=version_key)


HOOKS = Path(".pre-commit-hooks.yaml")


def hook_source(version: str) -> str:
    url = f"https://raw.githubusercontent.com/koxudaxi/heki/v{version}/.pre-commit-hooks.yaml"
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read().decode()


def hook_body(text: str) -> str:
    """The hook list of a definition file: everything from the first `- id:` line. The comments
    above it describe how each repository installs heki, so each keeps its own."""
    match = re.search(r"^- id:", text, flags=re.M)
    if match is None:
        raise SystemExit("no hook in .pre-commit-hooks.yaml")
    return text[match.start() :]


def sync_hooks(version: str) -> None:
    mirrored = HOOKS.read_text()
    header = mirrored[: re.search(r"^- id:", mirrored, flags=re.M).start()]
    HOOKS.write_text(header + hook_body(hook_source(version)))


def check_hooks() -> None:
    version = current()
    if hook_body(HOOKS.read_text()) != hook_body(hook_source(version)):
        raise SystemExit(f".pre-commit-hooks.yaml differs from the hook definition of heki v{version}")
    print(f"hook definition equals heki v{version}")


def pin(version: str) -> None:
    pyproject = Path("pyproject.toml")
    text = pyproject.read_text()
    text = re.sub(r'^version = "[0-9.]+"', f'version = "{version}"', text, flags=re.M)
    text = re.sub(r'"heki==[0-9.]+"', f'"heki=={version}"', text)
    pyproject.write_text(text)
    readme = Path("README.md")
    readme.write_text(re.sub(r"rev: v[0-9.]+", f"rev: v{version}", readme.read_text()))
    sync_hooks(version)
    subprocess.run(["git", "add", "pyproject.toml", "README.md", str(HOOKS)], check=True)
    subprocess.run(["git", "commit", "-m", f"heki {version}"], check=True)
    # An annotated tag: `git push --follow-tags` pushes only annotated tags.
    subprocess.run(["git", "tag", "-a", f"v{version}", "-m", f"heki {version}"], check=True)


def main() -> None:
    if sys.argv[1:] == ["--check"]:
        check_hooks()
        return
    pinned = version_key(current())
    for version in releases():
        if version_key(version) > pinned:
            pin(version)
            print(f"pinned heki {version}")


if __name__ == "__main__":
    main()
