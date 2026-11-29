#!/usr/bin/env python3
"""Generate the `http-get-v1` staging change for the bounded runner + read-only agents.

This does NOT touch `.opencode/**`. It writes proposed bytes under
`tools/opencode-maint/staging/http-get-v1/` and a `targets.json` that the owner-run
patcher consumes.

Design constraints (owner-mandated):
  * exact host (127.0.0.1) + exact port allowlist
  * EXACT path allowlist (no prefixes, no query, no fragment)
  * GET only; no method argument exists
  * redirects never followed
  * reject userinfo/@, backslash, encoded traversal, '..', control chars
  * streaming size cap, connection + total timeout
  * only an Accept header is sent; no cookies/credentials/arbitrary headers
  * body prefix only, with key-name redaction; sha256 of full body
  * no dependency on CWD; caller identity recorded from env
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OPENCODE = REPO / ".opencode"
OUT = Path(__file__).resolve().parent / "staging" / "http-get-v1"
CHANGE = "http-get-v1"

RUNNER = OPENCODE / "tools" / "runner.mjs"

# Exact allowlist.  /api/admin/replay is deliberately EXCLUDED (its handler runs live
# probes; proven non-mutating at source, but not granted in v1).
HTTP_PORTS = ["8000"]
HTTP_PATHS = [
    "/health",
    "/readyz",
    "/status",
    "/router",
    "/critic",
    "/tools",
    "/timeline",
    "/control/overview",
]

IMPORT_ANCHOR = 'import path from "node:path";'
OPS_ANCHOR = '  "pytest-run",\n];'
DEFAULT_ANCHOR = "  default:\n"

CONSTANTS = """
// ---- http-get (read-only runtime capability) ------------------------------
// Exact allowlist. A GET is not assumed read-only: every path here was inspected.
// /tools/execute (POST) and /generate (POST) are unreachable BY CONSTRUCTION:
// this op only ever issues method GET and only accepts the paths below.
const HTTP_ALLOWED_PORTS = new Set(%s);
const HTTP_ALLOWED_PATHS = new Set(%s);
const HTTP_TIMEOUT_MS = 5000;
const HTTP_MAX_BYTES = 1024 * 1024;
const HTTP_PREFIX_BYTES = 2048;

function redact(s) {
  return String(s).replace(
    /("(?:[A-Za-z0-9_]*(?:token|key|secret|password|authorization|cookie)[A-Za-z0-9_]*)"\\s*:\\s*)"[^"]*"/gi,
    '$1"[REDACTED]"',
  );
}
""" % (json.dumps(HTTP_PORTS), json.dumps(HTTP_PATHS))

HTTP_CASE = r'''  case "http-get": {
    if (args.length !== 1) emit(2, "", "usage: http-get http://127.0.0.1:<port><path>");
    const raw = args[0];
    if (typeof raw !== "string" || raw.length === 0 || raw.length > 512)
      emit(2, "", "refused: bad url length");
    if (/[\u0000-\u001f\u007f]/.test(raw)) emit(2, "", "refused: control chars");
    // Reject every alternate host spelling BEFORE parsing: the WHATWG URL parser
    // canonicalises numeric IPv4 forms (e.g. http://2130706433:8000) to 127.0.0.1,
    // so a parsed-host check alone is bypassable.
    if (!raw.startsWith("http://127.0.0.1:"))
      emit(3, "", "refused: url must start with http://127.0.0.1:");
    if (raw.includes("@")) emit(3, "", "refused: userinfo not permitted");
    if (raw.includes("?") || raw.includes("#"))
      emit(3, "", "refused: query/fragment not permitted");
    if (raw.includes("\\")) emit(3, "", "refused: backslash not permitted");
    if (raw.includes("..")) emit(3, "", "refused: traversal not permitted");
    if (/%2e|%2E|%25|%2f|%2F/.test(raw))
      emit(3, "", "refused: percent-encoded path not permitted");
    let u;
    try {
      u = new URL(raw);
    } catch {
      emit(2, "", "refused: malformed url");
    }
    if (u.protocol !== "http:") emit(3, "", "refused: http only");
    if (u.hostname !== "127.0.0.1") emit(3, "", "refused: host not allowlisted");
    if (!HTTP_ALLOWED_PORTS.has(u.port)) emit(3, "", "refused: port not allowlisted");
    if (!HTTP_ALLOWED_PATHS.has(u.pathname)) emit(3, "", "refused: path not allowlisted");
    if (u.search || u.hash || u.username || u.password)
      emit(3, "", "refused: url components not permitted");

    const caller = process.env.OPENCODE_AGENT || null;
    const started = Date.now();
    let done = false;
    const finish = (status, err, buf) => {
      if (done) return;
      done = true;
      const body = buf ? buf.toString("utf8") : "";
      emit(
        0,
        JSON.stringify({
          url: raw,
          method: "GET",
          caller,
          status,
          error: err,
          bytes: buf ? buf.length : 0,
          body_sha256: buf
            ? createHash("sha256").update(buf).digest("hex")
            : null,
          body_prefix: redact(body.slice(0, HTTP_PREFIX_BYTES)),
          elapsed_ms: Date.now() - started,
          redirect_followed: false,
          utc: new Date().toISOString(),
        }),
        "",
      );
    };
    const req = http.request(
      {
        host: "127.0.0.1",
        port: Number(u.port),
        path: u.pathname,
        method: "GET",
        agent: false,
        headers: { Accept: "application/json" },
      },
      (res) => {
        const chunks = [];
        let bytes = 0;
        res.on("data", (c) => {
          bytes += c.length;
          if (bytes > HTTP_MAX_BYTES) {
            res.destroy();
            finish(null, "response too large");
            return;
          }
          chunks.push(c);
        });
        res.on("end", () => finish(res.statusCode ?? 0, null, Buffer.concat(chunks)));
        res.on("error", (e) => finish(null, String(e.code || e.message)));
      },
    );
    req.setTimeout(HTTP_TIMEOUT_MS, () => {
      req.destroy();
      finish(null, "timeout");
    });
    req.on("error", (e) => finish(null, String(e.code || e.message)));
    req.end();
    break;
  }

'''


def _read(p: Path) -> str:
    # bytes-decode preserves CRLF; Path.read_text() would translate \r\n -> \n
    return p.read_bytes().decode("utf-8")


def _nl(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _adapt(block: str, nl: str) -> str:
    return block.replace("\n", nl) if nl == "\r\n" else block


def build_runner() -> bytes:
    src = _read(RUNNER)
    nl = _nl(src)
    assert IMPORT_ANCHOR in src, "import anchor missing"
    src = src.replace(
        IMPORT_ANCHOR, IMPORT_ANCHOR + _adapt('\nimport http from "node:http";', nl), 1
    )
    assert OPS_ANCHOR in src, "OPS anchor missing"
    src = src.replace(
        OPS_ANCHOR, _adapt('  "pytest-run",\n  "http-get",\n];', nl), 1
    )
    assert DEFAULT_ANCHOR in src, "default anchor missing"
    src = src.replace(DEFAULT_ANCHOR, _adapt(HTTP_CASE, nl) + DEFAULT_ANCHOR, 1)
    out_anchor = "// ---- Output contract"
    assert out_anchor in src
    src = src.replace(out_anchor, _adapt(CONSTANTS, nl) + nl + out_anchor, 1)
    return src.encode("utf-8")


AGENT_ANCHORS = {
    # agent -> anchor substring on the existing allow rule to insert after
    "researcher": "runner.mjs list *",
    "architect": "mii-report.mjs *",
    "reviewer": "runner.mjs list *",
    "security-reviewer": "runner.mjs list *",
    "tester": "runner.mjs list *",
}
RULE = (
    '  - action: shell\n'
    '    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs http-get *"\n'
    '    effect: allow\n'
)


def build_agent(name: str) -> bytes | None:
    p = OPENCODE / "agents" / f"{name}.md"
    src = _read(p)
    nl = _nl(src)
    lines = src.splitlines(keepends=True)
    anchor = AGENT_ANCHORS[name]
    idx = None
    for i, l in enumerate(lines):
        if anchor in l and "resource:" in l:
            idx = i
            break
    if idx is None:
        return None
    # insert after the 3-line rule block (action/resource/effect)
    insert_at = min(len(lines), idx + 3)
    new = lines[:insert_at] + [_adapt(RULE, nl)] + lines[insert_at:]
    return "".join(new).encode("utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    targets = []

    rb = build_runner()
    (OUT / "runner.mjs").write_bytes(rb)
    targets.append({"target": "tools/runner.mjs", "staged": "runner.mjs"})

    for name in AGENT_ANCHORS:
        data = build_agent(name)
        if data is None:
            print(f"SKIP {name}: anchor not found")
            continue
        fn = f"{name}.md"
        (OUT / fn).write_bytes(data)
        targets.append({"target": f"agents/{fn}", "staged": fn})

    (OUT / "targets.json").write_text(
        json.dumps({"change": CHANGE, "targets": targets}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"STAGED {len(targets)} targets -> {OUT}")
    for t in targets:
        p = OUT / t["staged"]
        print(f"  {t['target']}: {len(p.read_bytes())}b sha256={hashlib.sha256(p.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
