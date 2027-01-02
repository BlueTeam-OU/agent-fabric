#!/usr/bin/env python3
"""tools/fabric/managed_settings.py (agent-fabric ADR-043 rules 1-2) against scratch git repositories and a scratch
prefix, as a non-root login with the test overrides: the render byte-stable with every @ENTRY@ filled; the
template carrying every guard and no convenience, the workspace's moved entries each made a no-op by the managed
file, the workspace holding no entry for the shell seal (session-start.py runs its copy); an install read from the object store, with its MANIFEST, modes, `current` swapped, the managed file and the
boot script written, a second install of the same sha changing nothing and another sha swapping; a planted object
that does not hash to its name refused; the refusals (a sha that is not hex, unknown, not a commit, older than the
template, a non-root caller without the overrides); check's five states; restore. The channel plugin's marketplace
(ADR-043 rules 1 and 3, A 2026-12-08): its three keys rendered, an older template rendering as before; an install
from a synthetic archive the test repository's pin names, its layout, MANIFEST and modes, reuse, the link swapped
and rolled back, one previous version kept; each refusal (size, digest, a link or `..` member, the plugin's
version, the bridge's digest, no --plugin-archive) changing nothing; check's missing, drifted and tampered.
After ADR-045 step D (ADR-043 rule 2, A 2026-12-12): an engine commit with no operator/ tree refused without
--operator-sha (exit 2); with it, the operator repository's files (the clone beside the engine's by default) at
<snapshot>/operator/ of a snapshot named by both shas, which the guards' roots resolve under hook_entry's
environment whatever the session exports; check in force, drifted when either main moves, unreadable when the
operator's ref is not there; a planted operator object and an engine sha as --operator-sha refused; an engine
commit that still carries operator/ installed as before, --operator-sha said and not read.
Ownership cannot be root in a test, so check is handed the expected owner (this uid) and stops its walk up the
marketplace's directories at the scratch directory.
Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from instance_fixtures import (OPERATOR, OPERATOR_GIT, OPERATOR_REF, OperatorAbsent, live, login_home_at,  # noqa: E402
                               own_instance_tree, skip_line, split_fabric)
from git_env import git_env, scrub_process_env  # noqa: E402
own_instance_tree()
scrub_process_env()

ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "runtime", "claude-code", "managed"))
import managed_settings as ms  # noqa: E402
import hook_entry  # noqa: E402
import fabric_settings  # noqa: E402
import roots  # noqa: E402

TOOL = os.path.join(ROOT, "tools", "fabric", "managed_settings.py")
TEMPLATE = os.path.join(ROOT, ms.TEMPLATE)
WORKSPACE = os.path.join(ROOT, "runtime", "claude-code", "workspace", "settings.json")
# Each moved entry stands down only where the installed file names its own guard (review of #451, F13): a file installed
# from an older main lacks a guard added since, and that guard must keep running from the workspace until reinstall.
GATE_HEAD = "[ -x /usr/local/bin/fabric-python ] && grep -qF "


def gate(name: str) -> str:
    return f"{GATE_HEAD}'\"{name}\"' /etc/claude-code/managed-settings.json 2>/dev/null && exit 0; "
# The workspace scripts whose entries moved, and the managed guard each became.
MOVED = {"agent-dispatch-guard.sh": "agent-dispatch-guard", "subagent-clone-guard.sh": "subagent-clone-guard",
         "pipe-status-guard.sh": "pipe-status-guard", "self-kill-guard.py": "self-kill-guard",
         "inbox-pipe-guard.py": "inbox-pipe-guard", "post-review-shape-guard.py": "post-review-shape-guard",
         "job-copy-guard.sh": "job-copy-guard", "plan-hold.sh": "plan-hold", "model-switch-guard.sh": "model-switch-guard"}
CONVENIENCES = ("statusline", "session-start", "tab-title", "model-fallback-note", "gzcoord-inbox")


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], env=git_env(), check=True, capture_output=True,
                          text=True).stdout.strip()


def write(path: str, text: str, mode: int = 0o644) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, mode)


def commit(repo: str, msg: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


# What the live operator's data must put in a snapshot, at its snapshot paths.
OPERATOR_SNAPSHOT_HEADS = ("operator/identities/roles/", "operator/policies/", "operator/routing/",
                           "operator/projects/registry.json", "operator/runtime/hosts/registry.json")


def head_snapshot(engine: str, sha: str, environ: dict | None = None,
                  home: str | None = None) -> tuple[list[tuple[str, str, str]], str]:
    """The entries `install --sha <sha> --operator-sha <op>` reads for an engine commit that keeps no operator/ tree
    (ADR-045 step D), and <op>: the engine's half, and the operator's half from the repository a reader of `engine`
    at `sha` reads (roots.operator_git: AGENT_FABRIC_OPERATOR_GIT, else the login's clone, `home` standing in for
    the login's) at its ref. That repository is live data, so it is reached through live()."""
    og = roots.operator_git(engine, sha, environ, home=home)
    try:
        live(og.git_dir)
    except AssertionError as exc:
        raise AssertionError(f"{exc}; after step D the operator repository is read: {roots.ENV_OPERATOR_GIT}, "
                             f"else the login's clone (roots.operator_clone)") from None
    op_sha = git(og.git_dir, "rev-parse", "--verify", f"{og.ref}^{{commit}}")
    return ms.snapshot_entries(engine, sha) + ms.operator_entries(og.git_dir, op_sha), op_sha


def runner_operator_env(operator: str, operator_git: str | None, operator_ref: str | None,
                        environ: dict) -> dict | None:
    """The environment head_snapshot reads the live operator through, from what the runner exported: `operator`
    (instance_fixtures.OPERATOR, the login's clone unless one was exported), `operator_git` and
    `operator_ref` (AGENT_FABRIC_OPERATOR_GIT, _REF, else None). In roots.operator_git's order: the operator
    repository the runner exported, at its ref when set (the operator repository's CI after step D); else an operator
    tree it exported (that repository at its HEAD); else, with only a ref exported, the login's clone at that ref;
    else None, the login's clone at origin/main. Pure, so a case can hold it to that order."""
    runner = {k: v for k, v in ((roots.ENV_OPERATOR_GIT, operator_git), (roots.ENV_OPERATOR_REF, operator_ref)) if v}
    if operator_git:
        return {**environ, **runner}
    # The login's clone is roots.operator_root()'s own fallback, not a tree the runner exported: it is read at
    # origin/main below, as install reads it, never at whatever its HEAD has checked out.
    if operator != roots.operator_root({}) and os.path.isdir(operator):
        return {**environ, roots.ENV_OPERATOR_GIT: operator, roots.ENV_OPERATOR_REF: "HEAD"}
    return {**environ, **runner} if runner else None


def operator_named_by_runner() -> dict | None:
    """runner_operator_env on what the runner exported. own_instance_tree took all three variables out of this
    process, so they come from instance_fixtures, read at its import, before it did."""
    return runner_operator_env(OPERATOR, OPERATOR_GIT, OPERATOR_REF, dict(os.environ))


def hooks_of(doc: dict):
    for event, groups in doc.get("hooks", {}).items():
        for g in groups:
            for h in g["hooks"]:
                yield event, g.get("matcher"), h


def cli(*args: str, env_extra: dict | None = None, overrides: bool = True) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ms.OVERRIDES}
    env.update(env_extra or {})
    if not overrides:
        for k in ms.OVERRIDES:
            env.pop(k, None)
    return subprocess.run([sys.executable, TOOL, *args], env=env, capture_output=True, text=True, timeout=300)


AROOT = "interweave-9.9.9-test"
CP = f"{AROOT}/claude-plugin"


def plugin_members(version: str, bridge: bytes = b"\x7fELF bridge one\n", readme: bytes = b"readme\n") -> list[tuple]:
    """A release archive's members as the pinned one lays them out: programs at <root>/, the marketplace at
    <root>/claude-plugin/ (name, kind, data, mode)."""
    return [(f"{AROOT}/", "dir", b"", 0o755), (f"{AROOT}/transportctl", "file", b"not the plugin\n", 0o755),
            (f"{CP}/", "dir", b"", 0o755), (f"{CP}/.claude-plugin/", "dir", b"", 0o755),
            (f"{CP}/.claude-plugin/marketplace.json", "file",
             json.dumps({"name": "interweave", "plugins": [{"name": "interweave", "source": "./interweave"}]}).encode(), 0o644),
            (f"{CP}/interweave/", "dir", b"", 0o755),
            (f"{CP}/interweave/.claude-plugin/plugin.json", "file",
             json.dumps({"name": "interweave", "version": version}).encode(), 0o664),
            (f"{CP}/interweave/.mcp.json", "file", b"{}\n", 0o644),
            (f"{CP}/interweave/README.md", "file", readme, 0o600),
            (f"{CP}/interweave/bin/claude-channel", "file", bridge, 0o775)]


def make_archive(path: str, members: list[tuple]) -> tuple[int, str]:
    with tarfile.open(path, "w:gz") as tf:
        for name, kind, data, mode in members:
            ti = tarfile.TarInfo(name)
            ti.mode, ti.mtime = mode, 0
            if kind == "dir":
                ti.type = tarfile.DIRTYPE
                tf.addfile(ti)
            elif kind == "sym":
                ti.type, ti.linkname = tarfile.SYMTYPE, data.decode()
                tf.addfile(ti)
            else:
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
    raw = open(path, "rb").read()
    return len(raw), hashlib.sha256(raw).hexdigest()


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    tpl_text = open(TEMPLATE, encoding="utf-8").read()
    release_text = open(os.path.join(ROOT, ms.RELEASE), encoding="utf-8").read()
    roster_text = open(os.path.join(ROOT, ms.ROSTER), encoding="utf-8").read()
    tpl = json.loads(tpl_text)

    print("managed settings: the render")
    a, b = ms.render(tpl_text, "/p", release_text, roster_text), ms.render(tpl_text, "/p", release_text, roster_text)
    doc = json.loads(a)
    check("byte-stable: two renders are equal, sorted, indented by two, one trailing newline",
          a == b and a == json.dumps(doc, sort_keys=True, indent=2) + "\n" and not a.endswith("\n\n"))
    entry = "/p/managed/current/runtime/claude-code/managed/hook_entry.py"
    managed_hooks = list(hooks_of(doc))
    check("every @ENTRY@ filled: no placeholder left, each hook's args name the entry under the prefix",
          ms.PLACEHOLDER not in a and managed_hooks and all(h["args"][2] == entry for _e, _m, h in managed_hooks),
          a[:400])
    check("the comment is dropped", "_comment" not in doc)
    check("rule 1's keys: allowManagedModsOnly under cc-plugin-sec-default@builtin, disableSideloadFlags",
          doc.get("pluginConfigs", {}).get("cc-plugin-sec-default@builtin", {}).get("options") ==
          {"allowManagedModsOnly": True} and doc.get("disableSideloadFlags") is True)
    # The list replaces Anthropic's for every account on the host: a second pair, or a typo
    # in this one, silently changes which channel any session may register.
    pinned = json.loads(release_text)["channel_plugin"]
    check("rule 1's channel keys: channelsEnabled, and the carrier pin's channel_plugin as the only allowed channel",
          doc.get("channelsEnabled") is True and doc.get("allowedChannelPlugins") == [pinned]
          and pinned == {"plugin": "interweave", "marketplace": "interweave"},
          {k: doc.get(k) for k in ("channelsEnabled", "allowedChannelPlugins")})

    def render_refused(release: str | None, tpl: str = tpl_text, roster: str | None = roster_text) -> str:
        try:
            ms.render(tpl, "/p", release, roster)
        except ms.Failed as e:
            return str(e)
        return ""
    bad = json.loads(release_text)
    check("no pin, or a pin without channel_plugin: the render refuses, never an empty allowlist",
          "names no channel_plugin" in render_refused(None)
          and "names no channel_plugin" in render_refused(json.dumps({k: v for k, v in bad.items() if k != "channel_plugin"})))
    bad["channel_plugin"] = {"plugin": "Inter weave", "marketplace": "interweave"}
    check("a channel_plugin part that is no lower-case name is refused: root writes it for every account",
          "not {plugin, marketplace}" in render_refused(json.dumps(bad)))
    check("the placeholder inside a longer string is refused, not half-filled",
          "whole list item" in render_refused(release_text, tpl_text.replace('["@CHANNEL_PLUGIN@"]', '["x@CHANNEL_PLUGIN@"]')))
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "carrier_names_for_parity", os.path.join(ROOT, "tools", "fabric", "gzcoord", "carrier", "__init__.py"))
    carrier_names = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(carrier_names)
    samples = [{"plugin": "interweave", "marketplace": "interweave"}, {"plugin": "a-1", "marketplace": "b"},
               {"plugin": "interweave", "marketplace": "interweave", "x": "y"}, {"plugin": "-a", "marketplace": "b"},
               {"plugin": "\u00e9", "marketplace": "b"}, {"plugin": "A", "marketplace": "b"}, {"plugin": "", "marketplace": "b"},
               {"plugin": "a"}, {"plugin": 1, "marketplace": "b"}, ["a", "b"], None,
               # a valid first character then a bad one: a widened class or match-for-fullmatch passes these
               {"plugin": "a_b", "marketplace": "b"}, {"plugin": "a.b", "marketplace": "b"},
               {"plugin": "aB", "marketplace": "b"}, {"plugin": "a b", "marketplace": "b"},
               # each bad shape again on the marketplace, behind a valid plugin
               {"plugin": "a", "marketplace": "B"}, {"plugin": "a", "marketplace": "-b"},
               {"plugin": "a", "marketplace": "b_c"}, {"plugin": "a", "marketplace": ""}, {"plugin": "a", "marketplace": 1}]
    # Two checks, because no finite sample list covers the non-ASCII space. The patterns themselves are compared, which
    # catches any change to either character class or flag. The samples, every ASCII code point and one non-ASCII letter
    # first and after a valid first character in each part, and the extra-key samples after them, catch what the
    # pattern cannot show: the calling code (match for fullmatch, an unchecked part, extra keys), on one side alone.
    for ch in [chr(c) for c in range(128)] + ["\u00e9"]:
        for word in (ch, "a" + ch):
            samples += [{"plugin": word, "marketplace": "b"}, {"plugin": "a", "marketplace": word}]
    # Extra keys: a third key shaped like each part's name, an arbitrary one and the empty one, each with a value of every
    # JSON type (string, number, boolean, null, array, object).
    samples += [{"plugin": "a", "marketplace": "b", k: v}
                for k in ("plugin2", "marketplace2", "x", "") for v in ("y", 1, True, None, [], {})]
    check("the two channel_plugin rules are one pattern with one set of flags",
          (ms.PLUGIN_PART.pattern, ms.PLUGIN_PART.flags) == (carrier_names._PLUGIN_PART.pattern, carrier_names._PLUGIN_PART.flags),
          (ms.PLUGIN_PART, carrier_names._PLUGIN_PART))
    parity = []
    with tempfile.TemporaryDirectory() as pd:
        for n, cp in enumerate(samples):
            pin = os.path.join(pd, f"r{n}.json")
            with open(pin, "w", encoding="utf-8") as fh:
                json.dump({"channel_plugin": cp}, fh)
            try:
                root_says = tuple(ms.channel_plugin(open(pin, encoding="utf-8").read()).values())
            except ms.Failed:
                root_says = None
            parity.append((cp, root_says, carrier_names.channel_plugin(pin)))
    check("the carrier package's channel_plugin accepts exactly the pins managed_settings does, with the same pair",
          all(a == b for _cp, a, b in parity) and parity[0][1] == ("interweave", "interweave"),
          [p for p in parity if p[1] != p[2]])
    check("a template without the placeholder (one older than it) renders with no pin",
          render_refused(None, json.dumps({"hooks": {}}), None) == "")

    # The channel plugin from the root-owned marketplace (ADR-043 rules 1 and 3, A 2026-12-08), the keys the read-back
    # operator/docs/live-checks/2026-12-08-channel-plugin-managed-marketplace.md measured.
    from gzcoord.carrier import roster as carrier_roster  # noqa: E402
    from control import gateway  # noqa: E402
    profile = json.loads(roster_text)["profile"]
    check("the marketplace keys: a directory source at <prefix>/marketplace/<marketplace>, the plugin enabled, its two "
          "options the roster's profile and the claude endpoint",
          doc.get("extraKnownMarketplaces") == {"interweave": {"source": {"source": "directory", "path": "/p/marketplace/interweave"}}}
          and doc.get("enabledPlugins") == {"interweave@interweave": True}
          and doc["pluginConfigs"].get("interweave@interweave") == {"options": {"profile": profile, "endpoint": "claude"}}
          and set(doc["pluginConfigs"]) == {"cc-plugin-sec-default@builtin", "interweave@interweave"},
          {k: doc.get(k) for k in ("extraKnownMarketplaces", "enabledPlugins", "pluginConfigs")})
    check("no prependPlugins: a managed list would replace the default order, and the plugin is not a mod",
          "prependPlugins" not in tpl and "prependPlugins" not in doc)
    check("the template's literal endpoint is gzcoord.carrier.roster.CLAUDE_ENDPOINT",
          tpl["pluginConfigs"]["@CHANNEL_PLUGIN_ID@"]["options"]["endpoint"] == carrier_roster.CLAUDE_ENDPOINT)
    check("root's copies: the profile rule is roster.PROFILE_RE, the architectures gateway.ARCHES",
          (ms.PROFILE_NAME.pattern, ms.PROFILE_NAME.flags) == (carrier_roster.PROFILE_RE.pattern, carrier_roster.PROFILE_RE.flags)
          and ms.ARCHES == gateway.ARCHES)
    # The fixtures below write their own builds into a pin; this is the committed one, which root reads on every host.
    real = json.loads(release_text)
    for machine, arch_key in (("x86_64", "x86_64"), ("aarch64", "aarch64")):
        build = real["releases"][real["current"]].get(arch_key)
        if build is None:
            continue
        try:
            got = ms.channel_pin(release_text, machine)
        except ms.Failed as e:
            got = {"refused": str(e)}
        check(f"the committed pin's {arch_key} build passes root's checks, the gh line naming its repository",
              got.get("sha256") == build["sha256"] and got.get("bridge_sha256") == build.get("channel_bridge_sha256")
              and got.get("repo") == "BlueTeam-OU/InterWeave"
              and ms.version_dir(got) == f"interweave-{real['current']}-{build['sha256'][:12]}", got)
    check("the template asks for the marketplace; the comment's mention of a placeholder does not count",
          ms.template_asks_marketplace(tpl_text)
          and not ms.template_asks_marketplace(json.dumps({"_comment": "@MARKETPLACE_PATH@", "hooks": {}})))
    older = json.loads(tpl_text)
    del older["extraKnownMarketplaces"], older["enabledPlugins"], older["pluginConfigs"]["@CHANNEL_PLUGIN_ID@"]
    expect = json.loads(a)
    del expect["extraKnownMarketplaces"], expect["enabledPlugins"], expect["pluginConfigs"]["interweave@interweave"]
    try:
        older_out = ms.render(json.dumps(older), "/p", release_text, None)
    except ms.Failed as e:
        older_out = str(e)
    check("a template older than the marketplace renders as before with no roster, and asks for no marketplace",
          older_out == json.dumps(expect, sort_keys=True, indent=2) + "\n" and not ms.template_asks_marketplace(json.dumps(older)),
          older_out[:300])
    check("the template with the marketplace and no roster: refused, never an empty profile",
          "names no profile" in render_refused(release_text, roster=None))
    check("a roster profile that is no profile name: refused",
          "not a profile name" in render_refused(release_text, roster=json.dumps({"profile": "a b"})))
    check("a whole-string placeholder inside a longer key is refused",
          "whole key" in render_refused(release_text, tpl_text.replace('"@CHANNEL_PLUGIN_ID@": true', '"x@CHANNEL_PLUGIN_ID@": true')))
    check("…and inside a longer string value",
          "whole string" in render_refused(release_text, tpl_text.replace('"@MARKETPLACE_PATH@"', '"@MARKETPLACE_PATH@/x"')))
    check("a placeholder no tree value fills is left nowhere: refused",
          "@NOPE@ left in the rendered file" in render_refused(release_text, tpl_text.replace('"directory"', '"@NOPE@"')))
    clash = json.loads(release_text)
    clash["channel_plugin"] = {"plugin": "cc-plugin-sec-default", "marketplace": "builtin"}
    check("a pin whose plugin id is the built-in guard's: refused, its options never replaced",
          "meets another key" in render_refused(json.dumps(clash)))
    r = cli("render", "--prefix", "/p")
    check("the CLI's render is the module's", r.returncode == 0 and r.stdout == a, r.stderr)

    print("managed settings: the template and the workspace")
    names = {h["args"][3] for _e, _m, h in hooks_of(tpl)}
    check("each hook is exec form: the pinned interpreter by path, -I -S, the entry, one guard name",
          all(h["type"] == "command" and h["command"] == "/usr/local/bin/fabric-python"
              and h["args"][:3] == ["-I", "-S", "@ENTRY@"] and len(h["args"]) == 4 for _e, _m, h in hooks_of(tpl)))
    check("the template's guards are exactly hook_entry's table", names == set(hook_entry.GUARDS),
          names ^ set(hook_entry.GUARDS))
    check("each guard's module is in the tree",
          all(os.path.isfile(os.path.join(ROOT, rel)) for rel, _e, _a in hook_entry.GUARDS.values()))
    check("no convenience in the template: no status line, no Post* event, none of their scripts",
          "statusLine" not in tpl and set(tpl["hooks"]) <= {"SessionStart", "PreToolUse", "PreModelSwitch",
                                                            "UserPromptSubmit", "SessionEnd"}
          and not any(c in json.dumps(tpl["hooks"]) for c in CONVENIENCES))
    check("SessionStart carries only session-seal, the shell seal (ADR-038 rule 9), once and with no matcher",
          [(m, h["args"][3]) for e, m, h in hooks_of(tpl) if e == "SessionStart"] == [(None, "session-seal")],
          [(m, h["args"]) for e, m, h in hooks_of(tpl) if e == "SessionStart"])
    ws = json.load(open(WORKSPACE, encoding="utf-8"))
    moved, gated_wrong, sentinel = [], [], None
    for event, matcher, h in hooks_of(ws):
        script = next((s for s in MOVED if f"/runtime/claude-code/hooks/{s}" in h["command"]), None)
        if script:
            moved.append((event, matcher or "", h["timeout"], MOVED[script]))
            if not h["command"].startswith(gate(MOVED[script])):
                gated_wrong.append(h["command"][:80])
        elif h["command"].startswith(GATE_HEAD):
            gated_wrong.append("a convenience is gated: " + h["command"][:80])
        if event == "SessionStart" and "ADR-043" in h["command"]:
            sentinel = h["command"]
    theirs = sorted((e, m or "", h["timeout"], h["args"][3]) for e, m, h in hooks_of(tpl)
                    if h["args"][3] not in ("review-fence", "session-seal"))
    check("matchers, events and timeouts are the workspace's, guard for guard", sorted(moved) == theirs,
          (sorted(moved), theirs))
    check("every moved workspace entry, and only those, starts with the managed-file test", not gated_wrong,
          gated_wrong)
    check("review-fence is the one new entry: PreToolUse on Bash and the writing tools",
          [(e, m) for e, m, h in hooks_of(tpl) if h["args"][3] == "review-fence"] ==
          [("PreToolUse", "Bash|Write|Edit|MultiEdit|NotebookEdit")])
    # The seal's workspace copy is session-start.py's, not an entry of its own: rendered settings change only on
    # bootstrap and a launcher pull carries code alone, so a new entry would be missing on every account that
    # pulled without bootstrapping (review of #464, F1). That the copy seals is tests/test_session_seal.py's, which runs it.
    seals = [(e, h["command"]) for e, _m, h in hooks_of(ws) if "session-seal" in h["command"]]
    check("no workspace entry names session-seal.py; the seal's workspace copy is session-start.py's",
          not seals, seals)
    check(".claude/settings.json is the workspace template re-rendered",
          open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8").read() == fabric_settings.render(ROOT))

    with tempfile.TemporaryDirectory() as tmp:
        # The gate and the sentinel as the harness runs them (sh -c), with the managed file's path aimed at
        # a scratch one: present, the guard does not run; absent, it runs, and the sentinel speaks.
        flag = os.path.join(tmp, "managed-settings.json")
        fake_root = os.path.join(tmp, "fr")
        write(os.path.join(fake_root, "runtime", "claude-code", "hooks", "pipe-status-guard.sh"),
              f"touch {tmp}/guard-ran\n")
        gated = next(h["command"] for _e, _m, h in hooks_of(ws) if "pipe-status-guard.sh" in h["command"])
        gated = gated.replace("/etc/claude-code/managed-settings.json", flag)
        sentinel_cmd = (sentinel or "").replace("/etc/claude-code/managed-settings.json", flag)
        env = {"PATH": "/usr/bin:/bin", "AGENT_FABRIC_ROOT": fake_root}
        r1 = subprocess.run(["sh", "-c", gated], env=env, capture_output=True, timeout=30)
        r2 = subprocess.run(["sh", "-c", sentinel_cmd], env=env, capture_output=True, text=True, timeout=30)
        ran_absent = os.path.exists(os.path.join(tmp, "guard-ran"))

        def ran_with(managed: str) -> bool:
            write(flag, managed)
            if os.path.exists(os.path.join(tmp, "guard-ran")):
                os.remove(os.path.join(tmp, "guard-ran"))
            subprocess.run(["sh", "-c", gated], env=env, capture_output=True, timeout=30)
            return os.path.exists(os.path.join(tmp, "guard-ran"))

        ran_empty = ran_with("{}")
        ran_other = ran_with('{"hooks":{"PreToolUse":[{"hooks":[{"args":["-I","-S","e","self-kill-guard"]}]}]}}')
        ran_named = ran_with('{"hooks":{"PreToolUse":[{"hooks":[{"args":["-I","-S","e","pipe-status-guard"]}]}]}}')
        r3 = subprocess.run(["sh", "-c", gated], env=env, capture_output=True, timeout=30)
        r4 = subprocess.run(["sh", "-c", sentinel_cmd], env=env, capture_output=True, text=True, timeout=30)
        try:
            said = json.loads(r2.stdout)["hookSpecificOutput"]
        except (ValueError, KeyError):
            said = {}
        check("managed file absent: the workspace guard runs as before", r1.returncode == 0 and ran_absent)
        check("a managed file that names no guard: the workspace guard still runs", ran_empty)
        check("a managed file that names another guard only: this one still runs", ran_other)
        check("a managed file that names this guard: the workspace entry exits 0 at once, the guard not run",
              r3.returncode == 0 and not ran_named)
        check("the sentinel: absent, one SessionStart context line naming ADR-043 and the operator's command",
              r2.returncode == 0 and said.get("hookEventName") == "SessionStart"
              and "ADR-043" in said.get("additionalContext", "") and "sudo fabric-managed install" in said["additionalContext"],
              r2.stdout)
        check("…present, nothing", r4.returncode == 0 and r4.stdout == "", r4.stdout)

        # A gate whose script is not found asks; it never passes in silence. The pipe-status entry was
        # `[ -f "$f" ] && bash "$f"; true` and exited 0 with nothing on a host whose managed file did not run it
        # (gzapi.brand#19 F1, j182). Every PreToolUse entry runs with no fabric root, no HOME and no managed file,
        # so no script is found. plan-hold is no gate: it marks the inbox held and refuses no tool call (only a doorbell turn in a plan), and an ask
        # on every tool call where it is missing would hold the session, not the inbox.
        no_gate = ("plan-hold",)
        for rel in ("runtime/claude-code/workspace/settings.json", ".claude/settings.json"):
            doc = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))
            silent, seen = [], 0
            for event, matcher, h in hooks_of(doc):
                if event != "PreToolUse" or any(f"hooks/{n}." in h["command"] for n in no_gate):
                    continue
                seen += 1
                cmd = h["command"].replace("/etc/claude-code/managed-settings.json", os.path.join(tmp, "no-managed.json"))
                payload = {"tool_name": (matcher or "Bash").split("|")[0], "tool_input": {"command": "ls"}}
                r = subprocess.run(["sh", "-c", cmd], input=json.dumps(payload), env={"PATH": "/usr/bin:/bin"},
                                   capture_output=True, text=True, timeout=30)
                try:
                    said = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]
                except (ValueError, KeyError, TypeError):
                    said = None
                if r.returncode != 0 or said != "ask":
                    silent.append((matcher, h["command"][:120], r.returncode, r.stdout[-120:]))
            check(f"{rel}: every PreToolUse gate whose script is not found asks ({seen} run)", seen >= 7 and not silent,
                  silent)

        # A project's settings rendered before the template had the gate call the forwarder by path, ungated (j549):
        # the forwarder carries the same test. Its managed file and pinned interpreter are aimed at scratch, the
        # interpreter one that marks it ran; alone in scratch a forwarder that checks for its module asks instead.
        fake_py = os.path.join(tmp, "fabric-python")
        write(fake_py, f"#!/bin/sh\ntouch {tmp}/forwarder-ran\n", 0o755)
        stale = {}
        for script, name in MOVED.items():
            if not script.endswith(".sh"):
                continue
            text = open(os.path.join(ROOT, "runtime", "claude-code", "hooks", script), encoding="utf-8").read()
            copy = os.path.join(tmp, "stale", script)
            write(copy, text.replace("/etc/claude-code/managed-settings.json", flag)
                  .replace("/usr/local/bin/fabric-python", fake_py), 0o755)

            def forwarded(managed: str | None) -> bool:
                if managed is None:
                    if os.path.exists(flag):
                        os.remove(flag)
                else:
                    write(flag, managed)
                if os.path.exists(os.path.join(tmp, "forwarder-ran")):
                    os.remove(os.path.join(tmp, "forwarder-ran"))
                r = subprocess.run(["bash", copy], input="{}", env={"PATH": "/usr/bin:/bin"}, capture_output=True,
                                   text=True, timeout=30)
                return r.returncode != 0 or r.stdout != "" or os.path.exists(os.path.join(tmp, "forwarder-ran"))

            other = "self-kill-guard"
            stale[script] = (forwarded(None), forwarded(json.dumps({"x": [other]})),
                             forwarded(json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"args": ["-I", "-S", "e", name]}]}]}})))
        check("every moved forwarder: no managed file, it forwards; one naming only another guard, it forwards",
              all(a and o for a, o, _n in stale.values()) and len(stale) == 6, stale)
        check("every moved forwarder: a managed file naming its guard, it exits 0 at once and nothing runs",
              not any(n for _a, _o, n in stale.values()), stale)

        print("managed settings: install")
        repo = os.path.join(tmp, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        write(os.path.join(repo, "README.md"), "no template yet\n")
        write(os.path.join(repo, "runtime", "claude-code", "hooks", "x.sh"), "#!/bin/sh\n", 0o755)
        old = commit(repo, "before the template")
        # The pinned archive, made here: each pin the repository commits names one of these by size and digest, as
        # runtime/interweave/release.json names the real one (current's build for this architecture).
        arcs = os.path.join(tmp, "archives")
        os.makedirs(arcs)
        current = json.loads(release_text)["current"]
        arch = ms._arch()

        def archive(name: str, members: list[tuple]) -> dict:
            path = os.path.join(arcs, name)
            size, digest = make_archive(path, members)
            bridge = next(d for n, _k, d, _m in members if n.endswith("/bin/claude-channel"))
            return {"path": path, "size": size, "sha256": digest, "bridge": hashlib.sha256(bridge).hexdigest(),
                    "dir": f"interweave-{current}-{digest[:12]}", "members": members}

        def pin_text(arc: dict, **build) -> str:
            d = json.loads(release_text)
            d["releases"][current][arch] = {**d["releases"][current][arch], "name": os.path.basename(arc["path"]),
                                            "size": arc["size"], "sha256": arc["sha256"], "root": AROOT,
                                            "channel_bridge_sha256": arc["bridge"], **build}
            return json.dumps(d, indent=1) + "\n"
        v1 = archive("v1.tar.gz", plugin_members(current))
        v2 = archive("v2.tar.gz", plugin_members(current, readme=b"readme, two\n"))
        v3 = archive("v3.tar.gz", plugin_members(current, readme=b"readme, three\n"))
        write(os.path.join(repo, ms.TEMPLATE), tpl_text)
        write(os.path.join(repo, ms.RELEASE), pin_text(v1))
        write(os.path.join(repo, ms.ROSTER), roster_text)
        shutil.copy(os.path.join(ROOT, ms.ENTRY), os.path.join(repo, ms.ENTRY))
        write(os.path.join(repo, "tools", "fabric", "a.py"), "A = 1\n")
        write(os.path.join(repo, "routing", "r.json"), "{}\n")
        write(os.path.join(repo, "policies", "p.json"), "{}\n")
        write(os.path.join(repo, "projects", "registry.json"), "{}\n")
        write(os.path.join(repo, "identities", "roles", "r.md"), "role\n")
        write(os.path.join(repo, "identities", "other.md"), "not in a snapshot\n")
        write(os.path.join(repo, "docs", "d.md"), "doc\n")
        sha_a = commit(repo, "A")
        write(os.path.join(repo, "docs", "d.md"), "doc, changed\n")
        sha_d = commit(repo, "D: docs only")
        write(os.path.join(repo, "tools", "fabric", "a.py"), "A = 2\n")
        sha_c = commit(repo, "C: a snapshot path")
        write(os.path.join(repo, ms.TEMPLATE), tpl_text.replace('"timeout": 5', '"timeout": 6', 1))
        sha_b = commit(repo, "B: the template")
        write(os.path.join(repo, ms.TEMPLATE), tpl_text)
        write(os.path.join(repo, ms.RELEASE), pin_text(v2))
        sha_m = commit(repo, "M: the pin moves to archive two")
        write(os.path.join(repo, ms.RELEASE), pin_text(v3))
        sha_n = commit(repo, "N: the pin moves to archive three")
        blob = git(repo, "rev-parse", f"{sha_a}:README.md")

        prefix, etc = os.path.join(tmp, "usr", "agent-fabric"), os.path.join(tmp, "etc", "claude-code")
        rcdir = os.path.join(tmp, "rw", "config", "rc.local.d")
        os.makedirs(rcdir)
        rc = os.path.join(rcdir, "agent-fabric-managed.rc")
        managed = os.path.join(prefix, "managed")
        me = os.getuid()
        lines: list[str] = []

        market = os.path.join(prefix, "marketplace")
        mlink = os.path.join(market, "interweave")

        def inst(sha: str, rc_path: str = rc, into: str = prefix, from_repo: str = repo, arc: dict | None = v1) -> list[str]:
            lines.clear()
            ms.install(sha, from_repo, into, etc, rc_path, say=lines.append, plugin_archive=arc and arc["path"])
            return list(lines)

        def state(ref: str, **kw) -> dict:
            return ms.check(repo, ref, prefix, etc, owner=me, top=tmp, **kw)

        def leftovers() -> list[str]:
            return [n for n in os.listdir(market) if n.startswith((".archive-", ".interweave-")) or ".tmp-" in n or ".bad-" in n]

        out = inst(sha_a)
        snap_a = os.path.join(managed, f"fabric-{sha_a}")
        listed = git(repo, "ls-tree", "-r", "--full-tree", sha_a, "--", *ms.SNAPSHOT)
        want_manifest = f"sha {sha_a}\n" + "".join(line.replace(" blob ", " ", 1) + "\n" for line in listed.split("\n"))
        manifest = open(os.path.join(snap_a, ms.MANIFEST), encoding="utf-8").read()
        check("MANIFEST: the sha, then each snapshot file's mode, blob and path as git lists them",
              manifest == want_manifest, (manifest, want_manifest))
        check("only the snapshot paths: identities/roles/ in, identities/other.md, docs/ and README.md out",
              os.path.isfile(os.path.join(snap_a, "identities", "roles", "r.md"))
              and not os.path.exists(os.path.join(snap_a, "identities", "other.md"))
              and not os.path.exists(os.path.join(snap_a, "docs")) and not os.path.exists(os.path.join(snap_a, "README.md")))
        modes = {os.path.relpath(os.path.join(d, n), snap_a): stat.S_IMODE(os.lstat(os.path.join(d, n)).st_mode)
                 for d, _ds, fs in os.walk(snap_a) for n in fs}
        dmodes = {stat.S_IMODE(os.lstat(d).st_mode) for d, _ds, _fs in os.walk(snap_a)}
        check("modes: 0755 where git says 100755, 0644 otherwise, every directory 0755",
              modes["runtime/claude-code/hooks/x.sh"] == 0o755 and modes["tools/fabric/a.py"] == 0o644
              and modes[ms.ENTRY] == 0o644 and dmodes == {0o755}, (modes, dmodes))
        check("current -> fabric-<sha>, by a relative link", os.readlink(os.path.join(managed, "current")) == f"fabric-{sha_a}")
        rendered = ms.render(tpl_text, prefix, pin_text(v1), roster_text)
        check("the managed file and its kept copy are the template rendered for the prefix, 0644",
              open(os.path.join(etc, "managed-settings.json")).read() == rendered
              and open(os.path.join(managed, "managed-settings.json")).read() == rendered
              and stat.S_IMODE(os.stat(os.path.join(etc, "managed-settings.json")).st_mode) == 0o644)
        rc_text = open(rc).read() if os.path.exists(rc) else ""
        check("the boot script, where rc.local.d exists: sh, install -D of the kept copy to /etc",
              rc_text.startswith("#!/bin/sh\n") and
              f"install -D -m 0644 {os.path.join(managed, 'managed-settings.json')} /etc/claude-code/managed-settings.json\n"
              in rc_text, rc_text)
        check("one line per step, the last saying installed", len(out) >= 5 and out[-1].startswith("installed:"), out)

        vdir1 = os.path.join(market, v1["dir"])
        check("the marketplace link: <prefix>/marketplace/interweave -> interweave-<version>-<archive sha256[:12]>, "
              "the path the managed file names",
              os.readlink(mlink) == v1["dir"] and os.path.isdir(vdir1)
              and json.loads(rendered)["extraKnownMarketplaces"]["interweave"]["source"]["path"] == mlink,
              (os.listdir(market), out))
        files = sorted(os.path.relpath(os.path.join(d, n), vdir1) for d, _ds, fs in os.walk(vdir1) for n in fs)
        plugin_files = {n[len(CP) + 1:]: (d, m) for n, k, d, m in v1["members"] if k == "file" and n.startswith(CP + "/")}
        check("exactly the archive's claude-plugin/ files and the MANIFEST: nothing from beside it (transportctl)",
              files == sorted([*plugin_files, ms.MANIFEST]), files)
        fmodes = {f: stat.S_IMODE(os.lstat(os.path.join(vdir1, f)).st_mode) for f in files}
        vdmodes = {stat.S_IMODE(os.lstat(d).st_mode) for d, _ds, _fs in os.walk(vdir1)}
        check("fixed modes: 0755 where the member is executable (0775 in the archive), else 0644 (0664 and 0600 in it); "
              "directories 0755",
              fmodes["interweave/bin/claude-channel"] == 0o755 and fmodes["interweave/.claude-plugin/plugin.json"] == 0o644
              and fmodes["interweave/README.md"] == 0o644 and vdmodes == {0o755}, (fmodes, vdmodes))
        want_mf = f"marketplace interweave {current} {v1['sha256']}\n" + "".join(
            f"{'0755' if m & 0o111 else '0644'} {hashlib.sha256(d).hexdigest()}\t{p}\n"
            for p, (d, m) in sorted(plugin_files.items(), key=lambda kv: kv[0].encode()))
        check("its MANIFEST: the marketplace line, then mode, sha256 and path per file",
              open(os.path.join(vdir1, ms.MANIFEST), encoding="utf-8").read() == want_mf)
        check("the archive's copy removed, nothing half-built left", not leftovers(), os.listdir(market))
        check("the steps said: the archive read against the pin, the tree extracted, the link swapped",
              any(line.startswith(f"read {v1['path']}") for line in out) and any("extracted" in line for line in out)
              and any(line.startswith(f"{mlink} -> ") for line in out), out)
        if os.access(ms.FABRIC_PYTHON, os.X_OK):
            check("compiled by the pinned interpreter: a __pycache__ beside tools/fabric/a.py",
                  any(n.startswith("a.") for n in os.listdir(os.path.join(snap_a, "tools", "fabric", "__pycache__"))))
        ino = os.stat(snap_a).st_ino
        out = inst(sha_a)
        check("a second install of the same sha: the snapshot reused, unchanged", os.stat(snap_a).st_ino == ino
              and any("already in place" in line for line in out), out)
        vino = os.stat(vdir1).st_ino
        out = inst(sha_a, arc=None)
        check("…and with no --plugin-archive: the marketplace in place, its MANIFEST matching, reused",
              os.stat(vdir1).st_ino == vino and os.readlink(mlink) == v1["dir"]
              and any(line.startswith("marketplace ") and "already in place" in line for line in out), out)
        inst(sha_b)
        check("another sha: current swapped, the previous snapshot kept",
              os.readlink(os.path.join(managed, "current")) == f"fabric-{sha_b}" and os.path.isdir(snap_a)
              and open(os.path.join(etc, "managed-settings.json")).read() != rendered)
        inst(sha_c)
        check("a third: the one before the previous removed, the previous kept",
              not os.path.exists(snap_a) and os.path.isdir(os.path.join(managed, f"fabric-{sha_b}"))
              and os.readlink(os.path.join(managed, "current")) == f"fabric-{sha_c}")
        out = inst(sha_c, rc_path=os.path.join(tmp, "no-rw", "x.rc"))
        check("no rc.local.d (not a Qubes AppVM): no boot script", not os.path.exists(os.path.join(tmp, "no-rw")))

        # A failed install leaves the managed file in force running the snapshot it ran (review of #451, F15): the
        # file names hook_entry under `current`, so `current` must not move when the render or the /etc write fails.
        # Simulated in place: install chmods /etc 0755 itself, so a read-only directory would not stand.
        in_force = open(os.path.join(etc, "managed-settings.json")).read()
        kept_before = open(os.path.join(managed, "managed-settings.json")).read()
        real_render, real_write, real_new = ms.render, ms._write_atomic, ms._write_new

        def refuse_render(*_a, **_k):
            raise ms.Failed("the template at that sha is not an object")

        def refuse_etc(path, *a, **k):
            if path == os.path.join(etc, "managed-settings.json"):
                raise OSError(28, "No space left on device")
            return real_write(path, *a, **k)

        def refuse_kept(path, *a, **k):
            # The kept copy, F19: refused before /etc moves, never after it; and
            # refused mid-write, once the file exists, so a leftover shows (#484 F3).
            if os.path.dirname(path) == managed and os.path.basename(path).startswith(".managed-settings.json.tmp-"):
                real_own = ms._own

                def full(*_a, **_k):
                    raise OSError(28, "No space left on device")
                ms._own = full
                try:
                    return real_new(path, *a, **k)
                finally:
                    ms._own = real_own
            return real_new(path, *a, **k)

        real_point = ms._point

        def refuse_point(link, target, root):
            # Refused once its own temporary link exists, so a leftover of _point's shows too (#484 round 2).
            real_own = ms._own

            def full(*_a, **_k):
                raise OSError(28, "No space left on device")
            ms._own = full
            try:
                return real_point(link, target, root)
            finally:
                ms._own = real_own

        for label, patch in (("the render refused", ("render", refuse_render)),
                             ("the /etc write refused", ("_write_atomic", refuse_etc)),
                             ("the kept copy refused", ("_write_new", refuse_kept)),
                             ("the current swap refused", ("_point", refuse_point))):
            setattr(ms, *patch)
            try:
                # M moves the pin to another archive, so the marketplace link would move too.
                inst(sha_m, arc=v2)
                raised = False
            except (ms.Failed, OSError):
                raised = True
            finally:
                ms.render, ms._write_atomic, ms._write_new, ms._point = real_render, real_write, real_new, real_point
            check(f"install fails when {label}: current and the marketplace link still what is in force, /etc and the "
                  "kept copy unchanged",
                  raised and os.readlink(os.path.join(managed, "current")) == f"fabric-{sha_c}"
                  and os.readlink(mlink) == v1["dir"]
                  and open(os.path.join(etc, "managed-settings.json")).read() == in_force
                  and open(os.path.join(managed, "managed-settings.json")).read() == kept_before
                  and not [n for n in os.listdir(managed) if n.startswith((".managed-settings.json.tmp-", ".current-"))]
                  and not leftovers(),
                  (raised, os.readlink(os.path.join(managed, "current")), os.readlink(mlink), lines, leftovers()))

        out = inst(sha_m, arc=v2)
        check("a pin on another archive: the link swapped to its directory, the previous version kept",
              os.readlink(mlink) == v2["dir"] and os.path.isdir(vdir1) and any(f"(was {v1['dir']})" in line for line in out), out)
        inst(sha_n, arc=v3)
        check("a third: the version before the previous removed, the previous kept",
              os.readlink(mlink) == v3["dir"] and os.path.isdir(os.path.join(market, v2["dir"])) and not os.path.exists(vdir1)
              and not leftovers(), os.listdir(market))
        inst(sha_c)
        check("back on the first archive: rebuilt from it, current on C", os.readlink(mlink) == v1["dir"]
              and os.readlink(os.path.join(managed, "current")) == f"fabric-{sha_c}", os.listdir(market))

        print("managed settings: check")
        check("in force at the installed sha", state(sha_c)["state"] == "in force", state(sha_c))
        inst(sha_a)
        st = state(sha_a)
        check("in force at A, naming its snapshot", st["state"] == "in force" and st["snapshot"] == sha_a, st)
        st = state(sha_d)
        check("…and at D, which changes only docs/: a commit elsewhere on main is not drift", st["state"] == "in force", st)
        st = state(sha_c)
        check("drifted at C, a snapshot path changed, naming it", st["state"] == "drifted"
              and any("tools/fabric/a.py" in w for w in st["reasons"]), st)
        st = state(sha_b)
        check("drifted at B, the template changed: the managed file is not its render",
              st["state"] == "drifted" and any("is not the template at" in w for w in st["reasons"]), st)
        st = ms.check(repo, sha_a, os.path.join(tmp, "none"), os.path.join(tmp, "none-etc"), owner=me)
        check("missing: no managed file, no snapshot", st["state"] == "missing"
              and any("is absent" in w for w in st["reasons"]), st)
        st = state(sha_a, fabric_python="/nonexistent/fabric-python")
        check("missing: the pinned interpreter absent", st["state"] == "missing"
              and any("fabric-python is absent" in w for w in st["reasons"]), st)
        st = state(sha_a, jq_dirs=(os.path.join(tmp, "nowhere"),))
        check("missing: no jq", st["state"] == "missing" and any("no jq" in w for w in st["reasons"]), st)
        st = ms.check(repo, sha_a, prefix, etc, owner=me + 1)
        check("tampered: owned by another uid than the expected one", st["state"] == "tampered"
              and any("not %d" % (me + 1) in w for w in st["reasons"]), st)
        victim = os.path.join(snap_a, "tools", "fabric", "a.py")
        with open(victim, "a") as f:
            f.write("EVIL = 1\n")
        st = state(sha_a)
        check("tampered: a snapshot file edited", st["state"] == "tampered"
              and any("a.py: content is not its MANIFEST blob" in w for w in st["reasons"]), st)
        out = inst(sha_a)
        check("…and an install of that sha replaces the altered snapshot", state(sha_a)["state"] == "in force"
              and any("replaced" in line for line in out), out)
        os.chmod(victim, 0o664)
        st = state(sha_a)
        check("tampered: a snapshot file group-writable", st["state"] == "tampered"
              and any("group- or other-writable" in w for w in st["reasons"]), st)
        os.chmod(victim, 0o644)
        write(os.path.join(snap_a, "tools", "fabric", "planted.py"), "x = 1\n")
        st = state(sha_a)
        check("tampered: a file the MANIFEST does not hold", st["state"] == "tampered"
              and any("planted.py: in the snapshot, not in its MANIFEST" in w for w in st["reasons"]), st)
        os.remove(os.path.join(snap_a, "tools", "fabric", "planted.py"))
        etc_file = os.path.join(etc, "managed-settings.json")
        os.chmod(etc_file, 0o666)
        st = state(sha_a)
        check("tampered: the managed file other-writable", st["state"] == "tampered", st)
        os.chmod(etc_file, 0o644)
        if os.geteuid() != 0:
            os.chmod(etc_file, 0)
            st = state(sha_a)
            os.chmod(etc_file, 0o644)
            check("unreadable: the managed file cannot be read", st["state"] == "unreadable", st)
        st = state("refs/heads/no-such-branch")
        check("unreadable: the ref cannot be read", st["state"] == "unreadable", st)
        check("in force again once all is put back", state(sha_a)["state"] == "in force", state(sha_a))
        kept_copy = os.path.join(managed, "managed-settings.json")
        saved = open(kept_copy).read()
        write(kept_copy, "{}\n")
        st = state(sha_a)
        write(kept_copy, saved)
        check("drifted: the kept copy the boot restore uses is not the managed file", st["state"] == "drifted"
              and any("restore would bring back another file" in w for w in st["reasons"]), st)

        print("managed settings: check, the channel plugin's marketplace")
        vdir1 = os.path.join(market, os.readlink(mlink))
        st = state(sha_a)
        check("in force with the marketplace on the pin's archive", st["state"] == "in force" and vdir1.endswith(v1["dir"]), st)
        st = state(sha_m)
        check("drifted: the pin at the ref names another archive's directory",
              st["state"] == "drifted" and any(f"names {v2['dir']}" in w for w in st["reasons"]), st)
        os.rename(mlink, mlink + ".aside")
        st = state(sha_a)
        os.rename(mlink + ".aside", mlink)
        check("missing: no marketplace link where the template asks for it", st["state"] == "missing"
              and any(w.startswith(f"{mlink} is absent") for w in st["reasons"]), st)
        _point_real = ms._point
        _point_real(mlink, "../managed", False)
        st = state(sha_a)
        _point_real(mlink, v1["dir"], False)
        check("tampered: the link points anywhere but a version directory beside it", st["state"] == "tampered"
              and any("not a interweave-<version>-<digest>" in w for w in st["reasons"]), st)
        readme = os.path.join(vdir1, "interweave", "README.md")
        saved = open(readme, "rb").read()
        with open(readme, "ab") as f:
            f.write(b"EVIL\n")
        st = state(sha_a)
        with open(readme, "wb") as f:
            f.write(saved)
        check("tampered: a marketplace file modified", st["state"] == "tampered"
              and any("interweave/README.md: content is not its MANIFEST sha256" in w for w in st["reasons"]), st)
        planted = os.path.join(vdir1, "interweave", "bin", "planted")
        write(planted, "x\n")
        st = state(sha_a)
        os.remove(planted)
        check("tampered: a file the marketplace's MANIFEST does not hold", st["state"] == "tampered"
              and any("interweave/bin/planted: in the marketplace, not in its MANIFEST" in w for w in st["reasons"]), st)
        os.makedirs(os.path.join(vdir1, "hooks"), mode=0o755)
        st = state(sha_a)
        os.rmdir(os.path.join(vdir1, "hooks"))
        check("tampered: a directory holding no file of the MANIFEST", st["state"] == "tampered"
              and any(w.startswith("hooks/: in the marketplace") for w in st["reasons"]), st)
        os.chmod(os.path.join(vdir1, "interweave", "bin"), 0o775)
        st = state(sha_a)
        os.chmod(os.path.join(vdir1, "interweave", "bin"), 0o755)
        check("tampered: a marketplace directory group-writable", st["state"] == "tampered"
              and any("interweave/bin is group- or other-writable" in w for w in st["reasons"]), st)
        os.chmod(market, 0o777)
        st = state(sha_a)
        os.chmod(market, 0o755)
        check("tampered: a directory above it others may write", st["state"] == "tampered"
              and any(w.startswith(os.path.realpath(market) + " is group- or other-writable") for w in st["reasons"]), st)
        # Two levels above the marketplace directory: a walk that stopped at the first directory, or at the prefix,
        # would let a writable grandparent swap the whole chain below it (#830 round 1, F3).
        above = os.path.dirname(os.path.realpath(prefix))
        mode = stat.S_IMODE(os.lstat(above).st_mode)
        os.chmod(above, mode | 0o002)
        st = state(sha_a)
        os.chmod(above, mode)
        check("tampered: a directory above the prefix others may write", st["state"] == "tampered"
              and any(w.startswith(above + " is group- or other-writable") for w in st["reasons"]), st)
        check("in force once all is put back", state(sha_a)["state"] == "in force", state(sha_a))
        env = {ms.OVERRIDES[0]: prefix, ms.OVERRIDES[1]: etc, ms.OVERRIDES[2]: rc}
        r = cli("check", "--repo", repo, "--ref", sha_a, "--json", env_extra=env)
        try:
            j = json.loads(r.stdout)
        except ValueError:
            j = {}
        check("the CLI's check --json: one object, exit 1 unless in force (here: not root's files, so tampered)",
              r.returncode == 1 and j.get("state") == "tampered" and j.get("snapshot") == sha_a
              and isinstance(j.get("reasons"), list), (r.stdout, r.stderr))

        print("managed settings: restore and the CLI's install")
        os.remove(etc_file)
        r = cli("restore", env_extra=env)
        check("restore puts the kept copy back", r.returncode == 0 and
              open(etc_file).read() == open(os.path.join(managed, "managed-settings.json")).read(), r.stderr)
        r = cli("install", "--sha", sha_d, "--repo", repo, env_extra=env)
        check("install through the CLI under the overrides", r.returncode == 0
              and os.readlink(os.path.join(managed, "current")) == f"fabric-{sha_d}", r.stdout + r.stderr)

        print("managed settings: refusals")
        r = cli("install", "--sha", "xyz", "--repo", repo, env_extra=env)
        check("a sha that is not 40 hex: usage, exit 2", r.returncode == 2 and "not a 40-hex" in r.stderr, r.stderr)
        r = cli("install", "--sha", sha_a.upper(), "--repo", repo, env_extra=env)
        check("…upper case included", r.returncode == 2, r.stderr)
        r = cli("install", "--sha", "0" * 40, "--repo", repo, env_extra=env)
        check("an unknown sha: exit 1, one line", r.returncode == 1 and "not in the repository" in r.stderr
              and len(r.stderr.strip().splitlines()) == 1, r.stderr)
        r = cli("install", "--sha", blob, "--repo", repo, env_extra=env)
        check("a sha that names a blob, not a commit", r.returncode == 1 and "not a commit" in r.stderr, r.stderr)
        r = cli("install", "--sha", old, "--repo", repo, env_extra=env)
        check("a commit older than the template", r.returncode == 1 and "predates" in r.stderr, r.stderr)
        if os.geteuid() != 0:
            r = cli("install", "--sha", sha_a, "--repo", repo, overrides=False)
            check("a non-root caller without the overrides: refused, naming sudo", r.returncode == 1
                  and "run it as root" in r.stderr and "sudo fabric-managed install" in r.stderr, r.stderr)
            r = cli("restore", overrides=False)
            check("…restore too", r.returncode == 1 and "run it as root" in r.stderr, r.stderr)
        r = cli()
        check("no subcommand: usage, exit 2, naming git ls-remote", r.returncode == 2 and "git ls-remote origin" in r.stderr)

        print("managed settings: the marketplace's refusals change nothing")
        cur_link = os.path.join(managed, "current")

        def refused_by(label: str, arc: dict | None, pin: str, want: str) -> None:
            write(os.path.join(repo, ms.RELEASE), pin)
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "--allow-empty", "-m", label)
            sha_x = git(repo, "rev-parse", "HEAD")
            before = (os.readlink(cur_link), os.readlink(mlink), open(etc_file).read(), sorted(os.listdir(market)))
            try:
                inst(sha_x, arc=arc)
                said = ""
            except ms.Failed as e:
                said = str(e)
            after = (os.readlink(cur_link), os.readlink(mlink), open(etc_file).read(), sorted(os.listdir(market)))
            check(f"refused: {label}; current, the link, /etc and the marketplace directory as they were",
                  want in said and "\n" not in said and after == before, (said, lines, before, after))
        v4 = archive("v4.tar.gz", plugin_members(current, readme=b"readme, four\n"))
        refused_by("an archive of another size than the pin's", v4, pin_text(v4, size=v4["size"] + 1),
                   f"is {v4['size']} bytes, the pin's v4.tar.gz {v4['size'] + 1}")
        refused_by("an archive of another digest than the pin's", v4, pin_text(v4, sha256="0" * 64),
                   "does not hash to the pin's v4.tar.gz")
        sym = archive("sym.tar.gz", plugin_members(current) + [(f"{CP}/interweave/bin/link", "sym", b"/etc/passwd", 0o777)])
        refused_by("a symlink member", sym, pin_text(sym), "not a file or a directory (a link or a device)")
        dots = archive("dots.tar.gz", plugin_members(current) + [(f"{CP}/../../evil", "file", b"x\n", 0o644)])
        refused_by("a member with '..'", dots, pin_text(dots), "a member with '..'")
        mf = archive("mf.tar.gz", plugin_members(current) + [(f"{CP}/MANIFEST", "file", b"x\n", 0o644)])
        refused_by("a member named MANIFEST in claude-plugin/", mf, pin_text(mf), "no marketplace may hold")
        older_plugin = archive("older.tar.gz", plugin_members("0.0.1"))
        refused_by("a plugin.json of another version than the pin's current", older_plugin, pin_text(older_plugin),
                   f"says version \"0.0.1\", the pin says {current}")
        refused_by("a bridge of another digest than channel_bridge_sha256 (the directory in place is not reused)", v1,
                   pin_text(v1, channel_bridge_sha256="f" * 64), "the pin's channel_bridge_sha256 is ffffffffffff")
        check("…the directory in place for that archive is left as it was", os.path.isdir(os.path.join(market, v1["dir"])))
        fifo = os.path.join(arcs, "fifo.tar.gz")
        os.mkfifo(fifo)
        refused_by("a FIFO named as the archive, never waited on", {"path": fifo}, pin_text(v4), "is not a regular file")
        lnk = os.path.join(arcs, "link.tar.gz")
        os.symlink(v4["path"], lnk)
        refused_by("a link named as the archive", {"path": lnk}, pin_text(v4), "links not followed")
        refused_by("no --plugin-archive while the pinned directory is not in place", None, pin_text(v4),
                   f"gh release download {json.loads(release_text)['releases'][current]['tag']} -R BlueTeam-OU/InterWeave "
                   f"-p v4.tar.gz -D <dir>, then sudo fabric-managed install --sha ")
        sha_v4 = git(repo, "rev-parse", "HEAD")
        r = cli("install", "--sha", sha_v4, "--repo", repo, env_extra=env)
        check("…through the CLI: exit 1, one line naming --plugin-archive", r.returncode == 1
              and len(r.stderr.strip().splitlines()) == 1 and "--plugin-archive" in r.stderr, r.stderr)
        r = cli("install", "--sha", sha_v4, "--repo", repo, "--plugin-archive", v4["path"], env_extra=env)
        check("…and with it: installed, the link on its directory", r.returncode == 0 and os.readlink(mlink) == v4["dir"],
              r.stdout + r.stderr)

        # A template older than the marketplace: nothing asks for an archive, no marketplace is made, and check is
        # silent about one.
        older = json.loads(tpl_text)
        del older["extraKnownMarketplaces"], older["enabledPlugins"], older["pluginConfigs"]["@CHANNEL_PLUGIN_ID@"]
        write(os.path.join(repo, ms.TEMPLATE), json.dumps(older, indent=2) + "\n")
        sha_o = commit(repo, "a template from before the marketplace")
        p2, e2 = os.path.join(tmp, "old-prefix"), os.path.join(tmp, "old-etc")
        lines.clear()
        ms.install(sha_o, repo, p2, e2, os.path.join(tmp, "no-rw", "x.rc"), say=lines.append)
        st = ms.check(repo, sha_o, p2, e2, owner=me, top=tmp)
        check("a template from before the marketplace: installed with no archive, no marketplace made, check in force",
              not os.path.exists(os.path.join(p2, "marketplace")) and st["state"] == "in force"
              and not any("marketplace" in w for w in st["reasons"]), (lines, st))
        write(os.path.join(repo, ms.TEMPLATE), tpl_text)

        # A login owns its object store and can plant a loose object under the name of one the operator's sha
        # reaches; git reads it without re-hashing. The install hashes every object it reads.
        evil = os.path.join(tmp, "evil-repo")
        shutil.copytree(repo, evil)
        oid = git(evil, "rev-parse", f"{sha_a}:tools/fabric/a.py")
        obj = os.path.join(evil, ".git", "objects", oid[:2], oid[2:])
        os.chmod(obj, 0o644)
        with open(obj, "wb") as f:
            f.write(zlib.compress(b"blob 9\0EVIL = 1\n"))
        try:
            inst(sha_a, into=os.path.join(tmp, "evil-prefix"), from_repo=evil)
            check("a planted object that does not hash to its name is refused", False)
        except ms.Failed as e:
            check("a planted object that does not hash to its name is refused, nothing installed",
                  "does not hash to its name" in str(e)
                  and not os.path.exists(os.path.join(tmp, "evil-prefix", "managed", "current")), e)

    print("managed settings: the operator's tree and the shims at the old paths")
    engine_side = {("identities", "personas"), ("identities", "keys"), ("identities", "agents", "README.md"),
                   ("identities", "recovery.asc"), ("memory", "domains"), ("memory", "shared"), ("memory", "agents"),
                   ("docs", "live-checks"), ("docs", "legal"),
                   # born in the operator repository after step D (ADR-076): never shimmed, read by no guard
                   ("policies", "handoff-grants.json")}
    check("SHIMMED is roots' move list less what no guard reads (root cannot import roots, so the copy is pinned)",
          set(ms.SHIMMED) == set(roots._MOVING) - engine_side, sorted(set(ms.SHIMMED) ^ (set(roots._MOVING) - engine_side)))
    head = git(ROOT, "rev-parse", "HEAD")
    engine_half = ms.snapshot_entries(ROOT, head)
    check("...every entry a regular file: no shim link is carried into the snapshot",
          all(m in ("100644", "100755") for m, _o, _p in engine_half))
    own_label = ("this checkout's own HEAD snapshots (after step D with the operator repository's commit, as install "
                 "reads it), and the operator's roles, policies, routing, registry and hosts are in it")
    # The operator's data is live: before step D this checkout's operator/ tree, after it the operator repository a
    # reader of this HEAD reads (the runner's, as operator_named_by_runner says, or the login's clone). With none, the
    # check fails naming it, or, where the run has no operator by design (the marker), says it was not read.
    try:
        if ms.split_layout(engine_half):
            own, _op_sha = head_snapshot(ROOT, head, operator_named_by_runner())
        else:
            live(OPERATOR)
            own = engine_half
        own_paths = [p for _m, _o, p in own]
        check(own_label, all(any(p.startswith(w) for p in own_paths) for w in OPERATOR_SNAPSHOT_HEADS), own_paths[:5])
    except OperatorAbsent as exc:
        print(skip_line(own_label, exc))
    except (AssertionError, ms.Failed, subprocess.CalledProcessError) as exc:
        check(own_label, False, exc)
    with tempfile.TemporaryDirectory() as t1:
        # The split branch above runs live only where HEAD has no operator/ tree; this is it on a fixture, so the
        # build it does is proven on every tree: the operator's half at the clone's origin/main, read as install
        # reads it, under operator/, and nothing of the operator's outside OPERATOR_PATHS.
        fx_engine, fx_home, fx_clone = split_fabric(
            t1, {"policies/authority.json": "{}\n", "identities/roles/r.md": "role\n", "routing/aliases.json": "{}\n",
                 "projects/registry.json": "{}\n", "runtime/hosts/registry.json": "{}\n", "memory/m.md": "memory\n"},
            {ms.TEMPLATE: tpl_text, ms.ENTRY: open(os.path.join(ROOT, ms.ENTRY), encoding="utf-8").read()})
        fx_sha = git(fx_engine, "rev-parse", "HEAD")
        fx, fx_op = head_snapshot(fx_engine, fx_sha, environ={}, home=fx_home)
        fx_paths = [p for _m, _o, p in fx]
        check("after step D (fixture): the snapshot is the engine's commit and the operator clone's origin/main",
              ms.split_layout(ms.snapshot_entries(fx_engine, fx_sha)) and fx_op == git(fx_clone, "rev-parse", "origin/main")
              and all(any(p.startswith(w) for p in fx_paths) for w in OPERATOR_SNAPSHOT_HEADS)
              and "operator/memory/m.md" not in fx_paths and ms.TEMPLATE in fx_paths, (fx_op, fx_paths))

    with tempfile.TemporaryDirectory() as t2:
        def mk(name: str) -> str:
            r = os.path.join(t2, name)
            os.makedirs(r)
            git(r, "init", "-q", "-b", "main")
            write(os.path.join(r, ms.TEMPLATE), tpl_text)
            write(os.path.join(r, ms.RELEASE), release_text)
            shutil.copy(os.path.join(ROOT, ms.ENTRY), os.path.join(r, ms.ENTRY))
            return r

        def link(r: str, at: str, to: str) -> None:
            os.makedirs(os.path.dirname(os.path.join(r, at)), exist_ok=True)
            os.symlink(to, os.path.join(r, at))

        def refused(r: str, sha: str) -> bool:
            try:
                ms.snapshot_entries(r, sha)
            except ms.Failed as e:
                return "a snapshot holds regular files only" in str(e)
            return False

        post = mk("post")
        write(os.path.join(post, "operator", "policies", "signing.json"), "{}\n")
        write(os.path.join(post, "operator", "identities", "roles", "r.md"), "role\n")
        write(os.path.join(post, "operator", "identities", "keys", "k.asc"), "no guard reads it\n")
        link(post, "policies/signing.json", "../operator/policies/signing.json")
        link(post, "identities/roles", "../operator/identities/roles")
        sha_post = commit(post, "post-move")
        entries = ms.snapshot_entries(post, sha_post)
        paths = [p for _m, _o, p in entries]
        check("post-move fixture: the operator's files are in at their stored paths, its keys are not, the shims are skipped",
              "operator/policies/signing.json" in paths and "operator/identities/roles/r.md" in paths
              and not any("keys" in p for p in paths) and not any(p.startswith(("identities/", "policies/")) for p in paths),
              paths)
        check("...and the drift read of ls-tree lists the same entries",
              sorted(ms.listed_entries(post, sha_post)) == sorted(entries))

        stray = mk("stray")
        write(os.path.join(stray, "operator", "policies", "signing.json"), "{}\n")
        link(stray, "tools/fabric/evil", "/etc/passwd")
        check("a link anywhere but a moved path is still refused", refused(stray, commit(stray, "stray")))

        offlist = mk("offlist")
        write(os.path.join(offlist, "operator", "routing", "aliases.json"), "{}\n")
        link(offlist, "routing/aliases.json", "../operator/routing/aliases.json")
        check("a link at a path off the move list is refused even with an operator/ counterpart",
              refused(offlist, commit(offlist, "offlist")))

        orphan = mk("orphan")
        link(orphan, "policies/signing.json", "../operator/policies/signing.json")
        check("a link at a moved path whose commit has no operator/ counterpart is still refused",
              refused(orphan, commit(orphan, "orphan")))

        nested = mk("nested")
        write(os.path.join(nested, "operator", "identities", "roles", "r.md"), "role\n")
        link(nested, "identities/roles/x", "r.md")
        check("a link inside a moved directory, not the shim itself, is still refused",
              refused(nested, commit(nested, "nested")))

        pre = mk("pre")
        write(os.path.join(pre, "policies", "signing.json"), "{}\n")
        write(os.path.join(pre, "identities", "roles", "r.md"), "role\n")
        write(os.path.join(pre, "projects", "registry.json"), "{}\n")
        got = [p for _m, _o, p in ms.snapshot_entries(pre, commit(pre, "pre-move"))]
        check("a pre-move commit (no operator/ tree) snapshots its regular files as before",
              {"policies/signing.json", "identities/roles/r.md", "projects/registry.json"} <= set(got)
              and not any(p.startswith("operator/") for p in got), got)

    print("managed settings: the operator repository's commit after ADR-045 step D (ADR-043 rule 2, A 2026-12-12)")
    check("root's copies held equal: ENGINE_MARKER and PRE_MOVE_MARKER are roots', OPERATOR_DIR is hook_entry's OPERATOR",
          (ms.ENGINE_MARKER, ms.PRE_MOVE_MARKER, ms.OPERATOR_DIR) == (roots.ENGINE_MARKER, roots.PRE_MOVE_MARKER,
                                                                      hook_entry.OPERATOR))
    with open(os.path.join(ROOT, "runtime", "hosts", "README.md"), encoding="utf-8") as fh:
        runbook = fh.read()
    at = runbook.index("10. **The managed settings (ADR-043).**")
    step10 = runbook[at:runbook.index("\n## ", at)]
    check("the host runbook's step 10 teaches the split install: the operator's sha by ls-remote, --operator-sha, "
          "the snapshot named by both shas",
          "after ADR-045 step D" in step10
          and "ls-remote origin refs/heads/main" in step10.split("blueteam-fabric", 1)[-1]
          and "--operator-sha <that sha>" in step10 and "fabric-<engine>-<operator>" in step10, step10[-600:])
    check("the default operator repository beside an account's engine clone is roots.operator_clone",
          ms.default_operator_repo(roots.account_clone("/home/x")) == roots.operator_clone("/home/x"),
          ms.default_operator_repo(roots.account_clone("/home/x")))
    check("the operator's paths are SNAPSHOT's operator/ entries at the operator repository's root",
          ms.OPERATOR_PATHS == ("routing", "policies", "projects", "identities/roles", "runtime/hosts"), ms.OPERATOR_PATHS)
    with tempfile.TemporaryDirectory() as t3:
        no_market = json.loads(tpl_text)
        del no_market["extraKnownMarketplaces"], no_market["enabledPlugins"], no_market["pluginConfigs"]["@CHANNEL_PLUGIN_ID@"]
        no_market_text = json.dumps(no_market, indent=2) + "\n"
        projects = os.path.join(t3, "home", "projects")

        def engine_repo(name: str, with_operator: bool = False) -> tuple[str, str]:
            """An engine after step D: its own code (roots.py), no operator/ tree, no file at an old path."""
            r = os.path.join(projects, name)
            os.makedirs(r)
            git(r, "init", "-q", "-b", "main")
            write(os.path.join(r, ms.TEMPLATE), no_market_text)
            write(os.path.join(r, ms.RELEASE), release_text)
            write(os.path.join(r, ms.ROSTER), roster_text)
            shutil.copy(os.path.join(ROOT, ms.ENTRY), os.path.join(r, ms.ENTRY))
            write(os.path.join(r, ms.ENGINE_MARKER), open(os.path.join(ROOT, ms.ENGINE_MARKER), encoding="utf-8").read())
            write(os.path.join(r, "routing", "capabilities.json"), "{\"engine\": true}\n")
            write(os.path.join(r, "docs", "d.md"), "doc\n")
            if with_operator:
                write(os.path.join(r, "operator", "policies", "authority.json"), "{\"from\": \"the engine\"}\n")
            return r, commit(r, "engine")

        eng, sha_e = engine_repo("agent-fabric")
        op = os.path.join(projects, "blueteam-fabric")
        os.makedirs(op)
        git(op, "init", "-q", "-b", "main")
        op_files = {"policies/authority.json": "{\"owner\": \"o\"}\n", "routing/profiles.json": "{}\n",
                    "identities/roles/r/charter.md": "role\n", "projects/registry.json": "{\"projects\": []}\n",
                    "runtime/hosts/registry.json": "{\"hosts\": {}}\n"}
        for rel, text in op_files.items():
            write(os.path.join(op, rel), text)
        write(os.path.join(op, "runtime", "other.json"), "not in a snapshot\n")
        write(os.path.join(op, "memory", "m.md"), "not in a snapshot\n")
        sha_o1 = commit(op, "operator one")

        prefix, etc = os.path.join(t3, "usr", "agent-fabric"), os.path.join(t3, "etc", "claude-code")
        managed = os.path.join(prefix, "managed")
        rc = os.path.join(t3, "no-rw", "x.rc")
        me = os.getuid()
        lines: list[str] = []

        def inst(sha: str, operator_sha: str | None, into: str = prefix, **kw) -> list[str]:
            lines.clear()
            ms.install(sha, kw.pop("from_repo", eng), into, etc, rc, say=lines.append, operator_sha=operator_sha, **kw)
            return list(lines)

        check("the fixture engine (roots.py, no operator/ tree, no old-path file) is the split layout",
              ms.split_layout(ms.snapshot_entries(eng, sha_e)))
        try:
            inst(sha_e, None)
            refused = None
        except ms.Usage as e:
            refused = str(e)
        check("split, no --operator-sha: refused naming it, nothing written under the prefix",
              refused is not None and "--operator-sha" in refused and not os.path.exists(prefix), refused)
        r = cli("install", "--sha", sha_e, "--repo", eng,
                env_extra={ms.OVERRIDES[0]: prefix, ms.OVERRIDES[1]: etc, ms.OVERRIDES[2]: rc})
        check("…through the CLI: exit 2, the line names --operator-sha, then the usage",
              r.returncode == 2 and "--operator-sha" in r.stderr.splitlines()[0] and "usage:" in r.stderr
              and not os.path.exists(prefix), r.stderr)
        r = cli("install", "--sha", sha_e, "--operator-sha", "main", "--repo", eng,
                env_extra={ms.OVERRIDES[0]: prefix, ms.OVERRIDES[1]: etc, ms.OVERRIDES[2]: rc})
        check("an --operator-sha that is not 40-hex: exit 2", r.returncode == 2 and "--operator-sha" in r.stderr, r.stderr)

        out = inst(sha_e, sha_o1)          # the operator repository by default: the clone beside the engine's
        name1 = f"fabric-{sha_e}-{sha_o1}"
        snap1 = os.path.join(managed, name1)
        check("split with --operator-sha: current -> fabric-<engine sha>-<operator sha>, the default operator repository "
              "the clone beside the engine's",
              os.readlink(os.path.join(managed, "current")) == name1 and any(op in line for line in out), out)
        manifest = open(os.path.join(snap1, ms.MANIFEST), encoding="utf-8").read().split("\n")
        check("its MANIFEST: the engine sha, then the operator sha, then the files",
              manifest[0] == f"sha {sha_e}" and manifest[1] == f"operator {sha_o1}", manifest[:3])
        placed = {rel: open(os.path.join(snap1, "operator", rel), encoding="utf-8").read()
                  for rel in op_files if os.path.isfile(os.path.join(snap1, "operator", rel))}
        check("the operator's files at <snapshot>/operator/, as the operator repository stores them; nothing off the "
              "list (runtime/other.json, memory/)",
              placed == op_files and not os.path.exists(os.path.join(snap1, "operator", "runtime", "other.json"))
              and not os.path.exists(os.path.join(snap1, "operator", "memory")), sorted(placed))
        check("…and the engine's own files beside them", os.path.isfile(os.path.join(snap1, "routing", "capabilities.json"))
              and os.path.isfile(os.path.join(snap1, ms.ENGINE_MARKER)))

        # The guards' roots, as hook_entry runs them: the snapshot's own roots.py, under the environment hook_entry
        # builds from a session that aims every operator variable at a decoy. Each read lands in the snapshot.
        decoy = os.path.join(t3, "decoy")
        os.makedirs(decoy)
        session = {"HOME": os.path.join(t3, "home"), "AGENT_FABRIC_OPERATOR": decoy, "AGENT_FABRIC_OPERATOR_GIT": decoy,
                   "AGENT_FABRIC_OPERATOR_REF": "decoy", "AGENT_FABRIC_HOSTS_REGISTRY": os.path.join(decoy, "r.json"),
                   "AGENT_FABRIC_ROOT": decoy}
        genv = hook_entry.guard_environment(snap1, sys.executable, session)
        probe_code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import roots; print(json.dumps(["
                      "roots.operator_root(), roots.policy('authority.json'), roots.routing_profiles(), "
                      "roots.hosts_registry(), roots.projects_registry(), roots.role_dir('r')]))")
        r = subprocess.run([sys.executable, "-I", "-S", "-c", probe_code, os.path.join(snap1, "tools", "fabric")],
                           env=genv, capture_output=True, text=True, timeout=60)
        try:
            resolved = json.loads(r.stdout)
        except ValueError:
            resolved = []
        inside = os.path.join(snap1, "operator")
        check("the snapshot's guards resolve every operator path inside <snapshot>/operator, none at the session's decoy",
              len(resolved) == 6 and resolved[0] == inside
              and all(p.startswith(inside + os.sep) and os.path.exists(p) for p in resolved[1:]), (resolved, r.stderr))
        check("…the environment carries no operator variable of the session's",
              not {k for k in ("AGENT_FABRIC_OPERATOR_GIT", "AGENT_FABRIC_OPERATOR_REF", "AGENT_FABRIC_HOSTS_REGISTRY")
                   if k in genv} and genv["AGENT_FABRIC_OPERATOR"] == inside, genv)

        st = ms.check(eng, sha_e, prefix, etc, owner=me, top=t3, operator_ref=sha_o1)
        check("check: in force against both mains, naming both shas",
              st["state"] == "in force" and st["snapshot"] == sha_e and st["operator_snapshot"] == sha_o1, st)
        check("check: the operator half's own verdict, in force", st.get("operator_state") == "in force"
              and st.get("operator_reasons") == [], st)
        write(os.path.join(op, "policies", "authority.json"), "{\"owner\": \"o\", \"moved\": true}\n")
        write(os.path.join(op, "memory", "m.md"), "changed, not in a snapshot\n")
        sha_o2 = commit(op, "operator two")
        st = ms.check(eng, sha_e, prefix, etc, owner=me, top=t3, operator_ref=sha_o2)
        check("check: drifted when the operator's main moves a snapshot path, said as the operator's, naming the path",
              st["state"] == "drifted" and any("the operator's" in w and "operator/policies/authority.json" in w
                                               for w in st["reasons"]), st)
        check("check: the operator half's own verdict, drifted, its reasons the operator's only",
              st.get("operator_state") == "drifted" and st["operator_reasons"]
              and all("the operator's" in w for w in st["operator_reasons"]), st)
        st = ms.check(eng, sha_e, prefix, etc, owner=me, top=t3, operator_ref="no-such-ref")
        check("check: an operator ref that cannot be read is unreadable, never in force", st["state"] == "unreadable", st)
        check("check: the operator half's own verdict, unreadable", st.get("operator_state") == "unreadable", st)
        write(os.path.join(eng, "tools", "fabric", "new.py"), "X = 1\n")
        sha_e2 = commit(eng, "engine two")
        st = ms.check(eng, sha_e2, prefix, etc, owner=me, top=t3, operator_ref=sha_o1)
        check("check: drifted when the engine's main moves, said against the engine's ref",
              st["state"] == "drifted" and any("tools/fabric/new.py" in w and "operator's" not in w for w in st["reasons"]),
              st)
        check("check: the engine's drift leaves the operator half in force", st.get("operator_state") == "in force", st)
        # The operator/ directory itself is the operator half's: writable, the login could rename new files in.
        op_dir = os.path.join(snap1, "operator")
        os.chmod(op_dir, 0o775)
        try:
            st = ms.check(eng, sha_e, prefix, etc, owner=me, top=t3, operator_ref=sha_o1)
        finally:
            os.chmod(op_dir, 0o755)
        check("check: a writable snapshot operator/ makes the operator half tampered, naming the directory",
              st["state"] == "tampered" and st.get("operator_state") == "tampered"
              and any(w.startswith(f"{op_dir} is group- or other-writable") for w in st["operator_reasons"]), st)
        victim =os.path.join(snap1, "operator", "policies", "authority.json")
        os.chmod(victim, 0o644)
        with open(victim, "a") as f:
            f.write(" ")
        st = ms.check(eng, sha_e, prefix, etc, owner=me, top=t3, operator_ref=sha_o1)
        check("check: an operator file edited in the snapshot is tampered", st["state"] == "tampered"
              and any("operator/policies/authority.json: content is not its MANIFEST blob" in w for w in st["reasons"]), st)
        check("check: ...and the operator half is tampered too, never in force against its main",
              st.get("operator_state") == "tampered"
              and any("operator/policies/authority.json" in w for w in st["operator_reasons"]), st)

        out = inst(sha_e, sha_o2, operator_repo=op)
        name2 = f"fabric-{sha_e}-{sha_o2}"
        check("a new operator sha under the same engine sha: a new snapshot beside, the one before kept, not rebuilt "
              "in place", os.readlink(os.path.join(managed, "current")) == name2 and os.path.isdir(snap1)
              and ms.check(eng, sha_e, prefix, etc, owner=me, top=t3, operator_ref=sha_o2)["state"] == "in force",
              (os.listdir(managed), out))

        # A login owns the operator clone's object store as it owns the engine's.
        evil = os.path.join(t3, "evil-op")
        shutil.copytree(op, evil)
        oid = git(evil, "rev-parse", f"{sha_o2}:policies/authority.json")
        obj = os.path.join(evil, ".git", "objects", oid[:2], oid[2:])
        os.chmod(obj, 0o644)
        with open(obj, "wb") as f:
            f.write(zlib.compress(b"blob 16\0{\"owner\": \"me\"}\n"))
        evil_prefix = os.path.join(t3, "evil-prefix")
        try:
            inst(sha_e, sha_o2, into=evil_prefix, operator_repo=evil)
            why = None
        except ms.Failed as e:
            why = str(e)
        check("a planted object in the operator repository that does not hash to its name is refused, nothing installed",
              why is not None and "does not hash to its name" in why
              and not os.path.exists(os.path.join(evil_prefix, "managed", "current")), why)
        try:
            inst(sha_e, sha_e, into=evil_prefix, operator_repo=eng)
            why = None
        except ms.Failed as e:
            why = str(e)
        check("an engine commit given as --operator-sha is refused: it carries no policies/authority.json",
              why is not None and ms.OPERATOR_MARKER in why
              and not os.path.exists(os.path.join(evil_prefix, "managed", "current")), why)

        carried, sha_c = engine_repo("carried", with_operator=True)
        p3 = os.path.join(t3, "carried-prefix")
        out = inst(sha_c, sha_o1, into=p3, from_repo=carried)
        m3 = open(os.path.join(p3, "managed", f"fabric-{sha_c}", ms.MANIFEST), encoding="utf-8").read()
        check("an engine commit that still carries operator/: today's install, its own operator data, --operator-sha said "
              "and not read",
              os.readlink(os.path.join(p3, "managed", "current")) == f"fabric-{sha_c}"
              and "\noperator " not in m3 and "operator/policies/authority.json" in m3
              and any("not read" in line and sha_o1 in line for line in out), out)

    print("managed settings: the own-HEAD check asks the operator the runner named")
    base = {"KEEP": "1"}
    G, R = roots.ENV_OPERATOR_GIT, roots.ENV_OPERATOR_REF
    with tempfile.TemporaryDirectory() as exported, tempfile.TemporaryDirectory() as home, login_home_at(roots, home):
        # The unexported operator, the login's clone, there on disk: still the clone at origin/main, never its HEAD.
        own_tree = roots.operator_root({})
        os.makedirs(own_tree)
        order = {
            "the runner's repository at its ref": (runner_operator_env(own_tree, "/ci/op", "origin/main", base),
                                                   {**base, G: "/ci/op", R: "origin/main"}),
            "the runner's repository before an exported tree": (runner_operator_env(exported, "/ci/op", None, base),
                                                                {**base, G: "/ci/op"}),
            "an exported tree at its HEAD": (runner_operator_env(exported, None, None, base),
                                            {**base, G: exported, R: "HEAD"}),
            "a lone ref for the login's clone": (runner_operator_env(own_tree, None, "origin/x", base), {**base, R: "origin/x"}),
            "nothing exported: None, the login's clone at origin/main": (runner_operator_env(own_tree, None, None, base), None),
        }
    for label, (got, want) in order.items():
        check(f"runner_operator_env: {label}", got == want, got)
    # End to end through the import order the fix depends on: instance_fixtures reads _GIT and _REF before
    # own_instance_tree() pops them, and operator_named_by_runner() hands them back from there.
    probe_env = {k: v for k, v in os.environ.items() if k != roots.ENV_OPERATOR}
    probe_env.update({G: "/ci/operator-checkout", R: "origin/main"})
    probe = subprocess.run(
        [sys.executable, "-c", "import json, os, sys; sys.path.insert(0, sys.argv[1]); import test_managed_settings as t; "
         "e = t.operator_named_by_runner() or {}; "
         "print(json.dumps([e.get(sys.argv[2]), e.get(sys.argv[3]), sys.argv[2] in os.environ, sys.argv[3] in os.environ]))",
         HERE, G, R], capture_output=True, text=True, env=probe_env, timeout=120)
    check("a runner exporting only _GIT and _REF: the suite's process loses both, operator_named_by_runner keeps them",
          probe.returncode == 0 and probe.stdout.strip().splitlines()[-1:] ==
          [json.dumps(["/ci/operator-checkout", "origin/main", False, False])], (probe.stdout, probe.stderr[-400:]))

    print("managed settings: the probe's claude is no session")
    with tempfile.TemporaryDirectory() as tmp:
        argv_file, fake = os.path.join(tmp, "argv"), os.path.join(tmp, "claude")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{argv_file}"\n'
                    'echo "--plugin-dir is disabled (disableSideloadFlags)" >&2\nexit 1\n')
        os.chmod(fake, 0o755)
        got = ms.probe(prefix=tmp, claude=fake)[-1]
        argv = open(argv_file, encoding="utf-8").read().split("\n") if os.path.exists(argv_file) else []
        check("the probe passes --strict-mcp-config (ADR-064 rule 15) and still reads the sideload refusal",
              "--strict-mcp-config" in argv and got[0], (argv, got))

    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
