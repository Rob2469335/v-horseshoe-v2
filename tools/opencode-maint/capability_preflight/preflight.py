#!/usr/bin/env python3
"""OAEP capability preflight — enumerate required permissions, probe each safely,
report gaps, and refuse "ready" until every required probe passes.

Mission
-------
Operator platform requirement for autonomous missions: before a mission starts,
enumerate the permissions required by the execution profile (profile.json), probe
each capability harmlessly, report gaps, and refuse "ready" until satisfied.

Design rules
------------
* Deterministic, harmless probes. No secrets are ever printed, no destructive
  commands are run, and nothing outside the documented probe paths is touched.
* Never writes data/ or test.db. All writes happen in throwaway probe dirs that
  are removed in a finally block.
* Probes are fast (quick probes <=5s; pytest collect carries a 30s guard so a cold
  disk cache cannot flake the tool — typical runtime is well under 5s).

Output / exit contract
----------------------
stdout: single JSON object {"ready": bool, "probes": [{name, required, result,
evidence}, ...]}. result is one of PASS/FAIL/SKIP/NA.
stderr: one human summary line.
exit code 0 iff every REQUIRED probe PASSed (or SKIP where allowed), else 1.

USAGE
  python tools/opencode-maint/capability_preflight/preflight.py
  python tools/opencode-maint/capability_preflight/preflight.py --probe-network
  python tools/opencode-maint/capability_preflight/preflight.py --require-services
"""

from __future__ import annotations

import argparse
import ctypes
import json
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


# --- orchestration -----------------------------------------------------------

def run_all(repo_root: Path, probe_network: bool, require_services: bool, network_host: str):
    """Execute every profile probe. Returns a list of probe records."""
    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    required = {p["name"]: bool(p["required"]) for p in profile["probes"]}

    if require_services:
        required["services"] = True

    probes = []
    for name, req in required.items():  # ordered by profile
        if name == "services":
            ok, ev = _run(lambda: check_services(repo_root))
            probes.append(
                {"name": name, "required": req, "result": "PASS" if ok else "FAIL",
                 "evidence": ev + ("" if req or ok else " (report-only)")}
            )
            continue
        if name == "network":
            if not probe_network:
                probes.append(
                    {"name": name, "required": req, "result": "SKIP",
                     "evidence": "disabled; pass --probe-network to enable"}
                )
                continue
            ok, ev = _run(lambda: check_network(network_host))
            probes.append({"name": name, "required": req, "result": "PASS" if ok else "FAIL", "evidence": ev})
            continue
        if name == "admin":
            if sys.platform != "win32":
                probes.append(
                    {"name": name, "required": req, "result": "NA",
                     "evidence": "non-Windows host: not evaluated (report-only)"}
                )
                continue
            ok, ev = _run(check_admin)
            probes.append({"name": name, "required": req, "result": "PASS" if ok else "FAIL", "evidence": ev})
            continue
        ok, ev = _run(lambda: PROBES[name](repo_root))
        probes.append({"name": name, "required": req, "result": "PASS" if ok else "FAIL", "evidence": ev})

    return probes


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
}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="OAEP capability preflight")
    parser.add_argument("--probe-network", action="store_true", help="enable the network probe (SKIP by default)")
    parser.add_argument("--require-services", action="store_true", help="make the services probe required")
    parser.add_argument("--network-host", default=NETWORK_DEFAULT_HOST, help="allowlist host for the network probe")
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="repo root to probe (tests may point at a tmpdir)")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    try:
        probes = run_all(repo_root, args.probe_network, args.require_services, args.network_host)
    except Exception as exc:  # noqa: BLE001 - fail closed with a non-JSON-safe path
        print(json.dumps({"ready": False, "error": f"preflight crashed: {exc}"}))
        print("PREFLIGHT ERROR", file=sys.stderr)
        return 1

    ready = all(p["result"] == "PASS" for p in probes if p["required"])
    payload = {"ready": ready, "probes": probes}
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
    print("PREFLIGHT " + summary, file=sys.stderr)

    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())