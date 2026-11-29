#!/usr/bin/env python3
"""OAEP capability preflight — enumerate, probe, provision, verify, gate, report.

Round-8 platform capability: Discover -> Probe -> Provision -> Verify -> Report
-> Gate, so a properly authorized mission never stalls on permission dead-ends.

Mission
-------
Operator platform requirement for autonomous missions: before a mission starts,
enumerate the permissions required by the execution profile (profile.json), probe
each capability harmlessly, provision (create) what is safely provisionable,
verify, report gaps, and refuse "ready" until every required probe passes.

Design rules
------------
* Deterministic, harmless probes. No secrets are ever printed, no destructive
  commands are run, and nothing outside the documented probe paths is touched.
* Never writes data/ or test.db. All writes happen in throwaway probe dirs that
  are removed in a finally block, or in the mission evidence dir
  (<repo>/.opencode/evidence/<mission>/) during --provision.
* Provision is REPORT-ONLY by default. Only --provision executes acts, and only
  acts in the hardcoded ALLOWED_ACTS allowlist; every act is recorded
  {capability, act, before, after, success, boundary} — never silently.
* Elevation is NEVER auto-invoked. Only --request-elevation may fire one
  Start-Process -Verb RunAs-style prompt, and it records the attempt result.
* Probes are fast (quick probes <=5s; pytest collect carries a 30s guard so a
  cold disk cache cannot flake the tool — typical runtime is well under 5s).

Output / exit contract
----------------------
stdout: single JSON object {"ready": bool, "probes": [...], "provision_acts":
[...], "gate": {...}}. Each probe record carries {name, required, result,
evidence, authorization_boundary, missing_prerequisite|null, elevation_path|null,
provisioned, provision_evidence|null}. result is one of PASS/FAIL/SKIP/NA.
stderr: one human summary line.
exit code 0 iff every REQUIRED probe PASSed after provisioning, else 1.

USAGE
  python tools/opencode-maint/capability_preflight/preflight.py
  python tools/opencode-maint/capability_preflight/preflight.py --provision --mission M
  python tools/opencode-maint/capability_preflight/preflight.py --request-elevation
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[3]
PROFILE_PATH = TOOL_DIR / "profile.json"

DEFAULT_MISSION = "default"
MISSION_EVIDENCE_REL = Path(".opencode") / "evidence"

# A mission name must be a single path-segment-safe token: no separators, no
# drive letters, no traversal, max 64 chars. Enforced before ANY mkdir/write
# (RT round 10: ``--mission ..\..\..\Temp\x`` must refuse with no side effect).
_MISSION_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# RT round 10c: reserved names that resolve the mission evidence dir outside
# the per-mission subdir — "." is the evidence root itself, ".." is its parent.
# Also refused: any name carrying a standalone "." / ".." segment (the regex
# already bans literal separators; the segment pin keeps the semantic guarded
# against future grammar changes).
_RESERVED_MISSION_SEGMENTS = (".", "..")


def _valid_mission(mission: str) -> bool:
    """Return True only for a mission name that cannot escape the evidence root."""
    name = (mission or "").strip()
    if not _MISSION_RE.match(name):
        return False
    # whole-name "." / ".." resolve <evidence>/<mission> to the evidence root
    # itself or its parent — outside the per-mission subdir
    if os.path.normpath(name) in _RESERVED_MISSION_SEGMENTS:
        return False
    if any(seg in _RESERVED_MISSION_SEGMENTS for seg in re.split(r"[\\/]+", name)):
        return False
    return True

# The 10 live agent fleet definitions (deliberately named exactly; *.before-*
# artifacts are excluded by not listing them).
FLEET = [
    "architect.md",
    "evidence-recorder.md",
    "implementer.md",
    "orchestrator.md",
    "qwen.md",
    "repairer.md",
    "researcher.md",
    "reviewer.md",
    "security-reviewer.md",
    "tester.md",
]

SERVICE_PORTS = [8000, 8080, 8081, 8082, 8083, 6333, 5173]
NETWORK_DEFAULT_HOST = "https://example.com"
NETWORK_MAX_BYTES = 2048
PROBE_DIR_NAME = "preflight-probe"

# ---------------- round-8+: agent_permissions probe -------------------------
# Per-live-agent EFFECTIVE permission probe. NOT a config-presence check: for
# each role-required capability we resolve the sanctioned execution channels to
# the target they actually reach (repo-relative cwd, or the RUNNER's hardcoded
# ROOT constant) and PASS only when at least one form reaches THIS repo.
DEFAULT_ROLE_MAP = {
    "architect": ["read_repo"],
    "tester": ["read_repo", "pytest_this_repo"],
    "evidence-recorder": ["read_repo", "write_evidence"],
    "implementer": ["shell", "git", "edit"],
    "repairer": ["shell", "git", "edit"],
    "orchestrator": ["shell", "git", "edit"],
    "researcher": ["read_repo", "runner_ops"],
    "reviewer": ["read_repo", "run_scanners"],
    "security-reviewer": ["read_repo", "run_scanners"],
    "qwen": ["read_repo", "bound_model"],
}
_SCANNER_FORMS = ("semgrep", "gitleaks", "node --test", "bandit", "ruff check")


def _norm_path(p: str) -> str:
    return p.replace("\\", "/").strip().lower().rstrip("/")


def _parse_agent_file(path: Path) -> dict | None:
    """Parse an agent .md frontmatter. Returns {mode, model, permissions:[...]}
    or None (malformed / no permission block -> NOT-ESTABLISHED)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^---\s*\n(.*?)\n---", text, re.S | re.M)
    if not m:
        return None
    fm = m.group(1)
    mode = re.search(r"^mode:\s*(\S+)", fm, re.M)
    model = re.search(r"^model:\s*(\S+)", fm, re.M)
    perms = []
    for pm in re.finditer(
        r"^\s*-\s*action:\s*([A-Za-z_*.]+)\s*\n\s*resource:\s*[\"'](.*?)[\"']\s*\n\s*effect:\s*(\w+)",
        fm, re.M,
    ):
        perms.append((pm.group(1), pm.group(2), pm.group(3)))
    if not perms:
        return None
    return {
        "mode": mode.group(1) if mode else None,
        "model": model.group(1) if model else None,
        "permissions": perms,
    }


def _has_allow(perms, action: str, resource_contains: str | None = None) -> bool:
    for act, res, eff in perms:
        if act == action and eff == "allow":
            if resource_contains is None or resource_contains in res:
                return True
    return False


def _runner_root_from_form(resource: str, repo_root: Path) -> str | None:
    """If the shell form invokes an OAEP runner, return the runner script's
    hardcoded ROOT constant (normalised) or None if unreadable/absent. This is
    the EFFECTIVE-reachability evidence: a runner rooted elsewhere cannot reach
    THIS repo even when the form is allowlisted here."""
    m = re.search(r"(?:^|\s)node\s+([\S]+runner\.mjs)\s+", resource)
    if not m:
        return None
    runner = Path(m.group(1))
    if not runner.is_absolute():
        runner = repo_root / runner
    if not runner.is_file():
        return None
    try:
        src = runner.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    rm = re.search(r"const\s+ROOT\s*=\s*[\"'](.*?)[\"']", src)
    if not rm:
        return None
    return _norm_path(rm.group(1))


def _shell_form_reaches_repo(resource: str, repo_root: Path) -> bool:
    """Does a shell allowlist form reach THIS repo?
    - repo-relative / cwd-based forms (python, ./.venv, semgrep, gitleaks) run
      with the repo as cwd -> reach this repo.
    - an OAEP runner form reaches this repo only when its ROOT constant == repo.
    Returns False when the target cannot be established (fail-closed)."""
    root_norm = _norm_path(str(repo_root.resolve()))
    if "runner.mjs" in resource:
        runner_root = _runner_root_from_form(resource, repo_root)
        return runner_root is not None and runner_root == root_norm
    # absolute path forms: reach ONLY when the target path is inside this repo
    absm = re.search(r"(?:^|\s)([A-Za-z]:/[\S]*)", resource)
    if absm:
        return _norm_path(absm.group(1)).startswith(root_norm + "/")
    # bare / cwd-relative forms run inside the repo working directory
    return True


def check_agent_permissions(repo_root: Path, role_map: dict) -> tuple[bool, str, list]:
    """Probe every live agent's role-required capabilities against EFFECTIVE
    channels. Returns (ok, evidence_summary, per_agent_detail). Fail-closed:
    unparseable config or an unestablihed channel -> FAIL with NOT-ESTABLISHED."""
    agents_dir = repo_root / ".opencode" / "agents"
    if not agents_dir.is_dir():
        return False, "FAIL: .opencode/agents missing (NOT-ESTABLISHED)", []
    live = sorted(
        p for p in agents_dir.glob("*.md")
        if ".before-" not in p.name and p.is_file()
    )
    if not live:
        return False, "FAIL: no live agent .md definitions found (NOT-ESTABLISHED)", []

    opencode_json = repo_root / ".opencode" / "opencode.json"
    try:
        policies = json.loads(opencode_json.read_text(encoding="utf-8")).get("policies", [])
    except Exception:  # noqa: BLE001 - read-only best effort
        policies = []

    detail = []
    failures: list[str] = []
    for agent_path in live:
        agent = agent_path.stem
        required_caps = role_map.get(agent)
        if not required_caps:
            item = {
                "agent": agent, "role_required": [], "effective": [],
                "items": [{"capability": "role_defined", "result": "FAIL",
                           "evidence": "no role_map entry for live agent (NOT-ESTABLISHED)",
                           "boundary": "role map must cover every live agent"}],
                "boundary": "role map gap", "missing_prerequisite": "role_map entry",
                "provision_act": None,
            }
            detail.append(item)
            failures.append(agent)
            continue
        fm = _parse_agent_file(agent_path)
        if fm is None:
            item = {
                "agent": agent, "role_required": required_caps, "effective": [],
                "items": [{"capability": "parse", "result": "FAIL",
                           "evidence": "frontmatter permission block missing/malformed (NOT-ESTABLISHED)",
                           "boundary": "agent definition cannot be fully evaluated"}],
                "boundary": "NOT-ESTABLISHED", "missing_prerequisite": "parseable permissions block",
                "provision_act": None,
            }
            detail.append(item)
            failures.append(agent)
            continue
        perms = fm["permissions"]
        items = []
        effective = []
        for cap in required_caps:
            ok, ev, boundary = _probe_capability(cap, perms, repo_root, agent)
            items.append({"capability": cap, "result": "PASS" if ok else "FAIL",
                          "evidence": ev, "boundary": boundary})
            if ok:
                effective.append(cap)
        passed_all = all(i["result"] == "PASS" for i in items)
        detail.append({
            "agent": agent,
            "mode": fm["mode"], "model": fm["model"],
            "role_required": required_caps, "effective": effective,
            "items": items,
            "boundary": None if passed_all else "NOT-ESTABLISHED" if not fm else None,
            "missing_prerequisite": None if passed_all else "sanctioned channel reaching this repo",
            "provision_act": None,  # agent permissions are config, not provisionable
        })
        if not passed_all:
            failures.append(agent)

    ok = not failures
    summary = (
        f"{'PASS' if ok else 'FAIL'}: {len(live) - len(failures)}/{len(live)} live "
        f"agents meet role-required capabilities; boundary agents: "
        f"{', '.join(failures) or 'none'}; policies={len(policies)}"
    )
    return ok, summary, detail


def _probe_capability(capability: str, perms, repo_root: Path, agent: str):
    """One role-required capability -> (ok, evidence, boundary)."""
    root_norm = _norm_path(str(repo_root.resolve()))
    if capability == "read_repo":
        ok = _has_allow(perms, "read", "*")
        return (ok, f"read allow on '*'={'present' if ok else 'ABSENT'}",
                None if ok else "no read:* allow")
    if capability == "shell":
        ok = _has_allow(perms, "shell")
        return (ok, f"shell allow={'present' if ok else 'ABSENT'}",
                None if ok else "no shell allow")
    if capability == "git":
        ok = any(a == "shell" and e == "allow" and
                 (r.startswith("git") or r == "*") for a, r, e in perms)
        return (ok, f"git-capable shell form={'present' if ok else 'ABSENT'}",
                None if ok else "no git shell form")
    if capability == "edit":
        ok = any(a in ("edit", "write") and e == "allow" and r == "*" for a, r, e in perms)
        return (ok, f"edit/write '*' allow={'present' if ok else 'ABSENT'}",
                None if ok else "no edit:* allow")
    if capability == "write_evidence":
        ok = any(a in ("edit", "write") and e == "allow" and
                 (".opencode/evidence" in r or r.startswith(".opencode/evidence")
                  or "evidence/**" in r) for a, r, e in perms)
        return (ok, f"write to .opencode/evidence={'allowed' if ok else 'DENIED'}",
                None if ok else "no edit/write allow covering .opencode/evidence/**")
    if capability == "bound_model":
        model = re.search(r"^model:\s*(\S+)",
                          _raw_frontmatter(repo_root, agent) or "", re.M)
        ok = model is not None
        return (ok,
                f"bound model={'present (' + model.group(1) + ')' if ok else 'ABSENT'}",
                None if ok else "agent frontmatter has no model binding")
    if capability == "pytest_this_repo":
        # Fail-closed: PASS only when at least one sanctioned form EFFECTIVELY
        # reaches THIS repo's tests/ (direct repo-cwd form, or a runner whose
        # hardcoded ROOT == this repo). The historical defect: the ONLY pytest
        # runner resolves to another repo root -> FAIL with the boundary named.
        forms = [r for a, r, e in perms if a == "shell" and e == "allow" and "pytest" in r]
        if not forms:
            return (False, "no sanctioned pytest shell form (NOT-ESTABLISHED)",
                    "tester cannot reach tests/: no pytest form allowlisted")
        reachable = []
        for form in forms:
            if _shell_form_reaches_repo(form, repo_root):
                reachable.append(form[:80])
        if reachable:
            other = [f for f in forms if "runner.mjs" in f and not _shell_form_reaches_repo(f, repo_root)]
            boundary = None
            if other:
                r = _runner_root_from_form(other[0], repo_root)
                boundary = (f"runner pytest-run resolves to {r}, not {root_norm}; "
                            "direct repo-cwd pytest form still reaches this repo")
            return True, f"{len(reachable)} pytest form(s) reach this repo; forms={len(forms)}", boundary
        # every sanctioned pytest form is mis-rooted / unverifiable
        boundaries = []
        for f in forms:
            r = _runner_root_from_form(f, repo_root)
            boundaries.append(r or "unresolvable")
        return (False, "no sanctioned pytest form reaches this repo",
                (f"runner pytest-run resolves to {boundaries[0]}, not {root_norm} "
                 "-> tester required capability FAIL"
                 if boundaries[0] != "unresolvable"
                 else "shell allowlist denies pytest"))
    if capability == "runner_ops":
        forms = [r for a, r, e in perms if a == "shell" and e == "allow" and "runner.mjs" in r]
        if not forms:
            return False, "no runner shell form (NOT-ESTABLISHED)", "no runner.mjs form allowlisted"
        reachable = [f for f in forms if _shell_form_reaches_repo(f, repo_root)]
        other = [f for f in forms if "runner.mjs" in f and not _shell_form_reaches_repo(f, repo_root)]
        if reachable:
            return True, f"{len(reachable)} runner op(s) reach this repo", None
        r0 = _runner_root_from_form(other[0], repo_root) if other else None
        return (False, "no runner op reaches this repo",
                f"runner.mjs ROOT resolves to {r0}, not {root_norm} -> "
                "researcher runner ops cannot read this repo")
    if capability == "run_scanners":
        sc = [r for a, r, e in perms if a == "shell" and e == "allow" and
              any(s in r for s in _SCANNER_FORMS)]
        reachable = [f for f in sc if _shell_form_reaches_repo(f, repo_root)]
        if reachable:
            return True, f"scanners reach this repo: {sorted({f.split()[0] for f in reachable})}", None
        if sc:
            other = [f for f in sc if not _shell_form_reaches_repo(f, repo_root)]
            r0 = _runner_root_from_form(other[0], repo_root) if other else None
            return (False, "declared scanner channels cannot reach this repo",
                    (f"runner.mjs ROOT resolves to {r0}, not {root_norm}" if r0
                     else "scanner forms rooted outside this repo"))
        return (False, "no scanner channel declared (NOT-ESTABLISHED)",
                "reviewer/security-reviewer cannot run scanners on this repo")
    return False, f"unknown capability {capability!r} (NOT-ESTABLISHED)", "role map gap"


def _raw_frontmatter(repo_root: Path, agent: str) -> str | None:
    p = repo_root / ".opencode" / "agents" / f"{agent}.md"
    if not p.is_file():
        return None
    m = re.search(r"^---\s*\n(.*?)\n---", p.read_text(encoding="utf-8", errors="replace"), re.S | re.M)
    return m.group(1) if m else None


# ---------------- round-8: provision allowlist ----------------------------
# Hardcoded, allowlist-only, deterministic. Anything else is REFUSED with the
# boundary recorded; no act executes silently.
ALLOWED_ACTS = {
    "mkdir-evidence": "mkdir -p <repo>/.opencode/evidence/<mission>/",
    "write-grants-template": (
        "write a template trust_grants.json under the mission evidence dir IF "
        "absent (no secrets)"
    ),
    "report-only": "no act (report what WOULD be needed)",
}

# Template written by the write-grants-template act. Explicitly secret-free.
GRANTS_TEMPLATE = {
    "_template": True,
    "note": "template trust grants — replace with operator-authorized grants; "
            "the preflight never writes or stores secrets",
    "grants": [],
}

ELEVATION_PATH = {
    "kind": "uac",
    "command": "Start-Process -Verb RunAs -FilePath powershell "
               "-ArgumentList '-NoProfile','-Command','exit'",
    "note": "user must approve the UAC prompt; never auto-run without "
            "--request-elevation",
}

# Per-capability authorization boundary documentation (report field).
PROBE_BOUNDARIES = {
    "workspace_rw": "write/delete confined to a throwaway probe dir under the repo root; removed in finally",
    "shell_exec": "runs python/git --version with timeout; powershell presence detected, no execution",
    "file_ops": "create/edit/move/remove confined to .opencode/evidence/preflight-probe/",
    "testing": "venv pytest --collect-only on one test file; no writes",
    "mcp": "reads swarm_config.json only",
    "agent_fleet": "reads .opencode/agents/*.md only",
    "network": "SKIP by default; --probe-network enables one capped GET to the allowlist host",
    "services": "TCP connect to local ports only; no writes",
    "git": "read-only git rev-parse/status; no commit or index mutation",
    "admin": "records IsUserAnAdmin; elevation refused unless --request-elevation",
    "evidence": "write confined to .opencode/evidence/ (probe dir + mission evidence dir)",
    "gate_chain": "read-only verify of <repo>/.opencode/evidence/<mission>/gate/journal.jsonl",
}


def _run(fn):
    """Execute a probe function, converting exceptions into a FAIL record body."""
    try:
        ok, evidence = fn()
    except Exception as exc:  # noqa: BLE001 - a probe must never crash the tool
        return False, f"probe raised {type(exc).__name__}: {exc}"
    return ok, evidence


# --- probes -----------------------------------------------------------------

def check_workspace_rw(repo_root: Path) -> tuple[bool, str]:
    probe_dir = Path(tempfile.mkdtemp(prefix="oaeap-preflight-", dir=repo_root))
    try:
        probe = probe_dir / "probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        if probe.read_text(encoding="utf-8") != "ok":
            return False, "probe read-back mismatch"
        return True, f"wrote+read+deleted probe under {probe_dir.name}"
    finally:
        shutil.rmtree(probe_dir, ignore_errors=True)


def check_shell_exec() -> tuple[bool, str]:
    results = []
    for cmd in (["python", "--version"], ["git", "--version"]):
        try:
            out = subprocess.run(
                cmd, capture_output=True, text=True, timeout=5, check=False
            )
            results.append((cmd[0], out.returncode == 0, out.stdout.strip() or out.stderr.strip()))
        except (OSError, subprocess.TimeoutExpired) as exc:
            results.append((cmd[0], False, f"{type(exc).__name__}"))
    powershell = shutil.which("powershell") is not None
    ok = all(rc for _, rc, _ in results)
    detail = "; ".join(f"{name}:{rc}|{msg[:40]}" for name, rc, msg in results)
    return ok, f"{detail}; powershell={'present' if powershell else 'absent'}"


def check_file_ops(repo_root: Path) -> tuple[bool, str]:
    probe_dir = repo_root / ".opencode" / "evidence" / PROBE_DIR_NAME
    try:
        probe_dir.mkdir(parents=True, exist_ok=True)
        f = probe_dir / "probe.txt"
        f.write_text("v1", encoding="utf-8")
        f.write_text("v2", encoding="utf-8")  # edit
        moved = probe_dir / "probe-moved.txt"
        f.rename(moved)  # move
        moved.unlink()  # remove
        return True, f"create/edit/move/remove under {probe_dir.relative_to(repo_root)}"
    finally:
        shutil.rmtree(probe_dir, ignore_errors=True)


def _venv_python(repo_root: Path) -> str:
    venv = repo_root / ".venv" / "Scripts" / "python.exe"
    return str(venv) if venv.is_file() else "python"


def check_testing(repo_root: Path) -> tuple[bool, str]:
    cmd = [
        _venv_python(repo_root),
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "tests/test_models_discovery.py",
    ]
    out = subprocess.run(
        cmd, capture_output=True, text=True, timeout=30, cwd=str(repo_root), check=False
    )
    tail = (out.stdout.strip().splitlines() or [""])[-1][:80]
    return out.returncode == 0, f"exit {out.returncode}; {tail}"


def check_mcp(repo_root: Path) -> tuple[bool, str]:
    cfg_path = repo_root / "swarm_config.json"
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    servers = data.get("mcp_servers") or {}
    if not isinstance(servers, dict) or not servers:
        return False, "swarm_config.json parsed but mcp_servers empty"
    gated = sum(
        1
        for s in servers.values()
        if isinstance(s, dict)
        and any(str(k).lower().startswith("env") for k in s.keys())
    )
    return True, f"parsed; {len(servers)} mcp_servers; {gated} with env gate"


def check_agent_fleet(repo_root: Path) -> tuple[bool, str]:
    agents_dir = repo_root / ".opencode" / "agents"
    missing = [n for n in FLEET if not (agents_dir / n).is_file()]
    if missing:
        return False, f"missing: {', '.join(missing)}"
    return True, f"all {len(FLEET)} live agent definitions present"


def check_network(host: str) -> tuple[bool, str]:
    with urllib.request.urlopen(host, timeout=5) as resp:  # noqa: S310 - allowlisted host
        data = resp.read(NETWORK_MAX_BYTES + 1)
        if len(data) > NETWORK_MAX_BYTES:
            return True, f"GET {host} ok (content capped at {NETWORK_MAX_BYTES}B)"
        return True, f"GET {host} ok ({len(data)}B read, closed)"


def check_services(repo_root: Path) -> tuple[bool, str]:
    open_ports = []
    for port in SERVICE_PORTS:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                open_ports.append(port)
        except OSError:
            continue
    # Fail-closed: the probe passes only when every listed service answers.
    return len(open_ports) == len(SERVICE_PORTS), f"{len(open_ports)}/{len(SERVICE_PORTS)} up: {open_ports or 'none'}"


def check_git(repo_root: Path) -> tuple[bool, str]:
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, timeout=5, cwd=str(repo_root), check=False,
    )
    root_matches = top.returncode == 0 and Path(top.stdout.strip()).resolve() == repo_root.resolve()
    branch = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True, text=True, timeout=5, cwd=str(repo_root), check=False,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        capture_output=True, text=True, timeout=5, cwd=str(repo_root), check=False,
    )
    changed = len(status.stdout.splitlines())
    detail = f"toplevel_matches={root_matches}; branch={branch or '?'}; changed={changed}"
    return root_matches, detail


def check_admin() -> tuple[bool, str]:
    """Windows only — records IsUserAnAdmin, never probes elevation."""
    try:
        is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception as exc:  # noqa: BLE001
        return False, f"IsUserAnAdmin unavailable: {exc} (report-only)"
    return is_admin, f"IsUserAnAdmin()={is_admin} (report-only, never probed)"


def check_evidence(repo_root: Path) -> tuple[bool, str]:
    evidence_dir = repo_root / ".opencode" / "evidence"
    probe_dir = evidence_dir / PROBE_DIR_NAME
    try:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        probe_dir.mkdir(parents=True, exist_ok=True)
        probe = probe_dir / "probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        if probe.read_text(encoding="utf-8") != "ok":
            return False, "evidence probe read-back mismatch"
        return True, f".opencode/evidence writable via {PROBE_DIR_NAME}/"
    finally:
        shutil.rmtree(probe_dir, ignore_errors=True)


def _import_verify_chain():
    """Import research-gate verify_chain following the repo's canonical seam
    (round-7: tools/opencode-maint/research_gate/research_gate.py). Returns
    None when the module is absent so the caller can report SKIP."""
    sys.path.insert(0, str(TOOL_DIR.parent))
    try:
        from research_gate.research_gate import verify_chain
    except Exception:  # noqa: BLE001 - module absent is a first-class outcome
        try:
            from tools.opencode_maint.research_gate.research_gate import verify_chain  # type: ignore[no-redef]
        except Exception:  # noqa: BLE001
            return None
    return verify_chain


def compose_gate(repo_root: Path, mission: str) -> dict:
    """Gate compose: verify <repo>/.opencode/evidence/<mission>/gate/journal.jsonl.

    PASS  journal present and verify_chain ok
    FAIL  journal present but tampered / chain broken
    SKIP  journal absent, or research_gate module absent (fail soft, report-only)
    Always required:False — the gate is advisory for readiness.
    """
    journal = repo_root / MISSION_EVIDENCE_REL / mission / "gate" / "journal.jsonl"
    if not journal.is_file():
        return {
            "name": "gate_chain", "required": False, "result": "SKIP",
            "evidence": f"no research-gate journal at {journal.relative_to(repo_root)}; skipped (none present)",
            "authorization_boundary": PROBE_BOUNDARIES["gate_chain"],
            "missing_prerequisite": "research-gate journal absent" if not journal.exists() else None,
            "elevation_path": None, "provisioned": False, "provision_evidence": None,
        }
    verify_chain = _import_verify_chain()
    if verify_chain is None:
        return {
            "name": "gate_chain", "required": False, "result": "SKIP",
            "evidence": "research_gate module absent; gate chain not verified",
            "authorization_boundary": PROBE_BOUNDARIES["gate_chain"],
            "missing_prerequisite": "research-gate module absent",
            "elevation_path": None, "provisioned": False, "provision_evidence": None,
        }
    ok, errors = verify_chain(journal)
    return {
        "name": "gate_chain", "required": False,
        "result": "PASS" if ok else "FAIL",
        "evidence": (
            f"gate chain verified: {journal.relative_to(repo_root)}"
            if ok else f"gate chain TAMPERED: {'; '.join(errors)}"
        ),
        "authorization_boundary": PROBE_BOUNDARIES["gate_chain"],
        "missing_prerequisite": None,
        "elevation_path": None, "provisioned": False, "provision_evidence": None,
    }


# --- round-8: provision stage ----------------------------------------------

def mission_evidence_dir(repo_root: Path, mission: str) -> Path:
    """Resolve the mission evidence dir; raises ValueError on an invalid mission.

    Fail-closed (RT round 10): an invalid mission name (path separator, ``..``,
    drive letter, oversize) is refused BEFORE any mkdir/write — a traversal
    mission must never escape the evidence root. RT round 10c: "."/".." are
    reserved, and the normalised candidate path is containment-checked against
    the evidence root, so the pre-act boundary holds even when a caller bypasses
    CLI validation.
    """
    if not _valid_mission(mission):
        raise ValueError(
            f"invalid mission name {mission!r} (must match "
            r"^[A-Za-z0-9._-]{1,64}$; no path separators, traversal, "
            r"or dot-reserved names)"
        )
    evidence_root = (repo_root / MISSION_EVIDENCE_REL).resolve()
    candidate = (evidence_root / mission).resolve()
    if candidate != evidence_root and evidence_root not in candidate.parents:
        raise ValueError(
            f"invalid mission name {mission!r}: resolves outside the evidence root"
        )
    return repo_root / MISSION_EVIDENCE_REL / mission


def _execute_act(act: str, repo_root: Path, mission: str) -> dict:
    """Execute ONE allowlisted act. Returns {before, after, success, boundary}."""
    evdir = mission_evidence_dir(repo_root, mission)
    if act == "mkdir-evidence":
        before = "dir_present" if evdir.is_dir() else "dir_absent"
        evdir.mkdir(parents=True, exist_ok=True)
        after = "dir_present" if evdir.is_dir() else "dir_missing"
        return {
            "before": before, "after": after,
            "success": after == "dir_present",
            "boundary": f"mkdir -p {evdir.relative_to(repo_root)}",
        }
    if act == "write-grants-template":
        target = evdir / "trust_grants.json"
        before = "file_present" if target.is_file() else "file_absent"
        if not target.is_file():  # write ONLY if absent; template holds no secrets
            evdir.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(GRANTS_TEMPLATE, indent=2) + "\n", encoding="utf-8"
            )
        after = "file_present" if target.is_file() else "file_missing"
        return {
            "before": before, "after": after,
            "success": after == "file_present",
            "boundary": f"write template {target.relative_to(repo_root)} if absent (no secrets)",
        }
    return {"before": None, "after": None, "success": False,
            "boundary": f"act {act!r} has no executor (refused)"}


def run_provision(repo_root: Path, mission: str, profile: dict,
                  with_provision: bool,
                  required_results: dict[str, str]) -> tuple[list[dict], dict]:
    """Run the provision stage. Records every act — never silently.

    Default: REPORT-ONLY. Each capability's declared acts (default report-only)
    are recorded as "what WOULD be needed"; nothing executes without --provision.
    With --provision: only allowlisted acts execute; unknown acts are refused
    with the boundary recorded. Returns (provision_acts, provisioned_by_cap).
    """
    records: list[dict] = []
    provisioned_by_cap: dict[str, list[dict]] = {}
    for entry in profile.get("probes", []):
        cap = entry["name"]
        prov = entry.get("provision")
        acts = prov.get("acts") if isinstance(prov, dict) else None
        if not isinstance(acts, list) or not acts:
            acts = ["report-only"]
        requires = prov.get("requires") if isinstance(prov, dict) else None
        requires = [r for r in requires if isinstance(r, str)] if isinstance(requires, list) else []
        for act in acts:
            rec = {"capability": cap, "act": act, "before": None, "after": None,
                   "success": False, "boundary": None}
            if act == "report-only":
                rec["success"] = True
                rec["boundary"] = "report-only: no act (probe + report what WOULD be needed)"
            elif act not in ALLOWED_ACTS:
                rec["boundary"] = f"act {act!r} not in ALLOWED_ACTS: refused, no side effect"
            elif not with_provision:
                rec["boundary"] = "report-only mode: pass --provision to execute this act"
            else:
                unmet = [r for r in requires if required_results.get(r) != "PASS"]
                if unmet:
                    rec["boundary"] = f"missing prerequisite(s): {', '.join(unmet)}; act refused"
                else:
                    rec.update(_execute_act(act, repo_root, mission))
            records.append(rec)
            if rec["success"] and act != "report-only":
                provisioned_by_cap.setdefault(cap, []).append(rec)
    return records, provisioned_by_cap


def fire_elevation_prompt(capability: str) -> dict:
    """Fire ONE Start-Process -Verb RunAs-style prompt (UAC).

    NEVER auto-invoked: the caller gates this behind --request-elevation. The
    result is recorded, never silent. Non-Windows hosts refuse cleanly.
    """
    if sys.platform != "win32":
        return {"fired": False, "result": "refused: non-Windows host (elevation unavailable)"}
    cmd = ["powershell", "-NoProfile", "-Command",
           "Start-Process -Verb RunAs -FilePath powershell "
           "-ArgumentList '-NoProfile','-Command','exit'"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
        return {"fired": True, "result": f"UAC prompt dispatched once (exit {out.returncode})"}
    except Exception as exc:  # noqa: BLE001
        return {"fired": False, "result": f"elevation prompt failed: {exc}"}


# --- orchestration -----------------------------------------------------------

def _probe_record(name, required, result, evidence, boundary,
                  missing=None, elevation_required=False,
                  provisioned=False, provision_evidence=None) -> dict:
    return {
        "name": name, "required": required, "result": result, "evidence": evidence,
        "authorization_boundary": boundary,
        "missing_prerequisite": missing,
        "elevation_path": ELEVATION_PATH if elevation_required else None,
        "provisioned": provisioned,
        "provision_evidence": provision_evidence,
    }


def run_all(repo_root: Path, probe_network: bool, require_services: bool,
            network_host: str, mission: str, profile: dict,
            with_provision: bool, request_elevation: bool) -> tuple[list[dict], list[dict], dict]:
    """Discover -> Probe -> Provision -> Verify -> Gate. Returns
    (probes, provision_acts, gate_record)."""
    required = {p["name"]: bool(p["required"]) for p in profile["probes"]}
    elevation_required = {
        p["name"] for p in profile["probes"] if p.get("elevation_required")
    }
    if require_services:
        required["services"] = True

    probes = []
    role_map = DEFAULT_ROLE_MAP
    for entry in profile["probes"]:
        name = entry["name"]
        if name == "agent_permissions":
            role_map = entry.get("role_map") or DEFAULT_ROLE_MAP
            break
    for name, req in required.items():  # ordered by profile
        boundary = PROBE_BOUNDARIES.get(name, "no documented boundary")
        if name == "services":
            ok, ev = _run(lambda: check_services(repo_root))
            probes.append(_probe_record(
                name, req, "PASS" if ok else "FAIL",
                ev + ("" if req or ok else " (report-only)"), boundary))
            continue
        if name == "network":
            if not probe_network:
                probes.append(_probe_record(
                    name, req, "SKIP",
                    "disabled; pass --probe-network to enable", boundary))
                continue
            ok, ev = _run(lambda: check_network(network_host))
            probes.append(_probe_record(name, req, "PASS" if ok else "FAIL", ev, boundary))
            continue
        if name == "admin":
            if sys.platform != "win32":
                probes.append(_probe_record(
                    name, req, "NA",
                    "non-Windows host: not evaluated (report-only)", boundary,
                    elevation_required=name in elevation_required))
                continue
            ok, ev = _run(check_admin)
            probes.append(_probe_record(
                name, req, "PASS" if ok else "FAIL", ev, boundary,
                elevation_required=name in elevation_required))
            continue
        if name == "gate_chain":
            gate = compose_gate(repo_root, mission)
            gate["elevation_path"] = ELEVATION_PATH if name in elevation_required else None
            probes.append(gate)
            continue
        if name == "agent_permissions":
            ok, ev, detail = check_agent_permissions(repo_root, role_map)
            rec = _probe_record(
                name, req, "PASS" if ok else "FAIL", ev, boundary,
                missing="sanctioned agent execution channel" if not ok else None,
                elevation_required=name in elevation_required)
            rec["agents"] = detail
            probes.append(rec)
            continue
        ok, ev = _run(lambda: PROBES[name](repo_root))
        probes.append(_probe_record(
            name, req, "PASS" if ok else "FAIL", ev, boundary,
            elevation_required=name in elevation_required))

    # Verify stage (provision) runs BETWEEN probe and report; missing
    # prerequisites are derived from the probe results just computed.
    required_results = {p["name"]: p["result"] for p in probes}
    provision_acts, provisioned_by_cap = run_provision(
        repo_root, mission, profile, with_provision, required_results)

    for probe in probes:
        if probe["name"] in provisioned_by_cap:
            acts = provisioned_by_cap[probe["name"]]
            probe["provisioned"] = True
            probe["provision_evidence"] = "; ".join(
                f"{a['act']}: {a['after']}" for a in acts)

    # Elevation: fired ONCE, only when --request-elevation was passed.
    if request_elevation:
        for entry in profile.get("probes", []):
            if entry["name"] in elevation_required:
                attempt = fire_elevation_prompt(entry["name"])
                provision_acts.append({
                    "capability": entry["name"],
                    "act": "elevation(Start-Process -Verb RunAs)",
                    "before": "not_fired", "after": "fired_on_request" if attempt["fired"] else "not_fired",
                    "success": attempt["fired"],
                    "boundary": ELEVATION_PATH["note"],
                })
                provision_acts[-1]["elevation_result"] = attempt["result"]
                break  # ONCE

    gate = compose_gate(repo_root, mission)
    return probes, provision_acts, gate


PROBES = {
    "workspace_rw": lambda repo_root: check_workspace_rw(repo_root),
    "shell_exec": lambda repo_root: check_shell_exec(),
    "file_ops": lambda repo_root: check_file_ops(repo_root),
    "testing": lambda repo_root: check_testing(repo_root),
    "mcp": lambda repo_root: check_mcp(repo_root),
    "agent_fleet": lambda repo_root: check_agent_fleet(repo_root),
    "git": lambda repo_root: check_git(repo_root),
    "admin": lambda repo_root: check_admin(),
    "evidence": lambda repo_root: check_evidence(repo_root),
    "gate_chain": lambda repo_root: compose_gate(repo_root, DEFAULT_MISSION),
}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="OAEP capability preflight")
    parser.add_argument("--probe-network", action="store_true", help="enable the network probe (SKIP by default)")
    parser.add_argument("--require-services", action="store_true", help="make the services probe required")
    parser.add_argument("--network-host", default=NETWORK_DEFAULT_HOST, help="allowlist host for the network probe")
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="repo root to probe (tests may point at a tmpdir)")
    parser.add_argument("--mission", default=DEFAULT_MISSION, help="mission name; scopes the mission evidence dir and the gate journal")
    parser.add_argument("--profile", default=str(PROFILE_PATH), help="execution profile JSON (tests may override)")
    parser.add_argument("--provision", action="store_true", help="execute allowlisted provision acts (default: report-only)")
    parser.add_argument("--request-elevation", action="store_true", help="fire ONE UAC-style elevation prompt on the first elevation_required capability")
    args = parser.parse_args(argv)

    # RT round 10/10c (mission traversal + reserved dot names): refuse an
    # invalid mission BEFORE any probe/provision side effect; a traversal or
    # "."/".." mission never reaches the evidence root.
    if not _valid_mission(args.mission):
        print(json.dumps({
            "ready": False,
            "error": f"invalid mission name {args.mission!r} "
                     "(must match ^[A-Za-z0-9._-]{1,64}$; no traversal or "
                     "dot-reserved names)",
        }))
        print("PREFLIGHT ERROR invalid mission", file=sys.stderr)
        return 1

    repo_root = Path(args.repo_root).resolve()
    try:
        profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
        probes, provision_acts, gate = run_all(
            repo_root, args.probe_network, args.require_services,
            args.network_host, args.mission, profile,
            args.provision, args.request_elevation)
    except Exception as exc:  # noqa: BLE001 - fail closed with a non-JSON-safe path
        print(json.dumps({"ready": False, "error": f"preflight crashed: {exc}"}))
        print("PREFLIGHT ERROR", file=sys.stderr)
        return 1

    ready = all(p["result"] == "PASS" for p in probes if p["required"])
    payload = {"ready": ready, "probes": probes,
               "provision_acts": provision_acts, "gate": gate}
    print(json.dumps(payload, indent=2))

    failed = [p["name"] for p in probes if p["required"] and p["result"] != "PASS"]
    summary = (
        f"preflight {'READY' if ready else 'NOT READY'}: "
        f"{sum(1 for p in probes if p['result'] == 'PASS')} pass, "
        f"{sum(1 for p in probes if p['result'] == 'FAIL')} fail, "
        f"{sum(1 for p in probes if p['result'] in ('SKIP', 'NA'))} skip/na"
    )
    if failed:
        summary += f"; gaps: {', '.join(failed)}"
    exec_acts = sum(1 for a in provision_acts
                    if a["success"] and a["act"] != "report-only")
    refused = sum(1 for a in provision_acts
                  if a["boundary"] and "refused" in a["boundary"])
    summary += (f"; provision: {exec_acts} act(s) executed, "
                f"{refused} refused/recorded; gate={gate['result']}")
    print("PREFLIGHT " + summary, file=sys.stderr)

    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())