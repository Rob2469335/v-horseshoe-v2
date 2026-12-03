# Restore drill — quarantine

Time: 2026-12-03T23:56:30.732659+00:00
Source: `_oaep-archive/2026-12-03/quarantine/`
Destination (isolated): `restore-drill-20261203-185630/`

| Restored path | Bytes | SHA-256 | Result |
|---|---:|---|---|
| `.opencode/agents/architect.md.before-d234` | 1310 | `760f5959901bd21e` | **OK** |
| `.opencode/scratch/fleet-meta-fix.mjs` | 1141 | `cf96ece0a152fe02` | **OK** |
| `.opencode/scratch/freeze-tests/platform__test__sampling.test.mjs.tap` | 2848 | `a67270c9dec85c62` | **OK** |
| `.temp_fixup3/fetch_urls.bat` | 675 | `c790a909e9943b5a` | **OK** |
| `write_test.py` | 5107 | `1ae163d13d8e97da` | **OK** |

## Scope of this drill
- Reconstructs a 5-file sample (first, quartiles, last) from the archive to a new directory.
- Verifies size and SHA-256 against the source hash recorded before removal.
- `OK` = the archived copy is byte-identical to the source that was removed.
## What it does NOT prove
- Full 581-file recovery; directory structure completeness; permissions/ACLs.
- That the files are usable in their original context.
- Any restoration of tracked files (they live in Git, not the quarantine).