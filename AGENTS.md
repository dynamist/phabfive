# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Project Overview

phabfive is a CLI for Phabricator and Phorge. It provides commands for interacting with Passphrase, Diffusion, Paste, User, and Maniphest applications.

## Common Commands

```bash
# Install dependencies
uv sync --group dev

# Run the CLI
uv run phabfive --help

# Run tests
uv run pytest                        # quick test with current Python
uv run pytest tests/test_foo.py      # run single test file
uv run pytest -k test_name           # run specific test
uv run tox                           # test all Python versions (3.11-3.14)

# Lint, format and type check
uv run ruff check phabfive/ tests/
uv run ruff format phabfive/ tests/
uv run mypy                          # [tool.mypy] in pyproject.toml, checks phabfive/

# Local Phorge instance for testing, in the shared k3d cluster (see docs/phorge-setup.md)
make up                              # create/reuse the cluster, build and deploy Phorge
make reset && make up VERSION=master # stable (default), master or a tag like 2025.51 (remembered in .k8s/version)
make reset && make up VERSION=local  # the Phorge and Arcanist checkouts next to this repository, uncommitted changes too
make down                            # stop, keep data
make reset                           # delete the phorge namespace and its data
make creds                           # print the credentials of the running Phorge
make test-k8s                        # smoke, seed data and isolation tests against the cluster
make test-e2e                        # end-to-end tests of the CLI against the deployed Phorge

# Test against local Phorge (safe to run data-altering operations)
PHORGE_HOST=http://phorge.localhost PHORGE_TOKEN=api-supersecr3tapikeyfordevelop1 uv run phabfive ...

# Merge PRs (rebase only - merge and squash are disabled), see Before Merging below
gh pr merge --rebase --delete-branch
```

## Pre-commit Checks

**IMPORTANT: Always run before committing and pushing:**

```bash
uv run ruff check phabfive/ tests/
uv run ruff format phabfive/ tests/
uv run mypy
```

CI will fail if files are not properly formatted or do not type check. Run these commands before every commit to avoid CI failures.

mypy runs with `no_implicit_reexport`, as a consumer's mypy does, so a module re-exporting a name
says so with `__all__` or `import x as x`. Untyped third-party modules are allowed by name in
`[[tool.mypy.overrides]]` (only `phabricator` and `ptpython`); anything else gets a stub package
in the `test` group or a narrow `# type: ignore[code]`, never `ignore_errors`.

## Before Merging

No bot reviews pull requests: Greptile is no longer active in this repo, so do not wait for a
review from it. CI is the only automated gate, and `main` has no required checks, so
`gh pr merge` does not wait for it either:

```bash
gh pr checks <number>            # every check must pass, or be skipped for a stated reason
```

- A green run does not mean the CLI met a real Phorge - see the next section for when
  `Deploy and test ... in k3d` is skipped, and add `ci:k8s` when a change needs it
- A failure on one leg of the matrix that hit the job timeout is usually a flaky runner: rerun
  the failed jobs (`gh run rerun <run id> --failed`) before investigating
- Renovate's pull requests are decided by CI alone. Leave one whose `renovate/stability-days`
  status is pending until Renovate clears it: some update in it is younger than
  `minimumReleaseAge`

## The Kubernetes Check Is Gated

`Kubernetes / Deploy and test Phorge <version> in k3d` (or `Phabricator <branch>`) builds a k3d
cluster and a Phorge image, so it costs about four minutes, and `coexistence` far more. The
`decide` job in `.github/workflows/k8s.yml` decides whether a pull request pays for it:

- a push to `main`, the weekly `schedule` or a `workflow_dispatch` run always deploys
- the `ci:k8s` label, or a `ci:phorge-*` or `ci:phabricator-*` label, always deploys, draft or not
- a draft pull request otherwise never deploys
- otherwise it deploys only when the pull request touches `k8s/`, `phorge/`, `tests/k8s/`,
  `tests/e2e/`, `phabfive/`, `scripts/*.sh`, `Makefile`, `mise.toml`,
  `pyproject.toml`, `uv.lock` or `.github/workflows/k8s.yml`

The job summary always states which rule fired. So **a green pull request does not mean the CLI was
exercised against a real Phorge** - check whether `Deploy and test ... in k3d` ran, and add
`ci:k8s` if you need it:

```bash
gh pr edit <number> --add-label ci:k8s
```

The same job picks the Phorge versions the deploy matrix tests. A push to `main` and a pull request
test `stable`. A pull request labelled `ci:phorge-<branch or tag>` or `ci:phabricator-<branch>`
tests exactly those versions instead - any ref Phorge and Arcanist both have works once the label
exists, `master`, the release tags and `ci:phabricator-stable` are created. The weekly and manual runs are a full measurement: `stable`, `master`,
every release tag, found at run time, so a new Phorge release needs no workflow change,
`phabricator-stable` - Phabricator as Phacility left it, the closest stand-in for a Phacility-hosted
instance, which may carry patches that were never published - and `phabricator-master`. `master` runs
with `continue-on-error`: its breakage is a heads-up, not a failure.

```bash
gh pr edit <number> --add-label ci:phorge-master --add-label ci:phabricator-stable
gh workflow run k8s.yml -f versions="master 2025.51"
```

Adding or removing any other label does not rerun the workflow's jobs, and does not cancel a run in
progress.

The label is the manual override rather than an `/e2e-test` comment on purpose: it is sticky, so it
survives later pushes and "Re-run failed jobs", and it keeps the safe `pull_request` event. An
`issue_comment` trigger would run the default branch's copy of the workflow with a writable token
and report no check on the pull request. If a comment command is ever wanted, it should only add
this label, not run the job.

`Validate manifests` is never gated by the changed files - it is five seconds, and it is what
catches a broken overlay on a pull request that skips the deployment.

The `Tests` workflow is scoped the same way: a pull request that only changes documentation
(`docs/`, `mkdocs.yml`, top-level `*.md`, the issue and pull request templates) runs only Ubuntu on
3.13 - which still runs the tests that read the docs, lint and `mkdocs build --strict` - and no
fresh install. `phabfive/SKILL.md` ships in the package, so it is not documentation here. A push to
`main` always runs every leg.

## Support Matrix

`docs/support-matrix.md` states which Phorge and Phabricator versions phabfive works with, and
what fails where and why. Keep it true:

- A change that makes a feature work, or stop working, on some version updates its Known Gaps
  row in the same pull request, and the `phorge_older_than()` expectation in `tests/e2e` with it
- A change that relies on a Conduit method, constraint or field checks which versions have it.
  `make up VERSION=phabricator-stable` is the stand-in for Phacility-hosted Phabricator, which is live
  production and only ever gets read-only probes
- Where a version lacks a constraint or method, ask `phabfive/capabilities.py` rather than
  guessing at a version: nothing reports one over Conduit. A call site that already sends the
  constraint sends it as before, and only on `rejects_constraint` remembers that and falls back,
  so a server that has it is asked exactly what it always was - `search_projects` in
  `phabfive/project/fetchers.py` is the pattern
- A whole *method* a version lacks is asked about before it is called, never found out by
  calling: the `phabricator` client routes a method it was not told about to another one, so
  the error names `rule.search` where `herald.rule.search` was meant. `Herald.require_rule_search`
  is the pattern: `supports_method`, then a `PhabfiveUnsupportedException` whose sentence says
  which servers have it
- Something only Phorge `master` has is expected to fail everywhere else with `unreleased()`
  from `tests/phorge_versions.py`, strictly, `stable` included. When a release carries it the
  tests pass on `stable` unexpectedly, which fails the pull request leg on purpose: switch the
  mark to `missing_before("<that release>")` and name the release in the Known Gaps row.
  Herald is the one such feature today
- The weekly Kubernetes run is the full measurement. `.github/workflows/support-matrix.yml`
  reads it with `scripts/support_matrix.py --update-doc`: when it agrees with the run the doc
  cites, a bot commit to `main` moves "Last measured on" to it, and nothing else in the doc is
  ever written by a bot. Otherwise it opens or updates the issue "The support matrix no longer
  matches the weekly run" with the grid - a new release, a failure, or a strict xfail that
  passes (`X`: a gap has closed, so remove its marker and its Known Gaps row). Answer it by
  updating the Versions table and Known Gaps and citing that run; the next agreeing run closes
  it. After a change to `scripts/phorge-build-args.sh`, start a measurement by hand as the doc
  describes rather than waiting for Monday

## Architecture

### Public API (`__init__.py`)
- The package's `__all__` is the **promise**: `Phabfive`, the app classes, the exception
  types and `__version__`. Each submodule carries its own `__all__` listing its *full*
  public surface, and a name in a module's `__all__` but not the package's is public and
  reached one import deeper - `transitions`, `policy`, `constants`, `ordering`,
  `pagination` and friends are deliberately in that tier
- Names resolve through a PEP 562 module `__getattr__` against `_LAZY`, which maps each
  name to the module that exports it - the subpackage for an app class, not its `core`.
  `_SUBMODULES` resolves `phabfive.maniphest` and friends as attributes, and `__dir__`
  offers both. Resolved values are cached into `globals()`, so `__getattr__` runs once
  per name
- **Do not turn this into eager imports.** Two separate reasons: eagerly, `import
  phabfive` would pull in phabricator, requests, anyconfig and rich for a consumer who
  wants one class - and the `phabricator` package reads `~/.arcrc` and `./.arcconfig` as
  it imports, so that is file I/O, not just time. And `phabfive/cli/__init__.py` sets
  `os.environ["TYPER_USE_RICH"]` as it imports, so `cli` must stay out of `_SUBMODULES`:
  touching an attribute on `phabfive` must never mutate the process environment.
  `repl`, `setup`, `display`, `record_display`, `table`, `json_output` and `cache` stay
  out too: none of them is library code. `tests/test_public_api.py`
  asserts all of this out of process, because by the time the rest of the suite runs
  everything is already in `sys.modules`
- `__version__` is lazy too, and falls back to `0.0.0+unknown` rather than raising, so a
  vendored or never-installed tree stays importable. `--version` prints it, and
  `scripts/smoke.py` rejects that string, so an artifact that lost its dist-info still
  fails. Keep the literal `version("phabfive")` call: PyInstaller scans for it
- **Three places list the same names** - `__all__`, `_LAZY`, and the `TYPE_CHECKING`
  import block - and all three are load-bearing. `__all__` must be literal strings,
  because ruff cannot see a computed one and flags the TYPE_CHECKING imports as F401.
  mypy's `no_implicit_reexport` refuses to re-export a name missing from `__all__`. And a
  name in `__all__` and TYPE_CHECKING but missing from `_LAZY` type checks perfectly
  while raising `AttributeError` at runtime - which is why `tests/test_public_api.py`
  parses the file with `ast` and asserts the block equals `_LAZY`
- `__getattr__` returns **`object`, not `Any`**, so a consumer's typo is not silently
  well-typed. Correct names keep their real types from the TYPE_CHECKING block
- PyInstaller's module graph cannot follow `import_module(<variable>)`, so `_LAZY` is
  invisible to it. The frozen builds are whole only because `phabfive/cli/` imports
  every library module statically - a module only `_LAZY` reaches needs a
  `--hidden-import` in `.github/workflows/release.yml`
- `init_logging` lives in `phabfive/cli/log_setup.py`: configuring the root logger is
  the application's decision, never a library's
- typer, click, rich and InquirerPy stay unconditional runtime dependencies rather than
  moving behind a `[cli]` extra (#443). `[project.scripts]` installs unconditionally
  while extras do not, so `pip install phabfive` would ship a `phabfive` command that
  dies on `import typer`. The import-time cost is solved by the laziness above; what an
  extra would save is install weight

### CLI Layer (`cli/`)
- Uses `typer` for argument parsing with built-in shell completion
- Modular structure: `__init__.py` (main app), `maniphest.py`, `diffusion.py`, `paste.py`, `herald.py`, `user.py`, `passphrase.py`, `repl.py`
- Monogram shortcuts via `preprocess_monograms()`: `phabfive T123` expands to `phabfive maniphest show T123`
- Entry point: `cli_entrypoint()`
- Shell completion: `phabfive --install-completion bash|zsh|fish`

### Core Layer (`core.py`)
- `Phabfive` class: central configuration and API client management
- Loads config from `.arcconfig`, `~/.arcrc`, `~/.config/phabfive.yaml`, and environment variables
- Uses the `phabricator` library for Conduit API calls
- Output formatting: `rich`, `tree` and `table` (terminal), `yaml`, `json` and
  `jsonl` (machine-readable), `value` (bare values, for piping). `strict` is an alias
  for `yaml`, `ndjson` for `jsonl` and `simple` for `value`, all rewritten in argv by
  `preprocess_format_alias()`
- Every JSON emitter goes through `phabfive/json_output.py`, which is what keeps
  `json` and `jsonl` emitting the same records from the same builders
- Text that Phorge stores as Remarkup (task, project and repository descriptions) is
  marked by the formatters with `phabfive.text.remarkup()`. yaml prints it as a block
  when it has several lines, and json as a plain string. The rich and tree printers turn
  every multi-line value into lines through `phabfive.text.render_text()`, so rendering
  Remarkup for humans is a change to that one function. A task comment is a
  `CommentText`: the one string every format prints (date, author and `T1@2`, then the
  text), with its header and its Remarkup body kept apart for `render_text()`

### Feature Modules
Complex features use a consistent subpackage structure:
- `diffusion/`, `maniphest/`, and `passphrase/` follow this pattern:
  - `core.py` - main class inheriting from `Phabfive`
  - `display.py` - output formatting (passphrase)
  - `fetchers.py` - API data fetching (diffusion, maniphest)
  - `resolvers.py` - ID/name resolution (diffusion, maniphest)
  - `formatters.py` - output formatting (diffusion, maniphest)
  - `validators.py` - input validation (diffusion, maniphest)

### Simpler Modules
- `paste.py`, `user.py` - single-file implementations
- `transitions/` - state machine for task status/priority/column changes
- `herald/` - Herald rules, read-only: `herald.rule.search` is the only Herald method Conduit
  has. `formatters.py` is the one place that reads its field names. A rule's fields,
  conditions and actions are shown as Herald stores them and only PHIDs are named, so no
  table of labels has to follow Phorge. Its monogram is `HERALD_MONOGRAM`, and `H` is in
  `MONOGRAM_SHORTCUT` but **not** in `MONOGRAMS`: that table is also the spec format's
  reference grammar, and no spec key takes a rule yet. Rules are seeded by
  `phorge/seed/modules/herald.php` on every version, through the rule editor's own
  transactions, because nothing in Conduit creates one

### Completion Cache (`cache.py`)

- Server-backed shell completions are cached under `appdirs.user_cache_dir("phabfive")`,
  keyed by instance URL and token, with per-namespace TTLs from `CACHE_TTLS`
- Caching is **opt-in per call site**: `phabfive/cache.py` is called only from
  `cli/completers.py`, `cli/cache.py` and `cli/lookups.py`. Nothing wraps the API
  client, which is what keeps passphrase values out of the cache by construction.
  Do not add a transparent wrapper.
- The commands reach the cache too, but only through `Phabfive.lookup_store`: `None`
  on the class, so a program never writes to the user's cache directory, and a
  `cli.lookups.CommandLookups` that `cli/apps.py:new_app` gives every app, keyed by
  the app's own `conf`. `_from_parent` carries it to sibling apps, which is how
  `Edit.maniphest` gets it. Library code reads and writes it only at a call site
  written for it - today `Maniphest._get_api_status_map` (namespace `status-map`)
  and the `--icon` warning in `cli/lookups.py`
- `Phabfive.read_config()` is a classmethod so the cache can key entries by
  the endpoint without constructing `Phabfive()`, which validates a whole
  configuration the key does not need. Constructing makes no request any more -
  the client is built on first use - but that first use still costs an
  `update_interfaces` round trip before the lookup
- Every cache operation is best effort — a miss must never raise, or completion
  breaks
- A cached call site must use a fetch that **fails** on error. Helpers that
  answer a failure with invented defaults (`get_api_status_map`) must not be
  cached through, or the defaults get stored as if the server had said them —
  which is why completion has its own `_fetch_status_keys`, and the commands'
  status map goes through `fetch_api_status_map`, which raises
- `_get_board_columns` is the one API-backed completion that is deliberately
  not cached: it builds its own `Phabfive()` instead of going through
  `_get_values_with_api_fallback`, so it needs that refactor first
- `tests/conftest.py` disables the cache for the whole suite and provides the
  `enabled_cache` fixture that tests wanting it opt in with

### Configuration

Required: `PHORGE_TOKEN` and `PHORGE_HOST`. `PHORGE_HOST` is the instance
(`phorge.example.com` or `https://phorge.example.com`, a bare host reached over https
and a pasted `/api/` endpoint forgiven): the Conduit endpoint is `PHORGE_HOST/api/` and
every link is rooted at it. When the two come apart (issue #540), `PHORGE_API_HOST` and
`PHORGE_WEB_HOST` carry the halves, both or neither - half a pair is refused, since the
missing half cannot be derived. `Phabfive._resolve_hosts` settles them: the pair resolves
into `conf["PHORGE_HOST"]`, which always holds the root a reader opens, with no trailing
slash, and `conf["PHORGE_API_HOST"]` holds the endpoint when it differs. Readers of the
endpoint - the client, `_load_arcrc`, `cache._endpoint` - take `PHORGE_API_HOST` when it
is set and `PHORGE_HOST/api/` otherwise.

Every setting had a `PHAB_*` name before (`PHAB_URL` for `PHORGE_HOST`, `PHAB_API_URL`
and `PHAB_WEB_URL` for `PHORGE_API_HOST` and `PHORGE_WEB_HOST`, `PHAB_X` for `PHORGE_X`), listed
in `LEGACY_CONFIGURABLES`. `phabfive/settings.py` renames them wherever a setting can
be given - `modernize` for a mapping, `env_setting` for a reader that wants one value
straight from the environment - and warns once per process per place and name
(`warn_legacy`; `tests/conftest.py` forgets between tests). A `config` dict warns with
a `DeprecationWarning` instead, since that is a program's deprecation. The new name
wins when both are given. A reader that runs before `init_logging`, or during shell
completion - `cache.py`, `cli/profile.py:wants_profile` - reads under `settings.quiet()`
and leaves the warning to the command's own read. Nothing else may read
`os.environ["PHAB_*"]` or `os.environ["PHORGE_*"]` directly

Config precedence (later overrides earlier):
1. Hard-coded defaults
2. `/etc/phabfive.yaml`
3. `/etc/phabfive.d/*.yaml`
4. `~/.config/phabfive.yaml` (PHORGE_HOST/PHORGE_TOKEN deprecated here, use for PHORGE_SPACE/PHORGE_FALLBACK/PHORGE_CACHE/PHORGE_CACHE_TTL/PHORGE_CACHE_DIR/PHORGE_RETRY/PHORGE_BACKOFF_MAX/PHORGE_PACE/PHORGE_PROFILE/PHORGE_PROFILE_KEEP/PHORGE_PROFILE_DIR/PHORGE_PROFILER_ORIGIN)
5. `~/.config/phabfive.d/*.yaml`
6. `.arcconfig` in git root (provides PHORGE_HOST from `phabricator.uri`, and PHORGE_WORKBOARD
   from `phabfive.tags.workboard` in phabfive's own `phabfive` object, read strictly by
   `Phabfive._read_phabfive_block`. The command - never the library - applies it as the
   default `--tag` of `maniphest search`, `stats` and `create`; see `_default_tag` in
   `phabfive/cli/maniphest.py`). `.git` may be a file, as in a worktree. The whole file is
   `Phabfive.repository_config()`, a `RepositoryConfig`, which a discovered app keeps as
   `repository` (None when configured explicitly). `tags.hints` lives only there, never in
   `conf`: `phabfive hints` and the reminder on `create` read it through
   `phabfive/cli/hints.py`. `phabfive hints` constructs its app with `new_app(...,
   verify=False, select_host=None)`: it reports the configuration, so it never connects
   or prompts just to start
7. `~/.arcrc` (provides PHORGE_TOKEN for matched URL)
8. Environment variables

That order applies only when a class is constructed with no arguments. `Phabfive(url=,
token=, config=)` is explicit instead: defaults, then `config`, then `url`/`token`, and
nothing is discovered.

### Exceptions (`exceptions.py`)

- Library code raises a specific `PhabfiveException` subclass, never a bare
  `ValueError` or `PhabfiveException`; `tests/test_exceptions.py` pins it. A bad argument
  value is `PhabfiveInputException` (also a `ValueError`), something that does not exist
  is `PhabfiveNotFoundException` (also a `LookupError`). Each new type subclasses the one
  whose CLI handlers already answer its kind, so moving a raise to it never loses a handler
- `phabfive/conduit.py` is the only place that sees `phabricator.APIError` or `requests`
  exceptions: it translates them into `PhabfiveAPIException` (same `.code`, `.message` and
  `str()`) and `PhabfiveConnectionException`. Catch those; a test fails if any other
  module imports `requests` or names `APIError`, because such a handler would be dead code
- Tests that fake `__init__` and assign `.phab = MagicMock()` bypass `Conduit`, so their
  mocks must raise the phabfive types, not `APIError`
- `exceptions.py` stays standard-library only
- `cli_entrypoint` answers any `PhabfiveException` no command caught with one line and exit
  status 1. It runs outside click's main loop, so it leaves with `sys.exit`, never
  `typer.Exit`

### Retries (`retry.py`)

- One policy for every Conduit call: `phabfive/conduit.py` mounts an adapter built from the
  instance's `RetryPolicy` on each Resource - kept across a read's calls, so the pages of a
  search share a pooled connection, and fresh for every unsafe write - replacing the `phabricator` library's own retry
  (immediate, and willing to repeat a POST after a read timeout). `PHORGE_RETRY` and
  `PHORGE_BACKOFF_MAX` configure it; docs/retries.md is the user-facing description
- The policy is a `urllib3.Retry` subclass. urllib3 already retries a connect error for any
  method and a read error or retryable status only for an allowed method, so a read allows
  POST and a write allows nothing - which retries a write only when it never reached the
  server
- A write is retried like a read only inside `idempotent_writes()`. Mark a call site only
  when a second arrival changes nothing the first did not: setting fields of an existing
  object, or `diffusion.looksoon`, which only raises an existing repository's
  needs-update flag. `Maniphest.apply_task_edit` marks an edit whose transaction types
  are all in `IDEMPOTENT_TRANSACTIONS`. Never mark a create or a comment
- `is_read()` classifies by method name (`*search`, `*query`, `query*`, `get*`, `whoami`,
  `info`, `lookup`). A new read-only endpoint outside those shapes is treated as a write:
  safe, just not retried on a timeout
- Every wait goes through `phabfive.retry._sleep`, which tests replace. `tests/test_retry.py`
  fakes the transport at `urllib3.connectionpool.HTTPConnectionPool._make_request`, so the
  real adapter, Retry and client run and no socket is opened. It must pass on urllib3 1.26
  as well as 2.x, since `urllib3>=1.26` is the declared floor
- `Pacer` (`PHORGE_PACE`) spaces out the writes of a batch edit, in `edit_tasks_batch` and
  `Edit.apply_all`

### Profiling (`profiler.py`, `cli/profile.py`)

- `--profile` or `PHORGE_PROFILE` records a command as a Firefox Profiler processed profile
  (format version in `PROCESSED_PROFILE_VERSION`); `phabfive profile` serves it once from
  127.0.0.1 to `PHORGE_PROFILER_ORIGIN` through `/from-url/`. docs/profiling.md is the
  user-facing description
- **Licensing: written only from the public Firefox Profiler format** (its docs and type
  definitions), as Apache-2.0. Never copy or translate code from the profiler itself or
  from another tool that writes these profiles - both are MPL-2.0. The module docstring
  says so; keep it true
- The module-level `profiler` is off until `cli/profile.py:ProfileSession` starts it, and
  every hook is a no-op while it is off, so a program importing phabfive never records.
  Hooks sit in `conduit.Endpoint.__call__` (network), `retry` and `diffusion/waiting.py`
  (sleep, around `_sleep` rather than inside it, so test fakes keep their one-argument
  signature), `cache.get`/`set`, `cli/editor.py`, `cli/apps.py` and `cli/log_setup.py`
- Whatever is recorded must stay shareable: Conduit parameters go through
  `describe_params`, which drops private keys and keeps only a transaction's type, and
  log messages through `redact_text`. A prompt records its question, never its answer.
  A new hook that records free text needs the same treatment
- The samples are generated from the markers by `build_segments`, not sampled, so the
  timeline colours by what the run waited on
- `tests/conftest.py` sets `PHORGE_PROFILE=0` and a temporary `PHORGE_PROFILE_DIR` for every
  test, and switches the recorder off afterwards

### Editing (`edit/`)

- `phabfive.edit` is data only: `plan_task_edits` (`Edit.plan`) validates every task
  atomically and builds an `EditPlan`; `Edit.apply` sends one `TaskEdit`. Nothing under
  `phabfive/edit/` prints, prompts or reads stdin
- `phabfive/cli/edit_flow.py` is the command: `run_edit` reads IDs or stdin YAML, opens
  `$EDITOR`, reviews, confirms, previews, prints the summary and returns the exit status.
  `phabfive edit` and `maniphest edit` import it inside the function; tests patch
  `phabfive.cli.edit_flow.run_edit`
- `phabfive/cli/editor.py` holds `$EDITOR`, the prompts and `typer.confirm`

### Specs That Write: Create, Edit and Export

- `kind: create` and `kind: edit` are kept apart on purpose. `phabfive.spec.create`
  **never** sends an `objectIdentifier`; an edit document cannot bring an object into
  being. Do not merge them into an upsert: which of the two a file is decides what
  applying it twice does
- `kind: edit` is **never inferred** - its `tasks:` is spelled like a create's - and a
  create item carrying `task:` or `modified:` is refused with a sentence naming
  `kind: edit`. That refusal is what stops an edit that lost its kind from creating a
  duplicate; keep it when adding an object type
- `phabfive/spec/edit.py` is the vocabulary (standard library only): the identity key
  per object type, the `+`/`-` list grammar, the stamp. The edit keys are **derived**
  from the create declarations in `registry._edit_fields()`, so a key cannot drift
  between the two kinds - an export has to be readable as either
- `phabfive/edit/spec.py` is the planner. It builds no transaction: each key goes to
  `Maniphest.build_task_edit`, key by key so every problem is reported under its own
  key. A full-set list becomes "add these, remove whatever else is there"; nothing is
  ever sent as `.set`. Its three invariants are tested: a matching document plans
  nothing, applying twice is applying once, and `modified:` is compared **only when the
  item would change something** - otherwise the rerun after a successful or partial
  apply would be refused for the modification the first run made
- `phabfive/export/` writes values in **input grammar**, never display labels, which is
  why it is not a `--format` of `show`. `dump_spec` parses its own output back and falls
  back to JSON when YAML would not round-trip. An export says `interpolate: false`
- Adding an object type to edit and export: its section in `spec.edit.EDIT_OBJECT_KEYS`
  and `IDENTITY_KEYS`, its keys in `registry._EDITED`, a planner beside `_TaskPlanner`,
  an exporter in `phabfive/export/`, and the e2e round trip in
  `tests/e2e/test_export_edit.py` - an unchanged export must apply as no change.
  Passphrase cannot join: Phorge has no `passphrase.edit`

### Constructing an App

- **Library defaults, command choices.** `Phabfive(url=None, token=None, *, config=None,
  verify=False, select_host=None)`. By default constructing makes no request - `self.phab`
  is a `phabfive.conduit.Conduit` that builds the client and calls `update_interfaces` on
  first use. The command wants to fail fast, and to prompt for an `~/.arcrc` host, so it
  constructs through `phabfive/cli/apps.py` (`get_app`/`new_app`), which passes
  `verify=True, select_host=prompt_host` and applies `PHORGE_FALLBACK`. A new command must use
  `get_app` rather than constructing an app itself
- **No terminal, no process state in core.** Nothing under `phabfive/` outside `cli/`,
  `setup.py`, `repl.py` and the display modules may print, prompt, `sys.exit` or write
  `os.environ`/class-level output state as a side effect of constructing or calling a class.
  The InquirerPy host prompt lives in `cli/apps.py`; the yaml deprecation is `log.warning`;
  `/etc/phabfive` is named by `_site_config_base()` instead of rewriting `XDG_CONFIG_DIRS`
- **Output defaults are plain.** `_hyperlink_when` defaults to `"never"` and
  `_output_format` to `None`, so records a program receives hold `str`, not `rich.Text`.
  Every CLI command calls `_setup_output_options(ctx)` to get the terminal behaviour
- **Siblings share a client.** `Diffusion.passphrase` and `Edit.maniphest` are
  `cached_property`s built by `_from_parent()`. Never construct a sibling app inside
  another; it would discover the configuration and connect a second time
- `phabfive.core.Phabricator` is looked up when the client is built, so tests can keep
  patching it. Tests that fake `__init__` and assign `.phab = MagicMock()` bypass `Conduit`
  entirely, and have to assign sibling apps (`diffusion.passphrase = MagicMock()`) and any
  attribute a real instance has, such as `conf`

## AI Agent Usage

### UX Consistency Between Phorge Apps

When implementing new Phorge apps (countdown, paste, maniphest, etc.), **verify UX consistency** with existing apps:

1. **Compare CLI options**: Check that similar commands have similar options
   - Example: `maniphest show` vs `paste show` should have similar flags
   - Don't add options that don't exist in similar commands (e.g., `--show-description` when maniphest doesn't have it)

2. **Match output format structure**: Use the same nested structure as maniphest
   - Use `"Paste":` section like maniphest uses `"Task":` section
   - Fields should be capitalized (`Name`, `Status`, not `name`, `status`)
   - Author goes in the nested section, not at the top level

3. **Verify by comparing help output**:
   ```bash
   phabfive maniphest show --help
   phabfive paste show --help
   # These should have similar structure and options
   ```

4. **Reference maniphest as the canonical UX pattern** for Phorge apps - it's the most complete implementation

5. **Verify API field names**: Different Phorge apps use different API field names
   - maniphest: `fields.name`, transaction type `name`
   - paste: `fields.title`, transaction type `title`
   - description is often `fields.description.raw` (a dict, not a string)

6. **Verify search constraint names per endpoint**: `*.search` constraints are
   named per application and are not interchangeable
   - author filter: `paste.search` uses `authors`, `maniphest.search` uses `authorPHIDs`
   - assignee filter: `maniphest.search` uses `assigned`; `paste.search` has none
   - a wrong key fails with `ERR-INVALID-CONSTRAINT`, so check it against the
     instance before assuming another app's name carries over:
     ```bash
     curl -s "$PHORGE_HOST/paste.search" -d "api.token=$PHORGE_TOKEN" \
       -d 'constraints[authors][0]=PHID-USER-...'
     ```

7. **Display labels should match the Phorge web UI**, not the API field names
   - The web UI uses "Name" across all apps for the title/name field
   - So display `"Name": fields.get("title", "")` for paste (API field is "title", display label is "Name")

### Data-Altering Operations

**NEVER run create, edit, or delete operations on production instances.** Only run data-altering commands when explicitly overriding credentials with environment variables pointing to a test instance.

When using the local Phorge development instance, it is **safe to run data-altering operations** (create, edit, delete) without `--dry-run`:

```bash
PHORGE_HOST=http://phorge.localhost PHORGE_TOKEN=api-supersecr3tapikeyfordevelop1 uv run phabfive maniphest create "Test task"
PHORGE_HOST=http://phorge.localhost PHORGE_TOKEN=api-supersecr3tapikeyfordevelop1 uv run phabfive maniphest edit T123 --status=resolved
```

This is a disposable test environment. These specific credentials indicate a safe-to-modify development instance.

### Machine-Readable Output

Use `--format=yaml`, `--format=json` or `--format=jsonl` for machine-readable output:

```bash
# Get task details as YAML
phabfive --format=yaml T123

# Get task details as JSON
phabfive --format=json T123

# Search tasks with structured output
phabfive --format=json maniphest search --tag=projectname

# Pipe JSON to jq
phabfive --format=json T123 | jq '.Task.Title'
```

`jsonl` emits the same objects as `json` but one per line with no wrapping array
(https://jsonlines.org/), flushed as each is written. Use it when a reader consumes
records one at a time, or when appending to a file:

```bash
# One object per line, straight into jq -c
phabfive --format=jsonl maniphest show T123 T456 | jq -c '.Task.Name'

# Counting lines counts records - nothing is ever split across lines
phabfive --format=jsonl maniphest search --tag=projectname | wc -l

# Append a run to a log
phabfive --format=jsonl maniphest search --assigned=@me >> tasks.jsonl
```

`--format=ndjson` is accepted as a spelling of `jsonl`. `PHORGE_FALLBACK` sets the format
used when stdout is not a TTY and accepts `yaml`, `json` and `jsonl`.

## Dependency Updates

Renovate (Mend app, `renovate.json`) is the only bot, batching everything into one Monday window.

- Runtime deps under `[project.dependencies]` keep loose `>=` floors: phabfive ships as a wheel and
  must not over-constrain consumers. Renovate never bumps them; `lockFileMaintenance` (weekly
  `uv lock --upgrade`) is what keeps the resolved versions and transitive deps current.
- Dev/test/docs tooling lives only in `[dependency-groups]` (`uv sync --group dev`, and tox installs
  the `test` and `docs` groups), never as a published extra - `repl` stays an extra because
  ptpython is a runtime opt-in a user installs with `phabfive[repl]`, and uses `rangeStrategy: bump` so the floors track the
  revs pinned in `.pre-commit-config.yaml`. That is what makes the `ruff` and `uv` groups update
  both files in one PR.
- `minimumReleaseAge: "5 days"` exists to stay behind `[tool.uv] exclude-newer = "4 days"` in
  `pyproject.toml`. uv resolves as if four days ago, so a fresher version would be proposed but
  could not be locked. Change the two together or lock file updates start failing.
- `k8s/cluster/k3d.yaml` is shared verbatim with every repo in the `dynamist` cluster, and the
  `coexistence` job diffs it, so `kubectl` (mise) and the k3s image move together in the
  `kubernetes toolchain` group - and the PR has to be merged in every such repo in the same window.
- `ruff` is capped below 0.16 in both `pyproject.toml` and the `ruff` group's `allowedVersions`
  until #322. 0.16 widened the default rule set and there is no explicit `[tool.ruff] select`, so
  it reports 385 errors against a tree that 0.15.x calls clean. Lift both at the same time.
- `dynamist/phorge` is built from this repo and tagged at deploy time, so it is disabled.
- `phorge/Dockerfile` has one `php:<series>-apache` stage per PHP series some Phorge release needs, and a
  rule per series keeps Renovate from moving a stage to another one. A new PHP series is a new stage by
  hand, plus its place in `php_for` in `scripts/phorge-build-args.sh`.
- `.github/workflows/drift.yml` covers what the lock file structurally cannot: it installs
  unlocked with plain `pip` on a weekly schedule and runs `scripts/smoke.py`, so a release too
  new for `minimumReleaseAge`/`exclude-newer` is still seen. It opens an issue rather than just
  failing. If those two floors are ever removed, this job's remaining value is only that it does
  not depend on Renovate running at all.
- Leave `osvVulnerabilityAlerts` off. The hosted app cannot download the OSV database, so it only
  logs "Unable to read vulnerability information" as a repository problem
  (renovatebot/renovate#22502).

## Version Management

Version is defined only in `pyproject.toml`. Access it via:
```python
import phabfive
phabfive.__version__
```

`phabfive.__version__` is resolved on first access and falls back to `0.0.0+unknown`
when there is no distribution metadata to read - see the Public API section. So it
differs from `importlib.metadata.version("phabfive")` on an uninstalled source tree,
where the latter raises `PackageNotFoundError`. `scripts/smoke.py` rejects the fallback
string, so a built artifact missing its metadata is still caught.

## Release Workflow

Releases are triggered by pushing a git tag matching `v*`:

```bash
git tag -a v0.7.0 -m "Release v0.7.0"
git push origin v0.7.0
```

**The tag has to agree with `pyproject.toml`.** Every artifact is named after
`pyproject.toml` while the release is named after the tag, so the two disagreeing
publishes a release full of artifacts for another version - which is how `v0.10.0-rc.1`
went out over a `pyproject.toml` that still read `0.10.0-dev.0`, with every job green.
From rc.2 on they were kept in step by hand, which is a convention, not a check. The
same slip on a final tag publishes to PyPI, where a version cannot be replaced.

`scripts/check_version.py` is the check. It has its own job that `build`,
`build-executables` and `build-image` all `needs:`, so a mismatch is answered in seconds
rather than after six PyInstaller runs and two image builds, and it is named explicitly
in `github-release`'s `if:` because `always()` makes an unlisted job no gate at all. It
also refuses any `dev` version outright: `docs/releasing.md` ends a release by bumping
the tree to one, so a tag pushed before the next release's bump is the easy mistake, and
equality alone would pass it. Run it before tagging:

```bash
python3 scripts/check_version.py v0.11.0
```

Both release `scripts/smoke.py` runs pass `--expect-version "${GITHUB_REF_NAME#v}"`,
which is the same check from the other end: `check_version.py` compares the sources,
`--expect-version` compares what the built artifact reports at runtime, which is what
catches a binary built from the wrong revision. It imports `canonical_version` from
`smoke.py` rather than restating the rule, so the two ends cannot drift on what counts
as the same version - tag `v0.11.0-rc.1` and the `0.11.0rc1` hatchling builds compare
equal.

**The runner label decides the architecture, not the asset name.** `macos-14` and
`macos-latest` are both arm64, which is how v0.10.0 published an arm64 binary as
`phabfive-macos-amd64`. The macOS rows are pinned to `macos-15-intel` (x86_64) and
`macos-15` (arm64); `macos-15-intel` is the last x86_64 image Actions will offer and goes
away in August 2027. `scripts/check_arch.py` reads each built binary's ELF, Mach-O or PE
header and refuses one that does not match the `arch` its matrix row claims - reading the
header rather than shelling out to `file`, which the Windows runners do not have.
`scripts/smoke.py` structurally cannot catch this, because it runs each binary on the
machine that built it, where the architecture is native whatever the runner turned out to
be. Verify a release the same way:

```bash
gh release download v0.10.0 -R dynamist/phabfive -p 'phabfive-macos-*' && file phabfive-macos-*
```

**Artifacts produced:**
- Python wheel and sdist → PyPI
- Standalone executables for 6 platforms → GitHub Releases:
  - `phabfive-linux-amd64`, `phabfive-linux-arm64`
  - `phabfive-macos-amd64`, `phabfive-macos-arm64`
  - `phabfive-windows-amd64.exe`, `phabfive-windows-arm64.exe`
- Sigstore signatures (`.sigstore.json`) for all executables except Windows ARM64
- Scratch container image `ghcr.io/dynamist/phabfive` (`linux/amd64`, `linux/arm64`) holding
  phabfive and a uv-managed Python under `/opt/phabfive`, meant to be copied into other images:
  - glibc tags: `X.Y.Z`, `X.Y`, `latest`
  - musl tags: `X.Y.Z-musl`, `X.Y-musl`, `latest-musl`
  - signed with cosign; build locally with `make image` or `make image LIBC=musl`

**RC tags** (containing `-rc`) skip PyPI and the `X.Y`/`latest` image tags, but still build executables, push the image and create GitHub releases marked as prereleases.
