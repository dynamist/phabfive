# Local Phorge Setup

This guide covers setting up a local Phorge instance for **developing** and **testing** phabfive.

## Quick Start

**1. Start Phorge:**

```bash
make tools     # k3d, kubectl and kubeconform, pinned in mise.toml
make up
```

`make tools` runs `mise install`, and the other targets run the tools through `mise exec`. You do not need to run `mise trust` first. mise asks for trust only when a config file can run code or change your environment, through `[env]`, hooks, tasks with secrets or template syntax, and this repository's `mise.toml` has none of those: it only pins tool versions. Be aware that `mise install` and `mise exec` trust the config they run from automatically, so after `make tools` mise trusts this checkout's `mise.toml`, and its git worktrees too. If a later commit adds `[env]` or hooks to the file, a shell with `mise activate` applies them as soon as you `cd` into the repository, without asking. Review changes to `mise.toml` when you pull, or turn on [paranoid mode](https://mise.jdx.dev/paranoid.html), which turns off automatic trust and ties trust to the file's contents. `mise trust --show` prints whether a directory's config is trusted, and `mise trust --untrust` withdraws it.

`make up` creates the shared k3d cluster `dynamist` (or reuses it), builds the `dynamist/phorge` image, imports it into the cluster, deploys `k8s/overlays/local` into the namespace `phorge` and follows the logs until Phorge is ready, including the admin password recovery link. Docker is required, the cluster runs in it. See [Kubernetes Setup](#kubernetes-setup).

**2. Stop Phorge:** `make down` stops Phorge and MariaDB and keeps the data. `make reset` deletes the `phorge` namespace with all its data.

`make reset` also clears phabfive's completion cache for this host. The cache is keyed by URL and token, neither of which changes, so a fresh instance would otherwise reuse the previous one's cached projects and users. Every account cached for this host is cleared, since a fresh instance invalidates all of them; no other host is touched. `make destroy` clears it too.

Phorge is served at <http://phorge.localhost> and uploaded files at <http://cdn.localhost>, both through the cluster's Traefik ingress on `127.0.0.1:80`. No `/etc/hosts` entry is needed: names under `.localhost` are reserved for the loopback address by [RFC 6761](https://www.rfc-editor.org/rfc/rfc6761#section-6.3), and resolvers such as systemd-resolved map them automatically.

If your resolver does not, add the entries yourself:

```bash
# Check first - this should print a loopback address
getent hosts phorge.localhost

# Only if it prints nothing, add to /etc/hosts
127.0.0.1       phorge.localhost
127.0.0.1       cdn.localhost
```

## What Gets Created

On every start the container seeds sample data from [`phorge/seed/`](#sample-data), creating:

### Admin Account

- **Username:** `admin`
- **Password:** `supersecr3tpassw0rdfordevelop1` (if `PHORGE_ADMIN_PASS` is set)
- **Email:** `admin@domain.tld` (verified)
- **API Token:** `api-supersecr3tapikeyfordevelop1`

If `PHORGE_ADMIN_PASS` is not set, a one-time password recovery link is displayed in the logs instead.

### Dynatron's Bot Account

- **Username:** `dynatron` - Dynatron, a bot account (role `bot`), not an admin and with no password
- **API Token:** `api-dynatr0nb0tapikeyfordevelop1` (`PHORGE_DYNATRON_TOKEN`)

The account Dynatron's standup page calls Conduit as, so it does not need the admin's token. It
holds what any bot gets by default, which is enough for `user.whoami` and `maniphest.search`.
`make creds` prints its token beside the admin's.

### Test Users

Eight RMI GUNNAR team members for testing (all share the same password as admin if `PHORGE_ADMIN_PASS` is set):

- **daniel.lindgren** - Daniel Lindgren (daniel.lindgren@air.rmi.se)
- **gabriel.blomqvist** - Gabriel Blomqvist (gabriel.blomqvist@air.rmi.se)
- **mikael.wallin** - Mikael Wallin (mikael.wallin@air.rmi.se)
- **ove.pettersson** - Ove Pettersson (ove.pettersson@air.rmi.se)
- **sebastian.soderberg** - Sebastian Söderberg (sebastian.soderberg@air.rmi.se)
- **sonja.bergstrom** - Sonja Bergström (sonja.bergstrom@air.rmi.se)
- **tommy.svensson** - Tommy Svensson (tommy.svensson@air.rmi.se)
- **viola.larsson** - Viola Larsson (viola.larsson@air.rmi.se)

Two more accounts exist so that `user search --role` has something to find. Neither
has a password:

- **deploy.bot** - Deploy Bot, a bot account (role `bot`)
- **former.employee** - Former Employee, a disabled account (role `disabled`)

### Default Projects

Seven projects with 5-column workboards (Backlog → Up Next → In Progress → In Review → Done):

- **GUNNAR-Core** - Main chip blueprint development and secure design
- **Architecture** - System architecture and design specifications
- **Infrastructure** - Servers, virtualization, and network management
- **Development** - Development tools and environment setup
- **QA** - Testing, quality assurance, and compliance validation
- **SharePoint** - Windows SharePoint integration and document management
- **Security** - Security compliance, hardening, and vulnerability assessment

The admin user is a member of every project, and so are a few of the test users.

### Default Milestones

Two milestones with the same name and the same 5-column workboards:

- **Sprint 1** in **Development** - shown as "Sprint 1 (Development)" in the web UI
- **Sprint 1** in **QA** - shown as "Sprint 1 (QA)" in the web UI

Since they share a name, `--tag "Sprint 1"` only reaches one of them. Use the project ID (from `/project/view/<id>/`) or PHID to target a specific milestone, e.g. `--tag 9`.

Each milestone also has a column on its parent's board, named after it and listed
last, so the Development and QA boards end with a "Sprint 1" column. Phorge creates a
milestone's column the first time the board is drawn in a browser, and the seed
creates it instead, so that `project.column.search` lists it on an instance nobody
has opened.

The Development board also has a hidden column, **Won't Do**, after Done. Together
they are what `project show --columns` and `--column=forward` are tested on:

```bash
phabfive project show '#development' --columns=any
```

### Teams

Eight projects used as groups rather than for work: Management Team, Sales Team,
Marketing Team, Recruitment Team, SOC, Human Resources, Onboarding Team and
Offboarding Team. They have no workboards, and each one owns a space, below.

### Sample Tasks

A handful of tasks, one of them in the SOC space where the admin cannot see it.
For a fuller set, see [Create Test Tasks](#create-test-tasks).

### Tasks at Known Dates

A **Metrics** project holding seven tasks the `stats` seed module backdates to the
turn of 2025, created and closed - as Resolved or Wontfix, or closed and reopened - at
fixed dates, for `maniphest stats` to count. Conduit cannot backdate anything, so the
module creates each task through `maniphest.edit` and then writes its `dateCreated` and
`closedEpoch` to the row. Every date is noon UTC on a Wednesday, which is the same day
and ISO week in any time zone from UTC-11 to UTC+11. `phorge/seed/data/stats.json`
holds them, and `tests/k8s/test_seed.py` checks the dates the search answers with.

### Default Spaces

Ten spaces, S1 to S10. Most are restricted to a team, a project whose members are
the only ones who can see and edit that space:

| Space | Visible to | Admin sees it |
|-------|------------|---------------|
| **S1 Default** | all users; where everything lands unless told otherwise | yes |
| **S2 Sales Team** | ove.pettersson, sonja.bergstrom | no |
| **S3 Management Team** | admin, mikael.wallin | yes |
| **S4 Marketing Team** | sonja.bergstrom | no |
| **S5 Recruitment Team** | viola.larsson | no |
| **S6 SOC** | tommy.svensson, sebastian.soderberg | no |
| **S7 Human Resources** | viola.larsson, gabriel.blomqvist | no |
| **S8 Onboarding Team** | gabriel.blomqvist | no |
| **S9 Offboarding Team** | daniel.lindgren | no |
| **S10 Archive** | all users | yes |

The teams are ordinary projects, so they also show up in project searches and
completion.

Which spaces the admin cannot see is the point. Spaces have no Conduit search
method, so they are found by probing `S1`, `S2`, `S3`... and `phid.lookup` omits
a space the viewer cannot see exactly as though it did not exist. Visible numbers
are therefore sparse on a real instance, and anything listing them has to probe
past a gap rather than stop at the first miss. Through the admin's API token the
spaces are S1, S3 and S10: S10 sits more than five past S3, which is what an
earlier implementation gave up after, so a dev instance reproduces that case
instead of the tidy one. S3 covers the other side, a restricted space the viewer
is allowed into.

To see the instance as a team member instead, log in to the web UI as one (they
share the admin password) and create an API token under **Settings → Conduit API
Tokens**. With tommy.svensson's token, S6 SOC is listed and its tasks are found.

Filter by them with `maniphest search --space`, and note that phabfive defaults to
`PHORGE_SPACE=S1`, so tasks in S3 and S10 are excluded until you ask for them:

```bash
phabfive maniphest search --space '*' --tag '*'
phabfive maniphest search --space S3 --tag '*'
```

They are also where `--space` on `create` and `edit` can be exercised, this
being an instance it is safe to write to:

```bash
phabfive maniphest create "Something to file away" --space=Archive
phabfive maniphest edit T1 --space=S3
```

### Repositories

Two hosted git repositories, so nothing about them needs the network:

| Repository | Holds |
|------------|-------|
| **rGUNNAR** GUNNAR Firmware | three commits on `main` and `feature/telemetry`, and the tag `v1.0.0` |
| **rSPIKE** GUNNAR Spike | nothing, for the empty-repository path |

A hosted repository's working copy is normally created by the daemons, whenever
they next look. The seeder creates it itself instead, before Apache starts, and
writes the history in, so the refs are there as soon as the instance answers at
all and nothing has to wait for an import:

```bash
phabfive diffusion repo show GUNNAR --show-branches --show-tags
```

Every commit has a fixed author and date in the data file, so two instances
seeded from the same data have the same commit hashes.

They can be cloned and pushed to over SSH, see [Git over SSH](#git-over-ssh).

### Credentials

Five Passphrase credentials, created in data file order so the K numbers follow
it. Between them they cover what Diffusion asks of a credential:

| | Type | Conduit access | Covers |
|---|------|----------------|--------|
| **K1** Deployment notes | `note` | yes | the wrong type for a repository URI, and a secret Conduit never returns |
| **K2** Mirror key, no Conduit access | `ssh-generated-key` | **no** | a credential phabfive cannot read the secret of |
| **K3** Observe key | `ssh-generated-key` | yes | the happy path |
| **K4** Artifact registry login | `password` | yes | a username and password pair |
| **K5** Build agent token | `token` | yes | an API token |

**K2 has Conduit access turned off on purpose.** `passphrase show K2 -s` fails,
naming the URL to allow it at, while attaching it to a repository URI still
works, because that needs only the credential's PHID and type. It is the difference between a
code path that reads the secret and one that does not, so leave it as it is.

The SSH keys are generated by Phorge when the credential is created, and the
password and token are obviously-fake sample values. K1's note text is seeded
too, but `passphrase.query` has no material key for a note, so no Conduit
client can read it: `passphrase show K1 -s` fails the way K2 does.

### Herald Rules

Four Herald rules, created in data file order so the H numbers follow it.
Between them they cover each shape a rule's parts take:

| | Rule type | Covers |
|---|-----------|--------|
| **H1** Subscribe the SOC to security incidents | `global` | a text condition, a list of projects, and an action targeting a project and a user |
| **H2** Flag incidents assigned to me | `personal`, by `viola.larsson` | a rule written by someone other than the admin, a condition on another rule (H1), and a target that is a plain key |
| **H3** Mail the manager about work-in-progress revisions | `global`, **disabled** | a disabled rule, any-of matching, a regular expression, and an action with no target |
| **H4** Audit hotfix commits to the firmware | `object`, on `rGUNNAR` | a rule that hangs off one repository |

Conduit has no method that creates a rule, so the module applies the same
transactions the web UI's rule editor does. Every version is seeded with them,
though only Phorge `master` can list them back, see the
[Support Matrix](support-matrix.md).

The rules are live, so each asks for a marker nothing here writes, `[incident]`
in a task title or `[hotfix]` in a commit message, or is disabled. A test that
puts one of those markers in a title is asking for the rule to fire.

### Git over SSH

Phorge serves git over SSH as well as HTTP, from a second container in the
same pod: `web` runs Apache and the daemons, `sshd` runs OpenSSH with Phorge's
`ssh-auth` as its `AuthorizedKeysCommand`. The admin account has an SSH key,
which the `sshkeys` seed module registers: `k8s/base/ssh/phabfive-insecure`, a
known key committed to the repository like the API token, so every worktree and
every instance use the same one. **It is public, never authorize it anywhere
else.** ssh refuses a private key others can read, and git checks files out
readable, so `make deploy` and `make ssh-forward` copy it to
`.k8s/phabfive-insecure` with mode 0600, and that copy is the one to use.

No port on the host reaches sshd. The cluster's published ports are shared by
every Dynamist dev app (`k8s/cluster/k3d.yaml`), so instead `make ssh-forward`
forwards `localhost:2222` to the `ssh` Service for as long as it runs,
and prints the command to use:

```bash
make ssh-forward     # in one terminal
GIT_SSH_COMMAND="ssh -i $PWD/.k8s/phabfive-insecure -o UserKnownHostsFile=$PWD/.k8s/known_hosts -o StrictHostKeyChecking=accept-new" \
  git clone ssh://git@phorge.localhost:2222/source/gunnar-firmware.git
```

Phorge advertises these URIs itself, as the built-in URIs of every repository:
`phabfive diffusion uri list GUNNAR` lists them. Their host and port are
`PHORGE_SSH_HOST` and `PHORGE_SSH_PORT`, where `make ssh-forward` listens,
not the pod's own address. The HTTP built-ins stay hidden, because the seeded
repositories are not public and HTTP authentication is off.

How a request is served, the way a production install does it: sshd lets in
only the user `git`, `ssh-auth` answers with the keys of every Phorge account
and forces each to run `ssh-exec` as its owner, and `ssh-exec` runs git through
`sudo` as `www-data`, the daemon user (`phd.user`) that owns the repositories.
A push runs Phorge's commit hook, so the new commits are known at once.

The sshd host key is kept on the volume, so `known_hosts` stays valid across
`make down`/`make up`. `make reset` deletes it and `.k8s/known_hosts`
together, and `StrictHostKeyChecking=accept-new` records the next instance's
host key on first contact. The admin key stays the same.

Seeded repositories have dangerous change protection on, so a pushed branch
cannot be deleted again over SSH. Push to a repository of your own for
experiments:

```bash
phabfive diffusion repo create scratch --yes
```

## Configuration

The settings are in `k8s/base/config.env` and, for credentials, `k8s/base/secret.env`. To override settings locally, put them in the gitignored `k8s/overlays/local/config.local.env` and run `make up`:

```bash
echo PHORGE_SEED=users >> k8s/overlays/local/config.local.env
make up
```

### Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `PHORGE_URL` | `http://phorge.localhost` | Base URL for Phorge |
| `PHORGE_ALLOWED_URIS` | `http://web.phorge.svc.cluster.local` | Further URLs Phorge answers to, space-separated (`phabricator.allowed-uris`) |
| `PHORGE_CDN_URL` | `http://cdn.localhost` | CDN URL for serving files |
| `PHORGE_TITLE` | `RMI` | Instance title shown in UI |
| `PHORGE_ADMIN_USER` | `admin` | Admin username |
| `PHORGE_ADMIN_EMAIL` | `admin@domain.tld` | Admin email address |
| `PHORGE_ADMIN_NAME` | `Administrator` | Admin display name |
| `PHORGE_ADMIN_PASS` | `supersecr3tpassw0rdfordevelop1` | Admin password, enables immediate login (secret) |
| `PHORGE_ADMIN_TOKEN` | `api-supersecr3tapikeyfordevelop1` | Pre-configured API token (secret) |
| `PHORGE_DYNATRON_TOKEN` | `api-dynatr0nb0tapikeyfordevelop1` | API token of the `dynatron` bot, for Dynatron rather than the admin token (secret) |
| `PHORGE_SEED` | `all` | Seed modules to run, space-separated, or `all` / `none` |
| `PHORGE_SSH_USER` | `git` | User git over SSH logs in as (`diffusion.ssh-user`). Only `git`, the image's one VCS user, or empty to turn SSH off |
| `PHORGE_SSH_HOST` | `phorge.localhost` | Host in the SSH clone URIs Phorge advertises (`diffusion.ssh-host`) |
| `PHORGE_SSH_PORT` | `2222` | Port in the SSH clone URIs (`diffusion.ssh-port`), and where `make ssh-forward` listens, which reads it from the same files |
| `MYSQL_PASS` / `MARIADB_ROOT_PASSWORD` | `supersecr3tpassw0rdfordatabase1` | MariaDB root password (secret) |

### Phorge Versions

`VERSION` picks the Phorge to build: a branch or a release tag that both Phorge and Arcanist have, which upstream keeps true for its branches and release tags, or `local` for checkouts on disk.

| `VERSION` | Source |
|-----------|--------|
| `stable` (default) | the `stable` branch, the current release plus its hotfixes |
| `master` | the `master` branch, what the next release will be |
| `2026.27`, `2025.51`, ... | a release tag, see [the tags](https://github.com/phorgeit/phorge/tags) |
| `phabricator-stable`, `phabricator-master` | Phabricator, which Phorge was forked from: a branch of [phacility/phabricator](https://github.com/phacility/phabricator), unchanged since 2022 |
| `local` | the Phorge and Arcanist checkouts on disk, see [Local Checkouts](#local-checkouts) |

```bash
make reset && make up VERSION=2025.51
```

`scripts/phorge-build-args.sh` resolves the branch or tag to a commit of Phorge and of Arcanist before the build, so a rebuild of `stable` or `master` picks up what upstream committed since, and changes nothing when upstream did not move. The Phorge and Arcanist in the image are those commits, nothing is fetched when the pod starts.

The version is remembered in `.k8s/version`, so a plain `make up` builds the last one again. The pod remembers the version its data was set up with too, and refuses to start on another one, because a database cannot go back to an older Phorge and the schema of `master` is not the schema of `stable`. `make reset` deletes the data, then `make up VERSION=...` starts over. `make up` and `make ci-deploy` stop as soon as the pod cannot start, and print the end of its log, rather than waiting for the rollout to time out. `stable` moving on to a newer commit is not a change of version, it upgrades the database as usual.

`make ps` and `make creds` show the version, the commits and the PHP that are running.

#### Local Checkouts

`VERSION=local` is for trying a change to Phorge itself. It builds the Phorge checkout next to this repository, `../phorge`, and the Arcanist next to that one, which is where Phorge looks for it, as they are on disk. `PHORGE_CHECKOUT=` and `ARCANIST_CHECKOUT=` point elsewhere:

```bash
make reset && make up VERSION=local
make up VERSION=local PHORGE_CHECKOUT=~/src/phorge ARCANIST_CHECKOUT=~/src/arcanist
```

`phorge/checkout-local.sh` puts each checkout in the image as a shallow clone of its HEAD that holds the files of its working tree: uncommitted changes and new files are in, what its `.gitignore` excludes, like `conf/local/local.json`, is not. `make creds` names the checkouts, their commits and how many files they had not committed, `make ps` the commit of Phorge. A checkout has to be a clone, the `.git` of a git worktree points outside the build. Keep Arcanist on the branch Phorge is on, `master` with `master`: Phorge's `master` uses functions that Arcanist's `stable` does not have yet.

After a change, `make up` builds the checkouts again and rolls out the new image. The pod only knows that its data was set up by `local`, not by which branch, so `make reset` when the checkout moves to an older version of Phorge, or a branch whose schema differs.

Phorge's unit tests run in the pod, against its MariaDB, with the Arcanist that came with Phorge. `arc unit` runs the tests that go with the files it is given, a test case or the files you changed, and a directory runs nothing:

```bash
make shell
cd /app/phorge && ../arcanist/bin/arc unit -- src/applications/project/__tests__/PhabricatorProjectCoreTestCase.php
```

#### PHP

Phorge turns a deprecation that PHP raises while it runs into an error, so a release only works on the PHP series its code predates. Each release is built on the newest PHP it starts and seeds on:

| Phorge | PHP | What newer PHP deprecates |
|--------|-----|---------------------------|
| `2025.51` and newer, `stable`, `master` | 8.5 | |
| `2025.18` | 8.4 | `case ...;` with a semicolon (8.5) |
| `2023.32` to `2024.35` | 8.3 | implicitly nullable parameters (8.4) |
| `2022.37` to `2023.23`, `phabricator-*` | 8.0 | `strlen()` of null (8.1) |

`PHP=` builds on another series, one of the stages in `phorge/Dockerfile`: `make reset && make up VERSION=2025.18 PHP=8.5`.

## Configure phabfive

Use the pre-configured API token:

**Environment variables:**

```bash
export PHORGE_HOST=http://phorge.localhost
export PHORGE_TOKEN=api-supersecr3tapikeyfordevelop1
```

**Or configuration file:**

```bash
# Linux
echo "PHORGE_HOST: http://phorge.localhost" > ~/.config/phabfive.yaml
echo "PHORGE_TOKEN: api-supersecr3tapikeyfordevelop1" >> ~/.config/phabfive.yaml

# macOS
echo "PHORGE_HOST: http://phorge.localhost" > ~/Library/Application\ Support/phabfive.yaml
echo "PHORGE_TOKEN: api-supersecr3tapikeyfordevelop1" >> ~/Library/Application\ Support/phabfive.yaml
```

Test it:

```bash
uv run phabfive user whoami
uv run phabfive diffusion repo list
uv run phabfive maniphest search --tag '*'
```

`user whoami` reports the host `PHORGE_HOST` points at. Without `PHORGE_HOST` it reports every host in `~/.arcrc` instead; `--all` forces that.

## Create Test Tasks

After configuring phabfive, you can populate Phorge with a year of realistic test tasks:

```bash
uv run phabfive apply -f specs/create/large-programme.yaml
```

This creates a full year simulation of project work, including epics with subtasks, varied priorities, and assignments across the default projects. It is the largest example spec - about seventy objects - which is what makes it the one worth running against a disposable instance.

Use `--dry-run` to plan it without creating anything:

```bash
uv run phabfive apply -f specs/create/large-programme.yaml --dry-run
```

[`specs/`](https://github.com/dynamist/phabfive/tree/main/specs) holds smaller ones too: [`specs/create/sprint-tasks.yaml`](https://github.com/dynamist/phabfive/blob/main/specs/create/sprint-tasks.yaml) is three tasks, and [`specs/search/blocked-tasks.yaml`](https://github.com/dynamist/phabfive/blob/main/specs/search/blocked-tasks.yaml) is a search to run afterwards with `phabfive search -f`.

## Using the API Token

The API token works immediately without logging in:

```bash
curl "http://phorge.localhost/api/user.whoami" \
  -d "api.token=api-supersecr3tapikeyfordevelop1"
```

## Sample Data

The Phorge pod runs `phorge/seed/seed.php` on every start, after upgrading the
database. It writes through Phorge's own editors and in-process Conduit calls
rather than SQL, so objects get the PHIDs, slugs, memberships, search index and
transaction history the web UI would have given them.

The seeder logs only what it creates. What the instance actually holds is what
the banner prints afterwards, and `make creds` again later, both read back from
the database - the data files below say what a fresh instance would get, which
is a different thing as soon as another branch seeds one that keeps its volume.

```text
phorge/seed/
  seed.php                    runner: orders modules by dependency, logs what it creates
  src/PhabfiveSeedModule.php  base class with the shared helpers
  modules/<key>.php           one module per kind of data
  data/<key>.json             the records that module creates
```

| Module | Needs | Creates |
|--------|-------|---------|
| `auth` | | password login, admin account, API token (from `PHORGE_ADMIN_*`) |
| `users` | auth | test users |
| `dynatron` | auth | the `dynatron` bot account and its API token (from `PHORGE_DYNATRON_TOKEN`) |
| `teams` | users | team projects |
| `spaces` | auth, teams | spaces, in data file order |
| `projects` | users, spaces | projects, milestones, workboards |
| `tasks` | users, projects, spaces | tasks, through `maniphest.edit` |
| `credentials` | auth | Passphrase credentials, through Phorge's editors |
| `repositories` | auth, users | hosted git repositories and their history, through `diffusion.repository.edit` |
| `sshkeys` | auth | the admin's SSH key from `k8s/base/ssh/phabfive-insecure.pub`, through Phorge's editor |
| `herald` | auth, users, teams, repositories | Herald rules, in data file order, through Phorge's editor |

Every module is idempotent - it creates only what is missing - so restarting the
pod duplicates nothing. `PHORGE_SEED` is `all` by default; to seed only part of
it, name the modules and their dependencies come along, or `none` for an empty
instance:

```bash
echo 'PHORGE_SEED=users projects' >> k8s/overlays/local/config.local.env
make up
```

`PHORGE_SEED` reaches the pod through the ConfigMap, like every other setting,
so setting it only in the shell that runs `make up` has no effect. An unset or
empty value seeds everything, the same as `all`.

From a shell in the pod (`make shell`) the runner can be used directly:

```bash
php /usr/local/share/phabfive-seed/seed.php --list
php /usr/local/share/phabfive-seed/seed.php tasks
```

### Adding Sample Data

To add records of a kind that is already seeded, edit its `data/<key>.json`.

To seed something new, add `data/<key>.json` and a `modules/<key>.php` holding a
class that extends `PhabfiveSeedModule`, with `getKey()`, `getDependencies()`
and `seed()`. The runner picks it up without being told about it. `seed()` has
to check for what already exists before creating it. Rebuild the image to use
it (`make up` does).

Two things Phorge enforces that are easy to trip over:

- The editor refuses a policy that would lock out whoever applies it. An object
  the admin must not see has to be created as someone who can, which is why a
  team's space is created by a member of the team.
- A seed run is a single request, and Phorge caches some lookups for the length
  of one. The runner clears that cache between modules; within a module, load
  what you create rather than trusting an earlier query.

## Kubernetes Setup

Phorge runs in a local [k3d](https://k3d.io) cluster, which is k3s in Docker. The cluster can be shared with other Dynamist dev apps, and each app keeps to its own namespace:

- **Cluster:** `k8s/cluster/k3d.yaml`, identical in every repo that uses it. It pins the k3s version and publishes the bundled Traefik ingress on `127.0.0.1:80` and `:443`. Whichever app starts first creates the cluster, the others reuse it.
- **Routing:** each app has a standard `Ingress` with its own hostnames, here `phorge.localhost` and `cdn.localhost` to the `web` Service.
- **Phorge:** `k8s/base` holds the `phorge` namespace, MariaDB (StatefulSet `mariadb`), Phorge (Deployment `phorge`, `Recreate` so two pods never upgrade the same database), the Ingress, a ResourceQuota with default limits and NetworkPolicies. The Phorge pod has two containers, `web` (the default for `kubectl exec` and `logs`) and `sshd`, see [Git over SSH](#git-over-ssh). Only Traefik and Dynatron's Conduit clients reach Phorge - the `dynatron` and `worker` pods (`app.kubernetes.io/name`) of every Dynatron instance, main checkout or worktree (namespaces labelled `app.kubernetes.io/part-of: dynatron`), nothing reaches its sshd except `make ssh-forward`, and only Phorge reaches MariaDB, whose port is not published on the host. Overlays: `local` (with `config.local.env`) and `ci`.
- **In-cluster clients:** a pod cannot use `phorge.localhost`, which resolves to the pod itself. Phorge also answers to its Service name (`PHORGE_ALLOWED_URIS`), so a client the NetworkPolicy `phorge-from-dev-apps` admits reaches it at `http://web.phorge.svc.cluster.local/api/` and needs no `hostAlias`. Configure the Service name as `PHORGE_API_HOST`, with `PHORGE_WEB_HOST=http://phorge.localhost` beside it, so the links in whatever the pod renders still open on the host:

```bash
PHORGE_API_HOST=http://web.phorge.svc.cluster.local
PHORGE_WEB_HOST=http://phorge.localhost
```

Setting `PHORGE_HOST` to the Service name instead makes every link phabfive returns a `*.svc.cluster.local` address, which resolves nowhere outside the cluster.

The policy admits a pod by two labels, its namespace's `app.kubernetes.io/part-of` and its own `app.kubernetes.io/name`, and a new client needs both. Neither is proof of who the caller is: a namespace label is only as trustworthy as whoever may edit namespaces, and the pod selector narrows the grant, but anyone who can create pods in an admitted namespace can still give one an admitted name. That is fine in a local dev cluster, where the same people could edit the policy, and not something to copy into production unchanged.

Dynatron authenticates with the `dynatron` bot's token, `PHORGE_DYNATRON_TOKEN` in `k8s/base/secret.env`, not the admin's `PHORGE_ADMIN_TOKEN`: its standup page only reads, and a bot can do that without being an admin. See [Dynatron's Bot Account](#dynatrons-bot-account).
- **Images:** `make phorge-image` builds `dynamist/phorge`, tags it by content and imports it with `k3d image import`, no registry is involved.

Every `make` target passes `--context k3d-dynamist`, so it never acts on another cluster.

## Useful Commands

```bash
make up                  # Create/reuse the cluster, build and deploy Phorge, follow logs
make down                # Stop Phorge and MariaDB, keep data
make reset               # Delete the phorge namespace and its data, clear the completion cache
make destroy             # Delete the whole cluster (FORCE=1 if other apps run)
make logs / make ps      # Follow Phorge logs / show pods, ingress, volumes
make creds               # Print the credentials of the running Phorge
make shell               # Open a shell in the Phorge pod
make ssh-forward         # Forward localhost:2222 to Phorge's sshd, for git over SSH
make validate            # Validate the rendered manifests with kubeconform
make test-k8s            # Smoke, seed data and isolation tests against the deployed Phorge
make test-e2e            # End-to-end tests of the phabfive CLI against the deployed Phorge
```

## Testing Against the Cluster

Both test suites only run when asked for, a plain `pytest` skips them:

- **`make test-k8s`** (`tests/k8s`): the home page, the file domain and the API token work through Traefik, unknown hosts get a 404, the users, teams, projects, milestones, spaces, credentials and repositories from `phorge/seed/data/` exist (including the seeded repositories' branches and tags), git over SSH lists refs, refuses an unknown key and pushes through the commit hook, and pods in other namespaces cannot reach Phorge, its sshd or MariaDB.
- **`make test-e2e`** (`tests/e2e`): end-to-end tests of phabfive itself, running the CLI against the instance and creating and editing real tasks.

CI (`.github/workflows/k8s.yml`) validates the manifests, then creates a k3d cluster on the runner, deploys the `ci` overlay and runs both suites, once per Phorge version:

- a push to `main`, and a pull request, test `stable`
- a pull request labelled `ci:phorge-<branch or tag>` or `ci:phabricator-<branch>`, such as `ci:phorge-master`, `ci:phorge-2025.51` or `ci:phabricator-stable`, tests exactly the labelled versions instead, and deploys even when the gate would have skipped it. Any branch or tag works once the label exists
- the weekly run and a manual run are a full measurement: `stable`, `master`, every release tag, found when the run starts, `phabricator-stable` and `phabricator-master`. A manual run can name other versions in its `versions` input. The [Support Matrix](support-matrix.md#how-this-is-tested) is kept from the weekly run

`master` may fail without failing the workflow, it is a heads-up about the next release. A coexistence job deploys the apps listed in the repository variable `COEXISTENCE_REPOS` (space separated `owner/name`) into the same cluster and runs every app's tests, which also checks that the apps cannot reach each other and that all repos pin the same `k8s/cluster/k3d.yaml`. Each of those repos must provide the make targets `ci-deploy` and `ci-test`.

## Troubleshooting

### Forgot the credentials

```bash
make creds
```

It runs `phorge/lib/banner.sh` in the pod, the same summary the logs print at the
end of the setup. The credentials come from the deployment's own environment and
the user, project and Space lists are read back from the database, so both
describe the instance that is running rather than what this branch would seed
into an empty one.

### Get admin password recovery link

The link is one-time and only exists while the setup runs, so `make creds` cannot
show it. It is displayed in logs when Phorge starts:

```bash
make logs | grep "one-time link"
```

### Generate a new recovery link

```bash
make shell
/app/phorge/bin/auth recover admin
```

### Data Persistence

The database and Phorge's repositories and files are PersistentVolumeClaims in the `phorge` namespace, stored by k3s's `local-path` provisioner inside the cluster's Docker container. `make down` and restarting Docker keep them, `make reset` deletes them and `make destroy` deletes them along with the cluster.

## Security Notes

**⚠️ IMPORTANT:**

These scripts are intended for development and testing only. For production, follow best practices for securing your Phorge instance.

## References

- [Phorge Documentation](https://we.phorge.it/book/phorge/)
- [Configuring Accounts and Registration](https://we.phorge.it/book/phorge/article/configuring_accounts_and_registration/)
- [Local Phorge API Documentation](http://phorge.localhost/conduit/)
