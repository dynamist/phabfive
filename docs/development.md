# Development Guide

This guide covers everything you need to contribute to phabfive. The first sections are what
every change needs; [Advanced Topics](#advanced-topics) at the end is for changes to packaging,
typing or the release artifacts.

## Quick Start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). Everything else is
installed into the project's virtual environment.

```bash
git clone https://github.com/dynamist/phabfive.git
cd phabfive
make install          # or: uv sync --group dev

uv run pytest         # the unit tests need no Phorge
uv run phabfive --help
```

`uv run phabfive` runs the CLI from your working tree, so a change is live as soon as you save it.

### Run It Against a Local Phorge

Commands that talk to a server need one. Never try out commands that change data on a real
instance: start a disposable Phorge instead. It runs in a local k3d cluster, so it needs Docker
and [mise](https://mise.jdx.dev/):

```bash
make tools                   # k3d, kubectl and kubeconform, pinned in mise.toml
make up                      # build and deploy Phorge, follow the logs until it is ready

export PHORGE_HOST=http://phorge.localhost
export PHORGE_TOKEN=api-supersecr3tapikeyfordevelop1
uv run phabfive user whoami
uv run phabfive maniphest search --tag '*'
```

The instance comes seeded with users, projects, tasks and repositories, and anything you
create, edit or delete there is safe to lose. `make down` stops it and keeps the data,
`make reset` throws it away. The [Phorge Setup](phorge-setup.md) guide describes the seed
data, other Phorge versions and troubleshooting.

## Before You Commit

CI fails on unformatted code and on type errors, so run these before every commit:

```bash
uv run ruff check phabfive/ tests/
uv run ruff format phabfive/ tests/
uv run mypy
uv run pytest
```

The repository also has a [pre-commit](https://pre-commit.com/) configuration that runs ruff,
mypy and a set of file checks on every commit. To use it, install the hooks once:

```bash
uvx pre-commit install
```

One of its hooks runs [trufflehog](https://github.com/trufflesecurity/trufflehog) to catch
committed secrets, so it has to be on your `PATH`.

## Running Tests

`pytest` runs the unit tests, which need no server:

```bash
uv run pytest                        # every unit test
uv run pytest tests/test_foo.py      # one file
uv run pytest -k test_name           # tests matching a name
```

[tox](https://tox.wiki/) runs them on every supported Python version (3.11 to 3.14), using uv
through `tox-uv`. Versions you do not have installed are skipped by `make test`:

```bash
make test                     # every environment
uv run tox -e py313           # one Python version
uv run tox -e coverage        # coverage report
uv run tox -e mkdocs          # build the docs the way CI does
```

### End-to-End Tests

Two more suites run against the [local Phorge](#run-it-against-a-local-phorge). A plain
`pytest` skips them:

```bash
make test-e2e                        # the phabfive CLI against the deployed Phorge
make test-e2e PYTEST_ARGS="-k whoami"
make test-k8s                        # the deployment itself: seed data, ingress, isolation
```

Run `make test-e2e` when you change how phabfive talks to Phorge. To test against another
Phorge or Phabricator version, see [Phorge Versions](phorge-setup.md#phorge-versions); which
versions phabfive supports is in the [Support Matrix](support-matrix.md).

## Pull Requests

Pull requests are merged with rebase only, so keep each commit meaningful on its own.

Two workflows check a pull request:

- **Tests** runs the unit tests on every supported Python version and OS, then ruff, mypy and
  the docs build. A pull request that only changes documentation runs a single leg.
- **Kubernetes** validates the manifests, then deploys Phorge in k3d and runs the end-to-end
  tests. The deployment takes about four minutes, so a pull request only gets it when it is
  not a draft and touches something that can affect it: `phabfive/`, `k8s/`, `phorge/`,
  `tests/k8s/`, `tests/e2e/`, `scripts/*.sh`, `Makefile`, `mise.toml`, `pyproject.toml`,
  `uv.lock` or the workflow itself. The job summary of `Should we deploy?` says which rule
  decided.

So a green pull request has not necessarily met a real Phorge. To deploy anyway, for a draft or
a change the rules skip, add the `ci:k8s` label. It sticks, so later pushes keep deploying:

```bash
gh pr edit <number> --add-label ci:k8s
```

A `ci:phorge-<branch or tag>` or `ci:phabricator-<branch>` label tests those versions instead
of `stable`, see [Testing Against the Cluster](phorge-setup.md#testing-against-the-cluster).

## Building the Docs

The documentation is built with [MkDocs](https://www.mkdocs.org/) from `docs/`:

```bash
make docs             # serve with live reload at http://127.0.0.1:8000
```

CI builds it with `--strict`, so a warning such as a broken link fails the pull request. A new
page also needs an entry in the `nav` of `mkdocs.yml`. `uv run tox -e mkdocs` runs the same build locally.

## Advanced Topics

### Type Checking Details

mypy checks `phabfive/` with the configuration under `[tool.mypy]` in `pyproject.toml`. The
pre-commit hook runs the same `uv run mypy`, over the whole package whenever a file under
`phabfive/` changes, and the version comes from `uv.lock`, so the hook and CI cannot disagree.

mypy runs with `no_implicit_reexport`, which is what a consumer's mypy applies to
`from phabfive import Maniphest`. A module that re-exports a name has to say so, with `__all__`
or a redundant alias (`from phabfive.constants import is_machine_format as is_machine_format`),
and the `TYPE_CHECKING` block in `phabfive/__init__.py` is checked along with everything else.
The only modules allowed to lack types are `phabricator` and the optional `ptpython`, listed by
name; add a narrow `# type: ignore[code]` rather than widening that list or ignoring a module.

### Smoke Test a Build

The unit tests run against the source tree in the locked dev environment. That is not
what users get, and it is why an undeclared `click` dependency stayed invisible until
a release shipped six executables that could not start.

`scripts/smoke.py` runs a *built* phabfive and checks it actually works: `--version`
and `--help`, every command group's help, `--skill`, shell completion, and two real
commands against an unreachable endpoint to prove they fail on the network rather
than on a missing import. It only uses the standard library, so it runs anywhere --
on a bare CI runner and inside the container image alike.

```bash
make smoke                                      # unlocked install into a throwaway venv, then check it
python scripts/smoke.py --venv .venv            # check an existing venv
python scripts/smoke.py --executable dist/phabfive   # check a PyInstaller build
```

Run it after changing dependencies or packaging. The same script gates every artifact in the
release workflow and the container image build, so what you run locally is what CI runs.

### Building the Container Image

The `Dockerfile` builds a scratch image holding phabfive and a uv-managed Python under `/opt/phabfive`. The build runs `scripts/smoke.py` against the result in a `test` stage, and the final `scratch` stage copies from that stage -- so an image that cannot run is never produced.

```bash
make image             # phabfive:gnu, for glibc based images
make image LIBC=musl   # phabfive:musl, for Alpine based images
```

The image can't run by itself. To try it, copy it into another image:

```bash
printf 'FROM debian:trixie-slim\nCOPY --from=phabfive:gnu /opt/phabfive /opt/phabfive\nENTRYPOINT ["/opt/phabfive/bin/phabfive"]\n' \
  | docker build -t phabfive-try -
docker run --rm phabfive-try --help
```

### Releasing

Publishing to PyPI, the standalone executables and the container image is described in the
[Release Process](releasing.md).
