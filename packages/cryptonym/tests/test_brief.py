"""Regression test for the public pilot summary."""

import subprocess
import sys
from pathlib import Path


def test_brief_offline(tmp_path):
    script = Path(__file__).parents[1] / "evaluation" / "ai" / "brief.py"
    output = subprocess.check_output(  # noqa: S603
        [sys.executable, "-B", str(script)], text=True, cwd=tmp_path
    )
    lines = output.splitlines()
    assert [line.split() for line in lines[2:-1]] == [
        ["gpt-6-luna", "16", "13", "1"],
        ["gpt-6.2-sol", "16", "15", "15"],
        ["gpt-6.3-astra", "16", "16", "16"],
        ["Always", "abstain", "16", "12", "0"],
    ]
    assert "independent review" in lines[-1]
    assert not list(tmp_path.iterdir())
