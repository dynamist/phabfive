# phabfive

CLI for [Phabricator](https://www.phacility.com/phabricator/) and [Phorge](https://we.phorge.it/) - built for humans and AI agents.

![phabfive maniphest show](https://raw.githubusercontent.com/dynamist/phabfive/main/docs/maniphest-show.png)

## Features

- **Maniphest** - Full task management: create, show, edit, search, comment, parents/subtasks
- **Paste** - Create, show, edit, search, and comment on pastes
- **Diffusion** - Repository management, branches and tags, and URI configuration
- **Projects** - Create, show, edit and search projects, subprojects and milestones, with their members and roles
- **Herald** - Search and show Herald rules, with their conditions and actions
- **Passphrase** - Search, list, and retrieve secrets (passwords, tokens, SSH keys, notes)
- **User** - Search users and filter them by role, user info, and an interactive setup wizard

Cross-cutting features:

- **Monogram shortcuts** - `phabfive T123` expands to `phabfive maniphest show T123`
- **Batch editing** - Edit multiple objects at once: `phabfive edit T1,T2,T3 --status=resolved`
- **Policies** - Read and set who can see, edit, join and push to repositories, tasks and projects: `--show-policy`, `--visible-to`, `--editable-by`, `--joinable-by`, `--can-push`
- **Shell completion** - Tab completion for commands, options, and values
- **Machine-readable output** - `--format=json`, `--format=jsonl` or `--format=yaml` for scripting and AI agents
- **Table output** - `--format=table` renders a grid for the commands that answer with a list
- **Bare values** - `--format=value` prints the secret, the paste content or the monograms with nothing around them, for piping
- **Agent skill** - `phabfive --skill` prints a ready-to-use skill file for AI agents
- **Quiet by default** - `-v` reports which filters a search actually applied
- **Profiling** - `--profile` records where a command's time went; `phabfive profile --summary` sums it up in the terminal, `phabfive profile` opens it in the Firefox Profiler

For complete documentation, see [Read the Docs](https://phabfive.readthedocs.io/).

## Installation

[uv](https://docs.astral.sh/uv/) is a fast Python package installer (10-100x faster than pip):

```bash
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install from pypi.org
uv tool install phabfive

# Install from Github to get unreleased features and fixes
uv tool install git+https://github.com/dynamist/phabfive
```

If you prefer [mise-en-place](https://mise.jdx.dev/) the polyglot tool version manager:

```bash
# Install mise if you haven't already
curl https://mise.run | sh

# Install from pypi.org, needs a Python toolchain
mise use --global --pin pipx:phabfive

# Install the standalone executable instead, needs nothing
mise use --global github:dynamist/phabfive
```

The two differ in what they fetch. `pipx:` resolves the wheel from pypi.org and so needs Python
present, the same as uv above. `github:` downloads the release executable described below, which
bundles its own Python, so it is the one to reach for on a machine without a toolchain. Either way
mise handles pinning and upgrades.

### Standalone executable

Every release ships a single file executable that bundles its own Python, so it needs nothing
installed. Download it, make it executable and put it on your `PATH`:

```bash
# Linux amd64 - swap the asset name for your platform
curl -LO https://github.com/dynamist/phabfive/releases/latest/download/phabfive-linux-amd64
chmod +x phabfive-linux-amd64
sudo install phabfive-linux-amd64 /usr/local/bin/phabfive
```

The asset names are `phabfive-linux-amd64`, `phabfive-linux-arm64`, `phabfive-macos-amd64`,
`phabfive-macos-arm64`, `phabfive-windows-amd64.exe` and `phabfive-windows-arm64.exe`.
`latest/download/` always resolves to the newest release; pin a version by using
`download/v0.10.0/` instead. All builds are listed on the
[releases page](https://github.com/dynamist/phabfive/releases).

The executable unpacks itself on every run, so it starts in about two seconds against a fraction of
that for an installed phabfive. Where a Python toolchain is available, prefer an installed phabfive
via uv or `mise use pipx:phabfive`, and keep the executable for machines without one, such as a
bare CI image or a locked down workstation. `mise use github:dynamist/phabfive` installs this same
executable, and is the easier route to it if you already run mise.

**macOS:** the binaries are not notarized, so Gatekeeper refuses them after a browser download.
Clear the quarantine flag with `xattr -d com.apple.quarantine phabfive-macos-arm64`.

<details>
<summary>Verifying signatures</summary>

Every executable except `phabfive-windows-arm64.exe` is signed with
[Sigstore](https://www.sigstore.dev/) and ships a `.sigstore.json` bundle beside it. Download both
files and verify with [cosign](https://docs.sigstore.dev/):

```bash
cosign verify-blob phabfive-linux-amd64 \
  --bundle phabfive-linux-amd64.sigstore.json \
  --certificate-identity-regexp="https://github.com/dynamist/phabfive" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com"
```

</details>

### Container image

`ghcr.io/dynamist/phabfive` is a scratch image containing only phabfive and its own Python. It can't run by itself. Instead, copy phabfive from it into your own image, for example in CI:

```dockerfile
FROM debian:trixie-slim
COPY --from=ghcr.io/dynamist/phabfive:latest /opt/phabfive /opt/phabfive
ENV PATH=/opt/phabfive/bin:$PATH
```

Use the `-musl` tags (e.g. `latest-musl`) for Alpine based images. The files must stay at `/opt/phabfive`, because the install contains absolute paths.

## Quick Start

Run the interactive setup wizard:

```bash
phabfive user setup
```

The wizard will prompt for your Phabricator/Phorge URL and API token, then store them in `~/.arcrc` (Arcanist-compatible format). If you have multiple servers configured, phabfive will let you choose which one to use.

Then start using phabfive:

```bash
# Show tasks and pastes with monogram shortcuts
phabfive T123
phabfive P456

# Search and filter
phabfive maniphest search "migration tasks" --tag myproject
phabfive maniphest search --tag myproject --order updated --limit 10
phabfive maniphest search --author=@me          # tasks you created
phabfive maniphest search --assigned=@me        # tasks assigned to you
phabfive paste search "config"

# Create and edit
phabfive maniphest create "Fix the bug" --priority=high --tag myproject
phabfive maniphest edit T123 "New Title" --status=resolved

# Spaces - place a new task in one, or move a task between them
phabfive maniphest create "Quarterly cleanup" --space=Archive
phabfive maniphest edit T123 --space=S3

# Policies - read who can see and change an object, and set it
phabfive maniphest show T123 --show-policy
phabfive maniphest edit T123 --visible-to='#infra' --editable-by=admin --dry-run
phabfive diffusion repo edit R5 --visible-to=public --can-push='#infra' --dry-run

# Projects - members with their roles, subprojects and milestones
phabfive project show '#backend' --show-members
phabfive project create "Sprint 7" --milestone-of='#backend' --dry-run
phabfive project edit '#backend' --add-member=@alice,@bob --joinable-by=admin --dry-run
phabfive --format=jsonl project search --status=any --space='*' --show-policy -l 0

# Users - every person, with bots, mailing lists and disabled accounts left out
phabfive --format=jsonl user search --not-role=bot,list,disabled -l 0

# Smart navigation - raise/lower priority, move columns forward/backward
phabfive edit T123 --priority=raise
phabfive edit T123 --tag=MyBoard --column=forward

# Batch operations
phabfive edit T1,T2,T3 --status=resolved
phabfive maniphest search --assigned=@me | phabfive edit --column=Done

# Fewer results than expected? -v shows which filters were applied
phabfive -v maniphest search --tag myproject
```

## Shell Completion

Enable tab completion for bash, zsh or fish:

```bash
phabfive --install-completion
```

It installs for **the shell you are in**: the option takes no argument, so run
it from bash to get bash completion and from fish to get fish's. `phabfive
--show-completion` prints the script instead of writing it, if you would rather
put it somewhere yourself.

After installation, restart your shell or source your profile.

Completions that come from the server, such as usernames, are cached on disk so
only the first TAB waits for a round trip. Run `phabfive cache clear` after
somebody joins, leaves or is renamed, or set `PHORGE_CACHE=0` to switch caching
off. See [Caching](docs/caching.md) for what is cached and for how long;
secrets never are.

<details>
<summary>Manual configuration (advanced)</summary>

**Arcanist-compatible `~/.arcrc`** (recommended):

```json
{
  "hosts": {
    "https://yourserver.com/api/": {
      "token": "cli-ABC123"
    }
  }
}
```

**Or environment variables:**

```bash
export PHORGE_HOST=yourserver.com        # or https://yourserver.com; a pasted /api/ is forgiven
export PHORGE_TOKEN=cli-ABC123
```

A bare host is reached over https. The same keys work in `~/.config/phabfive.yaml`,
though a token belongs in `~/.arcrc` rather than there.

**Per repository, in a committed `.arcconfig`:**

```json
{
  "phabricator.uri": "https://yourserver.com/",
  "phabfive": {
    "tags": {
      "workboard": "backend",
      "hints": {
        "security-risk": "Anything that changes who can log in or what they can see",
        "policy": null
      }
    }
  }
}
```

- **`phabricator.uri`** picks the instance, so a repository finds the right host
  even when `~/.arcrc` holds several. It is Arcanist's own key.
- **`workboard`** is where this repository's tasks go. Inside the repository,
  `maniphest search`, `stats` and `create` use it whenever you don't pass `--tag`,
  so a bare `phabfive maniphest search` lists the board's open tasks.
  `PHORGE_WORKBOARD=` turns it off for one command.
- **`hints`** lists the other tags this repository's tasks often need, each with a
  note on when it applies here, or `null` when the tag's own description on Phorge
  says enough. They are suggestions for whoever writes a task, person or agent,
  and phabfive never adds one by itself.

`phabfive hints` shows the instance and what chose it, the workboard, with its
description and columns, and each hint with its project's description and the note. How the board itself is
used - what the columns mean, how priority and assignment are used - is written in
the workboard project's description on Phorge, since every repository using the board
shares it. `maniphest create` reminds you on stderr of the hinted tags a new task
doesn't have.

Arcanist ignores the `phabfive` object. See
[Repository Configuration](docs/repository-config.md) for when the workboard is
left out, how hints are meant to be written and shown, and what is warned about.

**When the endpoint is not the address people open:**

`PHORGE_HOST` is both the Conduit endpoint phabfive calls, at `PHORGE_HOST/api/`,
and the root of every link it returns. Those are the same address almost
everywhere, and come apart behind an ingress or split-horizon DNS -- a process
inside a Kubernetes cluster reaches Phorge at a Service name, while the report it
renders is read by people whose browsers cannot resolve one. Configure the two
halves instead:

```bash
export PHORGE_API_HOST=http://web.phorge.svc.cluster.local      # what phabfive calls
export PHORGE_WEB_HOST=https://phorge.example.com               # what links point at
```

Either `PHORGE_HOST` alone, or both of these -- half the pair is refused, because
the missing address cannot be derived from the one you gave. The token in
`~/.arcrc` and the completion cache stay keyed by the endpoint, so adopting the
pair does not orphan either.

**The old names still work.** `PHAB_URL`, `PHAB_TOKEN`, `PHAB_API_URL`,
`PHAB_WEB_URL` and every other `PHAB_*` setting are read as before -- from the
environment, a yaml file or a program's `config` -- and renamed to their
`PHORGE_*` successor with a deprecation warning that names it: `PHAB_URL` becomes
`PHORGE_HOST`, `PHAB_API_URL` and `PHAB_WEB_URL` become `PHORGE_API_HOST` and
`PHORGE_WEB_HOST`.

**Windows SSL certificates:** If you encounter certificate errors, install [pip-system-certs](https://pypi.org/project/pip-system-certs/) to use the Windows certificate store: `pip install pip-system-certs`

</details>

## Using phabfive as a library

The command is built on classes that return plain data, and those are exported
from the top level:

```python
from phabfive import Maniphest, User

maniphest = Maniphest(url="https://phorge.example.com", token="api-...")

result = maniphest.task_show([123])
for task in result["tasks"]:
    print(task["_url"], task["Task"]["Name"], task["Task"]["Status"])

created = maniphest.create_task("Rotate the build keys", tags=["Security"])
print(created["uri"])
```

A record is the same one `--format=json` prints, so the shapes described for the
CLI hold here too.

**Configuration.** Passing `url`, `token` or `config` configures an instance from
those alone - `url` is the instance, as `PHORGE_HOST` names it, and `config` takes
the other settings, such as `{"PHORGE_SPACE": "S2"}`. Nothing is read from the
environment or any file, so the program behaves the same whoever runs it.
With no arguments, `Maniphest()` discovers its configuration exactly as the
command does: `PHORGE_HOST` and `PHORGE_TOKEN` from the environment, `~/.arcrc`,
`.arcconfig` in the git root, and the yaml files under `/etc` and
`~/.config`. When `~/.arcrc` holds several hosts and nothing picks one,
`select_host=` is called with the list to choose from; without it that is an
error, never a prompt.

**Connecting.** Constructing makes no request. The client is built on the first
call, so a wrong token shows up as a `PhabfiveRemoteException` from that call;
pass `verify=True` to check the connection immediately instead. An app that
uses another internally - `Diffusion` reading credentials through `Passphrase` -
shares one client with it.

The library prints nothing, prompts for nothing and leaves `os.environ` alone.
It logs through the `logging` module under the `phabfive` logger, and the
records it returns hold plain strings.

**Editing.** `Edit.plan()` works out what an edit would change on each task and
changes nothing; `Edit.apply()` makes one planned edit. The review, confirmation
and preview the command puts between them are yours to decide:

```python
from phabfive import Edit

edit = Edit(url=url, token=token)
plan = edit.plan("T1,T2,T3", status="resolved", comment="Done in the migration")

for failure in plan.failures:
    print(f"{failure.monogram}: {failure.error}")

for task_edit in plan.edits:
    if task_edit.noop:
        continue  # already resolved
    for change in task_edit.changes:
        print(task_edit.monogram, change["field"], change["old"], "->", change["new"])
    edit.apply(task_edit)
```

Validation is all or nothing: if any task cannot be fetched, or is on several
boards when a column was asked for without `tag=`, `plan()` raises
`PhabfiveValidationException` naming every one and plans nothing.
`plan.needs_confirmation` says whether a title, description or policy would
change - the edits the command asks about. `edit.apply_all(plan)` applies every
edit and stops at the first the server refuses.

**Errors.** Everything phabfive raises on purpose is a `PhabfiveException`:

| | |
|---|---|
| `PhabfiveConfigException` | configuration missing or malformed, or an argument phabfive cannot use |
| `PhabfiveInputException` | an argument's value is wrong - also a `ValueError` |
| `PhabfiveDataException` | the data does not allow it |
| `PhabfiveValidationException` | some of several tasks failed validation, so none was changed; carries `.problems` |
| `PhabfiveNotFoundException` | the object does not exist, or is not visible - also a `LookupError` |
| `PhabfiveNameCollisionException` | a new name is too close to an existing one |
| `PhabfiveTimeoutException` | what was waited for did not happen in time; carries `.pending` |
| `PhabfiveRemoteException` | the server could not be asked, or refused |
| `PhabfiveAPIException` | Conduit answered with an error; carries `.code` and `.message` |
| `PhabfiveConnectionException` | the server could not be reached |

A program never needs to import `phabricator` or `requests` to catch what
phabfive raises:

```python
from phabfive import Maniphest, PhabfiveAPIException, PhabfiveNotFoundException

try:
    Maniphest(url=url, token=token).task_show([123])
except PhabfiveNotFoundException:
    ...
except PhabfiveAPIException as e:
    if e.code == "ERR-INVALID-AUTH":
        ...
```

Every public name is resolved lazily, so `import phabfive` loads no third-party
module; the module holding a name is imported the first time the name is used.

| | |
|---|---|
| Apps | `Maniphest`, `Paste`, `Diffusion`, `Passphrase`, `Project`, `User`, `Edit`, and their base `Phabfive` |
| Edits | `EditPlan`, `TaskEdit`, `EditFailure` |
| Errors | `PhabfiveException`, and its subclasses - see below |
| Version | `__version__` |

Other modules keep their own `__all__` - `phabfive.transitions`,
`phabfive.policy`, `phabfive.constants` - and are public from there, but are
not part of the narrower promise above. `phabfive.cli` and the display modules
are not library code at all.

## Documentation

- **[Full CLI Reference](https://phabfive.readthedocs.io)** - Complete command documentation
- **[Repository Configuration](docs/repository-config.md)** - A repository's instance, workboard and tag hints in `.arcconfig`
- **[Profiling](docs/profiling.md)** - Record a slow command and open it in the Firefox Profiler
- **[Development Guide](docs/development.md)** - Set up dev environment, run tests, local Phorge/Phabricator setup
- **[Release Process](docs/releasing.md)** - How to build and publish releases

## Contributing

See [docs/development.md](docs/development.md) for instructions on setting up your development environment.

## License

Copyright (c) 2017-2026 Dynamist AB

See the LICENSE file provided with the source distribution for full details.
