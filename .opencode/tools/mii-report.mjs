#!/usr/bin/env node
// Narrow MII intake for read-only OAEP roles: one operation, six percent-encoded fields,
// one fixed destination. No general shell, no path choice, no read access. Self-attesting:
// every report carries the sha256 of this source, so a role cannot forge another role.
// usage: node mii-report.mjs <source> <kind> <location> <message> <reporter> <nonce>
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, openSync, writeSync, closeSync, lstatSync } from "node:fs";
import path from "node:path";

const SELF = readFileSync(new URL(import.meta.url), "utf8");
const SELF_SHA256 = createHash("sha256").update(SELF, "utf8").digest("hex");
const OAEP = "C:\\Users\\rober\\Projects\\oaep-v4-remediation";
const INBOX = path.win32.join(OAEP, "missions", "OAEP-005", "mii-inbox");
const MAX_FIELD = 512;

function emit(code, obj) { process.stdout.write(JSON.stringify(obj) + "\n"); process.exit(code); }

function assertNoReparse(targetPath) {
  let cur = path.resolve(targetPath);
  while (cur !== path.dirname(cur)) {
    try {
      const st = lstatSync(cur);
      if (st.isSymbolicLink()) {
        emit(2, { ok: false, reason: `refused: path segment ${cur} is a symlink or reparse point` });
      }
    } catch (e) {
      if (e.code !== "ENOENT") {
        emit(2, { ok: false, reason: `refused: error inspecting ${cur}: ${e.message}` });
      }
    }
    cur = path.dirname(cur);
  }
}

function decodeField(raw, name) {
  if (typeof raw !== "string") emit(3, { ok: false, reason: `missing ${name}` });
  if (/\s/.test(raw)) emit(2, { ok: false, reason: `refused: whitespace in ${name}; percent-encode it` });
  if (!/^[A-Za-z0-9%._:\/@+\-]+$/.test(raw)) emit(2, { ok: false, reason: `refused: illegal character in ${name}` });
  let out;
  try {
    out = decodeURIComponent(raw);
  } catch {
    emit(2, { ok: false, reason: `refused: bad percent-encoding in ${name}` });
  }
  const maxLen = name === "message" ? 4096 : MAX_FIELD;
  if (out.length < 1 || out.length > maxLen) emit(2, { ok: false, reason: `refused: ${name} length outside 1..${maxLen}` });
  // Strict post-decode sanitization: reject NUL and ASCII control codes (allow \t, \n, \r in message)
  if (name === "message") {
    if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(out)) {
      emit(2, { ok: false, reason: `refused: control characters or NUL in ${name}` });
    }
  } else {
    if (/[\u0000-\u001f\u007f]/.test(out)) {
      emit(2, { ok: false, reason: `refused: control characters or NUL in ${name}` });
    }
  }
  // Safe path / location check: reject traversal sequences
  if (name === "location" && (out.includes("..") || /^[\\\/]{2}/.test(out))) {
    emit(2, { ok: false, reason: `refused: uncanonical directory traversal in location` });
  }
  return out;
}

const argv = process.argv.slice(2);
if (argv.length !== 6) emit(3, { ok: false, reason: "usage: mii-report <source> <kind> <location> <message> <reporter> <nonce>" });

const fields = {
  source: decodeField(argv[0], "source"),
  kind: decodeField(argv[1], "kind"),
  location: decodeField(argv[2], "location"),
  message: decodeField(argv[3], "message"),
  reporter: decodeField(argv[4], "reporter"),
};

if (!/^[a-z0-9_.-]{1,64}$/i.test(fields.source)) emit(2, { ok: false, reason: "refused: source format invalid" });
if (!/^[a-z0-9_.-]{1,64}$/i.test(fields.kind)) emit(2, { ok: false, reason: "refused: kind format invalid" });

const nonce = decodeField(argv[5], "nonce");
if (!/^[A-Za-z0-9-]{6,64}$/.test(nonce)) emit(2, { ok: false, reason: "refused: nonce must be 6-64 [A-Za-z0-9-]" });
if (!/^[a-z-]+:[A-Za-z0-9._-]{3,64}$/.test(fields.reporter)) emit(2, { ok: false, reason: "refused: reporter must be <role>:<session>" });

mkdirSync(INBOX, { recursive: true });
assertNoReparse(INBOX);

const doc = { ...fields, interface: "mii-report.mjs", interface_sha256: SELF_SHA256, nonce, submitted_utc: new Date().toISOString() };
const dest = path.win32.join(INBOX, `${nonce}.json`);

// Atomic exclusive file creation: 'wx' (O_CREAT | O_EXCL) prevents check-then-use TOCTOU race
let fd;
try {
  fd = openSync(dest, "wx");
} catch (err) {
  if (err.code === "EEXIST") {
    emit(2, { ok: false, reason: `refused: report already exists for nonce ${nonce}` });
  }
  emit(3, { ok: false, reason: `failed creating report file: ${err.message}` });
}

try {
  writeSync(fd, JSON.stringify(doc, null, 1), 0, "utf8");
} finally {
  closeSync(fd);
}

emit(0, { ok: true, path: dest, interface_sha256: SELF_SHA256 });
