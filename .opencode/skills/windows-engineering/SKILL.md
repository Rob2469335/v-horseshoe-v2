---
name: Windows engineering
description: PowerShell hazards — encoding, quoting, globbing, exit codes, paths and sandbox limits
---

## Encoding

- `>` and `Out-File` are not UTF-8 by default: PowerShell 5.1 writes UTF-16LE; 7 writes UTF-8 and may add a BOM. Never rely on the default.
- Write UTF-8 without BOM explicitly:
  `.\.venv\Scripts\python.exe -c "open(p,'w',encoding='utf-8',newline='\n').write(s)"`
  or `[IO.File]::WriteAllText($p, $s, (New-Object Text.UTF8Encoding $false))`.
- `Set-Content` appends a trailing newline and writes `\r\n` per line. `WriteAllText` writes the string byte-for-byte. Use `WriteAllText` for LF-only files.
- Use `-Encoding utf8NoBOM` only on PowerShell 7+; it does not exist on 5.1.
- Verify after writing: read the bytes and assert `0xEF 0xBB 0xBF` is absent and `0x0D 0x0A` is absent when LF is required.
- `Get-Content` splits on newlines and drops the original ending — never round-trip a file through it to preserve line endings.

## Quoting and arguments

- Single quotes are literal; double quotes interpolate `$`. Quote every path containing a space.
- PowerShell 5.1 mangles embedded quotes when calling native executables. Use `--%` (stop-parsing) or pass an argument array instead of one string.
- A native command's non-zero exit does **not** throw. Check `$LASTEXITCODE`, not `$?`.

## Globbing and selection

- PowerShell expands wildcards itself for some cmdlets but not for native exes; `git add *.py` and `Get-ChildItem -Filter` behave differently.
- `-Include` only filters when the path is a wildcard or `-Recurse` is present.
- Never use `git add -A` / `git add .` to satisfy a tool; stage explicit paths (repo rule).

## Paths and environment

- `\` is the separator; `/` usually works but normalises unexpectedly in some APIs. Build with `Join-Path`.
- Paths are case-insensitive but case-preserving — a case-only rename needs a two-step move.
- Trailing dots/spaces are stripped by the Win32 layer; long paths need `\\?\`.
- Use `$env:NAME` for env vars; `PATH` joins with `;`, and changing it affects only the current process.

## Execution policy

- A policy blocks script files, not interactive commands: `.ps1` may fail where `-Command` succeeds.
- `-ExecutionPolicy Bypass` is per-invocation only. Never change machine-wide policy for a task.

## Sandbox

- Reads and writes outside the workspace fail with `Permission denied: external_directory` — observed for `~/.config/opencode`. Do not retry the same path; find an in-workspace or approved temp path (`$env:TEMP` under the approved directory) instead.
- Sandbox denial is an external constraint: report it, do not route around it with another API.
