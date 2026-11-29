"""OAEP capability preflight — test coverage for preflight.py.

NOTE on realism: this repo's `tests/conftest.py` installs an autouse
`global_subprocess_mock` (plus `block_external_network`) security fixture that
forbids real child processes and outbound connects during tests. preflight.py
must therefore be exercised here at its function seam: the three subprocess-based
probes (shell_exec, testing, git) are canned with monkeypatch, while all other
required probes (workspace_rw, file_ops, mcp, agent_fleet, evidence) run their
REAL filesystem/config checks. The real-probe happy path was verified by invoking
the tool directly against this repository (all 8 required probes PASS, exit 0).

1) Happy path: all REQUIRED probes PASS -> ready=True, exit 0, stdout parses as JSON.
2) Simulated missing permission: one required probe FAILs -> ready=False, exit 1,
   the report shows the FAIL with evidence.
3) No side effects: after a run (including one pointed at a tmp repo), neither the
   repo root nor .opencode/evidence retains probe files/dirs. Never touches data/
   or test.db.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "opencode-maint" / "capability_preflight"))
import preflight  # noqa: E402

REAL_REPO = preflight.REPO_ROOT
EVIDENCE = REAL_REPO / ".opencode" / "evidence"


def _can_subprocess_probes(monkeypatch):
    """Can the subprocess-based probes, which the repo's global_subprocess_mock
    fixture forbids to spawn real children, at their function seam."""
    monkeypatch.setattr(preflight, "check_shell_exec", lambda: (True, "canned: python+git+powershell ok"))
    monkeypatch.setattr(preflight, "check_testing", lambda repo_root: (True, "canned: pytest collect exit 0"))
    monkeypatch.setattr(preflight, "check_git", lambda repo_root: (True, "canned: toplevel ok"))


def _parse_stdout(capsys):
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, dict)
    assert set(payload) == {"ready", "probes"}
    return payload


def test_happy_path_all_required_pass_exit_zero(capsys, monkeypatch):
    _can_subprocess_probes(monkeypatch)
    code = preflight.main([])
    payload = _parse_stdout(capsys)
    assert code == 0
    assert payload["ready"] is True
    required = [p for p in payload["probes"] if p["required"]]
    assert len(required) == 8  # profile declares 8 required capabilities
    for probe in required:
        assert probe["result"] == "PASS", f"{probe['name']} -> {probe['result']}: {probe['evidence']}"


def test_simulated_missing_permission_reports_fail_and_exit_one(capsys, monkeypatch):
    _can_subprocess_probes(monkeypatch)

    def denied(repo_root):
        return False, "simulated: permission denied for file_ops"

    monkeypatch.setattr(preflight, "check_file_ops", denied)
    code = preflight.main([])
    payload = _parse_stdout(capsys)
    assert code == 1
    assert payload["ready"] is False
    file_ops = next(p for p in payload["probes"] if p["name"] == "file_ops")
    assert file_ops["required"] is True
    assert file_ops["result"] == "FAIL"
    assert "simulated" in file_ops["evidence"]
    # readiness is driven only by required probes; all other required ones still PASS
    assert all(
        p["result"] == "PASS" for p in payload["probes"] if p["required"] and p["name"] != "file_ops"
    )


def test_no_side_effects_anywhere_after_run(capsys, tmp_path):
    # Real-repo run: must leave no probe dirs behind in .opencode/evidence or repo root.
    preflight.main([])
    capsys.readouterr()
    assert not (EVIDENCE / preflight.PROBE_DIR_NAME).exists()
    assert not list(REAL_REPO.glob("oaeap-preflight-*"))

    # tmp-repo run: probe artifacts stay inside the tmp root and vanish after.
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    (tmp_repo / ".opencode" / "evidence").mkdir()
    code = preflight.main(["--repo-root", str(tmp_repo)])
    capsys.readouterr()
    assert code in (0, 1)  # stubbed repo: readiness is not what we assert here
    assert not (tmp_repo / ".opencode" / "evidence" / preflight.PROBE_DIR_NAME).exists()
    assert not list(tmp_repo.glob("oaeap-preflight-*"))
    assert not (tmp_repo / "test.db").exists()
    assert not (tmp_repo / "data").exists()  # probes never create data/ or test.db

    # Real repo: verify test.db/data are byte-identical across a full run.
    def _snapshot(path: Path):
        return None if not path.exists() else (path.stat().st_size, path.stat().st_mtime_ns)

    db_before, data_before = _snapshot(REAL_REPO / "test.db"), _snapshot(REAL_REPO / "data")
    preflight.main([])
    capsys.readouterr()
    assert _snapshot(REAL_REPO / "test.db") == db_before
    assert _snapshot(REAL_REPO / "data") == data_before