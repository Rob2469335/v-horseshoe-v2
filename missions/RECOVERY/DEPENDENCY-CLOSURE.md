# Clean-export dependency closure — HEAD 705bfc75d149

Export: `git archive 705bfc75d149e5d0b240a7f6502352190657e673` -> 1773 tracked files.
Startup import results: {"swarm_os.api.routes": "OK", "swarm_os.app.main": "OK"}

| Path | Git state | Phase | SHA-256 |
|---|---|---|---|
| `swarm_os/api/evidence.py` | UNTRACKED | swarm_os.api.routes | `ab59c5137b5741f0` |
| `swarm_os/api/dependencies.py` | MODIFIED_TRACKED | swarm_os.api.routes | `9ac3d41fd02adb12` |
| `swarm_os/api/console_policy.py` | UNTRACKED | swarm_os.api.routes | `a29d26e4259e86cb` |
| `swarm_os/lib/file_acl.py` | UNTRACKED | swarm_os.api.routes | `4025e194c99bd46e` |
| `swarm_os/services/evidence_store.py` | UNTRACKED | swarm_os.api.routes | `3a6404e76519e89a` |
| `swarm_os/api/schemas.py` | MODIFIED_TRACKED | swarm_os.api.routes | `7dcf6207b72ec8f3` |
| `swarm_os/services/control_plane/universal_router.py` | UNTRACKED | request-time/runtime | `ea76b7065caded4b` |

Startup = required for `import swarm_os.app.main` from a clean export.
Request-time = lazy import; absence breaks the endpoint, not startup.
This table is the Group 1 minimum. It does not claim runtime success.