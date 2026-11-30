"""Check the `help` listing and the `cross-review` target of the Makefile.

The coverage container has no make, so these read the Makefile: the help
pipeline is taken from its recipe and run with the shell, grep and awk the
container does have, and the cross-review recipe is checked as text.
"""

from __future__ import annotations

import re
import shlex
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MAKEFILE = REPO_ROOT / "Makefile"
TEXT = MAKEFILE.read_text()


def recipe(target):
    """The recipe lines of a target, without the leading tab."""
    match = re.search(rf"^{re.escape(target)}:.*\n((?:\t.*\n)*)", TEXT, re.MULTILINE)
    assert match, f"no {target} target"
    return [line[1:] for line in match.group(1).splitlines()]


def help_listing(makefile=MAKEFILE):
    """The target list `make help` prints, from its own grep and awk line."""
    [line] = [r for r in recipe("help") if "grep" in r]
    command = (
        line.lstrip("@")
        .replace("$(firstword $(MAKEFILE_LIST))", shlex.quote(str(makefile)))
        .replace("$$", "$")
    )
    # The command is the Makefile's own help line, not outside input.
    return subprocess.run(  # noqa: S603
        ["/bin/sh", "-c", command], capture_output=True, text=True, check=True
    ).stdout


def test_help_lists_every_documented_target():
    listed = re.findall(r"^  (\S+)", help_listing(), re.MULTILINE)
    documented = re.findall(r"^([a-z-]+):.*## ", TEXT, re.MULTILINE)
    assert listed == documented
    assert "cross-review" in listed


def test_help_shows_the_cross_review_description():
    assert re.search(
        r"^  cross-review +Blind review of this branch by the other vendor's "
        r"agent \(REVIEWER=codex\|claude\)$",
        help_listing(),
        re.MULTILINE,
    )


def test_help_reads_a_makefile_whose_path_has_spaces(tmp_path):
    folder = tmp_path / "a checkout"
    folder.mkdir()
    shutil.copy(MAKEFILE, folder / "Makefile")
    assert help_listing(folder / "Makefile") == help_listing()


def test_cross_review_runs_the_manual_hook_over_all_files():
    # The hook runs only in the manual stage, and --all-files keeps
    # pre-commit from setting unstaged changes aside, so the hook can refuse
    # a dirty tree.
    assert recipe("cross-review") == [
        "pre-commit run cross-review --hook-stage manual --all-files"
    ]


def test_cross_review_is_phony():
    [phony] = re.findall(r"^\.PHONY:(.*)$", TEXT, re.MULTILINE)
    assert "cross-review" in phony.split()


def test_recipe_stops_at_the_first_line_without_a_tab():
    # cross-review is the last target, so its recipe ends at the end of the
    # file; print-shell-scripts ends at the blank line after it.
    assert recipe("print-shell-scripts") == ["@printf '%s\\n' $(SHELL_SCRIPTS)"]
