"""Verifica los contrastes, la reproducción y el filtro sin clave de respuestas."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1] / "evaluation" / "ai"
DATA = ROOT / "challenge"


def run(*args):
    # Solo ejecuta el intérprete actual y el evaluador local con datos de prueba.
    return subprocess.check_output(  # noqa: S603
        [sys.executable, str(ROOT / "compare.py"), *args], text=True
    )


def test_locked_pairs():
    prompts = json.loads(run("--prompts"))
    data = json.loads((DATA / "cases.json").read_text())
    assert prompts.keys() == data.keys()
    for key, prompt in prompts.items():
        assert json.loads(prompt.splitlines()[-1]) == {f: data[key][f] for f in ("claim", "records")}
    for name in {v["pair"] for v in data.values()}:
        a, b = [v for v in data.values() if v["pair"] == name]
        assert a["claim"] == b["claim"]
        assert a["expected"]["decision"] != b["expected"]["decision"]
        assert a["records"].keys() == b["records"].keys()
        assert sum(a["records"][r] != b["records"][r] for r in a["records"]) == 1


def test_replay():
    reports = json.loads(run())
    assert {k: (r["exact"], r["complete_pairs"]) for k, r in reports.items()} == {
        "gpt-6.2-sol": (10, 5),
        "gpt-6.3-astra": (11, 5),
        "gpt-6-luna": (1, 0),
    }
    assert all(r["details"]["y5"]["actual"] == "conflict" for r in reports.values())
    assert run("--html") == (DATA / "index.html").read_text()


def test_guard_and_escaping(tmp_path):
    p = tmp_path / "replies.json"
    row = {
        "u8": '{"decision":"corroborated","citations":["C"]}',
        "q1": '{"decision":"conflict","citations":["C","X"]}',
        "c5": '{"decision":"corroborated","citations":["A","F"]}',
        "j4": "<script>test</script>",
    }
    p.write_text(json.dumps({"a": row, "b": {}}))
    results = json.loads(run(p))
    flags = results["a"]["review"]
    assert flags["u8"] == ["insufficient_records"]
    assert flags["q1"] == ["unknown_record", "insufficient_records"]
    assert "c5" not in flags
    assert not results["a"]["details"]["c5"]["decision"]
    assert len(results["b"]["review"]) == 12
    assert "<script>" not in run(p, "--html")
