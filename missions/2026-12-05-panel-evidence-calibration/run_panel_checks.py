"""Run citation verification and correlation detection on preserved panel reports.

Reads session exports only; no model dispatch and no host command.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\rober\Projects\v-horseshoe-v2")
MISSION = ROOT / "missions" / "2026-12-05-panel-evidence-calibration"
SESSIONS = MISSION / "panel-sessions"
REPORTS = MISSION / "panel-reports"
EVIDENCE = MISSION / "evidence"
REPORTS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(MISSION))

from citation_verifier import verify_citations  # noqa: E402
from correlation_tripwire import Report, detect_correlation  # noqa: E402

names = ("glm", "minimax", "mimo", "qwen")
reports = []
for name in names:
    data = json.loads((SESSIONS / f"{name}.json").read_text(encoding="utf-8"))
    text = ""
    for message in data.get("messages", []):
        if message.get("type") != "assistant":
            continue
        for part in message.get("content") or []:
            if isinstance(part, dict) and part.get("type") == "text":
                candidate = str(part.get("text", ""))
                if "INDEPENDENTLY VERIFIED" in candidate or "INDEPENDENT VERIFIED" in candidate:
                    text = candidate
    path = REPORTS / f"{name}.md"
    path.write_text(text, encoding="utf-8", newline="")
    reports.append(Report(name=name, text=text))

tripwire = detect_correlation(reports)
citation_results = {}
for report in reports:
    result = verify_citations(
        report.text,
        ROOT,
        roots=[
            MISSION,
            MISSION / "calibration",
            MISSION / "calibration" / "public",
            ROOT / "tools",
            ROOT / "tests",
        ],
    )
    citation_results[report.name] = {
        "ok": result.ok,
        "issues": result.issues,
        "citations": len(result.citations),
        "resolved": sum(1 for item in result.citations if item.resolved),
        "unresolved": sum(1 for item in result.citations if not item.resolved),
        "malformed": result.malformed,
    }

output = {
    "reports": {
        name: {
            "bytes": (REPORTS / f"{name}.md").stat().st_size,
            "sha256": hashlib.sha256((REPORTS / f"{name}.md").read_bytes()).hexdigest(),
        }
        for name in names
    },
    "tripwire": {
        "warning": tripwire.warning,
        "verdict": tripwire.verdict,
        "reasons": tripwire.reasons,
        "pairwise_similarity": tripwire.pairwise_similarity,
        "shared_unsupported_claims": tripwire.shared_unsupported_claims,
        "independent_pairs": tripwire.independent_pairs,
        "refutations": tripwire.refutations,
    },
    "citations": citation_results,
}
(EVIDENCE / "panel-report-checks.json").write_text(
    json.dumps(output, indent=2, sort_keys=True), encoding="utf-8", newline=""
)
print(json.dumps(output, indent=2, sort_keys=True))
