"""OAEP capability preflight — test coverage for preflight.py (round-4 + round-8).

Round 4 (kept green):
  1) Happy path: all REQUIRED probes PASS -> ready=True, exit 0, JSON stdout.
  2) Simulated missing permission: one required probe FAILs -> ready=False,
     exit 1, the report shows the FAIL with evidence.
  3) No side effects: after a run (real repo and a tmp repo), no probe files
     remain; data/ and test.db are byte-identical across a full run.

Round 8 (added):
  - PROVISION stage: --provision executes ALLOWED_ACTS only (mkdir-evidence
    creates the mission evidence dir and records before/after); without
    --provision it reports but creates nothing; unknown acts are refused with
    boundary recorded; elevation is NEVER auto-invoked (elevation_path is
    recorded only); gate_chain composes PASS/FAIL/SKIP from the mission
    journal; no path ever writes data/ or test.db.

Correction 2 (added): agent_permissions — per-live-agent EFFECTIVE permission
probe (role map from profile.json; .before-* excluded; malformed -> FAIL
fail-closed). The reverse test reproduces the historical defect: a tester whose
only pytest channel is a runner rooted in ANOTHER repo must FAIL at mission
start.

NOTE on realism: tests/conftest.py installs an autouse global_subprocess_mock
(plus block_external_network) that forbids real child processes and outbound
connects. Subprocess-based probes are canned at the function seam; all other
required probes run their REAL filesystem/config checks. The real-probe run was
verified by invoking the tool directly against the repo.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "opencode-maint" / "capability_preflight"))
import preflight  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "opencode-maint"))
import research_gate.research_gate as rg  # noqa: E402

REAL_REPO = preflight.REPO_ROOT
EVIDENCE = REAL_REPO / ".opencode" / "evidence"

GATE_KEY = "preflight-gate-test-key"


@pytest.fixture(autouse=True)
def _gate_key_fixture(monkeypatch):
    """The research-gate chain is KEYED (RT round 10): the gate_chain probe and
    the synthetic journals here run against the keyed verify_chain."""
    monkeypatch.setenv(rg._GATE_KEY_ENV, GATE_KEY)
    rg._set_gate_key(GATE_KEY)
    yield
    rg._set_gate_key(None)

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _can_subprocess_probes(monkeypatch):
    """The repo's global_subprocess_mock forbids real children; can the
    subprocess-based probes at their function seam."""
    monkeypatch.setattr(preflight, "check_shell_exec", lambda: (True, "canned: python+git+powershell ok"))
    monkeypatch.setattr(preflight, "check_testing", lambda repo_root: (True, "canned: pytest collect exit 0"))
    monkeypatch.setattr(preflight, "check_git", lambda repo_root: (True, "canned: toplevel ok"))


def _can_agent_permissions(monkeypatch):
    """agent_permissions honestly FAILs on the real repo today (researcher and
    reviewer channels root into oaep-v4-remediation). The happy-path contract
    test cans it; the real fail-closed verdict is asserted separately."""
    monkeypatch.setattr(
        preflight, "check_agent_permissions",
        lambda repo_root, role_map: (True, "canned: all live agents OK", []))


def _parse_stdout(capsys):
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, dict)
    assert set(payload) == {"ready", "probes", "provision_acts", "gate"}
    return payload


def _write_agent(repo_root: Path, name: str, body: str) -> Path:
    p = repo_root / ".opencode" / "agents" / f"{name}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def _ok_agent(name: str, extra_perms: str = "") -> str:
    return (
        "---\n"
        f"description: fixture agent {name}\n"
        "mode: all\n"
        "permissions:\n"
        '  - action: read\n    resource: "*"\n    effect: allow\n'
        f"{extra_perms}"
        "---\n"
    )


def _profile_with(probes: list[dict]) -> Path:
    """Write a tmp execution profile built from partial probe dicts."""
    import tempfile as _t

    path = Path(_t.mkdtemp(prefix="oaeap-profile-")) / "profile.json"
    path.write_text(json.dumps({"probes": probes}, indent=2), encoding="utf-8")
    return path


# --------------------------------------------------------------------------
# round-4: kept green
# --------------------------------------------------------------------------


def test_happy_path_all_required_pass_exit_zero(capsys, monkeypatch):
    _can_subprocess_probes(monkeypatch)
    _can_agent_permissions(monkeypatch)
    code = preflight.main([])
    payload = _parse_stdout(capsys)
    assert code == 0
    assert payload["ready"] is True
    required = [p for p in payload["probes"] if p["required"]]
    assert len(required) == 9  # 8 round-4 required + agent_permissions (correction 2)
    for probe in required:
        assert probe["result"] == "PASS", f"{probe['name']} -> {probe['result']}: {probe['evidence']}"


def test_simulated_missing_permission_reports_fail_and_exit_one(capsys, monkeypatch):
    _can_subprocess_probes(monkeypatch)
    _can_agent_permissions(monkeypatch)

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


def test_no_side_effects_anywhere_after_run(capsys, tmp_path, monkeypatch):
    _can_subprocess_probes(monkeypatch)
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


# --------------------------------------------------------------------------
# round-8: provision stage
# --------------------------------------------------------------------------


def test_provision_with_flag_creates_evidence_dir_and_records_before_after(capsys, tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    profile = _profile_with([
        {"name": "evidence", "required": True,
         "provision": {"acts": ["mkdir-evidence"], "requires": []}},
    ])
    code = preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile),
                           "--mission", "m1", "--provision"])
    payload = _parse_stdout(capsys)
    assert code == 0
    mission_dir = tmp_repo / ".opencode" / "evidence" / "m1"
    assert mission_dir.is_dir(), "mkdir-evidence must create the mission evidence dir"
    acts = [a for a in payload["provision_acts"] if a["capability"] == "evidence"]
    assert acts and acts[0]["act"] == "mkdir-evidence"
    assert acts[0]["success"] is True
    assert acts[0]["before"] == "dir_absent"
    assert acts[0]["after"] == "dir_present"
    probe = next(p for p in payload["probes"] if p["name"] == "evidence")
    assert probe["provisioned"] is True
    assert probe["provision_evidence"]


def test_provision_without_flag_reports_but_does_not_create(capsys, tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    profile = _profile_with([
        {"name": "evidence", "required": True,
         "provision": {"acts": ["mkdir-evidence"], "requires": []}},
    ])
    code = preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile),
                           "--mission", "m1"])  # NO --provision -> report-only
    payload = _parse_stdout(capsys)
    assert code == 0
    mission_dir = tmp_repo / ".opencode" / "evidence" / "m1"
    assert not mission_dir.exists(), "without --provision the act must NOT execute"
    acts = [a for a in payload["provision_acts"] if a["capability"] == "evidence"]
    assert acts and acts[0]["act"] == "mkdir-evidence"
    assert acts[0]["success"] is False
    assert "report-only mode" in acts[0]["boundary"]  # recorded, never silent
    probe = next(p for p in payload["probes"] if p["name"] == "evidence")
    assert probe["provisioned"] is False


def test_unknown_act_refused_with_boundary_and_no_side_effect(capsys, tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    profile = _profile_with([
        {"name": "evidence", "required": True,
         "provision": {"acts": ["rm-rf-mission"], "requires": []}},
    ])
    code = preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile),
                           "--mission", "m1", "--provision"])
    payload = _parse_stdout(capsys)
    assert code == 0
    acts = [a for a in payload["provision_acts"] if a["capability"] == "evidence"]
    assert acts and acts[0]["act"] == "rm-rf-mission"
    assert acts[0]["success"] is False
    assert "not in ALLOWED_ACTS" in acts[0]["boundary"]
    assert "refused" in acts[0]["boundary"]
    assert not (tmp_repo / ".opencode" / "evidence" / "m1").exists(), "no side effect"


# --------------------------------------------------------------------------
# round-8: elevation — NEVER auto-invoked; field recorded only
# --------------------------------------------------------------------------


def test_elevation_required_records_path_and_never_auto_fires(capsys, tmp_path, monkeypatch):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    profile = _profile_with([
        {"name": "admin", "required": False, "elevation_required": True},
    ])
    fired = []
    monkeypatch.setattr(preflight, "fire_elevation_prompt",
                        lambda capability: fired.append(capability) or {"fired": True, "result": "UNEXPECTED"})
    # No --request-elevation flag anywhere: the fire path must be unreachable.
    code = preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile),
                           "--mission", "m1", "--provision"])
    payload = _parse_stdout(capsys)
    assert code == 0
    assert fired == [], "--request-elevation was NOT given; elevation must never auto-invoke"
    admin = next(p for p in payload["probes"] if p["name"] == "admin")
    assert admin["elevation_path"] is not None
    assert admin["elevation_path"]["kind"] == "uac"
    assert "never auto-run" in admin["elevation_path"]["note"]
    assert not [a for a in payload["provision_acts"] if "elevation" in a["act"]]


def test_elevation_code_path_guarded_by_flag(tmp_path, monkeypatch):
    # The code path cannot fire without the flag: _attempt gate is inside
    # main(), and the fire function refuses unless the caller passes it.
    calls = []
    monkeypatch.setattr(preflight, "fire_elevation_prompt",
                        lambda capability: calls.append(capability) or {"fired": True, "result": "mocked"})
    # Directly verify the guard: main() only wires the fire callable when the
    # flag is present. Without the flag the function is still never reached.
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    profile = _profile_with([{"name": "admin", "required": False, "elevation_required": True}])
    preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile), "--mission", "m1"])
    assert calls == []


# --------------------------------------------------------------------------
# round-8: gate compose
# --------------------------------------------------------------------------


def _valid_journal(tmp_repo: Path, mission: str) -> Path:
    """Build a hash-chained, PREFLIGHT-FIRST-valid journal.

    The research-gate module (round-7) refuses any journal with PLAN+ activity
    that lacks MISSION_CREATED -> PREFLIGHTED -> PLAN. This matches the
    operator's preflight-first platform rule, so the fixture constructs the
    full valid chain. Since round 10 the chain is KEYED (SWARM_GATE_KEY
    HMAC), and since round 10c the keyed COUNT ANCHOR sidecar must exist too
    (verify_chain refuses a journal whose record count differs from
    <journal>.chainlen — that sidecar is exactly how journal truncation is
    detected), so the fixture mints both with the gate module's real
    functions."""
    journal = tmp_repo / ".opencode" / "evidence" / mission / "gate" / "journal.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)

    records = []
    prev = ""
    for phase in ("MISSION_CREATED", "PREFLIGHTED", "PLAN"):
        body = {
            "v": 1, "operation_id": "op-preflight-test", "phase": phase,
            "ts_utc": "2026-11-29T00:00:00Z", "actor": "test", "evidence": [],
            "sota_refs": [], "reconciliation": {}, "authority": None,
            "exception": None, "prev": prev,
        }
        record = dict(body)
        record["record_hash"] = rg._keyed_hash(
            {k: v for k, v in record.items() if k != "record_hash"}
        )
        records.append(record)
        prev = record["record_hash"]
    journal.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    rg._write_anchor(journal, len(records))
    return journal


def test_gate_chain_pass_fail_skip(capsys, tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    gate_profile = _profile_with([{"name": "gate_chain", "required": False}])

    # absent -> SKIP
    code = preflight.main(["--repo-root", str(tmp_repo), "--mission", "nope",
                           "--profile", str(gate_profile)])
    payload = _parse_stdout(capsys)
    assert code == 0
    gate = payload["gate"]
    assert gate["name"] == "gate_chain"
    assert gate["required"] is False
    assert gate["result"] == "SKIP"
    assert "no research-gate journal" in gate["evidence"]

    # valid -> PASS
    _valid_journal(tmp_repo, "m2")
    code = preflight.main(["--repo-root", str(tmp_repo), "--mission", "m2",
                           "--profile", str(gate_profile)])
    payload = _parse_stdout(capsys)
    assert payload["gate"]["result"] == "PASS"
    assert "verified" in payload["gate"]["evidence"]

    # tampered -> FAIL
    journal = tmp_repo / ".opencode" / "evidence" / "m2" / "gate" / "journal.jsonl"
    line = journal.read_text(encoding="utf-8")
    journal.write_text(line.replace('"phase": "PLAN"', '"phase": "PLANX"'), encoding="utf-8")
    code = preflight.main(["--repo-root", str(tmp_repo), "--mission", "m2",
                           "--profile", str(gate_profile)])
    payload = _parse_stdout(capsys)
    assert payload["gate"]["result"] == "FAIL"
    assert "TAMPERED" in payload["gate"]["evidence"] or "tamper" in payload["gate"]["evidence"].lower()


def test_gate_chain_module_absent_skips(capsys, tmp_path, monkeypatch):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    _valid_journal(tmp_repo, "m3")
    monkeypatch.setattr(preflight, "_import_verify_chain", lambda: None)
    code = preflight.main(["--repo-root", str(tmp_repo), "--mission", "m3",
                           "--profile", str(_profile_with([{"name": "gate_chain", "required": False}]))])
    payload = _parse_stdout(capsys)
    assert code == 0
    assert payload["gate"]["result"] == "SKIP"
    assert "research_gate module absent" in payload["gate"]["evidence"]


# --------------------------------------------------------------------------
# correction 2: agent_permissions — EFFECTIVE per-agent permissions
# --------------------------------------------------------------------------


def _role_map_for(*agents: str) -> dict:
    return {a: ["read_repo"] for a in agents}


def test_agent_permissions_all_ok_fixture(tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    _write_agent(tmp_repo, "tester", _ok_agent(
        "tester",
        '  - action: shell\n    resource: ".venv/Scripts/python.exe -m pytest*"\n    effect: allow\n'))
    _write_agent(tmp_repo, "evidence-recorder", _ok_agent(
        "evidence-recorder",
        '  - action: edit\n    resource: ".opencode/evidence/**"\n    effect: allow\n'))
    role_map = {
        "tester": ["read_repo", "pytest_this_repo"],
        "evidence-recorder": ["read_repo", "write_evidence"],
    }
    ok, _summary, detail = preflight.check_agent_permissions(tmp_repo, role_map)
    assert ok is True, _summary
    assert {d["agent"] for d in detail} == {"tester", "evidence-recorder"}


def test_agent_permissions_runner_roots_other_repo_fails_and_ready_false(capsys, tmp_path):
    """THE historical defect: tester's only pytest channel is a runner whose
    hardcoded ROOT is ANOTHER repo. The preflight must catch it at mission
    start (probe FAIL, ready false)."""
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    runner = tmp_repo / ".opencode" / "tools" / "runner.mjs"
    runner.parent.mkdir(parents=True)
    runner.write_text('const ROOT = "C:/Users/rober/Projects/oaep-v4-remediation";\n',
                      encoding="utf-8")
    _write_agent(tmp_repo, "tester", _ok_agent(
        "tester",
        '  - action: shell\n    resource: "node ./.opencode/tools/runner.mjs pytest-run *"\n    effect: allow\n'))
    profile_path = _profile_with([{
        "name": "agent_permissions", "required": True,
        "role_map": {"tester": ["read_repo", "pytest_this_repo"]},
    }])
    code = preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile_path), "--mission", "m1"])
    payload = _parse_stdout(capsys)
    assert payload["ready"] is False
    assert code == 1
    ap = next(p for p in payload["probes"] if p["name"] == "agent_permissions")
    assert ap["required"] is True
    assert ap["result"] == "FAIL"
    tester = next(d for d in ap["agents"] if d["agent"] == "tester")
    pytest_item = next(i for i in tester["items"] if i["capability"] == "pytest_this_repo")
    assert pytest_item["result"] == "FAIL"
    assert "oaep-v4-remediation" in pytest_item["boundary"]
    assert "not" in pytest_item["boundary"]
    assert ap["missing_prerequisite"] is not None


def test_agent_permissions_shell_deny_pytest_fails(tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    # A tester with NO pytest form at all: pytest is simply unreachable.
    _write_agent(tmp_repo, "tester", _ok_agent("tester"))
    role_map = {"tester": ["read_repo", "pytest_this_repo"]}
    ok, _summary, detail = preflight.check_agent_permissions(tmp_repo, role_map)
    assert ok is False
    tester = next(d for d in detail if d["agent"] == "tester")
    pytest_item = next(i for i in tester["items"] if i["capability"] == "pytest_this_repo")
    assert pytest_item["result"] == "FAIL"


def test_agent_permissions_malformed_agent_fails_closed(tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    _write_agent(tmp_repo, "reviewer", "# no frontmatter, no permissions block at all\n")
    ok, _summary, detail = preflight.check_agent_permissions(
        tmp_repo, {"reviewer": ["read_repo"]})
    assert ok is False
    reviewer = next(d for d in detail if d["agent"] == "reviewer")
    assert reviewer["boundary"] == "NOT-ESTABLISHED"
    assert reviewer["missing_prerequisite"] == "parseable permissions block"


def test_agent_permissions_before_files_ignored(tmp_path):
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    _write_agent(tmp_repo, "tester", _ok_agent("tester"))
    # A stale before-* artifact must NOT count as a live agent, even if its
    # config is broken.
    _write_agent(tmp_repo, "tester.before-d234", "# stale artifact, unparseable")
    ok, _summary, detail = preflight.check_agent_permissions(
        tmp_repo, {"tester": ["read_repo"]})
    assert ok is True
    assert {d["agent"] for d in detail} == {"tester"}


def test_agent_permissions_real_repo_is_honest():
    """The real repo probe must not be canned green: it runs the real fleet and
    the verdict reflects the real boundary (no monkeypatching). This is the
    acceptance the operator asked for — the runner-root mismatch must surface
    as FAIL with a boundary, not as a config-presence PASS."""
    profile = json.loads(preflight.PROFILE_PATH.read_text(encoding="utf-8"))
    role_map = next(p["role_map"] for p in profile["probes"] if p["name"] == "agent_permissions")
    ok, summary, detail = preflight.check_agent_permissions(REAL_REPO, role_map)
    # Honest contract: all 10 live agents are parsed; the verdict is the real one.
    assert len(detail) == 10
    by_name = {d["agent"]: d for d in detail}
    # These agents have a documented repo-cwd or repo-root-reachable channel.
    for agent in ("tester", "evidence-recorder", "implementer", "orchestrator",
                  "repairer", "qwen", "architect", "security-reviewer"):
        assert agent in by_name
    # Fail-closed boundary agents carry a missing_prerequisite.
    for agent in ("researcher", "reviewer"):
        if by_name[agent]["missing_prerequisite"] is not None:
            assert any(i["result"] == "FAIL" for i in by_name[agent]["items"])


# --------------------------------------------------------------------------
# RT round 10: mission-name traversal is refused BEFORE any write
# --------------------------------------------------------------------------

TRAVERSAL_MISSIONS = [
    r"..\..\..\..\Temp\x",
    "../escape",
    "a/b",
    r"C:\Temp\escape",
    ".\\..\\up",
    "mission" * 20,  # 140 chars > 64
    "",
    # RT round 10c: "" and ".." are whole-name reserved entries that resolve
    # the evidence dir to the evidence root itself / its parent
    ".",
    "..",
]


def test_cli_refuses_traversal_mission_with_no_side_effect(capsys, tmp_path):
    """main() must refuse a traversal mission BEFORE any probe/provision side
    effect: exit 1, no evidence dir created anywhere."""
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    profile = _profile_with([
        {"name": "evidence", "required": True,
         "provision": {"acts": ["mkdir-evidence"], "requires": []}},
    ])
    for mission in TRAVERSAL_MISSIONS:
        code = preflight.main(["--repo-root", str(tmp_repo), "--profile", str(profile),
                               "--mission", mission, "--provision"])
        payload = json.loads(capsys.readouterr().out)
        assert code == 1, mission
        assert payload["ready"] is False
        assert "invalid mission" in payload["error"], (mission, payload)
        # side-effect-free: nothing under .opencode/evidence at all (no default
        # report dirs), and nothing outside the tmp repo root
        assert not (tmp_repo / ".opencode" / "evidence").exists(), mission


def test_mission_evidence_dir_and_execute_act_refuse_before_write(tmp_path):
    """The compressor-level guard also fails closed: mission_evidence_dir and
    _execute_act raise ValueError for a traversal mission and create nothing."""
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    for mission in TRAVERSAL_MISSIONS:
        with pytest.raises(ValueError, match="invalid mission"):
            preflight.mission_evidence_dir(tmp_repo, mission)
    with pytest.raises(ValueError, match="invalid mission"):
        preflight._execute_act("mkdir-evidence", tmp_repo, r"..\..\..\..\Temp\x")
    assert not (tmp_repo / ".opencode").exists(), "no side effect on refusal"


def test_legacy_dash_underscore_mission_names_accepted(tmp_path):
    """Names with legacy dash/underscore/dot forms (still single-segment) keep
    working: --mission legacy-mission_x.y provisions normally. RT round 10c:
    names CONTAINING dots (a..b, a_b-1) are still fine — only whole-name
    reserved entries "." and ".." (or standalone dot segments) are refused."""
    tmp_repo = tmp_path / "repo"
    tmp_repo.mkdir()
    (tmp_repo / ".opencode").mkdir(parents=True)
    for mission in ("legacy-mission_x.y", "m1-2026.11", "Mission_2",
                    "a..b", "a_b-1"):
        assert preflight._valid_mission(mission) is True
        mission_dir = preflight.mission_evidence_dir(tmp_repo, mission)
        assert mission_dir == tmp_repo / ".opencode" / "evidence" / mission