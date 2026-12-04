---
name: phabfive
description: "Read and change Phabricator/Phorge objects - Maniphest tasks, Pastes, Diffusion repositories, Projects, Herald rules and Passphrase credentials - through the phabfive CLI. Use when the user names phabfive or a Phabricator/Phorge instance, or refers to a T, P, K, R or H monogram such as T123. Do not use for other issue trackers such as Jira, GitHub or GitLab. Requires PHORGE_HOST and PHORGE_TOKEN."
---

# phabfive

phabfive is a command line client for Phabricator and Phorge. It covers Maniphest
(tasks), Paste, Diffusion (repositories), Projects, Herald (rules, read-only) and
Passphrase (credentials), and prints machine-readable YAML or JSON on request.

Before anything else, confirm the CLI is configured and can reach a server:

```bash
phabfive user whoami
```

It reports the host and the user phabfive is authenticated as, and exits 1 if every
configured host failed. If it fails, say phabfive is not configured and stop. Do **not**
run `phabfive user setup` to fix it: that is an interactive wizard and it will hang.
Configuration comes from `PHORGE_HOST` and `PHORGE_TOKEN`, from `~/.arcrc`, and from
`.arcconfig` in the repository root. The older `PHAB_URL` and `PHAB_TOKEN` still work,
with a deprecation warning on stderr.

A repository's `.arcconfig` can also name its workboard, as
`"phabfive": {"tags": {"workboard": "<project>"}}`. Inside it, `maniphest search` and
`maniphest stats` without `--tag` are scoped to that workboard, and `maniphest create`
without `--tag` puts the new task on it; stderr then says `Searching workboard <name>`,
`Counting workboard <name>` or `Tagging with workboard <name>`. So a bare
`phabfive maniphest search` lists the repository's open tasks. Pass `--tag` for a
different project, or prefix the command with `PHORGE_WORKBOARD=` to search every project.
`--ids`, `--phids` and `edit` are never scoped.

The same object can list `"hints"`: other tags this repository's tasks often need, as
`"tags": {"hints": {"<tag>": "<when it applies here>"}}`.

Run `phabfive --format=yaml hints` before working with tasks, and read all of it. It
never prompts or changes anything. It is one record whose sections appear only where they
apply:

- `Instance`: the instance phabfive will use (`URL`) and what chose it (`From`). A null
  `URL` means none is chosen; `From` says how to choose, and `Instances` lists the ones in
  `~/.arcrc`. Ask the user which to use rather than picking one.
- `Workboard`: where the repository's tasks go. Its `Description` says how the board is
  used (what the columns mean, how priority and assignment are used), and `Columns` lists
  its columns, in board order on Phorge 2023.32 and later. Phabricator and older Phorge
  don't report the order, so there the list is in creation order and may include hidden
  columns: take the order from the description, not the list. Follow the description when
  choosing a column, priority or assignee.
- `Tags`: each hinted tag, with its project's `Description` and the repository's `Note` on
  when it applies here; a null note means the description says enough. Add a hinted tag
  with `--tag` only when the task matches its note or description; phabfive never adds one
  by itself. A tag with a `Problem` names no project: mention it to the user rather than
  guessing.
- `Repository`: the `.arcconfig` read. A `Problem` there means its hints were left out,
  because phabfive is using another instance.

`maniphest create` and `phabfive apply -f` repeat the hinted tags a task lacks on stderr
as `Not tagged: ...`, in a dry run too, so read that line before creating for real.

## Learn the installed CLI

The installed binary is the authority for command syntax. Start with:

```bash
phabfive --help
```

Then print a group's subcommands by running the group on its own:

```bash
phabfive maniphest
phabfive paste
phabfive diffusion
phabfive project
phabfive passphrase
phabfive user
phabfive cache
```

A group invoked without a subcommand writes its help to **stderr and exits 2**. That is
how phabfive lists commands, not a failure. `--help` on any command is safe.

Never run `phabfive repl` or `phabfive user setup`. Both are interactive and neither
returns.

## Ask for machine-readable output

```bash
phabfive --format=json maniphest show T123
phabfive --format=yaml maniphest search --tag Backend
phabfive --format=jsonl maniphest show T123 T456   # one object per line
```

Global options must come **before** the subcommand. `phabfive maniphest show T123
--format=json` is a parse error; `phabfive --format=json maniphest show T123` is correct.

- `json`, `jsonl` and `yaml` are the machine-readable formats. All three emit the same
  objects with the same keys.
- `json` and `yaml` wrap them in a list. `jsonl` does not: it writes one object per line
  with no wrapper, which is what `jq -c`, `while read` loops and appended log files want.
  Nothing in a `jsonl` line is ever split across lines, so counting lines counts records.
- A search that finds nothing prints `[]` in `json` and `yaml`, nothing in `jsonl`, and
  exits 0. A search that could not run - a `--tag` naming no project, say - prints
  nothing on stdout and exits non-zero, so an empty list is always an answer.
- `rich`, `tree` and `table` are for humans. `rich` refuses to render a line longer than
  4096 characters and raises instead, which real task descriptions do hit.
- `table` is a grid, and list-shaped: `diffusion repo list`, `diffusion uri list`,
  `maniphest search`, `maniphest parents`, `maniphest subtasks`, `paste search`,
  `project search`, `herald search` and `user search` render one row per record. A `show` command
  registers no table and falls back to `rich`. The
  columns are derived from the record, a cell is cut to 60 characters, and a column empty
  in every row is dropped - so never parse it, ask for `json` instead.
- `value` prints bare values - no keys, no header, no decoration - for piping. Which
  value is each command's own choice: `passphrase show --show-secret` prints the secret
  (without `--show-secret` it is an error), `passphrase search` one monogram per line, `paste show` the content, `paste search` (or
  `paste show --no-content`) one monogram per line, and `herald search` and `herald show`
  one monogram per line. No other app has one to
  print, so for maniphest and diffusion it silently falls back to `rich`.
- `strict` is accepted as an alias for `yaml`, `ndjson` as an alias for `jsonl`, and
  `simple` as an alias for `value`, which it used to be called.

When stdout is not a terminal phabfive already defaults to YAML, but pass `--format`
explicitly so the output does not change under you. `PHORGE_FALLBACK` changes that default
to `json` or `jsonl`, and does not accept `table`.

Data goes to stdout; logging, diagnostics, status lines, and the help a bare group or search prints, go
to stderr. Capturing stdout alone is safe - `phabfive --format=json ... 2>/dev/null | jq .`
parses for every command, including the ones that write.

**Every** command honours `--format`, the ones that write included. A write answers a
machine-readable format with the same record `show` gives for the object it touched, so
the link and every field arrive together - `maniphest create/edit/comment`, the bare
`edit`, `paste create/edit/comment`, `diffusion repo create/edit`,
`diffusion repo nudge`, `diffusion uri create/edit` and `project create/edit`:

```bash
phabfive --format=json maniphest create "probe" --yes | jq -r '.[0].Link'
phabfive --format=json maniphest edit T123 --priority=high --yes | jq -r '.[0].Task.Priority'
phabfive --format=json paste create "notes" --content=- --yes | jq -r '.[0].Link'
phabfive --format=json diffusion repo create probe --yes | jq -r '.[0].Repository.Monogram'
phabfive --format=json project create "Probe" | jq -r '.[0].Project.Hashtag'
```

`project edit` reports by ID for the same reason, since `--name` moves the hashtag.
`repo edit` reports by monogram, because `--short-name` can move the short name out from
under the identifier you looked it up by. A URI write answers with the repository's URI
records - what `diffusion uri list` gives - because a URI has no page of its own and
there is no `uri show`. It is the whole set and not the one URI named: `uri create`
demotes every URI already on the repository, so the set is what changed.

An edit that needed no transaction still answers with the object's record: "already at
the target state" is an answer about it, not an absence of one. Under `rich`, `tree`,
`table` and `value` these commands print what they always have - a URL for `create`, a
change list for `edit`.

`--dry-run` on a write command wrote nothing, so there is no record to give: it puts its
preview on stderr and leaves stdout empty under a machine-readable format. Check the exit
code, not the output, to tell a dry run from a refusal. `apply --dry-run` is the one
exception, and deliberately so: it prints the plan itself on stdout, one record per
object it would create, because the plan is the thing you asked for.

`apply -f SPEC` answers with one record per object the spec created, parents and
children alike, in the order they were created - `status`, `monogram`, `phid` and the
`path` in the file that asked for it. A run that stopped partway still answers with the
whole list, the objects that were not reached marked `skipped`, and exits 4.

`cache clear` is the one write with no Phorge object behind it, so it has no `show`
record to give. It answers with what it did instead, in `cache info`'s vocabulary:

```json
{"Removed": 12, "Namespaces": ["users"], "Host": null, "AllInstances": false}
```

`Namespaces` is null when every namespace was cleared, `Host` names the `--url` host
when that was the scope, and `AllInstances` reports `--all` - so the scope is readable
without parsing the sentence that states it.

## Monograms, and the one that writes

A bare monogram as the first argument expands to a command:

| Monogram | Expands to |
| --- | --- |
| `T123` | `maniphest show T123` |
| `P123` | `paste show P123` |
| `K123` | `passphrase show K123` |
| `R123` | `diffusion repo show R123` |
| `H123` | `herald show H123` |

A monogram followed by a word is **not** a read:

```bash
phabfive T123 "looks fine to me"   # posts a comment on T123
```

For `T` and `P`, `phabfive <monogram> <text>` expands to `<app> comment <monogram> <text>`
and writes immediately. `--dry-run` after the text previews the comment and posts nothing.
Prefer the explicit form whenever you mean to read:

```bash
phabfive --format=json maniphest show T123
```

Expansion only happens when the monogram is the first positional argument, so
`phabfive maniphest parents T123` is left alone.

## Text through the shell: a quoted heredoc

Comments, descriptions and titles are Remarkup, and Remarkup writes inline code in
backticks. An unquoted heredoc (`<<EOF`) or a double-quoted string hands those backticks
to the shell, which runs them as commands and pastes their output in, or deletes them,
and expands every `$`. A posted comment cannot be removed through phabfive. Build any
multi-line or Remarkup text in a variable with a **quoted** heredoc (`<<'EOF'`), and pass
it as one quoted argument:

```bash
body=$(cat <<'EOF'
Fixed in `api_frontend.py`; see {T123}. Cost: $0.
EOF
)
phabfive maniphest comment T123 "$body" --dry-run
phabfive maniphest comment T123 "$body"
```

Or feed the same heredoc to stdin, where these read `-` as "read the text from stdin":
the comment text of `maniphest comment` and `paste comment` (also `phabfive T123 -`),
`--description` on `maniphest create`, `maniphest edit` and `edit`, and `--content` on
`paste create` and `paste edit`:

```bash
phabfive maniphest create "Title" --description=- --dry-run <<'EOF'
Calls `api.load()` once per request.
EOF
```

`--comment` on `edit` and `maniphest edit`, and `--description` on `project create` and
`project edit`, do not: `--comment=-` posts a comment that is a single dash. Give those
`"$body"` instead. A one-line text with backticks or `$` goes in single quotes. Dry-run a
comment you built in the shell and read the preview before posting it.

## Read a task completely

A plain `maniphest show` looks like the whole task but omits the discussion. Comments,
transition history and filter metadata are each behind a flag:

```bash
phabfive --format=json maniphest show T123 --show-comments --show-history --show-metadata
```

Short forms: `-C` comments, `-H` history, `-M` metadata, `-P` policy.
`--no-description` / `-n` drops the description when you only want the fields.

Use `-C` whenever the question is about what was decided, agreed or reported on a task.
Without it you are reading the summary and guessing at the rest.

Several tasks at once, space- or comma-separated:

```bash
phabfive --format=json maniphest show T123 T124
phabfive --format=json maniphest show T123,T124
```

If any ID is missing, the others are still printed and the exit code is 1, so a partial
result is distinguishable from a complete one.

Relations have their own commands:

```bash
phabfive maniphest parents T123
phabfive maniphest subtasks T123
```

`--show-policy` / `-P` adds a `Policy` section, holding three entries where a
repository holds three of its own:

```bash
phabfive --format=json maniphest show T123 --show-policy
```

```yaml
  Policy:
    Visible To: All Users
    Editable By: '#infrastructure'
    Can Interact: All Users
```

It is opt-in because naming a policy that points at a project or a user costs a
`phid.query`, which a read that never looks at the section should not pay.
`maniphest search --show-policy` adds it to every task on the page for one lookup.
`-P` means `--show-policy` on every command that has the flag, and nothing else.

The keys are Phorge's own labels, not the API's field names. `Can Interact` is the
one repositories do not have, and a task does not store it - it derives it from
`Visible To`, and answers `No One` while the task's status locks comments. So
`Can Interact` differing from `Visible To` is how a locked task says so, and there is
no option to set it: the way to move it is the status. A policy naming a project or a
user is shown as `#projectslug` or `@username`, the same spelling the options below
take.

The defaults differ per app: `paste show` prints the content by default, and
`passphrase show` neither fetches nor prints the **secret** unless `--show-secret` (`-s`)
is passed. Pass it only when the user asked for the value, and never echo a retrieved
secret into a summary, a commit message or a file. To find out what a credential is
for, read its `Description` and `Username`, which are shown without `--show-secret`.

A secret Phorge does not return is an error, not a value: `Secret` is `null`, the
reason and the credential's URL go to stderr, and the exit status is 1 even when other
credentials asked for in the same command were printed. That happens when Conduit
access is off (`ConduitAccess: false`, which is shown without `--show-secret`), when
the credential is locked or its secret destroyed, and always for a note, whose text
`passphrase.query` never returns. Tell the user to read it in the web UI instead.

## Spaces hide objects that exist

Searches are silently scoped to the Space in `PHORGE_SPACE`, which defaults to `S1`. A task
that exists in another Space returns no results and looks deleted.

```bash
phabfive --format=yaml maniphest search --tag Backend --space='*'   # every Space
phabfive --format=yaml maniphest search --space=Archive             # one Space
phabfive -v maniphest search --tag Backend                          # what was searched
```

`--space` takes a monogram, a name, a glob (`S*`, `*Public*`) or a comma-separated list.
`-v` reports on stderr which Space and which projects the search actually used — reach for
it whenever a search returns fewer results than expected.

`PHORGE_SPACE` is deliberately not consulted when creating; a new task lands in the server's
default Space unless `--space` says otherwise.

## Search tasks

```bash
phabfive --format=json maniphest search "let's encrypt"
phabfive --format=json maniphest search --tag Backend --assigned=@me
phabfive --format=json maniphest search --author=@me --created-after=2w --status=any
phabfive --format=json maniphest search --tag Backend --order=updated --limit 20
```

- The text argument goes to Phorge's full-text search as it stands, in `maniphest search`,
  `paste search` and `project search` alike. It matches **whole words**, stemmed:
  `migration` finds "migrations" but `igrat` finds nothing. Write `~igrat` to match part
  of a word; `"a phrase"`, `-word` to leave a word out and `title:word` also work. An
  empty text search says so on stderr and suggests the `~` form - retry with it before
  concluding that nothing matches. `user search` is the exception: its text matches any
  part of a username or real name.
- `--tag` filters by project or workboard, and supports wildcards and `,` for OR and `+`
  for AND (`--tag "Backend*+Sprint 42"`). An empty name next to either is refused
  (`team+`, `a,,b`), and a project whose name contains `+` or `,` is named by its hashtag
  or ID.
- `--assigned` and `--author` accept a username or `@me`.
- `--status=open|closed|any` sets which statuses a search reaches; it is `open` by default,
  so closed tasks are excluded unless asked for. `--all` is a deprecated `--status=any`.
- `--visible-to` and `--editable-by` keep tasks whose view or edit policy is exactly that
  value (`users`, `admin`, `#project`, `@user`, `@me`, a PHID). It is the stored value: `users`
  means "set to All Users". Applied on the client, before `--limit`.
- `--include T123` pins a task into the results whatever the filters say; `--exclude T123`
  removes one. Include bypasses the limit, exclude is applied before it.
- Times are relative - `h`, `d`, `w`, `m` (30 days), `y` (365 days), a bare number
  meaning days - or an absolute date in **local time**: `2026-07-01`, `2026-07-01T09:30`.
  A bare date is its midnight, so July is `--created-after=2026-07-01
  --created-before=2026-08-01`. No time zone suffix. `--created-after`, `--created-before`,
  `--updated-after`, `--updated-before`, `--closed-after`, `--closed-before`.
- `--limit` defaults to 100 and is applied on the client *after* ordering, so it keeps the
  top N of the requested order.
- `--order` is `<field>[:asc|:desc]` over `priority`, `updated`, `created`, `closed`,
  `title`, `relevance`. Default `priority`. `relevance` takes no direction.

A search with no criteria at all prints its help and exits 2 rather than returning every task,
as `paste search`, `passphrase search` and `user search` do.
`--status=any` on its own is the deliberate way to ask for every task. Like every search it
is confined to the default Space, so a script that means every task passes
`--status=any --space='*' -l 0`; without `--space='*'`, tasks in other Spaces are silently
missing.

Output timestamps are local time, `%Y-%m-%dT%H:%M:%S`.

### Transition filters

`--column`, `--priority` and `--status` filter on how a task *moved*, not just where it is:

```bash
phabfive --format=json maniphest search --tag Backend --column='in:Blocked'
phabfive --format=json maniphest search --tag Backend --status='been:Resolved'
phabfive --format=json maniphest search --tag Backend --column='from:Review:backward'
```

Grammar: `from:`, `to:`, `in:`, `been:`, `never:`. `,` separates OR groups, `+` joins AND
conditions inside a group, `not:` negates a single condition. A third `:direction` part
(`forward`/`backward` for columns, `raised`/`lowered` for priority and status) is legal
only on `from:`.

A `--status` pattern still reaches open tasks only, so `--status='in:Resolved'` matches
nothing and warns. AND a scope into the group: `--status='closed+in:Resolved'`,
`--status='any+been:Blocked'`. A group of nothing but `open`/`closed`/`any` is answered by
the server and fetches no history.

These filters fetch each candidate task's full transaction history — one API call per
task. On a broad search that is slow; narrow with `--tag` and `--limit` first. A
`--column` made only of `in:` and `not:in:` is the exception: the column a task is in now
comes with the search, so it fetches no history.

With several boards in `--tag`, `--column` is judged on each board the task is on, and the
task is kept when one of them matches. `Metadata.MatchedBoards` (`--show-metadata`) names
those boards, so `not:in:Icebox` keeps a task in Icebox on one board and Backlog on another,
with only the second in `MatchedBoards`. `Metadata.Query.column` says a column filter ran.

`docs/maniphest-cli.md` in the repository has the full grammar with worked examples.

## Count tasks per period

To ask how a project is trending rather than which tasks match, count instead of
paging through `search` output:

```bash
phabfive --format=json maniphest stats --tag Backend --since 2026-07-01
phabfive --format=jsonl maniphest stats --tag Backend --since 2026-01-01 --period month --by owner
```

One record per period - `--period week` (ISO weeks, the default), `month` or `quarter`,
in local time - with `Created`, `Closed`, `Net`, `MedianDaysToClose` and
`P85DaysToClose`, plus `PointsAdded`/`PointsCompleted` only where the instance has points.
`--by owner|project|subtype|closer` adds that key and one record per group. It takes the
`search` filters; `--since` is required and `--until` defaults to now. `Closed` counts the
default closed status (Resolved) only; `--all-closed` counts Invalid, Duplicate and
Wontfix too. A task is counted once per group however many matched projects it is in. A
reopened task counts only at its last close, and not at all while it is open. There is
no backlog size over time. In a search spec the same count is a `type: task-stats` item.

## Write safely

Writes go to a live instance and are not undoable from the CLI. Only run them against an
instance the user has pointed you at, and prefer this order: dry run, show the user, then
apply.

```bash
phabfive maniphest create "Fix the flaky import test" --priority=high --tag Backend --dry-run
phabfive maniphest edit T123 --status=resolved --dry-run
phabfive maniphest edit T123 --visible-to='#infra' --editable-by=admin --dry-run

# the preview is on stderr here, and stdout is empty
phabfive --format=json maniphest edit T123 --status=resolved --dry-run
```

An option that adds or removes several values - `--tag`/`--untag` and
`--subscribe`/`--unsubscribe` on `maniphest create/edit`, `phabfive edit` and
`paste create/edit`, the `project` list options - is repeatable and comma-separated:
`--tag=Backend,QA` is `--tag=Backend --tag=QA`. Use `,`, not `+`, which is deprecated there
and means AND only in a search filter.

Rename a task or a paste with `--title` (`-t`): `phabfive maniphest edit T123 --title="..."`,
`phabfive paste edit P42 --title="..."`. Prefer it to the positional form
(`maniphest edit T123 "New title"`), which reads a title that looks like a monogram as another
task to edit. `maniphest create` and `paste create` take `--title` too. Giving both forms with
different titles is refused.

`--assign` sets the assignee and `--unassign` removes it (`phabfive edit T123 --unassign`); the two
cannot be combined.

`maniphest edit` and `paste edit` take `--subscribe` and `--unsubscribe`, and send
only what changes (`--add-subscriber` and `--remove-subscriber` are hidden aliases):

```bash
phabfive maniphest edit T123 --subscribe=@bob --unsubscribe=@me
```

`paste edit` adds and removes project tags with `--tag` and `--untag` (hidden aliases
`--add-tag` and `--remove-tag`), again sending only what changes. Each value names exactly
one project - a name, `#hashtag`, ID or PHID, never a wildcard - and an unknown project, or
one both added and removed, fails the edit before anything is sent:

```bash
phabfive paste edit P42 --tag=backend --untag='#frontend' --dry-run
```

Commits work the same way with `--attach` and `--detach` (hidden aliases `--add-commit` and
`--remove-commit`), and `maniphest create` takes `--attach`. A commit is `rCALLSIGN<hash>`,
`R1:<hash>`, a bare hash of at least 7 characters (searched in every repository; one found in
several is an error listing them) or a `PHID-CMIT-...`. `maniphest show` lists them under
`Commits`, and a create spec takes `commits:`:

```bash
phabfive maniphest edit T123 --attach=7d7fc2c --detach=rGUNNAR3ce278cd9912
```

To connect a commit to a task, **attach it** - do not paste its URL, or its hash, into a
comment or the description. Text only links: the commit is not listed under `Commits` in
`maniphest show`, and the task does not appear on the commit's page. If a comment should
also say what the commit did, attach it and reference it in the same edit:

```bash
phabfive maniphest edit T123 --attach=7d7fc2c --comment='Fixed in {rGUNNAR7d7fc2c3e002}' --yes
```

### Referencing objects in text

Comments, descriptions and titles are Remarkup. Write a monogram instead of a URL:

| Written | Renders as |
| --- | --- |
| `T123` | a link reading `T123` |
| `{T123}` | a link reading `T123: <the task's title>` |
| `rGUNNAR7d7fc2c3e002`, `7d7fc2c` | a link to the commit, reading what was written |
| `{rGUNNAR7d7fc2c3e002}` | a link reading `rGUNNAR7d7fc2c3e002: <the commit's summary>` |

Use the braces when the reader needs context - a list of related work, a summary, a
hand-over - so that `{T45}` says what T45 is without anyone opening it. Use the plain
form where the title would only repeat what the sentence already says. The title is
fetched when the text is shown, so it stays current if the task is renamed.

Watching a project cannot be changed from phabfive: Conduit's `project.edit` has no watchers
transaction, so it is done in the web UI. `project search --watcher` only filters by it.

`--visible-to` and `--editable-by` set who can see and who can edit a task, named after
the labels Phorge's own form uses. Each takes

| Value | Means |
|---|---|
| `public`, `users`, `admin`, `no-one` | the Phorge keyword |
| `#projectslug` | that project; a display name works too, `#'Human Resources'` |
| `@username` | that user |
| `@me` | you, the token's owner |
| `PHID-...` | that object, including a custom policy rule |

and anything else is refused before a call is made, because Conduit reads a value it
does not recognise as a policy nobody satisfies - so `--visible-to=nonsense` would
otherwise come back as a permissions error rather than a spelling one. `--dry-run`
names both ends of the change rather than showing a PHID:

```
  Visible To: All Users -> #infrastructure
  Editable By: Administrators -> @admin
```

`maniphest create` takes the same two. Phorge refuses a policy that would stop you
seeing or editing the task yourself, and that refusal is reported as a sentence.
There is no `--can-interact`: see the `Policy` section above.

`--dry-run` exists on every write command, `comment` included: a comment notifies
subscribers at once and takes an administrator to remove. Under `--format=json`, `jsonl` or
`yaml` a dry run's preview is on stderr and stdout is empty. Preview first on anything that
cannot be undone: a repository cannot be removed once created, and
`diffusion uri create` **demotes every URI already on the repository** to
`io=read, display=never` before adding the new one, so it can un-publish a clone
URL that nothing asked it to touch. Its `--dry-run` names each URI it would demote.
`diffusion uri edit --uri` to another host or protocol **clears the URI's credential** -
Phorge does it, and the preview adds a `Credential` line ending `[cleared: the host
changed]`. Pass `--cred` in the same edit to keep or replace the key.

### Things that will hang you

- `phabfive edit T123` with **no other option** means "edit the description in `$EDITOR`".
  It opens `vi` without checking for a terminal. Always pass at least one edit option.
- `maniphest create` with no `--description` opens `$EDITOR` on a terminal, then asks for
  confirmation. Always pass `--description`.
- `paste create` with no file and no `--content`, and `paste comment` with no text, do the
  same.
- Editing **one** task applies straight away. Editing **two or more** reviews them one at a
  time when you are at a terminal: each task's changes are printed, then `[y,n,a,q,?]` -
  apply it, skip it, apply all the rest, or quit. Nothing you skip is touched.
- Without a terminal there is nobody to ask, so a batch applies unreviewed - except a title,
  description or policy change, which fails with `--yes required for non-interactive mode`
  rather than rewriting text, or narrowing a policy, that nobody has read.
- `--dry-run` never asks, so it never needs `--yes`.
- `--interactive` forces the review for a single task, and reaches past a piped stdin to the
  terminal. With no terminal to show the changes on it fails rather than applying unreviewed.

Feed long text through stdin instead of an editor:

```bash
phabfive maniphest edit T123 --description=- <<'EOF'
New description, with `inline code` kept intact.
EOF
```

### Directional edits

You do not need to know the current value to change it by one step:

```bash
phabfive edit T123 --priority=raise
phabfive edit T123 --priority=lower
phabfive edit T123 --tag="Sprint 42" --column=forward
```

`raise`/`lower` walk the priority ladder and skip Triage. `forward`/`backward` move by
workboard column order and stay put at either end. They step over hidden columns and
over the columns of milestones and subprojects, which would move the task into that
project.

To move a task to a named column, look the board's columns up first rather than
guess a name like "Review" or "Doing" - the name must match exactly:

```bash
phabfive --format=json project show '#backend' | jq -r '.[0].Columns[].Name'
phabfive edit T123 --tag=Backend --column="In Review"
```

A name not on the board is refused, and the error lists the board's columns in order.

If a task is on more than one board, `--column` without `--tag` fails and the error lists
ready-to-run commands, one per board. Read those instead of guessing which board was meant.

### Tags

`phabfive edit` and `maniphest edit` add a task to projects with `--tag` and remove it with
`--untag` (hidden aliases `--add-tag` and `--remove-tag`). Both are repeatable and
comma-separated, and send only what changes: a tag already on the task is not added again,
one it does not have is not removed, and an edit that changes nothing reports no change.
Each value names exactly one project - a name, `#hashtag`, ID or PHID, never a wildcard -
and an unknown project, or one both added and removed, fails the edit before any task is
touched. With `--column`, the first `--tag` is also the board.

```bash
phabfive edit T123 --tag=Backend,QA --untag=Triage --dry-run
phabfive edit T123 --tag="Sprint 42",Backend --column=Done
```

### Batch and pipelines

```bash
phabfive edit T1,T2,T3 --status=resolved --dry-run
phabfive --format=yaml maniphest search --assigned=@me --tag Backend | phabfive edit --column=Done
```

`phabfive edit` with no ID reads YAML from stdin. Every object must carry a `Link` field,
which is what `--format=yaml` emits, so a search pipes straight into an edit. Both shapes
are accepted: one document holding a list of objects, and one mapping per `---` document.

Batch validation is atomic: if any task fails validation nothing is modified, and the error
suggests how to partition the tasks by board. Batch mode refuses `$EDITOR` mode. With no
terminal to review on, a title, a description or a **policy** change fails for want of
`--yes` rather than applying unreviewed - the three that are hard to notice afterwards.
Everything else applies unprompted, so dry-run the batch first.

## Other apps

```bash
phabfive --format=json paste search "nginx" --author=@me | jq -r '.[].Paste.Name'
phabfive --format=json paste show P42 | jq -r '.[0].Paste.Content'
phabfive paste create "deploy notes" notes.md --dry-run

phabfive --format=json passphrase search "deploy" --type=password
phabfive --format=json passphrase show K12                 # no Secret key
phabfive --format=value passphrase show K12 --show-secret  # the bare secret

phabfive --format=json diffusion repo list            # active ones only
phabfive --format=table diffusion repo list           # a grid, for a human
phabfive --format=json diffusion repo list --status=any --show-uris
phabfive --format=json diffusion repo show R5
phabfive diffusion repo show R5 R6 --show-uris --show-branches
phabfive --format=json diffusion repo show R5 --show-policy
phabfive diffusion repo nudge R5 R6         # Update Now: fetch soon, returns at once
phabfive diffusion repo nudge R5 --commit 7d7fc2c3e002,1b2eccf4a6c9   # and wait until both are imported
phabfive --format=json diffusion uri list R5
phabfive --format=table diffusion uri list R5        # the matrix, one row per URI
phabfive diffusion uri list R5 --clone
phabfive diffusion uri list R5 --io=observe
phabfive diffusion uri list R5 --display=always --external
phabfive diffusion uri list R5 --disabled
phabfive diffusion repo edit R5 --default-branch main --dry-run
phabfive diffusion repo edit R5 --visible-to=public --editable-by='#infra' --can-push=admin --dry-run
phabfive diffusion repo create <name> --dry-run
phabfive diffusion repo create <name> --allow-similar
phabfive diffusion uri create K1 R5 <uri> --observe --dry-run
```

`diffusion repo show` takes several repositories, space- or comma-separated, and
answers with a `Link` and a `Repository` section, plus - only when asked - `URIs`,
`Branches`, `Tags`, `Metadata` and `Policy`: `--show-uris` / `-U`,
`--show-branches` / `-B`, `--show-tags` / `-T`, `--show-metadata` / `-M`,
`--show-policy` / `-P`, and `--no-description` to leave the description out. A
repository that does not exist is a failed lookup, not an empty result: it is
reported on stderr and the exit code is 1 even when the other repositories asked
for were shown.

`diffusion repo list` answers with those same records, minus the per-repository
sections, sorted by name and filtered by the optional `active`, `inactive` or `all`
argument. `--show-uris` and `--show-policy` add their sections; branches and tags
are deliberately not offered here, because each costs one query per repository.
`--url` is a deprecated alias for `--show-uris` and warns on stderr.

`diffusion uri list` answers with one record per URI, covering all four of the
dimensions a URI has: `URI`, `Origin` (`built-in` when Phorge generated it,
`external` when it was added), `Role`, `I/O`, `Display`, the `Credential` it is
bound to, named by monogram, and `Disabled`. A URI is reported as its display
URI, the one the web UI shows, by `uri list`, `repo list --show-uris` and
`repo show --show-uris` alike, which all render this same record.

`I/O` and `Display` are each published as `Raw`, `Default` and `Effective` -
what is written on the URI, what it would inherit, and what is in force. A URI
with `Raw: default` behaves according to `Default`, which itself depends on
whether the repository is hosted and whether the URI is built-in, so neither
`Raw` nor `Effective` alone is the whole answer. `table` has one cell where the
other formats have three levels and spells it `observe (set)` or
`readwrite (default)`.

`Role` is the one-line answer to what the URI does, derived from the effective
I/O and carried in every format: `Phorge pulls from here` (observe),
`Phorge pushes here` (mirror), `clone + push` (readwrite), `clone (read-only)`
(read), `not in use` (none), and `disabled`, which overrides the rest.

The filters combine, and are validated before a request is made:
`--io`, `--display`, `--builtin` / `--external`, `--disabled` / `--enabled`.
`--io` and `--display` match a value that is either set on the URI or in force
on it, so `--io=default` finds the URIs that inherit their I/O and
`--io=readwrite` finds the ones that do read-write however they came by it.
`--clone` keeps only the URIs the instance shows as clone URIs, which is
`--display=always` on the effective value.

A hosted repository can report no URIs at all, and a filter that matches
nothing is an empty result - neither is a failure. stderr tells them apart:
`No URIs found: R1 has none`, or `No URIs found: R3 has 2, none matching the
filters given`. An empty `repo list` says `No repositories found` the same way,
adding `: the instance has N, none of them active` when the status filter left
every repository out.

`diffusion repo edit` changes `--name`, `--short-name`, `--default-branch` and
`--status`. Phorge derives the built-in clone URIs from the repository's short
name if it has one and its name if it does not, so a change to either can move
them - `--dry-run` names every built-in URI that would move, with its current
and new address, before anything is applied.

`diffusion repo nudge` is Update Now (`diffusion.looksoon`): Phorge checks a
repository that rarely changes less and less often, so after a push upstream or a
new observe URI, nudge it rather than wait. On its own it only schedules the
update and returns at once. To block until the work is done:

- `--wait` waits until each repository's **initial** import has finished
  (`Importing` false) - what a new repository or a new observe URI goes through.
  A repository imported once does not import again for new commits, so for one
  of those `--wait` returns at once and proves nothing.
- `--commit <hash>` waits until every commit named is imported into the one
  repository named - found *and* fully imported, so Diffusion can show it and it
  can be attached to a task. Repeatable and comma-separated. Name every commit of
  a push that is needed, not just the newest: Phorge discovers a push in order
  but imports its commits independently, so the newest being imported says
  nothing about the ones before it. Each value is a hash alone, at least 7
  characters; the repository is the argument.
- Give one of `--wait` and `--commit`, not both: they wait for different things,
  and both together is refused.
- `--timeout <seconds>` (default 300) bounds either. Running out exits 1 with
  what was still pending. A repository that is inactive, or is deactivated
  during the wait, fails it at once, since no daemon ever updates one; so does a
  repository that can no longer be found.

A nudge without a wait still warns about an inactive repository, and sends the
nudge anyway.

`diffusion repo create` and a `repo edit --short-name` both refuse a name that
differs from an existing repository only in **case** or in `.` `-` `_`
punctuation - `MyRepo`, `my-repo`, `my_repo` and `my.repo` all count as the same
name as `myrepo`. The error names the repository clashed with, by monogram, so
it is clear whether the existing one was what was meant. `--allow-similar`
creates or renames it anyway.

This is stricter than Phorge, deliberately. Phorge stores `repositorySlug` in a
`utf8mb4_unicode_ci` column under a unique key, so it refuses a short name that
differs only in case or accents, but it happily accepts one that differs only in
punctuation - and a repository cannot be deleted afterwards through Conduit or
the web UI, only deactivated by an admin running `bin/remove destroy`. Cheap to
create and impossible to remove is why the default is to refuse.

An **exact** clash is always refused: `--allow-similar` does not reach it, because
Phorge would refuse it as well. The check runs at build time, so `--dry-run`
reports the clash rather than previewing a creation that cannot happen.

It also sets the three policies: `--visible-to`, `--editable-by` and
`--can-push`, named the way Phorge names the capability each one sets. Each takes

| Value | Means |
|---|---|
| `public`, `users`, `admin`, `no-one` | the Phorge keyword |
| `#projectslug` | that project; a display name works too, `#'Human Resources'` |
| `@username` | that user |
| `@me` | you, the token's owner |
| `PHID-...` | that object, including a custom policy rule |

and anything else is refused before a call is made, because Conduit reads a value
it does not recognise as a policy nobody satisfies - so `--visible-to=nonsense`
would otherwise come back as a permissions error rather than a spelling one.
`--dry-run` names both ends of the change rather than showing a PHID:

```
  Visible To: All Users -> Public (No Login Required)
  Editable By: Administrators -> #infrastructure
```

`repo show --show-policy` and `repo list --show-policy` report the same names under
`Policy`, in the same spelling the options take, so what a policy is shown as can be
typed straight back in. The section is opt-in because naming a policy that points at
a project or a user costs a `phid.query`, which a read that never looks at the
section should not pay - one lookup for a whole listing, but a lookup all the same.
Setting a policy needs no `--show-policy`. Phorge refuses a policy that would stop
you seeing or editing the repository yourself, and that refusal is reported as a
sentence.

```yaml
  Policy:
    Visible To: All Users
    Editable By: Administrators
    Can Push: All Users
```

The keys are Phorge's own labels rather than the API's field names, and the third
one is `Can Push` for the same reason a task's third one is `Can Interact`: Phorge
special-cases exactly three capabilities into the `-able By` family - `Visible To`,
`Editable By` and `Joinable By` - and names every other one after the capability
itself. `Pushable By` is a label one management panel applies to its own row.

`Can Push` only means anything on a repository Phabricator hosts. On one that
follows a remote, the stored push policy is never consulted, so it is reported as
the string `Not a Hosted Repository` in every format - `Repository.Hosted`, in the
same record, is the boolean to test. It is empty (`null` in JSON) when the instance
does not say: Phabricator and Phorge before 2025.51 report hosting only through the
frozen `repository.query`, which phabfive asks, and an instance that will not answer
that leaves it unknown - then `Can Push` is shown as stored. `--can-push` still sets a
policy on a repository that is not hosted, because Phorge allows it and a repository
can be made hosted later, but it warns on stderr that nothing will consult it yet.

A repository is addressable by monogram (`R5`), callsign or short name. Not every
repository has a short name, so prefer the monogram when scripting.

```bash
phabfive --format=json project show '#development'
phabfive --format=json project show '#humans' --show-members
phabfive --format=json project show '#development' --columns=any
phabfive --format=json project show 13 --show-policy --show-metadata
phabfive --format=table project search
phabfive --format=json project search --member=@me
phabfive --format=json project search --parent='#development' --milestones
phabfive --format=jsonl project search --status=any --space='*' --show-policy -l 0
phabfive project create "Platform" --icon=infrastructure --member=@me,@alice --dry-run
phabfive project create "Backend" --parent='#platform' --dry-run
phabfive project create "Sprint 2" --milestone-of='#platform' --dry-run
phabfive project edit '#platform' --join=@bob --leave=@alice --dry-run
phabfive project edit '#platform' --add-slug=plat --editable-by='#platform' --dry-run
```

A project is named by `#hashtag`, bare hashtag, ID, PHID or exact name - quote a
hashtag, or the shell reads `#` as a comment. A milestone has no hashtag and usually
shares its name with other teams' milestones ("Sprint 1"), so name one by its ID: a
name two projects share is refused, and the error lists the ID of each. There is no
monogram shortcut for projects.

`project show` answers with a `Link` and a `Project` section - `Name`, `Hashtag`,
`Status`, `Icon`, `Color`, `Parent`, `Milestone`, `Description` - `Space` and
`Columns`, plus `Policy` (`--show-policy` / `-P`), `Members` (`--show-members`) and `Metadata`
(`--show-metadata` / `-M`) when asked. Every project carries the same `Project` keys,
a milestone included: `Hashtag` is null on a milestone and `Parent` is null on a root
project. `Members` lists each member as `Username`, `Name` and `Roles`, the roles
passed through from Phorge unchanged - `bot`, `admin`, `disabled`, `verified` and so
on - which is how to tell a bot account from a person:

```bash
phabfive --format=json project show '#humans' --show-members \
  | jq -r '.[0].Members[] | select(.Roles | index("bot") | not) | .Username'
```

`Columns` lists the workboard's columns in board order, each as `Name` - what
`--column` takes - `Sequence`, `Hidden`, `Default` (where new tasks land) and `Proxy`,
the milestone or subproject a column stands for (its name is the column's name).
`--columns` picks which: `active` (the default) the ones the board shows, `hidden`,
`any`, or `none` to leave the section out. A project with no workboard has
`Columns: null`. On Phabricator and Phorge before 2023.32, which do not report which
column is hidden, `active` lists every column with a warning on stderr and `hidden` is
refused.

`project search` answers with those same records, sorted by name. `--status` picks
`active` (the default), `archived` or `any`; `--all` is a deprecated alias for
`--status=any` and warns on stderr. Subprojects and milestones are included unless
`--milestones` or `--no-milestones` says otherwise. The other filters are `--member`,
`--parent`, `--ancestor`, `--icon`, `--color` and `--space`, and a free-text query as
the argument. `--icon` and `--color` match what Phorge shows: a milestone is the
`milestone` icon and its parent's color, and an archived project matches the color it
was given, not the `disabled` it is shown as. An unknown color is refused; an unknown
icon (they are instance configuration) matches nothing. Like `maniphest search` it looks only in `PHORGE_SPACE` unless `--space`
names other Spaces, so every project on the instance is
`--status=any --space='*' -l 0`; `--show-policy` costs one extra lookup for the whole
listing, not one per project.

`project create` takes `--description`, `--icon`, `--color`, `--slug`, `--member`,
`--space` and the three policies, and `--parent` for a subproject or `--milestone-of`
for a milestone, which takes no `--icon`, `--color` or `--slug` (`edit` refuses those
on a milestone too). `project edit` takes `--name`,
`--description`, `--icon`, `--color`, `--add-slug`, `--join`, `--leave` (hidden aliases
`--add-member`, `--remove-member`), `--space` and the three policies; anything already at its target is left out, and
adding a hashtag keeps the ones already there. A name whose hashtag another project
has is refused before anything is sent. The list options are repeatable and
comma-separated: `--member=@a,@b --member=@c`.

The policies are `--visible-to`, `--editable-by` and `--joinable-by`, in the same
grammar as a repository's, reported under `Policy` as `Visible To`, `Editable By` and
`Joinable By` - a project being the one object whose third capability is in the
`-able By` family. Restricting a project's view or edit policy to the project itself
locks out anyone not in it, you included, unless you are a member; Phorge refuses
that and it is reported as a sentence.

A project cannot be archived, unarchived or deleted through Conduit - there is no
transaction for it - so do that in the web UI.

```bash
phabfive --format=table user search --role=any
phabfive --format=json user search viola
phabfive --format=json user search --username=holm
phabfive --format=json user search --realname=larsson
phabfive --format=json user search --role=admin
phabfive --format=jsonl user search --not-role=bot,list,disabled -l 0
```

`user search` lists users, each as a `Link` and a `User` section of `Username`,
`Name` and `Roles` - the same record `project show --show-members` gives for each
member, so the two compare directly. `Metadata` is added with `--show-metadata` /
`-M`. The roles are Phorge's own: `disabled`, `bot`, `list` (a mailing list),
`admin`, `verified`, `approved` and `activated`. The text argument finds any part of
the username or the real name; `--username` searches the username alone and
`--realname` the real name alone, both ignoring case and accents. `--role` keeps users with every
role named and `--not-role` drops users with any of them, both repeatable and
comma-separated; an unknown role is refused. So every person who can use the
instance is `--not-role=bot,list,disabled`. A bare `user search` prints its help and
exits 2 rather than reading every user on the instance; `--role=any` asks for all of
them on purpose. The members of a project who are missing from it are a diff away:

```bash
comm -23 \
  <(phabfive --format=jsonl user search --not-role=bot,list,disabled -l 0 | jq -r .User.Username | sort) \
  <(phabfive --format=json project show '#humans' --show-members | jq -r '.[0].Members[].Username' | sort)
```

```bash
phabfive --format=json herald search                    # every rule, disabled ones too
phabfive --format=json herald search --status=active --rule-type=global
phabfive --format=json herald search --affects='#security'
phabfive --format=json herald show H12 | jq '.[0].Conditions'
phabfive --format=yaml herald search --order=created:asc --limit=0 > herald-rules.yaml
```

`herald search` and `herald show` read Herald rules, the automation an instance runs
when a task, a revision or a commit changes. Both answer with a `Link`, a `Rule`
section - `Name`, `Status` (`Active` or `Disabled`), `Rule Type` (`global`, `personal`
or `object`), `Content Type`, `Author`, `Match` (`all` or `any` of the conditions),
`Repeat` (`every`, `first` or `change`), `Created`, `Modified` - and two lists:
`Conditions`, each a `Field`, a `Condition` and a `Value`, and `Actions`, each an
`Action` and a `Target`. Fields, conditions and actions are Herald's own keys
(`maniphest.task.title`, `contains`, `subscribers.add`), not the labels the web UI
shows. What a value or a target names is spelled `@user`, `#hashtag` or `H12` instead
of a PHID; a PHID that is left is an object you may not see or one that no longer
exists. A `Target` is `null` for an action that takes none.

A bare `herald search` lists every rule, newest first, disabled ones included.
`--status` is `active` (the rules that run), `disabled` or `any`; `--rule-type`,
`--content-type`, `--author`, `--ids` and `--phids` are repeatable and comma-separated;
`--affects` finds the rules with an action naming an object, given as `#project`,
`@user`, a monogram or a PHID; `--order=created:asc` is oldest first and `--limit=0`
reads every rule. There is no text search on rules, so filter the JSON with `jq`. A
`--content-type` is spelled as a rule's `Content Type` reads -
`HeraldManiphestTaskAdapter`, `differential`, `commit` - and a misspelled one finds
nothing rather than failing.

Herald rules are read-only: Phorge has no Conduit method that creates, edits or
disables one, so there is no `herald create` or `herald edit`, and `phabfive edit H12`
is `No such command 'edit'`. The one method there is, `herald.rule.search`, is in
Phorge's `master` branch since November 2026 and in the releases after 2026.27. An
older Phorge, and Phabricator, answer both commands with one line, `ERROR: Cannot list
Herald rules: this server does not offer herald.rule.search ...`, and exit 1. No flag
changes that. A current Phorge answers the same way when Herald is uninstalled or the
account behind the token may not use Herald, since a server lists only the methods the
caller may call.

Search constraints are named per application and are not interchangeable: `paste search`
has `--author` but no `--assigned`, and a constraint borrowed from another app fails with
`ERR-INVALID-CONSTRAINT`.

`phabfive edit` only implements tasks, and the two other monograms are refused for
different reasons. A `P` returns `Paste editing not yet implemented` - pending work. A
`K` returns `Passphrases cannot be edited: Phorge exposes no passphrase.edit endpoint.
Credentials must be edited in the web UI.` - not pending work: Phorge exposes
`passphrase.query` and nothing else, so no flag, token or newer server changes the
answer. Both exit 1. A create spec's `passphrases:` section is refused offline for the
same reason.

## Specs

A repeatable search or a bulk creation lives in a **spec file**: one document that says
what it is, and then says it.

```yaml
spec: phorge/v1alpha1
kind: create            # or: search
metadata:
  name: sprint-tasks
  description: The plan, the work and the review
  version: "1"
  author: phabfive
variables:
  sprint: 12
tasks:
  - title: "Plan sprint {{ sprint }}"
    projects:
      - Development
```

Two commands run one:

```bash
phabfive apply -f specs/create/sprint-tasks.yaml --dry-run
phabfive apply -f specs/create/sprint-tasks.yaml --set sprint=13
phabfive search -f specs/search/blocked-tasks.yaml
phabfive --format=json apply -f specs/create/platform-bootstrap.yaml --dry-run
```

`apply` creates everything a `kind: create` spec holds - tasks, projects, milestones,
linked to each other by the `$local-id`s the file gives them. `search` runs every search
a `kind: search` spec holds, in document order, through one client. Handed the other's
kind, each refuses by name and prints the command that does run it, exit 1.

`apply` also runs a `kind: edit` spec, which changes tasks that already exist, and
`export` writes one from a task as it is:

```bash
phabfive export T123 > task.yaml          # the task in the spelling a spec takes
phabfive export T123 | phabfive apply -f - --dry-run   # reports no change
phabfive apply -f task.yaml --dry-run     # after editing: only the difference
phabfive apply -f task.yaml
phabfive export T123 --as create | phabfive apply -f -   # a new task like T123
phabfive maniphest search --tag=backend | phabfive export > backend.yaml
```

Use `export`, not `show`, when the output is going to be edited and sent back: `show`
prints display labels (`Status: Resolved`) that no option accepts, and leaves out tags
and subscribers. An edit item names its task with `task: T123` and states what the task
should be. **A key that is absent is left alone**, so `{task: T123, status: resolved}`
is a whole edit. A list is the full set (`[alice, bob]`, anyone else is removed) or a
delta (`["+carol", "-bob"]`), never a mix. `kind: edit` must be written; it is never
inferred. Only the difference is sent, so applying a file twice changes nothing the
second time and still exits 0, each record saying `edited` or `unchanged`.

An export stamps each task with `modified:`. `apply` refuses, exit 2 and code `stale`,
to change a task modified after its stamp; export again, or pass `--force` to let the
file win. Any problem with any item - a name that does not resolve, a task that does
not exist - refuses the whole file before anything is written. `apply -f -` reads the
spec from standard input. Tasks only, for now.

`apply -f` and `search -f` read YAML, JSON, JSONL and TOML, chosen by extension:
`.yaml`/`.yml`, `.json`, `.jsonl`/`.ndjson`, `.toml`. Several `---` documents in one file are folded into one
spec, whichever kind it is, so a search spec's items and a `searches:` list are the same
thing written two ways.

Every string is rendered with Jinja2. A `{{ name }}` the file does not declare under
`variables:` and no `--set NAME=VALUE` supplies is an error before anything runs, not an
empty string. `--set` is repeatable and beats the file's own default. A file whose text
quotes `{{ ... }}` itself says `interpolate: false` at the top level: every string is
then sent as written, and the file takes no variables.

Check a file without running it:

```bash
phabfive spec validate specs/create/sprint-tasks.yaml --offline
phabfive --format=json spec validate specs/create/sprint-tasks.yaml
```

There are two layers and both commands run both before writing or asking anything. The
**offline** layer needs no token, no `PHORGE_HOST` and no network - shapes, keys, variables,
`$local-id` links - and is all `--offline` runs. The **online** layer resolves the names
the file uses against the instance: users, projects, Spaces, workboard columns. So a
spec whose tenth task names a user who does not exist creates nothing at all. Under
`--format=json` each problem is a record carrying `code`, `layer` (`offline` or
`online`), `severity`, the `object` and the `field`.

`--dry-run` on `apply` plans and prints and writes nothing; under a machine-readable
format it emits one planned-item record per object. A real run emits one result record
per object instead, each with `status` (`created`, `failed` or `skipped`), `monogram`
and `phid` - which is what makes a partial failure readable: exit 4 means it stopped
partway and the records say which objects exist.

Branch on the exit status, not on the output. `apply`: `0` created, or planned cleanly
under `--dry-run`; `1` the file could not be read, is the wrong kind, or failed the
offline layer; `2` the online layer failed - a name does not resolve, or the instance
refused what was asked; `3` there is no instance to ask; `4` it stopped partway and some
objects exist. `search` is the same without `4`, and adds a search item that names no
filter at all to `1`. `spec validate` is the same without `4` too. A usage mistake - a
missing `-f`, an unknown flag - is click's own exit 2, so a `2` from any of the three is
not always an online failure; the message says which.

`specs/` in the repository holds runnable examples of every kind and of all four
serializations; `specs/broken/` holds files that are wrong on purpose, each named after
the code it produces. `docs/phorge-spec.md` defines the format itself;
`docs/create-specs.md`, `docs/edit-specs.md` and `docs/search-specs.md` are the guides.

## Caching

Only shell-completion data is cached on disk, keyed by instance and token, and never
secrets or task content. `phabfive cache info` reports counts and sizes without printing
values; `phabfive cache clear` drops them. Set `PHORGE_CACHE=0` to disable. Nothing here
touches the server.

## Profiling a slow command

`phabfive --profile <command>` records where the command's time went - each Conduit
call, retry backoff, prompt and log record - and says on stderr where it saved the
profile. Tokens and written text are left out of it. Read it with
`phabfive --format=json profile --summary`: time per activity (`Time`), Conduit calls
per method with failures and their slowest call (`Conduit`), retry and pacing sleeps
(`Sleeps`), and warnings (`Problems`). Never run `phabfive profile` without `--summary`
or `--list` unattended: it opens a browser and waits for it to fetch the file.

## Exit codes

- `0` success. Also a search that matched nothing, and a search given no criteria.
- `1` API, configuration or validation error — and a `show` where some of the requested
  IDs were missing but the rest printed.
- `2` a group or the root command was invoked without a subcommand; the help was written
  to stderr.
- `130` interrupted.

`apply`, `search` and `spec validate` are the exception and share their own table,
above: they use `2` for an online failure, `3` for no instance, and `apply` uses `4` for
a run that stopped partway. Their `2` is therefore not always a usage mistake, and the
message says which.

## Rules

- Read with `maniphest show`, never with the bare-monogram form, which comments when a
  word follows it.
- Pass `--show-comments` before concluding anything about a task's discussion or decisions.
- Attach commits to tasks with `--attach`, never by pasting a URL or hash into a comment.
  In text, write `{T123}` rather than `T123` or a URL where the title gives useful context.
- Build multi-line or Remarkup text with a quoted heredoc (`<<'EOF'`), never `<<EOF` or a
  double-quoted literal: the shell runs backticks and expands `$`. Pass it as `"$body"`,
  or on stdin to an option that reads `-`, and dry-run the comment first.
- Pass `--format=json`, `--format=jsonl` or `--format=yaml` before parsing, and put it
  before the subcommand.
- Add `--space='*'` before reporting that a task or project does not exist.
- Dry-run every create, edit and batch, and show the user the preview before applying it.
- One task applies without asking. Two or more are reviewed one at a time when there is a
  terminal. Pass `--yes` to skip the review, `--interactive` to force it for a single task
  or for piped input. Neither overrides a validation error, and `--force` is a deprecated
  alias for `--yes`.
- Never run a data-altering command against an instance the user has not named.
- Never print a Passphrase secret anywhere except a direct answer to a request for it.
