"""tests/grant_world.py — a scratch fleet for the sealed-handoff suites (agent-fabric ADR-076): an operator repository
whose origin/main stands for the merged identities, a root (the parent), a granter child and a recipient child, each a
scratch home with its own keyring (never $HOME/.gnupg), and a fake provider.

    w = World(tmp)                      # builds everything; w.granter / w.recipient are role envs
    with w.acting(w.granter): ...       # os.environ is that role's, for an in-process call
    w.add_minting_key(b"value")         # the root puts client/gzapi/TOKEN_MINTER.gpg in the granter's store, the granter takes it
    w.provider                          # the fake provider module (secretstore.providers.fake_edge)

The fake provider keeps its calls and can be told to fail; its token value is a marker the suite looks for. Logins and
roles: the granter is `architect-cto`, the recipient `edge-hosting`; the root is whoever runs the suite."""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "fabric", "secret_store.py")
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from git_env import scrub_process_env  # noqa: E402
scrub_process_env()
import secret_store  # noqa: E402
from instance_fixtures import write_secrets_instance  # noqa: E402

MINTER = "client/gzapi/TOKEN_MINTER.gpg"
READ = "client/gzapi/EDGE_READ_TOKEN.gpg"
MINTING_KEY_VALUE = "fixture-minting-key-0001"
TOKEN_MARKER = b"FIXTURE-TOKEN-VALUE-6f1d9c2a"
REQUEST = "0194c000-0000-7000-8000-000000000001"

PROVIDER_SOURCE = f'''
from secretstore import providers
carries_expiry = True
calls = []
fail = set()
seen_key = []
hooks = []
def mint(scope, expires):
    calls.append(("mint", tuple(scope), expires))
    seen_key.append(providers.minting_key())
    if "mint" in fail:
        raise RuntimeError("provider down")
    if "badvalue" in fail:
        return "tok-1", "not bytes"
    return "tok-1", {TOKEN_MARKER!r}
def revoke(token_id):
    calls.append(("revoke", token_id))
    seen_key.append(providers.minting_key())
    if "revoke" in fail:
        raise RuntimeError("revoke refused")
def widen(token_id, permissions):
    for hook in hooks:
        hook()
    calls.append(("widen", token_id, tuple(permissions)))
    if "widen" in fail:
        raise RuntimeError("widen refused")
def narrow(token_id, permissions):
    calls.append(("narrow", token_id, tuple(permissions)))
    if "narrow" in fail:
        raise RuntimeError("narrow refused")
'''


class World:
    def __init__(self, tmp: str):
        self.tmp = tmp
        self.gnupgs: list[str] = []
        self.fabric = os.path.join(tmp, "fabric")
        os.makedirs(os.path.join(self.fabric, "identities", "keys"))
        os.makedirs(os.path.join(self.fabric, "identities", "roles"))
        os.makedirs(os.path.join(self.fabric, "policies"))
        os.makedirs(os.path.join(self.fabric, "projects"))
        write_secrets_instance(self.fabric)
        self.fixture = self._role("fixture")
        self.root, self.granter, self.recipient = self._role("root"), self._role("granter"), self._role("recipient")
        self._git(self.fabric, "init", "-q", "-b", "main")
        self.remote = os.path.join(tmp, "granter-remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True, env=self.fixture)
        self.rremote = os.path.join(tmp, "recipient-remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.rremote], check=True, env=self.fixture)
        self.root_id = secret_store.mint_agent_id(secret_store.born_ms_of("2026-01-14 21:27:33 +0100"))
        self.granter_id = secret_store.mint_agent_id(secret_store.born_ms_of("now"))
        self.recipient_id = secret_store.mint_agent_id(secret_store.born_ms_of("now"))
        self.store = self.granter["AGENT_FABRIC_SECRET_STORE"]
        self.mirror = os.path.join(tmp, "root", ".local", "share", "agent-fabric", "children", self.granter_id)
        self._run(self.root, "init", "--agent-id", self.root_id)
        self._run(self.root, "certify", "--root")
        self._enrol(self.granter, self.granter_id, self.remote, "architect-cto")
        self._enrol(self.recipient, self.recipient_id, self.rremote, "edge-hosting")
        self.write_operator()
        subprocess.run(["git", "clone", "-q", self.remote, self.mirror], check=True, env=self.root, capture_output=True)
        self._run(self.root, "trust-base", "--store", self.mirror)
        self.rmirror = os.path.join(tmp, "root", ".local", "share", "agent-fabric", "children", self.recipient_id)
        subprocess.run(["git", "clone", "-q", self.rremote, self.rmirror], check=True, env=self.root, capture_output=True)
        self._run(self.root, "trust-base", "--store", self.rmirror)
        self.provider_dir = os.path.join(tmp, "providers")
        os.makedirs(self.provider_dir)
        with open(os.path.join(self.provider_dir, "edge.py"), "w") as fh:
            fh.write(PROVIDER_SOURCE)
        from secretstore import providers
        providers.__path__.append(self.provider_dir)
        self._providers = providers
        self.provider = providers.load("edge")

    # ── scratch roles and git ────────────────────────────────────────────────────────────────────────────────
    def _role(self, name: str) -> dict:
        h, g = os.path.join(self.tmp, name), os.path.join(self.tmp, f"{name}-gnupg")
        os.makedirs(h)
        os.makedirs(g, mode=0o700)
        self.gnupgs.append(g)
        return {**{k: v for k, v in os.environ.items() if not k.startswith(("AGENT_FABRIC_", "GITHUB_", "CLAUDE", "GIT_"))},
                "HOME": h, "GNUPGHOME": g, "AGENT_FABRIC_ROOT": self.fabric, "AGENT_FABRIC_OPERATOR": self.fabric,
                "AGENT_FABRIC_SECRET_STORE": os.path.join(h, "store"), "GIT_CONFIG_GLOBAL": os.path.join(h, ".gitconfig"),
                "GIT_CONFIG_NOSYSTEM": "1"}

    def _git(self, repo: str, *a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                              env=self.fixture, check=True, capture_output=True, text=True)

    def git(self, env: dict, repo: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", repo, *args], env=env, capture_output=True, text=True, errors="replace")

    def _run(self, env: dict, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
        r = subprocess.run([sys.executable, TOOL, *args], env=env, input=stdin, cwd=self.tmp, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"store {' '.join(args[:2])}: {r.stderr[-400:]}")
        return r

    def publish(self) -> None:
        self._git(self.fabric, "add", "-A")
        self._git(self.fabric, "commit", "-q", "--allow-empty", "-m", "operator")
        self._git(self.fabric, "update-ref", "refs/remotes/origin/main", "HEAD")

    def _enrol(self, env: dict, aid: str, remote: str, login: str) -> None:
        self._run(env, "init", "--agent-id", aid, "--remote", remote)
        store = env["AGENT_FABRIC_SECRET_STORE"]
        self.git(env, store, "push", "-q", "origin", "HEAD:main")
        exported = os.path.join(self.tmp, f"{login}.asc")
        fpr = open(os.path.join(store, ".gpg-id")).read().split()[0]
        with open(exported, "w") as fh:
            subprocess.run(["gpg", "--armor", "--export", fpr], env=env, check=True, stdout=fh)
        self._run(self.root, "certify", login, exported)
        self.publish()

    # ── the operator's files ─────────────────────────────────────────────────────────────────────────────────
    def write_operator(self, *, policy: object = "default", registry: object = None, clients: object = None) -> None:
        def put(rel: str, doc: object) -> None:
            path = os.path.join(self.fabric, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if doc is None:
                if os.path.exists(path):
                    os.remove(path)
                return
            with open(path, "w") as fh:
                json.dump(doc, fh)
        put("identities/roles/catalog.json", {"roles": [{"id": r} for r in ("architect-cto", "edge-hosting", "python-dev", "reviewer")]})
        put("policies/authority.json", {"role_definitions": []})
        put("projects/registry.json", registry or {"projects": {"gzapp": {"client": "gzapi"}}})
        put("projects/clients.json", clients or {"clients": {"gzapi": {}}})
        put("policies/handoff-grants.json", self.policy() if policy == "default" else policy)
        self.publish()

    def policy(self, entries: tuple[str, ...] = (READ,), role: str = "architect-cto") -> dict:
        return {"schema": 1, "grants": [{"granter_role": role, "provider": "edge", "project": "gzapp", "minting_key": MINTER,
                                         "recipients": [{"role": "edge-hosting", "entries": list(entries)}]}]}

    # ── the granter's store ──────────────────────────────────────────────────────────────────────────────────
    def add_minting_key(self, value: str = MINTING_KEY_VALUE) -> None:
        self._run(self.root, "put", "architect-cto", "TOKEN_MINTER", "--client", "gzapi", stdin=value)
        self._run(self.granter, "set", "OWN", stdin="o1")  # the child's next write takes the parent's put, verified
        self.git(self.granter, self.store, "push", "-q", "origin", "HEAD:main")

    @contextlib.contextmanager
    def acting(self, env: dict):
        """os.environ is `env` for an in-process call (the suite's own environment is not the role's)."""
        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(env)
        try:
            yield
        finally:
            os.environ.clear()
            os.environ.update(saved)

    def reset_provider(self) -> types.ModuleType:
        self.provider.calls.clear()
        self.provider.fail.clear()
        self.provider.seen_key.clear()
        self.provider.hooks.clear()
        return self.provider

    def close(self) -> None:
        import sys as _s
        if self.provider_dir in self._providers.__path__:
            self._providers.__path__.remove(self.provider_dir)
        _s.modules.pop("secretstore.providers.edge", None)
        for g in self.gnupgs:
            subprocess.run(["gpgconf", "--homedir", g, "--kill", "all"], capture_output=True)
        shutil.rmtree(self.tmp, ignore_errors=True)


def make_world() -> World:
    return World(tempfile.mkdtemp(prefix="grant-world-", dir=os.environ.get("TMPDIR")))
