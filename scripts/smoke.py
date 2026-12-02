#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Run a built phabfive and prove it works, before it is signed or published.

v0.10.0-rc.1 shipped six standalone executables that could not start at all:
phabfive imported click without declaring it, so a fresh resolve installed no
click and importing phabfive.cli died. Every release job reported success,
because nothing in the pipeline ever ran what it had just built.

This is what runs it. One script for every artifact -- the one-file
executables, the wheel installed into a clean venv, and the tree inside the
container image -- so the checks cannot drift apart between them.

    python scripts/smoke.py --executable dist/phabfive-linux-amd64
    python scripts/smoke.py --venv /tmp/fresh-venv
    python scripts/smoke.py --venv .venv --expect-version 0.10.0.dev0

phabfive is also a library, and --venv adds a check for that: the wheel has
to import and resolve every name in phabfive.__all__ without dragging in the
CLI. Note that phabfive/__init__.py reaches its modules through
import_module(<variable>), which PyInstaller's module graph cannot follow --
the frozen builds are whole only because phabfive/cli/ imports every library
module statically. A module that only _LAZY reaches needs a --hidden-import in
the release workflow, and nothing here would catch its absence: the library
check runs for --venv only.

Deliberately imports nothing outside the standard library: it has to run on a
bare CI runner and inside a distro image that has no pip.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# A token is format-checked before any request is made, so a smoke token has
# to look real: exactly 32 characters of [a-zA-Z0-9-] (constants.VALIDATORS).
SMOKE_TOKEN = "api-smoketest0000000000000000000"

# The discard port. Refuses instantly rather than hanging, which is what makes
# an offline connection-error check fast and reliable.
DEAD_URL = "http://127.0.0.1:9/api/"
# How a clean failure against DEAD_URL reads: the error names the server
DEAD_URL_ERROR = "Error: 127.0.0.1:9 could not be reached"

# This script lives in scripts/, so the corpus is one directory up.
REPOSITORY = Path(__file__).resolve().parent.parent

# Every command group phabfive exposes. Reaching each one's help proves its
# module was actually bundled, which is what the PyInstaller --hidden-import
# list is guessing at.
COMMAND_GROUPS = [
    "maniphest",
    "diffusion",
    "passphrase",
    "paste",
    "herald",
    "user",
    "cache",
    "spec",
]

# How much of PEP 440 normalization reaches --version depends on how phabfive
# was installed: a pip install of the wheel reports pyproject's "0.10.0-dev.0"
# verbatim, while uv's editable install reports the normalized "0.10.0.dev0".
# So only require that it looks like a version, and compare versions with
# canonical_version() rather than as strings.
VERSION_PATTERN = re.compile(r"^\d+\.\d+[0-9A-Za-z.\-+]*$")

# What phabfive/__init__.py reports when importlib.metadata has no phabfive to
# find. Importable, but never a real release artifact -- see check_version.
NO_METADATA_VERSION = "0.0.0+unknown"

# A frozen build that lost a module reports it as a traceback on stderr and
# still exits non-zero, which a "did it fail?" check alone would accept.
IMPORT_FAILURES = [
    "ModuleNotFoundError",
    "ImportError",
    "Traceback (most recent call last)",
]


class Failure(Exception):
    """A check that did not hold."""


def resolve_executable(args) -> str:
    """The phabfive to run: given directly, or found inside a venv."""
    if args.executable:
        if not os.path.isfile(args.executable):
            sys.exit(f"no such executable: {args.executable}")
        return os.path.abspath(args.executable)

    for relative in ("bin/phabfive", "Scripts/phabfive.exe", "Scripts/phabfive"):
        candidate = os.path.join(args.venv, *relative.split("/"))
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    sys.exit(f"no phabfive console script in venv: {args.venv}")


def resolve_python(venv) -> str:
    """The interpreter inside `venv`, for the library import check.

    Absolute but deliberately *not* resolved: bin/python is a symlink to the
    base interpreter, and following it lands outside the venv, where
    sys.prefix no longer finds pyvenv.cfg and the venv's site-packages is
    never put on sys.path. The check would then fail with ModuleNotFoundError
    on a wheel that installed perfectly. Hence os.path.abspath, never
    os.path.realpath or Path.resolve.
    """
    for relative in ("bin/python", "Scripts/python.exe", "Scripts/python"):
        candidate = os.path.join(venv, *relative.split("/"))
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    sys.exit(f"no python in venv: {venv}")


def smoke_env(home: str, url: str = DEAD_URL) -> dict:
    """An environment no real configuration can leak into.

    phabfive reads /etc/phabfive.yaml, ~/.config/phabfive.yaml, ~/.arcrc and
    a .arcconfig in the git root. A smoke run that picked one up could talk to
    a real instance, or block on the interactive setup wizard. Pointing HOME
    at an empty directory and running from there closes every path but the
    environment variables set here, which take precedence anyway.
    """
    env = dict(os.environ)
    env.update(
        {
            "HOME": home,
            "USERPROFILE": home,
            "PHORGE_HOST": url,
            "PHORGE_TOKEN": SMOKE_TOKEN,
            "PHORGE_CACHE": "0",
            "NO_COLOR": "1",
        }
    )
    # Inherited from the caller these would re-enable the completion cache or
    # point it back at a real directory, or record every check's run somewhere
    # outside HOME - under their current names or the deprecated PHAB_ ones,
    # which phabfive still honours.
    for key in list(env):
        if key.startswith("PHAB_") or key in (
            "PHORGE_CACHE_DIR",
            "PHORGE_SPACE",
            "PHORGE_PROFILE",
            "PHORGE_PROFILE_DIR",
            "PHORGE_PROFILE_KEEP",
        ):
            env.pop(key)
    return env


def run(executable: str, arguments: list, home: str, timeout: int, env_extra=None):
    """Run phabfive once and return (returncode, combined output)."""
    env = smoke_env(home)
    if env_extra:
        env.update(env_extra)

    try:
        completed = subprocess.run(
            [executable, *arguments],
            capture_output=True,
            text=True,
            timeout=timeout,
            # cwd is the empty HOME, so .arcconfig discovery walks a tree that
            # has no git root and no config to find.
            cwd=home,
            env=env,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise Failure(f"timed out after {timeout}s -- it is probably waiting for input")

    return completed.returncode, completed.stdout + completed.stderr


def expect_success(executable, arguments, home, timeout):
    """Run phabfive and require a clean exit."""
    code, output = run(executable, arguments, home, timeout)
    if code != 0:
        raise Failure(f"exited {code}\n{indent(output)}")
    return output


def indent(text: str) -> str:
    lines = text.strip().splitlines() or ["(no output)"]
    return "\n".join(f"    | {line}" for line in lines[:20])


def canonical_version(version: str) -> str:
    """Compare versions without caring which separators survived.

    "0.10.0-dev.0", "0.10.0.dev0" and "0.10.0dev0" are the same release; so
    are tag v0.10.0-rc.1 and the "0.10.0rc1" importlib.metadata may report.
    Dropping the separators makes all of them compare equal, which is enough
    to catch a binary built from the wrong revision.
    """
    return re.sub(r"[-._]", "", version).lower()


def check_version(executable, home, timeout, expected):
    """--version runs the whole eager import graph.

    Every module under phabfive/cli/ is imported at the top of
    phabfive/cli/__init__.py, so this alone is what catches an undeclared
    dependency like the missing click.

    A build that did not carry the distribution metadata does not fail to
    start: phabfive.__version__ falls back to NO_METADATA_VERSION so that a
    vendored or never-installed tree stays importable as a library. That
    string matches VERSION_PATTERN, and a run without --expect-version would
    go green on a build that lost its dist-info, so reject it outright. A
    release artifact has its metadata or it is broken.
    """
    output = expect_success(executable, ["--version"], home, timeout).strip()

    if not VERSION_PATTERN.match(output):
        raise Failure(f"not a version: {output!r}")
    if output == NO_METADATA_VERSION:
        raise Failure(
            "reported the no-metadata fallback -- the build lost its dist-info"
        )
    if expected and canonical_version(output) != canonical_version(expected):
        raise Failure(f"reported {output!r}, expected {expected!r}")

    return output


# Run inside the venv's own interpreter. One program, so the whole library
# contract is one subprocess: the front door opens, the version is real, every
# promised name resolves, an app can be constructed from arguments without a
# request, and none of it drags in the CLI or changes the environment.
LIBRARY_PROGRAM = """
import json, os, sys
before = dict(os.environ)
import phabfive

heavy = [n for n in ("phabricator", "requests", "rich", "typer", "click")
         if n in sys.modules]
missing = [n for n in phabfive.__all__ if not hasattr(phabfive, n)]
maniphest = phabfive.Maniphest(url=%(url)r, token=%(token)r)
cli = [n for n in ("typer", "click", "InquirerPy", "rich", "phabfive.cli")
       if n in sys.modules]
json.dump(
    {"version": phabfive.__version__, "heavy": heavy, "missing": missing,
     "cli": cli, "environ": before == dict(os.environ),
     "requested": maniphest.phab.is_built,
     "names": len(phabfive.__all__)},
    sys.stdout,
)
""" % {"url": DEAD_URL, "token": SMOKE_TOKEN}


def check_library_import(python, home, timeout):
    """`import phabfive` works, promises what it says, and stays cheap.

    tests/test_public_api.py covers this against the source tree; this covers
    it against the artifact a consumer actually installs. It is the only check
    that treats phabfive as a library rather than a command, so it is what
    would catch a build that stopped shipping a module, a py.typed that went
    missing, or a dependency only the library path needs going undeclared.

    Venv only: a one-file executable has no interpreter to drive, and is not a
    library consumer.
    """
    code, output = run(python, ["-c", LIBRARY_PROGRAM], home, timeout)
    if code != 0:
        raise Failure(f"import phabfive failed\n{indent(output)}")

    try:
        result = json.loads(output)
    except json.JSONDecodeError:
        raise Failure(f"no result\n{indent(output)}")

    if result["missing"]:
        raise Failure(
            f"__all__ promises names that do not resolve: {result['missing']}"
        )
    if result["version"] == NO_METADATA_VERSION:
        raise Failure("imported, but the distribution metadata is missing")
    if result["heavy"]:
        raise Failure(
            f"a bare `import phabfive` pulled in {', '.join(result['heavy'])}"
        )
    if result["cli"]:
        raise Failure(
            f"touching the public names or constructing an app imported "
            f"{', '.join(result['cli'])}"
        )
    if not result["environ"]:
        raise Failure("importing phabfive changed os.environ")
    if result["requested"]:
        raise Failure("constructing an app made a request")

    return f"{result['names']} names, nothing eager"


def check_help(executable, home, timeout):
    """Root help lists every group and ends with the agent footer."""
    output = expect_success(executable, ["--help"], home, timeout)

    for group in COMMAND_GROUPS + ["edit"]:
        if group not in output:
            raise Failure(f"--help does not mention {group!r}")

    # Written by AgentFooterGroup.format_epilog, a click rendering path.
    if "Are you an AI?" not in output:
        raise Failure("--help is missing the agent resources footer")

    return "lists " + ", ".join(COMMAND_GROUPS)


def check_group_help(executable, group, home, timeout):
    """Each group's help proves its module is really in the bundle."""
    expect_success(executable, [group, "--help"], home, timeout)
    return "ok"


def check_skill(executable, home, timeout):
    """--skill reads phabfive/SKILL.md through importlib.resources.

    A data file, not a module: a one-file build without --collect-data
    phabfive, or a wheel that dropped the non-Python file, fails only here.
    """
    output = expect_success(executable, ["--skill"], home, timeout)

    if not output.startswith("---"):
        raise Failure(f"does not start with YAML frontmatter: {output[:60]!r}")
    if "name: phabfive" not in output:
        raise Failure("frontmatter does not name the skill")

    lines = len(output.splitlines())
    if lines < 300:
        raise Failure(f"only {lines} lines -- SKILL.md looks truncated")

    return f"{lines} lines"


def completion_var(program):
    """Name the completion variable the way typer derives it.

    typer.core builds it as

        f"_{prog_name}_COMPLETE".replace("-", "_").upper()

    which is click's pre-8.2 rule: "-" becomes "_" and a "." is left alone.
    click 8.2 started mapping dots too, so the two rules agree on every name
    without a dot and disagree on exactly one asset -- the Windows .exe. Since
    phabfive is a typer app, typer's TyperGroup is what runs, so follow typer.
    """
    return f"_{program}_COMPLETE".replace("-", "_").upper()


def program_name(executable, home, timeout):
    """Ask the binary what it calls itself, rather than guessing.

    click derives the completion variable from sys.argv[0], so the variable
    follows whatever the binary is named -- and the release renames every
    executable to phabfive-<os>-<arch> before smoke testing it. A hardcoded
    _PHABFIVE_COMPLETE reaches none of them: the renamed binary never sees an
    instruction, falls through to an ordinary run with no arguments, prints
    usage and exits 2, which reads exactly like broken completion.

    Deriving the name from the file name instead would be a second guess:
    console scripts trim a ".exe" off sys.argv[0] and frozen binaries do not,
    so the two disagree on Windows. The "Usage:" line is what click itself
    resolved, so it is right on every platform.
    """
    code, output = run(executable, ["--help"], home, timeout)
    match = re.search(r"^Usage:\s+(\S+)", output, re.MULTILINE)
    if code != 0 or not match:
        # Not fatal on its own -- check_help reports a broken --help.
        return os.path.basename(executable)
    return match.group(1)


def check_completion(executable, home, timeout):
    """Drive click's completion protocol the way a shell does.

    This is the code path that broke: phabfive/cli/shell_completion.py builds
    click CompletionItems, and MonogramGroup offers the monogram letters.
    """
    program = program_name(executable, home, timeout)
    code, output = run(
        executable,
        [],
        home,
        timeout,
        env_extra={
            completion_var(program): "complete_bash",
            "COMP_WORDS": f"{program} ",
            "COMP_CWORD": "1",
        },
    )

    if code != 0:
        raise Failure(f"completion exited {code}\n{indent(output)}")

    offered = output.split()
    for expected in ["maniphest", "T"]:
        if expected not in offered:
            raise Failure(f"completion did not offer {expected!r}: {offered[:12]}")

    return f"offers {len(offered)} candidates"


#: A spec this script writes for itself, rather than reading one from the
#: repository. Deliberately minimal: what is under test is that
#: `phabfive.spec` is reachable and that validating needs no configuration,
#: not what any particular shipped file contains.
SMOKE_SPEC = """spec: phorge/v1alpha1
kind: search
metadata:
  name: smoke
searches:
  - type: task
    search:
      status: open
"""


def check_spec_validate_offline(executable, home, timeout):
    """`spec validate --offline` on a spec this check writes, no configuration.

    The only check that reaches phabfive/spec/ in a frozen build. Every
    other command imports its app module, which PyInstaller follows; the
    spec subpackage is reached through `phabfive/__init__.py`'s `_LAZY`
    table, which it cannot, so a missing `--hidden-import phabfive.spec`
    shows up here and nowhere else.

    It also pins the promise the subpackage is built on: no token, no URL,
    no ~/.arcrc and no network, on a HOME that has nothing in it.

    The spec is written here rather than read from `specs/`, because this
    script does not always run inside a checkout. The Dockerfile copies it
    to `/tmp/smoke.py` and nothing else, so `REPOSITORY` resolved to `/` and
    the shipped corpus was not there at all - green on every executable and
    every wheel, red only inside the image, which is where v0.11.0-rc.1
    found it. A check that needs the repository cannot be the check that
    runs where the repository is absent.
    """
    spec_file = Path(home) / "smoke-spec.yaml"
    spec_file.write_text(SMOKE_SPEC, encoding="utf-8")

    code, output = run(
        executable, ["spec", "validate", str(spec_file), "--offline"], home, timeout
    )

    for marker in IMPORT_FAILURES:
        if marker in output:
            raise Failure(f"broke on an import\n{indent(output)}")

    if code != 0:
        raise Failure(f"exit {code} on a shipped spec\n{indent(output)}")
    if "no problems found" not in output:
        raise Failure(f"no clean report\n{indent(output)}")

    return "shipped spec validates clean"


def check_offline_command(executable, arguments, home, timeout):
    """Run a real command against an endpoint that is not there.

    The only check that reaches lazily imported code. requests, phabfive.core,
    phabfive.display and the app modules are imported inside command bodies,
    so --version and --help never touch them -- requests was undeclared for
    exactly as long as click was, and no amount of help output would show it.

    Failing to connect is the expected outcome. What is being checked is that
    it fails *cleanly*, rather than dying on an import on the way there.
    """
    code, output = run(executable, arguments, home, timeout)

    for marker in IMPORT_FAILURES:
        if marker in output:
            raise Failure(
                f"broke on an import rather than on the network\n{indent(output)}"
            )

    if code == 0:
        raise Failure(f"unexpectedly succeeded against {DEAD_URL}\n{indent(output)}")
    if DEAD_URL_ERROR not in output:
        raise Failure(f"no clean connection error\n{indent(output)}")

    return "clean connection error"


def check_profile(executable, home, timeout):
    """Record an offline run with --profile, then find it with profile --list.

    The recorder hooks into the Conduit client, the retry policy and logging,
    so a run that fails to connect still passes through most of it, and
    building and writing the profile is the rest.
    """
    env = {"PHORGE_PROFILE_DIR": os.path.join(home, "profiles")}
    code, output = run(
        executable,
        ["--profile", "--format=json", "user", "whoami"],
        home,
        timeout,
        env_extra=env,
    )
    for marker in IMPORT_FAILURES:
        if marker in output:
            raise Failure(f"broke on an import\n{indent(output)}")
    if "Profile saved to" not in output:
        raise Failure(f"no profile was saved\n{indent(output)}")

    code, output = run(
        executable,
        ["--format=value", "profile", "--list"],
        home,
        timeout,
        env_extra=env,
    )
    if code != 0 or "profile-" not in output:
        raise Failure(f"profile --list did not find it\n{indent(output)}")
    return "recorded and listed"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--executable", help="path to a phabfive executable")
    target.add_argument(
        "--venv", help="path to a venv holding a phabfive console script"
    )
    parser.add_argument(
        "--expect-version", help="exact PEP 440 version --version must report"
    )
    parser.add_argument(
        "--timeout", type=int, default=120, help="seconds per check (default: 120)"
    )
    args = parser.parse_args()

    executable = resolve_executable(args)
    print(f"smoke testing {executable}\n")

    checks = [
        (
            "--version",
            lambda home: check_version(
                executable, home, args.timeout, args.expect_version
            ),
        ),
        ("--help", lambda home: check_help(executable, home, args.timeout)),
    ]
    checks += [
        (
            f"{group} --help",
            (
                lambda g: (
                    lambda home: check_group_help(executable, g, home, args.timeout)
                )
            )(group),
        )
        for group in COMMAND_GROUPS
    ]
    checks += [
        ("--skill", lambda home: check_skill(executable, home, args.timeout)),
    ]
    if args.venv:
        # Only a venv has an interpreter to import phabfive with.
        python = resolve_python(args.venv)
        checks += [
            (
                "library import",
                lambda home: check_library_import(python, home, args.timeout),
            ),
        ]
    checks += [
        (
            "shell completion",
            lambda home: check_completion(executable, home, args.timeout),
        ),
        (
            "spec validate --offline",
            lambda home: check_spec_validate_offline(executable, home, args.timeout),
        ),
        (
            "user whoami (offline)",
            lambda home: check_offline_command(
                executable, ["user", "whoami"], home, args.timeout
            ),
        ),
        (
            "maniphest show (offline)",
            lambda home: check_offline_command(
                executable,
                ["--format=json", "maniphest", "show", "T1"],
                home,
                args.timeout,
            ),
        ),
        (
            "maniphest show jsonl (offline)",
            lambda home: check_offline_command(
                executable,
                ["--format=jsonl", "maniphest", "show", "T1"],
                home,
                args.timeout,
            ),
        ),
        (
            "--profile (offline)",
            lambda home: check_profile(executable, home, args.timeout),
        ),
    ]

    failures = []

    # A fresh HOME per check, so nothing one command writes can change what
    # the next one sees.
    for name, check in checks:
        with tempfile.TemporaryDirectory(prefix="phabfive-smoke-") as home:
            try:
                print(f"  ok   {name}: {check(home)}")
            except Failure as failure:
                print(f"  FAIL {name}: {failure}")
                failures.append(name)

    print()
    if failures:
        print(f"{len(failures)} of {len(checks)} checks failed: {', '.join(failures)}")
        return 1

    print(f"all {len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
