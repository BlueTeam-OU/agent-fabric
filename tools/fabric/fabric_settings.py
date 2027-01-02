#!/usr/bin/env python3
"""tools/fabric/fabric_settings.py — agent-fabric's own .claude/settings.json,
rendered from the workspace template.

    fabric_settings.py --write     render it into .claude/settings.json
    fabric_settings.py --check     exit 1 when the committed file differs
    fabric_settings.py --project DIR --write|--check
                                   the same for a managed project's working copy

A managed project's copy reaches the fabric as
${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}, never as
$CLAUDE_PROJECT_DIR/../agent-fabric: a worktree not beside agent-fabric
(~/drain-wc/<date>/<project>-j<N>-...) found no guard there, and the clone
guard's fallback asked on every Bash call (job j162, 2026-12-09). Every
launch exports AGENT_FABRIC_ROOT into the claude process, which each hook
inherits (tools/fabric/launch.py, ADR-022 A 2026-10-30) unless the
project's own "env" sets it, which wins in the hook process: the render
refuses such a file (HOOK_STEERING_ENV, j175). The default is
the control plane's fixed home, for a claude started without the
launcher. The project's own keys (enabledPlugins, permissions, ...) are
kept; hooks, statusLine and the template's env keys are the template's.

Claude Code reads a project's settings from the folder a session starts
in, not from its parents. Every managed project commits a
.claude/settings.json carrying the fabric's hooks and status line (--project,
above); agent-fabric had none,
because until python-dev-01 (2026-10-01) only the coordinator worked here,
started from the workspace, whose settings bootstrap.sh writes from
runtime/claude-code/workspace/settings.json. A session started inside this
clone ran with no SessionStart context, no dispatch guard, no status line.
This renders the same template with the fabric at $CLAUDE_PROJECT_DIR, so
the hooks a session gets here are the workspace's, never a second list.
"""
from __future__ import annotations

import json
import os
import sys

FABRIC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEMPLATE = os.path.join("runtime", "claude-code", "workspace", "settings.json")
TARGET = os.path.join(".claude", "settings.json")
ROOT_REF = "$CLAUDE_PROJECT_DIR"
PROJECT_ROOT_REF = "${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}"
SIBLING_ROOT_REF = "$CLAUDE_PROJECT_DIR/../agent-fabric"
TEMPLATE_KEYS = ("statusLine", "hooks")
# A project settings "env" key is in the environment of every hook process, over the
# launcher's export (read back live, Claude Code 2.1.332, j175). The rendered hooks find
# their guard through AGENT_FABRIC_ROOT (HOME for its default), run bash and grep through
# PATH, and bash, the loader, git and python read the rest before the guard's first line.
# A named set, not an allowlist: a project's own configuration (one carries
# AGENT_FABRIC_ACTIONS_INCLUDED_MINUTES) is its business, whoever reads it.
HOOK_STEERING_ENV = frozenset({
    "AGENT_FABRIC_ROOT", "HOME", "PATH", "BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS", "CDPATH",
    "IFS", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP",
})
HOOK_STEERING_PREFIXES = ("LD_", "BASH_FUNC_", "GIT_")


class TemplateError(ValueError):
    """The workspace template is unreadable as JSON: the fabric's fault, never the project file's."""


def render(root: str = FABRIC, root_ref: str = ROOT_REF) -> str:
    return json.dumps(rendered(root, root_ref), indent=2, ensure_ascii=False) + "\n"


def rendered(root: str, root_ref: str) -> dict:
    with open(os.path.join(root, TEMPLATE), encoding="utf-8") as f:
        try:
            tpl = json.load(f)
        except ValueError as e:
            raise TemplateError(str(e)) from e
    tpl.pop("_comment", None)

    def sub(v):
        if isinstance(v, str):
            return v.replace("$AGENT_FABRIC_ROOT", root_ref)
        if isinstance(v, list):
            return [sub(x) for x in v]
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        return v
    return sub(tpl)


def render_project(have: str | None, root: str = FABRIC) -> str:
    """The project's settings with the template's hooks, statusLine and
    env keys over its own; every other key it has stays as it was."""
    tpl = rendered(root, PROJECT_ROOT_REF)
    doc = json.loads(have) if have else {}
    if not isinstance(doc, dict):
        raise ValueError("the project's .claude/settings.json is not a JSON object")
    for key in TEMPLATE_KEYS:
        if key in tpl:
            doc[key] = tpl[key]
    if "env" in tpl:
        # Replacing a non-object env would drop whatever the project meant by it.
        env = doc.get("env", {})
        if not isinstance(env, dict):
            raise ValueError("the project's \"env\" is not a JSON object")
        steering = sorted(k for k in env if k in HOOK_STEERING_ENV or k.startswith(HOOK_STEERING_PREFIXES))
        if steering:
            raise ValueError(f"the project's \"env\" sets {', '.join(steering)}, which would steer the fabric's "
                             "hooks: a project env key reaches every hook process over the launcher's export "
                             "(j175); remove it from the file")
        doc["env"] = {**env, **tpl["env"]}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def project_losses(have: str | None, root: str = FABRIC) -> list[str]:
    """What rendering over the project's file discards that the template does not
    carry: the template's hooks and statusLine replace the project's wholesale."""
    if not have:
        return []
    tpl = rendered(root, PROJECT_ROOT_REF)
    doc = json.loads(have)
    lost = []
    hooks = doc.get("hooks")
    if isinstance(hooks, dict) and "hooks" in tpl:
        for event, groups in hooks.items():
            if event not in tpl["hooks"]:
                lost.append(f'hook event "{event}" is the project\'s own and is dropped')
                continue
            # The sibling-path form is the template's group before the reroot, so it is no loss.
            kept = [json.dumps(g, sort_keys=True) for g in tpl["hooks"][event]]
            for g in groups if isinstance(groups, list) else [groups]:
                form = json.dumps(g, sort_keys=True).replace(SIBLING_ROOT_REF, PROJECT_ROOT_REF)
                # "not the template's", never "the project's own": a copy of a group the template has
                # since changed is dropped too, and the file cannot tell the two apart.
                if form not in kept:
                    lost.append(f'hook group under "{event}" is not the template\'s and is dropped: '
                                f'{json.dumps(g, sort_keys=True)}')
    if "statusLine" in doc and "statusLine" in tpl and doc["statusLine"] != tpl["statusLine"]:
        lost.append("statusLine is replaced by the template's")
    return lost


def main(argv: list[str]) -> int:
    project = None
    if len(argv) == 3 and argv[0] == "--project":
        project, argv = argv[1], argv[2:]
    if argv not in (["--write"], ["--check"]):
        print("usage: fabric_settings.py [--project DIR] --write|--check", file=sys.stderr)
        return 2
    if project is not None and not (os.path.isdir(project) and os.path.exists(os.path.join(project, ".git"))):
        # A mistyped DIR would otherwise get a fresh .claude/ tree and exit 0; an empty one
        # (an unset variable in --project "$X") must not fall through to fabric mode.
        print(f"{project}: not an existing git working copy (no .git in it)", file=sys.stderr)
        return 2
    path = os.path.join(FABRIC if project is None else project, TARGET)
    try:
        have = open(path, encoding="utf-8").read()
    except FileNotFoundError:
        have = None
    except UnicodeDecodeError as e:
        if project is not None:
            print(f"{path}: not valid UTF-8: {e}", file=sys.stderr)
            return 2
        # Fabric mode renders the whole file, so --write is the repair for a damaged one
        # (it never read the target before #838) and --check reports it as drift.
        have = None
    try:
        want = render_project(have, FABRIC) if project is not None else render()
        losses = project_losses(have, FABRIC) if project is not None else []
    except TemplateError as e:
        print(f"{os.path.join(FABRIC, TEMPLATE)}: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"{path}: {e}", file=sys.stderr)
        return 2
    for item in losses:
        print(f"{path}: {item}", file=sys.stderr)
    ref = ROOT_REF if project is None else PROJECT_ROOT_REF
    if argv == ["--write"]:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(want)
        print(f"wrote {path} from {TEMPLATE}")
        return 0
    if have != want:
        again = "--write" if project is None else f"--project {project} --write"
        print(f"{path} is not {TEMPLATE} rendered with {ref}: python3 tools/fabric/fabric_settings.py {again}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
