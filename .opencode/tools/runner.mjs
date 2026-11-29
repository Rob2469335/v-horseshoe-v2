#!/usr/bin/env node
// OAEP fleet bounded runner (hardened Phase 1 implementation).
//
// ROUND-9 ROOT REPAIR (operator-authorized, grants #5/#8; root-cause evidence:
// round-8 real preflight, commit deff6d6a). LOAD-BEARING for the per-agent
// capability preflight (tools/opencode-maint/capability_preflight/preflight.py),
// whose agent_permissions probe resolves the first `const ROOT` literal in this
// file against the repo the probe runs for.
//
// Defects repaired (one shared root cause — the old single hardcoded OAEP
// default at line 47):
//   RT-B1      bounded read-only agents (researcher/reviewer/security-reviewer)
//              could not reach THIS repo via the runner (rooted in uaep repo)
//   tester-blocked  tester's runner pytest-run resolved to oaep-v4-remediation,
//              so the runner carried no sanctioned channel into this repo's tests
//
// Design (minimal, fail-closed, auditable):
//   - ROOT       = v-horseshoe-v2  (this repo's own fleet default; the agent
//                 permission forms invoke this runner WITHOUT --root, so the
//                 default MUST be this repo for those channels to be effective)
//   - OAEP_ROOT  = oaep-v4-remediation (still fully supported; see --root)
//   - ALLOWED_ROOTS = strict allowlist of exactly the two roots above.
//   - Override: `--root <path>` as the FIRST argument, or the environment
//     variable RUNNER_ROOT. Accepted ONLY when it normalizes to an entry in
//     ALLOWED_ROOTS; anything else is REFUSED with exit 3 and a message naming
//     the violation, BEFORE any operation executes (fail-closed).
//   - Containment: every path-resolving op (pytest-collect/run, sha256,
//     git-status, git-status-summary, list, git-rev-parse) confines resolved
//     paths to the SELECTED root, plus the fixed allowlisted evidence path
//     C:\Users\rober\Projects\v-horseshoe-v2\.opencode\evidence. No op may
//     escape the selected root via relative paths.
//   - `--list-roots` prints ONLY the two allowlisted root paths.
//
// Operations (9):
//   --list-roots                print the allowlisted root repository paths
//   sha256 <filePath>           hash regular non-reparse file under readable roots / allowlisted files
//   git-rev-parse [HEAD|ROOT]   `git -C <ROOT> rev-parse HEAD` (fsmonitor/hooks disabled, scrubbed env)
//   git-status [ROOT]           `git -C <ROOT> status --short` (fsmonitor/hooks disabled, scrubbed env)
//   git-status-summary [ROOT]   bounded branch, HEAD, counts, and sample paths via `--porcelain=v1`
//   list [dir]                  list selected root (0 args) or non-reparse directory entries (capped at 200)
//   pytest-collect [rel|abs.py] collect tests under <selected>/tests with isolated basetemp, no cache writes
//   pytest-run [rel|abs.py]     run tests under <selected>/tests with isolated basetemp, no cache writes
//   http-get <url>              read-only GET to allowlisted 127.0.0.1:8001 paths (see below)
//
// Output contract: writes exactly ONE JSON line to stdout and exits 0:
//   {"op","argv","cwd","exit","stdout","stderr"}
// Operation status is carried in payload `exit`:
//   0 success | 1 unknown op | 2 usage/malformed/type/too-large
//   3 scope violation, traversal, reparse point, hard-link, or secret name
//   4 missing/unresolvable path or I/O error | -1 spawn failure or timeout
// A refused root override exits 3 (non-zero) with the message in stderr.

import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  closeSync,
  constants,
  existsSync,
  fstatSync,
  lstatSync,
  mkdirSync,
  openSync,
  readdirSync,
  readSync,
  realpathSync,
  rmSync,
  writeSync,
} from "node:fs";
import path from "node:path";
import http from "node:http";

// ---- Round-9 root selection (operator-authorized runner repair #5/#8). ----
// The FIRST `const ROOT` literal in this file is what the capability preflight
// (tools/opencode-maint/capability_preflight/preflight.py) statically resolves
// as this runner's repository root. This runner lives in v-horseshoe-v2 and its
// sanctioned agent forms carry no --root flag, so ROOT (the selected default)
// MUST be this repo for bounded agents' channels to reach this repo's tests.
const ROOT = "C:/Users/rober/Projects/v-horseshoe-v2";

// Strict allowlist of permitted root repositories (exact paths as they exist
// on this machine). An override is honored ONLY when it normalizes to one of
// these two entries; anything else is refused before any op executes.
// NOTE: literal forward-slash form is REQUIRED: the capability preflight
// normalizes the first `const ROOT` literal via _norm_path(), so a JS-escaped
// backslash form ("C:\\Users\\...") would normalize to c://users//... and can
// never compare equal to the repo root c:/users/...
const OAEP_ROOT = "C:/Users/rober/Projects/oaep-v4-remediation";
const ALLOWED_ROOTS = [ROOT, OAEP_ROOT];

// Root override channels (see header): `--root <path>` as the FIRST argument,
// or the RUNNER_ROOT environment variable. Fail-closed: a present override
// that is not allowlisted is REFUSED (exit 3) naming the violation.
const argvRaw = process.argv.slice(2);
let rootOverride = null;
let argvRest = argvRaw;
if (argvRaw[0] === "--root") {
  rootOverride = argvRaw[1];
  argvRest = argvRaw.slice(2);
} else if (
  argvRaw[0] !== undefined &&
  typeof argvRaw[0] === "string" &&
  argvRaw[0].indexOf("--root=") === 0
) {
  rootOverride = argvRaw[0].slice("--root=".length);
  argvRest = argvRaw.slice(1);
} else if (process.env.RUNNER_ROOT !== undefined) {
  rootOverride = process.env.RUNNER_ROOT;
}
const [op, ...args] = argvRest;

// `--list-roots` may be given as a bare flag-op (no --root prefix needed).
const LIST_ROOTS_FLAG = op === "--list-roots" || op === "list-roots";

function refuseRoot(reason) {
  const line =
    JSON.stringify({
      op: op ?? "none",
      argv: argvRaw,
      cwd: process.cwd(),
      exit: 3,
      stdout: "",
      stderr: reason,
    }) + "\n";
  writeSync(1, line);
  process.exit(3);
}

// Resolve SELECTED (used by every derived constant below). Runs BEFORE any op.
let SELECTED;
(function selectRootNow() {
  if (rootOverride === null) {
    SELECTED = ROOT;
    return;
  }
  if (typeof rootOverride !== "string" || rootOverride.length === 0) {
    refuseRoot("refused: malformed --root override (empty value)");
  }
  if (badToken(rootOverride)) {
    refuseRoot("refused: malformed root override: " + rootOverride);
  }
  if (hasDotDotSegment(rootOverride)) {
    refuseRoot("refused: root override traversal '..' not permitted");
  }
  const wanted = normalizeWin(rootOverride);
  const hit = ALLOWED_ROOTS.find((r) => normalizeWin(r) === wanted);
  if (!hit) {
    refuseRoot(
      "refused: root override not in ALLOWED_ROOTS: " + rootOverride +
      " (allowed: " + ALLOWED_ROOTS.join(", ") + ")"
    );
  }
  SELECTED = hit;
})();

// ---- Derived path constants (from the SELECTED root; round-9 containment). -
const DOCS = path.win32.join(SELECTED, "docs");
const PLATFORM = path.win32.join(SELECTED, "platform");
const SCRIPTS = path.win32.join(PLATFORM, "scripts");
const ROOT_TESTS = path.win32.join(SELECTED, "tests");
const MISSIONS = path.win32.join(SELECTED, "missions");
const ROOT_EVIDENCE = path.win32.join(SELECTED, "evidence");
const ROOT_OPENCODE_EVIDENCE = path.win32.join(SELECTED, ".opencode", "evidence");
const V2_EVIDENCE = "C:\\Users\\rober\\Projects\\v-horseshoe-v2\\.opencode\\evidence";

const SELF_RUNNER = "C:\\Users\\rober\\Projects\\v-horseshoe-v2\\.opencode\\tools\\runner.mjs";
const ROOT_RUNNER = path.win32.join(SELECTED, "tools", "runner.mjs");
const ROOT_PYTEST_INI = path.win32.join(SELECTED, "pytest.ini");
const ROOT_PACKAGE_JSON = path.win32.join(SELECTED, "package.json");

const READABLE_DIRS = [
  DOCS,
  PLATFORM,
  SCRIPTS,
  ROOT_TESTS,
  MISSIONS,
  ROOT_EVIDENCE,
  ROOT_OPENCODE_EVIDENCE,
  V2_EVIDENCE,
];

const ALLOWLISTED_FILES = [
  SELF_RUNNER,
  ROOT_RUNNER,
  ROOT_PYTEST_INI,
  ROOT_PACKAGE_JSON,
];

const DENIED_SUBTREES = [
  path.win32.join(PLATFORM, "data"),
  path.win32.join(SELECTED, ".git"),
  path.win32.join(SELECTED, "node_modules"),
  path.win32.join(SELECTED, ".venv"),
  path.win32.join(ROOT_TESTS, "__pycache__"),
];

const DENIED_SEGMENT_NAMES = new Set([".git", "node_modules", ".venv", "__pycache__"]);

const GIT = "C:\\Program Files\\Git\\cmd\\git.exe";
const PYTHON_CANDIDATES = [
  path.win32.join(SELECTED, ".venv", "Scripts", "python.exe"),
  "C:\\Users\\rober\\Projects\\v-horseshoe-v2\\.venv\\Scripts\\python.exe",
];
const TEMP_OPENCODE_DIR = "C:\\Users\\rober\\AppData\\Local\\Temp\\opencode";

const MAX_BYTES = 32 * 1024 * 1024;
const READ_CHUNK_BYTES = 64 * 1024;
const MAX_LIST_ENTRIES = 200;
const RUN_TIMEOUT_MS = 120000;
const GIT_TIMEOUT_MS = 60000;
const OPS = [
  "list-roots",
  "sha256",
  "git-rev-parse",
  "git-status",
  "git-status-summary",
  "list",
  "pytest-collect",
  "pytest-run",
  "http-get",
];


// ---- http-get (read-only runtime capability) ------------------------------
// Exact allowlist. A GET is not assumed read-only: every path here was inspected.
// /tools/execute (POST) and /generate (POST) are unreachable BY CONSTRUCTION:
// this op only ever issues method GET and only accepts the paths below.
// Broker routes (9) + original routes (4) = 13 paths. Port 8001 = broker.
const HTTP_ALLOWED_PORTS = new Set(["8001"]);
const HTTP_ALLOWED_PATHS = new Set(["/health", "/readyz", "/status", "/router", "/critic", "/tools", "/timeline", "/control/overview", "/agents", "/agents/models", "/traces/summary", "/control/permissions", "/features/healing-policy"]);
const HTTP_TIMEOUT_MS = 5000;
const HTTP_MAX_BYTES = 1024 * 1024;
const HTTP_PREFIX_BYTES = 2048;

// Redact sensitive values from response bodies and headers.
// Covers: JSON key/value pairs with token/key/secret/password/authorization/cookie names,
// Bearer tokens, X-API-Key values, and high-entropy strings (32+ chars).
function redact(s) {
  let out = String(s);
  // JSON key/value redaction
  out = out.replace(
    /("(?:[A-Za-z0-9_]*(?:token|key|secret|password|authorization|cookie)[A-Za-z0-9_]*)"\s*:\s*)"[^"]*"/gi,
    '$1"[REDACTED]"',
  );
  // Bearer token redaction
  out = out.replace(/("Authorization"\s*:\s*")Bearer\s+[A-Za-z0-9\-_=.]+/gi, '$1Bearer [REDACTED]');
  // X-API-Key redaction
  out = out.replace(/("X-API-Key"\s*:\s*")[A-Za-z0-9\-_]{32,}/gi, '$1[REDACTED]');
  // High-entropy token-like strings (32+ chars, base64url-ish)
  out = out.replace(/\b[A-Za-z0-9\-_]{40,}\b/g, '[REDACTED]');
  return out;
}

// ---- Output contract ------------------------------------------------------
function emit(code, stdout, stderr, argv = op === undefined ? [] : [op, ...args]) {
  const line =
    JSON.stringify({
      op: op ?? "none",
      argv,
      cwd: process.cwd(),
      exit: code,
      stdout: String(stdout ?? ""),
      stderr: String(stderr ?? ""),
    }) + "\n";
  writeSync(1, line);
  process.exit(0);
}

// ---- Path & token validation (A2/A4/A5) -----------------------------------
function badToken(t) {
  if (typeof t !== "string" || t.length === 0 || t.length > 1024) return true;
  if (/[\u0000-\u001f\u007f]/.test(t)) return true; // NUL / ASCII control chars
  if (t.startsWith("-") || t.startsWith("@")) return true; // option or @args file injection
  if (/^[\\/]{2}/.test(t)) return true; // UNC, \\?\, \\.\, //host/share
  if (t.includes("://")) return true; // URL-style
  if (/^[A-Za-z]:$/.test(t) || /^[A-Za-z]:(?![\\/])/.test(t)) return true; // bare drive or drive-relative
  const afterDrive = t.replace(/^[A-Za-z]:/, "");
  if (afterDrive.includes(":")) return true; // NTFS alternate data stream (ADS)
  return false;
}

function hasDotDotSegment(t) {
  return t.split(/[\\/]+/).some((seg) => seg === "..");
}

function normalizeWin(p) {
  const resolved = path.win32.resolve(p);
  const parsed = path.win32.parse(resolved);
  if (resolved.length > parsed.root.length && resolved.endsWith("\\")) {
    return resolved.slice(0, -1).toLowerCase();
  }
  return resolved.toLowerCase();
}

function strictlyInside(root, target) {
  const r = normalizeWin(root);
  const t = normalizeWin(target);
  const rel = path.win32.relative(r, t);
  return (
    rel !== "" &&
    rel !== ".." &&
    !rel.startsWith(".." + path.win32.sep) &&
    !path.win32.isAbsolute(rel)
  );
}

function insideOrEqual(root, target) {
  const r = normalizeWin(root);
  const t = normalizeWin(target);
  return r === t || strictlyInside(r, t);
}

function secretName(name) {
  // Strip Windows trailing spaces/dots before extension checks.
  const b = String(name).trimEnd().replace(/\.+$/, "").toLowerCase();
  if (b === ".env") return true;
  if (b.startsWith(".env.") && b !== ".env.example") return true;
  if (b.includes(".env.") && !b.endsWith(".env.example")) return true;
  if (b.endsWith(".env")) return true;
  if (b.endsWith(".pem") || b.endsWith(".key") || b.endsWith(".pfx") || b.endsWith(".p12")) return true;
  if (b === "id_rsa" || b.startsWith("id_rsa.") || b === "id_ed25519" || b.startsWith("id_ed25519.")) return true;
  return false;
}

function isDeniedPath(absPath) {
  const norm = normalizeWin(absPath);
  if (DENIED_SUBTREES.some((d) => insideOrEqual(d, norm))) return true;
  const parsed = path.win32.parse(norm);
  const segments = norm.slice(parsed.root.length).split("\\").filter(Boolean);
  for (const seg of segments) {
    if (DENIED_SEGMENT_NAMES.has(seg)) return true;
    if (secretName(seg)) return true;
  }
  return false;
}

// Walks every path segment from drive root to leaf using lstatSync so no
// junction or symlink anywhere along the path is ever traversed.
function noReparseWalk(absPath) {
  const resolved = path.win32.resolve(absPath);
  const parsed = path.win32.parse(resolved);
  if (!parsed.root) {
    return { ok: false, code: 2, reason: "refused: non-rooted path" };
  }
  let cur = parsed.root;
  let rootSt;
  try {
    rootSt = lstatSync(cur);
  } catch (e) {
    return { ok: false, code: 4, reason: String(e.code ?? e.message) };
  }
  if (rootSt.isSymbolicLink()) {
    return { ok: false, code: 3, reason: "refused: reparse point at drive root" };
  }
  const rest = resolved.slice(parsed.root.length).split(/[\\/]+/).filter(Boolean);
  for (const seg of rest) {
    if (seg === "." || seg === "..") {
      return { ok: false, code: 2, reason: "refused: non-canonical path segment" };
    }
    cur = path.win32.join(cur, seg);
    let st;
    try {
      st = lstatSync(cur);
    } catch (e) {
      return { ok: false, code: 4, reason: String(e.code ?? e.message) };
    }
    if (st.isSymbolicLink()) {
      return { ok: false, code: 3, reason: "refused: reparse point in path" };
    }
  }
  let real;
  try {
    real = realpathSync.native(resolved);
  } catch (e) {
    return { ok: false, code: 4, reason: String(e.code ?? e.message) };
  }
  if (normalizeWin(real) !== normalizeWin(resolved)) {
    return { ok: false, code: 3, reason: "refused: canonical path mismatch" };
  }
  return { ok: true, real };
}

// ---- Subprocess helpers (A3/A6) -------------------------------------------
const GIT_ENV_DROP = [
  "GIT_DIR",
  "GIT_WORK_TREE",
  "GIT_INDEX_FILE",
  "GIT_OBJECT_DIRECTORY",
  "GIT_ALTERNATE_OBJECT_DIRECTORIES",
  "GIT_COMMON_DIR",
  "GIT_NAMESPACE",
  "GIT_CEILING_DIRECTORIES",
  "GIT_CONFIG_PARAMETERS",
  "GIT_CONFIG_GLOBAL",
  "GIT_CONFIG_SYSTEM",
  "GIT_CONFIG_COUNT",
  "GIT_CONFIG_NOSYSTEM",
  "GIT_EXEC_PATH",
  "GIT_ASKPASS",
  "GIT_SSH_COMMAND",
  "GIT_PAGER",
  "GIT_TERMINAL_PROMPT",
  "GIT_EXTERNAL_DIFF",
  "GIT_DIFF_OPTS",
];

function gitEnv() {
  const env = { ...process.env };
  for (const k of GIT_ENV_DROP) delete env[k];
  for (const k of Object.keys(env)) {
    if (/^GIT_CONFIG_KEY_/.test(k) || /^GIT_CONFIG_VALUE_/.test(k)) delete env[k];
    if (/^GIT_TRACE/.test(k)) delete env[k];
    if (env[k] === undefined) delete env[k];
  }
  env.GIT_OPTIONAL_LOCKS = "0";
  env.GIT_CONFIG_NOSYSTEM = "1";
  env.GIT_CONFIG_GLOBAL = "NUL";
  return env;
}

const PYTEST_ENV_KEEP = [
  "PATH",
  "PATHEXT",
  "SystemRoot",
  "SystemDrive",
  "windir",
  "TEMP",
  "TMP",
  "COMSPEC",
  "USERPROFILE",
  "LOCALAPPDATA",
  "APPDATA",
  "NUMBER_OF_PROCESSORS",
  "PROCESSOR_ARCHITECTURE",
];

function pytestEnv() {
  const env = {};
  for (const k of PYTEST_ENV_KEEP) {
    if (process.env[k] !== undefined) env[k] = process.env[k];
  }
  env.PYTHONDONTWRITEBYTECODE = "1";
  env.PYTEST_ADDOPTS = "";
  return env;
}

function execSafe(command, commandArgs, cwd, timeout, env, maxOut = 16000) {
  const r = spawnSync(command, commandArgs, {
    cwd,
    env,
    encoding: "utf8",
    timeout,
    windowsHide: true,
    shell: false,
  });
  const didNotRun = r.status === null || r.status === undefined;
  const code = didNotRun ? -1 : r.status;
  let stderr = r.stderr ?? "";
  if (didNotRun) {
    const why = r.error && (r.error.code || r.error.message);
    if (why) stderr += (stderr ? "\n" : "") + String(why);
  }
  return {
    code,
    stdout: (r.stdout ?? "").slice(0, maxOut),
    stderr: stderr.slice(0, 8000),
  };
}

function resolvePython() {
  for (const cand of PYTHON_CANDIDATES) {
    if (!existsSync(cand)) continue;
    const walk = noReparseWalk(cand);
    if (walk.ok && lstatSync(walk.real).isFile()) return walk.real;
  }
  return null;
}

function validateGitRoot() {
  const walk = noReparseWalk(SELECTED);
  if (!walk.ok) emit(walk.code, "", walk.reason);
  if (!existsSync(path.win32.join(walk.real, ".git"))) {
    emit(4, "", "git repository marker missing");
  }
  const gitWalk = noReparseWalk(GIT);
  if (!gitWalk.ok || !lstatSync(gitWalk.real).isFile()) {
    emit(4, "", "git executable missing or unsafe");
  }
  return { repo: walk.real, gitBin: gitWalk.real };
}

function validateExactRootArg(t) {
  if (badToken(t)) emit(2, "", "refused: malformed path token");
  if (hasDotDotSegment(t)) emit(3, "", "refused: path traversal '..' not permitted");
  const resolved = path.win32.resolve(t);
  if (!ALLOWED_ROOTS.some((r) => normalizeWin(r) === normalizeWin(resolved))) {
    emit(3, "", "refused: path outside authorised repository roots");
  }
}

// ---- Operations -----------------------------------------------------------
if (LIST_ROOTS_FLAG) {
  const line =
    JSON.stringify({ op: "list-roots", allowedRoots: ALLOWED_ROOTS }) + "\n";
  writeSync(1, line);
  process.exit(0);
}

if (!op) {
  emit(2, "", "usage: runner.mjs [--root <allowlisted-repo>] <--list-roots|sha256|git-rev-parse|git-status|git-status-summary|list|pytest-collect|pytest-run|http-get> [arg]");
}

switch (op) {
  case "list-roots": {
    if (args.length !== 0) emit(2, "", "usage: list-roots");
    emit(0, JSON.stringify({ op: "list-roots", allowedRoots: ALLOWED_ROOTS }), "");
    break;
  }
  case "list": {
    if (args.length === 0) {
      emit(
        0,
        JSON.stringify({
          ops: OPS,
          op: "list",
          root: SELECTED,
          allowedRoots: ALLOWED_ROOTS,
          readableDirs: READABLE_DIRS,
          allowlistedFiles: ALLOWLISTED_FILES,
        }),
        "",
      );
    }
    if (args.length !== 1) emit(2, "", "usage: list [dir]");
    const t = args[0];
    if (badToken(t)) emit(2, "", "refused: malformed path token");
    if (hasDotDotSegment(t)) emit(3, "", "refused: path traversal '..' not permitted");
    const resolved = path.win32.resolve(t);
    const inDir = READABLE_DIRS.some((d) => insideOrEqual(d, resolved));
    if (!inDir || isDeniedPath(resolved)) {
      emit(3, "", "refused: directory outside authorised readable roots");
    }
    const walk = noReparseWalk(resolved);
    if (!walk.ok) emit(walk.code, "", walk.reason);
    if (isDeniedPath(walk.real)) emit(3, "", "refused: denied directory path");
    let dirSt;
    try {
      dirSt = lstatSync(walk.real);
    } catch (e) {
      emit(4, "", String(e.code ?? e.message));
    }
    if (!dirSt.isDirectory()) emit(2, "", "refused: not a directory");

    let dirents;
    try {
      dirents = readdirSync(walk.real, { withFileTypes: true });
    } catch (e) {
      emit(4, "", String(e.code ?? e.message));
    }
    dirents.sort((a, b) => a.name.localeCompare(b.name));

    const entries = [];
    let visibleTotal = 0;
    for (const d of dirents) {
      const full = path.win32.join(walk.real, d.name);
      if (isDeniedPath(full) || secretName(d.name)) continue;
      visibleTotal += 1;
      if (entries.length >= MAX_LIST_ENTRIES) continue;
      if (d.isSymbolicLink()) {
        entries.push({ name: d.name, dir: false, reparsePoint: true, bytes: null });
        continue;
      }
      let est;
      try {
        est = lstatSync(full);
      } catch {
        continue;
      }
      if (est.isSymbolicLink()) {
        entries.push({ name: d.name, dir: false, reparsePoint: true, bytes: null });
      } else if (est.isDirectory()) {
        entries.push({ name: d.name, dir: true, bytes: null });
      } else if (est.isFile()) {
        entries.push({ name: d.name, dir: false, bytes: est.size });
      } else {
        entries.push({ name: d.name, dir: false, bytes: null });
      }
    }
    emit(
      0,
      JSON.stringify({
        path: walk.real,
        count: entries.length,
        truncated: visibleTotal > MAX_LIST_ENTRIES,
        entries,
      }),
      "",
    );
    break;
  }

  case "sha256": {
    if (args.length !== 1) emit(2, "", "usage: sha256 <filePath>");
    const t = args[0];
    if (badToken(t)) emit(2, "", "refused: malformed path token");
    if (hasDotDotSegment(t)) emit(3, "", "refused: path traversal '..' not permitted");
    const resolved = path.win32.resolve(t);
    const isAllowFile = ALLOWLISTED_FILES.some((f) => normalizeWin(f) === normalizeWin(resolved));
    const isInReadable = READABLE_DIRS.some((d) => strictlyInside(d, resolved));
    if (!isAllowFile && !isInReadable) {
      emit(3, "", "refused: path outside authorised readable roots");
    }
    if (secretName(path.win32.basename(t)) || secretName(path.win32.basename(resolved)) || isDeniedPath(resolved)) {
      emit(3, "", "refused: secret-bearing or denied path");
    }
    const walk = noReparseWalk(resolved);
    if (!walk.ok) emit(walk.code, "", walk.reason);
    const realIsAllowFile = ALLOWLISTED_FILES.some((f) => normalizeWin(f) === normalizeWin(walk.real));
    const realIsInReadable = READABLE_DIRS.some((d) => strictlyInside(d, walk.real));
    if ((!realIsAllowFile && !realIsInReadable) || isDeniedPath(walk.real) || secretName(path.win32.basename(walk.real))) {
      emit(3, "", "refused: canonical path outside authorised scope");
    }

    let lst;
    try {
      lst = lstatSync(walk.real);
    } catch (e) {
      emit(4, "", String(e.code ?? e.message));
    }
    if (lst.isSymbolicLink()) emit(3, "", "refused: reparse point");
    if (!lst.isFile()) emit(2, "", "refused: not a regular file");
    if (lst.nlink > 1) emit(3, "", "refused: hard-linked file");
    if (lst.size > MAX_BYTES) emit(2, "", "refused: file larger than 32 MiB");

    let fd;
    try {
      fd = openSync(walk.real, constants.O_RDONLY);
      const fst = fstatSync(fd);
      if (!fst.isFile()) emit(2, "", "refused: not a regular file");
      if (fst.nlink > 1) emit(3, "", "refused: hard-linked file");
      if (fst.size > MAX_BYTES) emit(2, "", "refused: file larger than 32 MiB");

      const afterWalk = noReparseWalk(walk.real);
      if (!afterWalk.ok) emit(afterWalk.code, "", afterWalk.reason);
      const lstAfter = lstatSync(walk.real);
      if (lstAfter.isSymbolicLink() || lstAfter.dev !== fst.dev || lstAfter.ino !== fst.ino) {
        emit(3, "", "refused: path changed after verification");
      }

      const hash = createHash("sha256");
      const chunk = Buffer.allocUnsafe(READ_CHUNK_BYTES);
      let totalBytes = 0;
      for (;;) {
        const n = readSync(fd, chunk, 0, chunk.length, null);
        if (n === 0) break;
        totalBytes += n;
        if (totalBytes > MAX_BYTES) {
          emit(2, "", "refused: file exceeded 32 MiB while reading");
        }
        hash.update(chunk.subarray(0, n));
      }
      emit(0, JSON.stringify({ path: walk.real, bytes: totalBytes, sha256: hash.digest("hex") }), "");
    } catch (e) {
      emit(4, "", String(e.code ?? e.message));
    } finally {
      if (fd !== undefined) {
        try {
          closeSync(fd);
        } catch {
          /* ignore */
        }
      }
    }
    break;
  }

  case "git-rev-parse": {
    if (args.length > 1) emit(2, "", "usage: git-rev-parse [HEAD|ROOT]");
    if (args.length === 1 && args[0] !== "HEAD") {
      validateExactRootArg(args[0]);
    }
    const { repo, gitBin } = validateGitRoot();
    const res = execSafe(
      gitBin,
      [
        "-C",
        repo,
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.hooksPath=NUL",
        "--no-pager",
        "--no-optional-locks",
        "rev-parse",
        "HEAD",
      ],
      repo,
      GIT_TIMEOUT_MS,
      gitEnv(),
    );
    emit(res.code, res.stdout, res.stderr);
    break;
  }

  case "git-status": {
    if (args.length > 1) emit(2, "", "usage: git-status [ROOT]");
    if (args.length === 1) validateExactRootArg(args[0]);
    const { repo, gitBin } = validateGitRoot();
    const res = execSafe(
      gitBin,
      [
        "-C",
        repo,
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.hooksPath=NUL",
        "--no-pager",
        "--no-optional-locks",
        "status",
        "--short",
      ],
      repo,
      GIT_TIMEOUT_MS,
      gitEnv(),
    );
    emit(res.code, res.stdout, res.stderr);
    break;
  }

  case "git-status-summary": {
    if (args.length > 1) emit(2, "", "usage: git-status-summary [ROOT]");
    if (args.length === 1) validateExactRootArg(args[0]);
    const { repo, gitBin } = validateGitRoot();
    const env = gitEnv();
    const baseFlags = [
      "-C",
      repo,
      "-c",
      "core.fsmonitor=false",
      "-c",
      "core.hooksPath=NUL",
      "--no-pager",
      "--no-optional-locks",
    ];
    const headRes = execSafe(gitBin, [...baseFlags, "rev-parse", "HEAD"], repo, GIT_TIMEOUT_MS, env);
    if (headRes.code !== 0) emit(headRes.code, headRes.stdout, headRes.stderr);
    const branchRes = execSafe(gitBin, [...baseFlags, "rev-parse", "--abbrev-ref", "HEAD"], repo, GIT_TIMEOUT_MS, env);
    if (branchRes.code !== 0) emit(branchRes.code, branchRes.stdout, branchRes.stderr);
    const stRes = execSafe(gitBin, [...baseFlags, "status", "--porcelain=v1"], repo, GIT_TIMEOUT_MS, env, 1024 * 1024);
    if (stRes.code !== 0) emit(stRes.code, stRes.stdout, stRes.stderr);

    const lines = stRes.stdout.split(/\r?\n/).filter((l) => l.length > 0);
    const counts = {};
    for (const l of lines) {
      const code = l.slice(0, 2).trim() || "??";
      counts[code] = (counts[code] || 0) + 1;
    }
    const maxSample = 50;
    emit(
      0,
      JSON.stringify({
        root: repo,
        branch: branchRes.stdout.trim(),
        head: headRes.stdout.trim(),
        total: lines.length,
        counts,
        paths: lines.slice(0, maxSample),
        truncated: lines.length > maxSample,
      }),
      "",
    );
    break;
  }

  case "pytest-collect":
  case "pytest-run": {
    if (args.length > 1) emit(2, "", "usage: " + op + " [relative-or-canonical-py-under-tests]");
    const testsWalk = noReparseWalk(ROOT_TESTS);
    if (!testsWalk.ok) emit(testsWalk.code, "", testsWalk.reason);
    const rootWalk = noReparseWalk(SELECTED);
    if (!rootWalk.ok) emit(rootWalk.code, "", rootWalk.reason);
    const iniWalk = noReparseWalk(ROOT_PYTEST_INI);
    if (!iniWalk.ok) emit(iniWalk.code, "", iniWalk.reason);

    let target = testsWalk.real;
    if (args.length === 1) {
      const t = args[0];
      if (badToken(t)) emit(2, "", "refused: malformed test path token");
      if (hasDotDotSegment(t)) emit(3, "", "refused: path traversal '..' not permitted");
      // Relative test args are accepted in BOTH shapes: bare filename
      // ("test_x.py" -> resolved against <selected>/tests, the historical
      // contract) and root-relative ("tests/test_x.py" -> resolved against the
      // selected root). Either way the resolved path MUST stay strictly inside
      // <selected>/tests (containment is preserved; nothing else is reachable).
      const fromTests = path.win32.resolve(testsWalk.real, t);
      const fromRoot = path.win32.resolve(rootWalk.real, t);
      const candidate = path.win32.isAbsolute(t)
        ? path.win32.resolve(t)
        : (existsSync(fromTests) ? fromTests : fromRoot);
      if (!strictlyInside(testsWalk.real, candidate)) {
        emit(3, "", "refused: test path outside selected root tests");
      }
      const walk = noReparseWalk(candidate);
      if (!walk.ok) emit(walk.code, "", walk.reason);
      if (!strictlyInside(testsWalk.real, walk.real) || isDeniedPath(walk.real)) {
        emit(3, "", "refused: canonical test path outside selected root tests");
      }
      let lst;
      try {
        lst = lstatSync(walk.real);
      } catch (e) {
        emit(4, "", String(e.code ?? e.message));
      }
      if (!lst.isFile()) emit(2, "", "refused: not a regular file");
      const base = path.win32.basename(walk.real).toLowerCase();
      if (!base.endsWith(".py") || base === "conftest.py") {
        emit(2, "", "refused: not a .py test file");
      }
      target = walk.real;
    }

    const pythonBin = resolvePython();
    if (!pythonBin) emit(4, "", "python interpreter not found");

    mkdirSync(TEMP_OPENCODE_DIR, { recursive: true });
    const tempWalk = noReparseWalk(TEMP_OPENCODE_DIR);
    if (!tempWalk.ok) emit(tempWalk.code, "", tempWalk.reason);
    const basetemp = path.win32.join(tempWalk.real, `runner-pytest-basetemp-${process.pid}-${Date.now()}`);

    const pytestArgs = [
      "-B",
      "-m",
      "pytest",
      "-c",
      iniWalk.real,
      "--rootdir",
      rootWalk.real,
      "--confcutdir",
      testsWalk.real,
      "-p",
      "no:cacheprovider",
      "--basetemp",
      basetemp,
      "-q",
      "--no-header",
    ];
    if (op === "pytest-collect") pytestArgs.push("--collect-only");
    pytestArgs.push(target);

    try {
      const res = execSafe(pythonBin, pytestArgs, testsWalk.real, RUN_TIMEOUT_MS, pytestEnv());
      emit(res.code, res.stdout, res.stderr);
    } finally {
      try {
        rmSync(basetemp, { recursive: true, force: true });
      } catch {
        /* ignore cleanup errors */
      }
    }
    break;
  }

  case "http-get": {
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
    const sessionId = process.env.OPENCODE_SESSION_ID || null;
    // Hash session_id in output to prevent credential leakage (broker treats it as bearer)
    const sessionIdHash = sessionId ? createHash("sha256").update(sessionId).digest("hex").slice(0, 16) : null;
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
          session_id_hash: sessionIdHash,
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
        headers: {
          Accept: "application/json",
          "X-OpenCode-Session-ID": sessionId || "",
          "X-OpenCode-Agent": caller || "",
        },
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

  default:
    emit(1, "", "unknown operation: " + String(op));
}
