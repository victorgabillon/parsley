"""Exercise the release job's external writes without publishing anything."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml


@pytest.mark.parametrize(
    ("state", "tag", "succeeds", "creates"),
    [
        ("missing", "v0.6.0", True, True),
        ("published", "v0.5.0", True, False),
        ("draft", "v0.6.0", False, False),
        ("denied", "v0.6.0", False, True),
        ("missing", "v0.6.0rc1", True, True),
    ],
)
def test_release_retry_preserves_published_notes(
    tmp_path: Path, state: str, tag: str, succeeds: bool, creates: bool
) -> None:
    """Retry only creates missing releases and never masks a failed write."""
    workflow = yaml.safe_load(
        Path(".github/workflows/release.yml").read_text(encoding="utf-8")
    )
    job = workflow["jobs"]["github-release"]
    assert job["needs"] == ["publish"]
    assert job["permissions"] == {"contents": "write"}
    step = job["steps"][-1]
    calls = tmp_path / "calls.jsonl"
    gh = tmp_path / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['CALLS'], 'a') as log:\n"
        "    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "state = os.environ['STATE']\n"
        "if sys.argv[2] == 'view':\n"
        "    if state in ('missing', 'denied'): sys.exit(1)\n"
        "    print('true' if state == 'draft' else 'false')\n"
        "elif state == 'denied': sys.exit(1)\n",
        encoding="utf-8",
    )
    gh.chmod(0o755)
    result = subprocess.run(
        ["bash", "-c", step["run"]],
        env=dict(
            os.environ,
            PATH=f"{tmp_path}:{os.environ['PATH']}",
            STATE=state,
            CALLS=str(calls),
            RELEASE_TAG=tag,
        ),
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode == 0) is succeeds, result.stderr
    observed = [json.loads(line) for line in calls.read_text().splitlines()]
    assert observed[0][:3] == ["release", "view", tag]
    assert (len(observed) == 2) is creates
    if creates:
        assert observed[1][:3] == ["release", "create", tag]
        assert "--verify-tag" in observed[1]
        assert "--generate-notes" in observed[1]
        assert ("--prerelease" in observed[1]) is ("rc" in tag)
