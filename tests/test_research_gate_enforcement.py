"""CI commit scanner — every authored governed commit requires a Gate-Auth footer.

Mirrors the structure, fixtures and _REAL_POPEN approach of
tests/test_agent_sota_enforcement.py (read first). The gate policy is NEW
(effective point = the gate's own landing commit GATE_POLICY_START_COMMIT,
dcee15ff): governed commits authored BEFORE the gate existed are pre-policy
and are listed in KNOWN_LEGACY_VIOLATIONS (84 SHAs) — a pre-policy commit
cannot carry a footer without history rewrite, so it is NOT a violation. That
is correct EFFECTIVE-POINT SEMANTICS, not an exemption mechanism; a NEW
governed commit is never grandfathered. The functional enforcement point is
the REAL repository range GATE_POLICY_START_COMMIT..HEAD — EXCLUSIVE
(:func:`test_gate_real_repo_range`), mirroring the SOTA sibling's real-range
scan (``run_scanner_on_repo(os.getcwd(), POLICY_START_COMMIT, "HEAD")``): the
policy binds governed commits authored AFTER the policy's creator dcee15ff,
and the creator itself is pre-policy by construction — its footer cited the
round-7 demonstration journal at tools/opencode-maint/research_gate/evidence/
research-gate-r7/gate/journal.jsonl, and 2c33877e (FIX, correct) removed that
legacy-UNKEYED demo journal after round 10 keyed the chain, so the creator's
footer cannot verify at HEAD and cannot be amended without a history rewrite.
This is the same effective-point pattern the SOTA scanner uses for
POLICY_START_COMMIT; an owner may later choose to audit dcee15ff retroactively
(requires a history rewrite or a documented waiver) — that decision is out of
scope for this test. Synthetic-tmp-repo coverage
alone would leave the policy silent on the actual repository. Merges are
exempt from carrying their own footer but can never hide a non-compliant
authored commit
(:func:`run_gate_scanner_on_repo` uses ``--no-merges``, exactly like the SOTA
scanner).

Beyond footer PRESENCE the scanner is fail-closed on footer TRUTHFULNESS at HEAD:
(a) a Gate-Auth footer that references a journal path which does not exist at
HEAD, or whose :func:`verify_chain` fails (tampered/rewritten journal), FAILS;
(b) a footer that cites an evidence artifact whose sha256 at HEAD does not match
the sha256 recorded in that journal FAILS (stale/mismatched evidence).

Scope honesty: the footer + journal are the persistence/CI layer. The footer
alone cannot prevent runtime bypass — the runtime enforcement is the machine's
own EXECUTING-requires-AUTHORIZED check (see the research_gate module docstring).
This scanner applies to EVERY authored governed commit regardless of author:
there is no author-based exemption branch ("orchestrator" included).
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

# The gate policy's effective point is the gate's OWN landing commit, NOT the
# SOTA policy start: the SOTA scanner's range constant is deliberately not
# imported/reused here. Verified via `git log -1 --format=%H dcee15ff`.
# Effective-point semantics (orchestrator decision, documented): the policy
# binds governed commits authored AFTER dcee15ff; dcee15ff itself (the policy
# CREATOR) is pre-policy by construction and is the EXCLUSIVE start of the
# real-range scan — exactly like POLICY_START_COMMIT in the SOTA scanner.
GATE_POLICY_START_COMMIT = "dcee15ff51d0173e30a66b652213d17ce2d8f40d"

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "tools" / "opencode-maint")
)
from research_gate.research_gate import (  # noqa: E402
    _GATE_KEY_ENV,
    _set_gate_key,
    mint_token,
    verify_chain,
)

GATE_KEY = "research-gate-enforcement-key"


@pytest.fixture(autouse=True)
def _gate_key_fixture(monkeypatch):
    """The gate is KEYED: the synthetic journals/tokens in this file need the
    key in-process (transition + verify_chain), exactly like the product."""
    monkeypatch.setenv(_GATE_KEY_ENV, GATE_KEY)
    _set_gate_key(GATE_KEY)
    yield
    _set_gate_key(None)

# The governed-prefix grammar, single-sourced here. Case-insensitive
# enforcement is the scanner's git log grep (--regexp-ignore-case, RT round 10):
# a lowercased 'arch(api):' subject must be scanned exactly like 'ARCH(api):',
# so casing can never dodge the footer requirement. (RT round 10c: the unused
# Python-level case-insensitive matcher _GOVERNED_PREFIX_MATCH_CI was REMOVED —
# git's --regexp-ignore-case is the single enforcement point and a second,
# divergent matcher could only create a false-exemption surface.)
GOVERNED_PREFIX_RE = r"^(ARCH|INFRA|API|DOMAIN|SERVICE)(\([a-z0-9_-]+\))?:"
# The CANONICAL (case-sensitive) form: only commits matching THIS were governed
# when the policy started, i.e. ONLY they may be grandfathered in the legacy
# set. A commit that matches only case-insensitively (e.g. 'arch(api):') is a
# NEW governed form and can never be both legacy-exempt and footer-free
# (structural assert below).
_GOVERNED_PREFIX_MATCH_CS = re.compile(GOVERNED_PREFIX_RE)

# The 84 governed commits in POLICY_START_COMMIT..HEAD that predate the
# Gate-Auth policy (verified via `git log --no-merges --grep`). These are the
# same commits scanned for SOTA-Basis; they were authored BEFORE this gate
# existed, so they are grandfathered. NEW governed commits are never exempt.
KNOWN_LEGACY_VIOLATIONS = {
    "d93cebf2d58451dbd38b951acc712d1a96451d7d",
    "9c57a21637d6f443f954840fa399f9d4a9b6ef36",
    "04d592537f9d6765a0fc0367a6ba132af3961989",
    "5aa7a1e8838fd99bb3c0817e9e1a4682f7798f83",
    "495da63ec5c4d8a3b439a5cbc348c693c93275d3",
    "fe8771cc14b0530384451924990341b18dfdc4f2",
    "11ff9c3c33cd7595df6ae9f0f2ee6e011c92bae6",
    "d623df30deba9cfd1565e6b5e06c580fab6ca4eb",
    "60f05c9475027b6bbdbec10765c55f1345b81818",
    "c34e7bd7112e150bcca7e28213e7592e8cf338b0",
    "908d28eb48a8ed5bd0bf2b647248107a119dcc87",
    "1a6decd539e352a04be744aa7b981538cb04a7d5",
    "e84b237fe1334cec8961853ebb4e798e6f57c447",
    "8f9c03acf5c231097178a4be8f420cbc9a2c7b35",
    "3ea1137a566c12c2b77efa45132d0a77443c766b",
    "60203327acb0a22dab648f76907025bdeb42bd08",
    "8ecc01ee466ae44e20f7f1021f700c91fd4ec48c",
    "e9bbd0740bd8d57a2459bd680126e81bd7f03eb5",
    "de7215e7fffb9f4c8b20eb5e53dd98f4f38e0000",
    "fd67b60e40923c0d97f6faafd0d1af17e82c6cf0",
    "75eceee2717efca248505efa936654afe13361f4",
    "455c66abe8ba564f7d5a536700770a218556de31",
    "eb9d6c65d18f51a61181a44053b780801c120a1b",
    "716332364479b49a0adeeec4e876e3230712b5cc",
    "c2bfa85655b8ced357500a6427c27c657c7a7c0e",
    "0c47ecc4798dc7b1f6548de289aaf4d3eac4513d",
    "15f6b48fd2b6b13105ee883b272567f4f40d5f7c",
    "710d8fb28f4ec171ff78fa73166ed5306a5543c7",
    "3fc9baebd8eaa96370757dbffc343e9923fec798",
    "81897f552515552890f0f7e0c08ef29d84b91b7f",
    "26dd42880299737c47c3a4e86e19c09e3bd68e04",
    "cdcc4e71a29a2d6a929223d73e7b2f3b212abe8e",
    "405c4b32f74114123045448816e674e3db580bcd",
    "0890a729f5854e955acff4855a1a451aa23c8433",
    "362f84c7f98eac784ca10329da60a553e5c2e41a",
    "c0a1c22c5aa8526629b04474da0943f312f1d563",
    "8cfcdf3e0e3392317c12b973c2a19e84ed63bc15",
    "4cb27163201ae3af3f28e8589de801fa3b75a28c",
    "8bd3f4e8a431a0a56f27e1f9ad05a1058d625c88",
    "83db44916988b3b6b298782ac9db7ade6dcf9012",
    "6bf8ff030c911e9de25f7105db94c99878a7e65f",
    "4fc2a6792929fa3c547d29bda0f16f50787374e3",
    "173fcffc964abf85aac3e31e096aae5fbdc8ddaf",
    "f5e1db5376ad108eb65170da6ceaa8cd9d67c8bd",
    "27bb00f4dd6ddae472199bfffa357c30617f5196",
    "bc033705ef6b90b198760c9d2523afe1c290995c",
    "aab2fc0917911f898b907fd5a8a97fd8b5bab5bd",
    "bbdc50ba90b9ea83d10d2865894ea8842ea7a381",
    "e9fa5b11b76331b2e2dc5ff91f4bf138ce13300b",
    "e653fbab8a6f40fb17c5aeb4846ff47b6e3b8f22",
    "445ad4351555317c582f8c7e23451a62fa1376cd",
    "be0626495de61392722320dbeb704daea7ce8569",
    "9cabbf41775d00995ef076b0520556c0790b6342",
    "ec6294eef5c7354692c563f58a5fb6aec2a9f941",
    "c871bd712e55b323a7c915b71ec2171503c7c974",
    "3a726afff8df24554cfa7bfb44569e3accf32760",
    "5704b5770bf399093d96e07bea9a0609a4ffce25",
    "4b26abc56f2ef0594a89cbead74f2b4998aa2af4",
    "365a2da02b9755490a2fd932931cd8791a23d5f6",
    "77fd4cf4637ed510890129c78e27d28e009ee994",
    "8365f06e0420195751a58099a750c97205eeed83",
    "38641846e67f1a208c7efc22a146e4459461dab4",
    "d5e7dd74c6ddf1f051b239e793dd8d1ea63c4fdb",
    "f2604e090a7e52ba08211efdc47fa99e803c0037",
    "b84faae38cca6574a4de90520d8afd073142000b",
    "972d6ae02b7eb25307956bcb73edb5f37593d5c3",
    "db32025327875dda8d088e1d2079bf15f69eb35e",
    "77c083d5fe6ce6b50bdd955d56669835ec5def4b",
    "04ae5feb882b3d47ca1c3d103197a9af056acaf7",
    "46834d677a4025f5c7f87ac45b82318edf363ff7",
    "e11a435b07ed8c15a5220216fab307f592786393",
    "225a508a5cda66a483164877774d4a26f5e25a88",
    "cc92133c83069894c925bd16c64d900872a8d5ff",
    "48108b9961f72bdd0e6bb989f4376481d2192938",
    "852190be3ec206138ae40fc5ac8d293cd88b6128",
    "2ced72896520a98d78c0349b2d760635cb122c97",
    "324db2adee96aeaf114afd8d579d926a563d3d6c",
    "f4826f7835671a086a14a6f5957c33103156fc50",
    "2e830667fe02d4dbd66254466528f385ad9720b3",
    "3c0f7390fb05684bed2fafaf2ee6826d95d5e0d8",
    "0dd119eea7092ba2b18958a793ca4d538c78efd2",
    "c4fe0a8704913187396dea3a38f9d2dc8c169ffa",
    "b6df0171cc8210cfbfe9664e1e215d9f7eac2302",
    "f287a472502fc88bc4dec6ab57a24d8f3190ad14",
}


# --------------------------------------------------------------------------
# footer parsing
# --------------------------------------------------------------------------
def parse_gate_auth(message: str):
    """Return (ok, journal_rel, [evidence_rel, ...]) for a ``Gate-Auth:`` footer.

    The footer value is whitespace-separated: the FIRST token is the journal
    path (relative to the repo root), the REMAINING tokens are evidence artifact
    paths cited by that journal. Exactly one ``Gate-Auth:`` line is required and
    at least one token (the journal) must be present.
    """
    lines = message.splitlines()
    auth_lines = [ln for ln in lines if ln.startswith("Gate-Auth:")]
    if not auth_lines:
        return False, None, []
    if len(auth_lines) > 1:
        return False, None, []
    value = auth_lines[0][len("Gate-Auth:"):].strip()
    tokens = value.split()
    if not tokens:
        return False, None, []
    return True, tokens[0], tokens[1:]


# --------------------------------------------------------------------------
# scanner
# --------------------------------------------------------------------------
def _journal_sha256_map(journal_path):
    """Map evidence path -> recorded sha256 from a (verified) journal's records."""
    import json

    journal_path = Path(journal_path)
    ok, errors = verify_chain(journal_path)
    if not ok:
        raise AssertionError(f"Gate-Auth journal fails verify_chain: {errors}")
    mappings = {}
    for line in journal_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        for entry in record.get("evidence") or []:
            mappings.setdefault(entry["path"], entry["sha256"])
    return mappings


def _verify_footer_at_head(repo_dir, journal_rel, evidence_tokens):
    """(a)/(b): journal exists + verifies; cited evidence sha matches at HEAD."""
    repo = os.path.abspath(repo_dir)
    journal = os.path.join(repo, journal_rel)
    if not os.path.isfile(journal):
        pytest.fail(f"Gate-Auth journal does not exist at working tree: {journal_rel}")
    try:
        mappings = _journal_sha256_map(journal)
    except AssertionError as exc:
        pytest.fail(f"Gate-Auth journal invalid: {exc}")
    if not evidence_tokens:
        return
    for token in evidence_tokens:
        path = os.path.join(repo, token)
        if not os.path.isfile(path):
            pytest.fail(f"Gate-Auth cited evidence missing at HEAD: {token}")
        import hashlib

        actual = hashlib.sha256(open(path, "rb").read()).hexdigest()
        expected = mappings.get(os.path.abspath(path))
        if expected is None:
            expected = mappings.get(token)
        if expected != actual:
            pytest.fail(
                f"Gate-Auth evidence sha mismatch at HEAD for {token}: "
                f"journal recorded {expected}, working tree {actual}"
            )


def run_gate_scanner_on_repo(repo_dir, start_commit, end_commit,
                             legacy_exemptions=None):
    """Fail unless every authored governed commit has a truthful Gate-Auth footer."""
    if legacy_exemptions is None:
        legacy_exemptions = KNOWN_LEGACY_VIOLATIONS

    try:
        subprocess.run(
            ["git", "rev-parse", "--verify", f"{start_commit}^{{commit}}"],
            check=True, capture_output=True, text=True, cwd=repo_dir,
        )
    except subprocess.CalledProcessError:
        pytest.fail(f"Policy start commit {start_commit} is not in the local Git history.")

    try:
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", start_commit, end_commit],
            check=True, capture_output=True, text=True, cwd=repo_dir,
        )
    except subprocess.CalledProcessError:
        pytest.fail(
            f"Policy start commit {start_commit} exists but is not an ancestor of {end_commit}."
        )

    result = subprocess.run(
        [
            "git", "log", f"{start_commit}..{end_commit}",
            # same rule as the SOTA scanner: the merge commit itself never needs
            # to carry the footer, but authored governed commits reachable
            # through a merge still appear here and remain subject to it.
            "--no-merges",
            "--extended-regexp",
            # RT round 10: the governed-prefix grep is CASE-INSENSITIVE, so
            # 'arch(api):' cannot dodge the footer by casing. The grammar is
            # single-sourced from GOVERNED_PREFIX_RE (round 10c).
            "--regexp-ignore-case",
            f"--grep={GOVERNED_PREFIX_RE}",
            "--format=%H%n%B%n---COMMIT_SEP---",
        ],
        capture_output=True, text=True, check=True, cwd=repo_dir,
    )

    output = result.stdout.strip()
    if not output:
        return
    for commit_block in output.split("---COMMIT_SEP---"):
        commit_block = commit_block.strip()
        if not commit_block:
            continue
        lines = commit_block.splitlines()
        sha = lines[0]
        message = "\n".join(lines[1:])
        if sha in legacy_exemptions:
            # Structural assert (RT round 10): a commit may not be BOTH
            # legacy-exempt AND carry a NEW governed prefix. Only the CANONICAL
            # uppercase form was governed at policy creation, so only those
            # commits exist in KNOWN_LEGACY_VIOLATIONS; a lowercased governed
            # subject (matched only case-insensitively) can only have been
            # slipped in as a NEW commit and must carry a footer like any other.
            if not _GOVERNED_PREFIX_MATCH_CS.match(message):
                pytest.fail(
                    f"Commit {sha} is legacy-exempt but carries a new-case "
                    "governed prefix (would dodge the Gate-Auth footer); "
                    "lowercased governed commits can never be grandfathered."
                )
            continue
        ok, journal_rel, evidence_tokens = parse_gate_auth(message)
        if not ok:
            pytest.fail(
                f"Commit {sha} has a missing or malformed 'Gate-Auth:' footer. "
                "See tests/test_research_gate_enforcement.py."
            )
        _verify_footer_at_head(repo_dir, journal_rel, evidence_tokens)


def test_gate_commits_have_gate_auth(tmp_path):
    """KEYED contract (round-10): a committed governed commit's Gate-Auth
    footer must cite a mission journal that exists at HEAD and whose chain
    verifies under SWARM_GATE_KEY, with the cited evidence sha matching the
    artifact at HEAD. SELF-CONTAINED: the journal is minted in-process through
    the research_gate API (transition + keyed mint_token) — the round-7
    committed demo journal (legacy, UNKEYED) was removed, and verify_chain
    now (correctly) refuses legacy-unkeyed records. The REAL scanner path
    (run_gate_scanner_on_repo over committed governed commits) is unchanged;
    only the journal fixture is rebuilt keyed.
    """
    import hashlib
    import json
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    # REAL tracked evidence artifact: the gate module itself, present at HEAD.
    real_evidence = pathlib.Path(
        __file__).resolve().parents[1] / "tools" / "opencode-maint" / \
        "research_gate" / "research_gate.py"
    assert real_evidence.is_file(), f"evidence artifact missing: {real_evidence}"

    repo = pathlib.Path(tmp_path) / "keyed-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        _make_valid_gate_journal(repo, evidence_artifact=real_evidence)
        _sync_git(repo, "add", ".gate", "evidence", "tracked.txt")
        _sync_git(repo, "commit", "-m",
                  "seed keyed gate journal + evidence")
        base = _rev(repo, "HEAD~1")

        journal = repo / ".gate" / "journal.jsonl"
        footer = (
            f"Gate-Auth: .gate/journal.jsonl {real_evidence}\n"
            "SOTA-Basis: None\nJustification: keyed fixture commit"
        )

        # (a) the cited journal exists at HEAD and its chain verifies (keyed)
        assert journal.is_file(), "keyed journal must exist at HEAD"
        ok, errors = verify_chain(journal)
        assert ok, f"keyed journal must verify: {errors}"

        # (b) the journal's recorded sha for the REAL tracked artifact equals
        # the artifact's sha at HEAD (same file at transition time and now)
        recorded = _journal_sha256_map(journal)
        at_head = hashlib.sha256(real_evidence.read_bytes()).hexdigest()
        assert recorded[os.path.abspath(str(real_evidence))] == at_head, (
            "gate journal evidence sha must match the artifact at HEAD"
        )

        # REAL scanner path: governed commit with a truthful footer passes
        _commit(repo, "ARCH: keyed governed commit with authentic footer",
                footer, "k1")
        run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                 legacy_exemptions=set())

        # (c) a tampered journal (chain broken) FAILS the scanner
        lines = journal.read_text(encoding="utf-8").splitlines()
        first = json.loads(lines[0])
        first["actor"] = "evil"
        lines[0] = json.dumps(first)
        journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
        _sync_git(repo, "add", ".gate")
        _commit(repo, "ARCH: footer cites a tampered keyed journal", footer, "k2")
        with pytest.raises(Failed, match="verify_chain"):
            run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                     legacy_exemptions=set())


def test_gate_real_repo_range():
    """REAL-repository enforcement: the Gate-Auth policy scans the ACTUAL
    committed range GATE_POLICY_START_COMMIT..HEAD — exclusive of dcee15ff
    (synthetic-tmp-repo-only coverage would leave the policy non-functional
    for the real repository).

    Effective-point semantics (orchestrator decision, documented): the policy
    binds governed commits authored AFTER dcee15ff, the policy's own creator.
    dcee15ff is pre-policy BY CONSTRUCTION — it cannot be amended without a
    history rewrite, and its round-7 footer's demonstration journal was
    legitimately removed by 2c33877e (FIX, correct) after round 10 keyed the
    chain. It is therefore the EXCLUSIVE range start, identically to how the
    SOTA scanner's POLICY_START_COMMIT is the exclusive start of its real
    range. No exemption is added (dcee15ff is NOT in KNOWN_LEGACY_VIOLATIONS)
    and _verify_footer_at_head is NOT relaxed: this is a policy-boundary
    definition, not a grandfathering mechanism. An owner may later choose to
    audit dcee15ff retroactively (history rewrite or documented waiver) — out
    of scope here.

    CURRENT STATE at HEAD 43ddbc40 (empirically re-verified below with the
    exact same grep the scanner uses): the in-range governed authored set over
    ``dcee15ff..HEAD --no-merges`` is EMPTY — every post-dcee15ff commit
    (391fc557, c268d8cb, d7dab70f, e1b6573b, 2d9b7a7d, b2b52f0e, 5d976c63,
    2c33877e, 131fffbe, 43ddbc40) is FIX:-prefixed. The test is therefore
    ARMED but vacuous-now: the scanner below still FAILS any governed commit
    that appears after dcee15ff without a truthful footer, because it is the
    exact enforcement path exercised by the synthetic suites.
    """
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN

    # EXCLUSIVE effective-point start: `dcee15ff..HEAD --no-merges` scans
    # authored governed commits after the policy's creator; dcee15ff itself is
    # not in the scanned set (git range A..B excludes commits reachable from A,
    # A included). Structural guard: the policy CREATOR must never be scanned —
    # if a future edit reverts to inclusive `start^` semantics, dcee15ff shows
    # up here and the assertion fires instead of the scanner silently judging it.
    start = GATE_POLICY_START_COMMIT
    with patch("subprocess.Popen", new=_REAL_POPEN):
        # Structural guard runs inside the REAL-Popen patch, like the scanner.
        enum = subprocess.run(
            [
                "git", "log", f"{start}..HEAD", "--no-merges",
                "--extended-regexp", "--regexp-ignore-case",
                f"--grep={GOVERNED_PREFIX_RE}", "--format=%H",
            ],
            capture_output=True, text=True, check=True, cwd=os.getcwd(),
        )
        in_range = [ln for ln in enum.stdout.splitlines() if ln.strip()]
        assert GATE_POLICY_START_COMMIT not in in_range, (
            "effective-point violation: the policy creator dcee15ff must be EXCLUDED "
            "from the real-range scan (pre-policy by construction)"
        )

        # The scanner below is the single enforcement point: it runs the exact
        # same grep over `start..HEAD --no-merges` and FAILS any governed
        # commit lacking a truthful footer. With the current empty in-range
        # set the call is trivially green; the moment a governed commit after
        # dcee15ff appears without a footer, this test FAILS (no exemption).
        run_gate_scanner_on_repo(os.getcwd(), start, "HEAD")


# --------------------------------------------------------------------------
# parser unit cases + structural no-exemption assertions
# --------------------------------------------------------------------------
def test_parse_gate_auth_cases():
    cases = [
        ("ARCH: x\nGate-Auth: j/gate/journal.jsonl", (True, "j/gate/journal.jsonl", [])),
        ("ARCH: x\nGate-Auth: journal.jsonl e/one.md e/two.txt",
         (True, "journal.jsonl", ["e/one.md", "e/two.txt"])),
        ("ARCH: x\nGate-Auth:", (False, None, [])),
        ("ARCH: x\nGate-Auth:   ", (False, None, [])),
        ("ARCH: x", (False, None, [])),
        ("ARCH: x\nGate-Auth: a\nGate-Auth: b", (False, None, [])),
    ]
    for msg, expected in cases:
        assert parse_gate_auth(msg) == expected, f"failed on:\n{msg}"


def test_scanner_has_no_author_exemption_branch():
    """STRUCTURAL: the scanner source has no author-based skip condition.

    The string 'orchestrator' must not appear as a skip condition, and the git
    log invocation must not filter by author: every authored governed commit is
    scanned regardless of who wrote it.
    """
    import inspect

    src = inspect.getsource(run_gate_scanner_on_repo)
    assert "--author" not in src, "scanner must never filter commits by author"
    assert "orchestrator" not in src, "scanner must never skip orchestrator commits"

    # command construction never references a username
    assert "user.name" not in src
    assert "getpass" not in src and "USERNAME" not in src


def test_orchestrator_authored_governed_commit_still_scanned(tmp_path):
    """BEHAVIORAL: a governed commit authored by 'orchestrator' without a footer
    fails the scanner — there is no author-shaped exemption."""
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "orchestrator-repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=str(repo), check=True, capture_output=True)

    with patch("subprocess.Popen", new=_REAL_POPEN):
        git("init")
        git("config", "user.email", "test@example.com")
        git("config", "user.name", "Test User")
        (repo / "f.txt").write_text("init")
        git("add", "f.txt")
        git("commit", "-m", "init")
        init_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(repo), check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        # authored AS the orchestrator subagent, with a governed prefix but no footer
        (repo / "f.txt").write_text("arch")
        git("commit", "-am", "ARCH: orchestrator authored without Gate-Auth")
        head_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(repo), check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        with pytest.raises(Failed, match="Gate-Auth"):
            run_gate_scanner_on_repo(str(repo), init_sha, head_sha,
                                     legacy_exemptions=set())


# --------------------------------------------------------------------------
# synthetic histories (mirror test_agent_sota_enforcement.py)
# --------------------------------------------------------------------------
GOVERNED_PREFIXES = ("ARCH", "INFRA", "API", "DOMAIN", "SERVICE")
NON_GOVERNED_PREFIXES = ("FIX", "CI", "DOCS")
VALID_GATE_FOOTER = (
    "Gate-Auth: .gate/journal.jsonl evidence/one.md\n"
    "SOTA-Basis: None\nJustification: synthetic scanner test commit"
)
INVALID_FOOTER = "SOTA-Basis: None\nmissing justification"


def _sync_git(repo, *args):
    subprocess.run(["git", *args], cwd=str(repo), check=True, capture_output=True)


def _rev(repo, ref="HEAD"):
    return subprocess.run(
        ["git", "rev-parse", ref], cwd=str(repo), check=True,
        capture_output=True, text=True,
    ).stdout.strip()


def _new_gate_repo(repo):
    repo.mkdir(parents=True, exist_ok=True)
    _sync_git(repo, "init")
    _sync_git(repo, "config", "user.email", "test@example.com")
    _sync_git(repo, "config", "user.name", "Test User")
    (repo / "tracked.txt").write_text("0")
    _sync_git(repo, "add", "tracked.txt")
    _sync_git(repo, "commit", "-m", "init")
    branch = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(repo),
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return _rev(repo), branch


def _make_valid_gate_journal(repo, evidence_artifact=None):
    """Create a trivial but VALID journal + evidence artifact inside the repo.

    The journal is minted through the research_gate API under the KEYED
    contract (SWARM_GATE_KEY is pinned by the module-level autouse fixture),
    so :func:`verify_chain` accepts it. When ``evidence_artifact`` (a real
    tracked file at HEAD, e.g. tools/opencode-maint/research_gate/
    research_gate.py) is given, it is cited as an evidence artifact too, so
    the evidence-sha check runs against a real file rather than a stub only.
    """
    import json

    journal = repo / ".gate" / "journal.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)
    ev = repo / "evidence" / "one.md"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("synthetic-evidence", encoding="utf-8")

    from research_gate.research_gate import (  # noqa: PLC0415
        transition,
        _evidence_entries,
        evidence_hash,
    )

    os.environ["RESEARCH_GATE_JOURNAL"] = str(journal)
    try:
        mission, op = "synthetic", "syn-op"
        ok, rec = transition(mission, op, "MISSION_CREATED")
        assert ok, rec
        preflight = repo / "evidence" / "preflight.json"
        preflight.write_text(json.dumps({
            "ready": True,
            "probes": [{"name": "network", "required": True,
                        "result": "PASS", "evidence": "probe"}],
            "ran_at": "2026-11-29T00:00:00Z",
        }), encoding="utf-8")
        ok, rec = transition(mission, op, "PREFLIGHTED",
                             evidence_paths=[f"{preflight}:preflight"])
        assert ok, rec
        ok, rec = transition(mission, op, "PLAN")
        assert ok, rec
        ok, rec = transition(mission, op, "RESEARCH")
        assert ok, rec
        cited = [str(ev), str(preflight)]
        if evidence_artifact is not None:
            cited.insert(0, str(evidence_artifact))
        entries = _evidence_entries(cited)
        paths = [
            f"{evidence_artifact}:gate" if evidence_artifact is not None
            else None,
            f"{ev}:ev",
            f"{preflight}:preflight",
        ]
        evidence_paths = [p for p in paths if p is not None]
        ok, rec = transition(
            mission, op, "RECONCILED",
            evidence_paths=evidence_paths,
            sota_refs=[("T", "https://example.com")],
        )
        assert ok, rec
        token = repo / ".gate" / "token.json"
        token.write_text(json.dumps(mint_token(
            mission=mission, op=op, scope=op,
            evidence_hash=evidence_hash(entries),
            expires_utc="2099-01-01T00:00:00Z",
        )), encoding="utf-8")
        ok, rec = transition(
            mission, op, "AUTHORIZED",
            evidence_paths=evidence_paths,
            sota_refs=[("T", "https://example.com")],
            token_path=str(token),
        )
        assert ok, rec
    finally:
        del os.environ["RESEARCH_GATE_JOURNAL"]


def _commit(repo, subject, body, token):
    (repo / "tracked.txt").write_text(token)
    message = subject if not body else f"{subject}\n\n{body}"
    _sync_git(repo, "commit", "-am", message)
    return _rev(repo)


def test_scanner_covers_scoped_and_unscoped_governed_prefixes(tmp_path):
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "scoped-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        _make_valid_gate_journal(repo)
        _sync_git(repo, "add", ".gate", "evidence", "tracked.txt")
        _sync_git(repo, "commit", "-m", "seed valid gate journal + evidence")
        base = _rev(repo, "HEAD~1")

        for i, prefix in enumerate(GOVERNED_PREFIXES):
            _commit(repo, f"{prefix}: valid unscoped {i}", VALID_GATE_FOOTER, f"u{i}")
            _commit(repo, f"{prefix}(scope{i}): valid scoped {i}", VALID_GATE_FOOTER, f"s{i}")
        run_gate_scanner_on_repo(str(repo), base, _rev(repo), legacy_exemptions=set())

        head = _rev(repo)
        for prefix in GOVERNED_PREFIXES:
            _commit(repo, f"{prefix}: invalid unscoped", INVALID_FOOTER, f"x{prefix}")
            with pytest.raises(Failed, match="Gate-Auth"):
                run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                         legacy_exemptions=set())
            _sync_git(repo, "reset", "--hard", head)

            _commit(repo, f"{prefix}(scope): invalid scoped", INVALID_FOOTER, f"y{prefix}")
            with pytest.raises(Failed, match="Gate-Auth"):
                run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                         legacy_exemptions=set())
            _sync_git(repo, "reset", "--hard", head)


def test_scanner_ignores_non_governed_prefixes(tmp_path):
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN

    repo = pathlib.Path(tmp_path) / "nongov-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        for i, prefix in enumerate(NON_GOVERNED_PREFIXES):
            _commit(repo, f"{prefix}: no footer required {i}", "", f"n{i}")
        run_gate_scanner_on_repo(str(repo), base, _rev(repo), legacy_exemptions=set())


def test_scanner_merge_cannot_hide_invalid_authored_commit(tmp_path):
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "merge-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, branch = _new_gate_repo(repo)
        _make_valid_gate_journal(repo)
        _sync_git(repo, "add", ".gate", "evidence")
        _sync_git(repo, "commit", "-m", "seed journal")
        base = _rev(repo, "HEAD~1")

        _sync_git(repo, "checkout", "-b", "feature")
        _commit(repo, "ARCH: valid feature commit", VALID_GATE_FOOTER, "fvalid")
        _sync_git(repo, "checkout", branch)
        _sync_git(
            repo, "merge", "--no-ff", "feature", "-m",
            "ARCH: merge feature branch\n\n(merge carries no footer)",
        )
        merge_sha = _rev(repo)
        run_gate_scanner_on_repo(str(repo), base, merge_sha, legacy_exemptions=set())

        # an invalid authored governed commit through a merge is still caught
        _sync_git(repo, "checkout", "-b", "badfeature")
        _commit(repo, "ARCH: invalid feature commit", "", "finvalid")
        _sync_git(repo, "checkout", branch)
        _sync_git(
            repo, "merge", "--no-ff", "badfeature", "-m",
            "ARCH: merge bad feature\n\n(merge carries no footer)",
        )
        merge_bad = _rev(repo)
        with pytest.raises(Failed, match="Gate-Auth"):
            run_gate_scanner_on_repo(str(repo), base, merge_bad,
                                     legacy_exemptions=set())


def test_scanner_fails_on_stale_or_mismatched_evidence_sha(tmp_path):
    """(b) fail-closed breadth: a footer citing an evidence artifact whose sha256
    at HEAD differs from the journal's recorded sha256 FAILS the scanner."""
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "stale-sha"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        _make_valid_gate_journal(repo)
        _sync_git(repo, "add", ".gate", "evidence")
        _sync_git(repo, "commit", "-m", "seed journal + evidence v1")

        # mutate the cited evidence artifact (in the WORKING TREE, i.e. at HEAD
        # of the next commit) without updating the journal's recorded sha
        (repo / "evidence" / "one.md").write_text(
            "STALE-CHANGED-CONTENT", encoding="utf-8")
        _commit(repo, "ARCH: footer cites evidence whose sha changed",
                "Gate-Auth: .gate/journal.jsonl evidence/one.md\n"
                "SOTA-Basis: None\nJustification: stale sha test",
                "stale")
        with pytest.raises(Failed, match="sha mismatch"):
            run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                     legacy_exemptions=set())

        # restore == footer + journal consistent again
        (repo / "evidence" / "one.md").write_text(
            "synthetic-evidence", encoding="utf-8")
        run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                 legacy_exemptions=set())


def test_scanner_fails_on_missing_or_tampered_journal(tmp_path):
    """(a) fail-closed breadth: footer referencing a missing journal path, or a
    journal whose verify_chain fails (tampered/rewritten), FAILS the scanner."""
    import json
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "missing-j"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)

        # footer references a journal that was never created
        _commit(repo, "ARCH: references missing journal",
                "Gate-Auth: .gate/never-created.jsonl evidence/one.md\n"
                "SOTA-Basis: None\nJustification: missing journal test",
                "missing")
        with pytest.raises(Failed, match="does not exist"):
            run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                     legacy_exemptions=set())
        _sync_git(repo, "reset", "--hard", base)

        # footer references a TAMPERED journal (hash chain broken)
        _make_valid_gate_journal(repo)
        journal = repo / ".gate" / "journal.jsonl"
        lines = journal.read_text(encoding="utf-8").splitlines()
        first = json.loads(lines[0])
        first["actor"] = "evil"
        lines[0] = json.dumps(first)
        journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
        _sync_git(repo, "add", ".gate", "evidence")
        _commit(repo, "ARCH: references tampered journal",
                "Gate-Auth: .gate/journal.jsonl evidence/one.md\n"
                "SOTA-Basis: None\nJustification: tampered journal test",
                "tampered")
        with pytest.raises(Failed, match="verify_chain"):
            run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                     legacy_exemptions=set())


def test_legacy_exemption_mechanism_honored(tmp_path):
    """Governed commits in KNOWN_LEGACY_VIOLATIONS pass only because they are
    grandfathered; the same commit fails when the set is empty."""
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "legacy-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        _commit(repo, "ARCH: legacy styled commit without footer", "", "legacy")
        head = _rev(repo)

        with pytest.raises(Failed, match="Gate-Auth"):
            run_gate_scanner_on_repo(str(repo), base, head, legacy_exemptions=set())
        run_gate_scanner_on_repo(str(repo), base, head,
                                 legacy_exemptions={head})


def test_missing_baseline_and_disconnected_baseline(tmp_path):
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "baseline-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        head = _rev(repo)

        with pytest.raises(Failed, match="not in the local Git history"):
            run_gate_scanner_on_repo(str(repo), "deadbeef", head,
                                     legacy_exemptions=set())

        _sync_git(repo, "checkout", "--orphan", "orphan_gate")
        (repo / "tracked.txt").write_text("orphan")
        _sync_git(repo, "commit", "-am", "ARCH: orphan")
        orphan = _rev(repo)
        with pytest.raises(Failed, match="not an ancestor"):
            run_gate_scanner_on_repo(str(repo), head, orphan,
                                     legacy_exemptions=set())


# --------------------------------------------------------------------------
# RT round 10: case-insensitive governed-prefix scanning + no dual exemption
# --------------------------------------------------------------------------


def test_scanner_case_insensitive_governed_prefix_needs_footer(tmp_path):
    """'arch(api):' (lowercased governed prefix) cannot dodge the footer: the
    scanner's grep is case-insensitive, so a footerless lowercased governed
    commit fails and one WITH the footer passes."""
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "ci-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        _make_valid_gate_journal(repo)
        _sync_git(repo, "add", ".gate", "evidence", "tracked.txt")
        _sync_git(repo, "commit", "-m", "seed valid gate journal + evidence")
        base = _rev(repo, "HEAD~1")
        seed_head = _rev(repo)  # the journal-bearing state resets return to

        # footerless lowercased governed subject -> caught
        _commit(repo, "arch(api): lowercased subject without footer", "", "ci1")
        with pytest.raises(Failed, match="Gate-Auth"):
            run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                     legacy_exemptions=set())

        _sync_git(repo, "reset", "--hard", seed_head)
        # with the footer -> passes (the new form is scanned, not exempted)
        _commit(repo, "arch(api): lowercased subject with footer",
                VALID_GATE_FOOTER, "ci2")
        run_gate_scanner_on_repo(str(repo), base, _rev(repo),
                                 legacy_exemptions=set())


def test_legacy_exemption_cannot_cover_new_case_governed_commit(tmp_path):
    """STRUCTURAL: a commit may not be BOTH legacy-exempt AND carry a new-case
    governed prefix. Only the canonical uppercase form was governed at policy
    creation; a lowercased 'arch(api):' commit in the exemption set must fail
    the scanner instead of silently passing."""
    import pathlib
    from unittest.mock import patch

    from tests.conftest import _REAL_POPEN
    from _pytest.outcomes import Failed

    repo = pathlib.Path(tmp_path) / "dual-exempt-gate"
    with patch("subprocess.Popen", new=_REAL_POPEN):
        base, _branch = _new_gate_repo(repo)
        # a real grandfathered-style commit with the CANONICAL uppercase prefix
        # stays exempt (pre-policy governed history)
        _commit(repo, "ARCH: legacy canonical uppercase commit", "", "legit")
        legit_head = _rev(repo)
        run_gate_scanner_on_repo(str(repo), base, legit_head,
                                 legacy_exemptions={legit_head})

        # a NEW-CASE governed commit ('arch(api):') is never grandfathered
        _commit(repo, "arch(api): lowercased governed without footer", "", "bad")
        bad_sha = _rev(repo)
        with pytest.raises(Failed, match="new-case governed prefix"):
            run_gate_scanner_on_repo(str(repo), base, bad_sha,
                                     legacy_exemptions={legit_head, bad_sha})