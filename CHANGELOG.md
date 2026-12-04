# 0.13.0 (2026-12-04)

## New Features

* **`phabfive herald`: list and show Herald rules.** `herald search` lists every rule on
  the instance, disabled ones included, and `herald show H12`, or just `phabfive H12`,
  shows them one by one. A rule is its `Rule` section - name, status, rule type, content
  type, author, whether all or any of its conditions must match, and when its actions
  repeat - with its `Conditions` and its `Actions`. Fields, conditions and actions are
  shown as Herald stores them (`maniphest.task.title`, `contains`, `subscribers.add`),
  and the users, projects and other rules they name are spelled `@user`, `#hashtag` and
  `H12` instead of PHIDs. Filter with `--status` (`active`, `disabled`, `any`),
  `--rule-type`, `--content-type`, `--author`, `--ids`, `--phids` and `--affects`, which
  finds the rules whose actions name a project, a user or any other object. Every
  `--format` works, and `--format=value` prints monograms. Rules are read-only, because
  `herald.rule.search` is the only Herald method Conduit has. Phorge gained that method
  in November 2026, so it is in `master` and in the releases after 2026.27: an older
  Phorge, and Phabricator, are told so in one line, `PhabfiveUnsupportedException` for a
  program. For a program, `phabfive.Herald` has `search()`, `show()` and
  `require_rule_search()`. See [Herald CLI](docs/herald-cli.md)
* **A repository can name its workboard.** Add a `phabfive` object to the repository's
  `.arcconfig`, next to `phabricator.uri`:
  `"phabfive": {"tags": {"workboard": "dynatron"}}`. Inside that repository `maniphest
  search` and `maniphest stats` are scoped to the workboard and `maniphest create` tags the
  new task with it, whenever no `--tag` is given. A bare `phabfive maniphest search` then
  lists the board's open tasks rather than printing help, and `--column` on create needs
  no `--tag`. Each such command says on stderr which workboard it used. `--tag` names
  another, `--ids` and `--phids` find tasks wherever they are, a spec (`--with`) is never
  touched, nor is `edit`, and `PHORGE_WORKBOARD` sets or, set empty, clears it for one
  run. The library never applies it. A key phabfive does not know inside the object is
  warned about, and Arcanist ignores the object. See
  [Repository Configuration](docs/repository-config.md)
* **`phabfive hints`: what to know before working here.** One command, aware of where it
  runs. It always shows the instance phabfive would use and what chose it - `PHORGE_HOST`,
  a repository's `.arcconfig`, the configuration files or `~/.arcrc` - and outside a
  repository every instance `~/.arcrc` holds, or how to pick one when several are there.
  Inside a repository it shows the `.arcconfig`, the workboard with its description and the
  columns its board shows, and the repository's tag hints: `"tags": {"hints":
  {"security-risk": "when it applies here", "policy": null}}` in the same `phabfive` object
  lists the other tags its tasks often need, and each is shown with its project's
  description and the note. How a board is used belongs in the workboard project's
  description on Phorge, which every repository on the board shares. It is one record in
  every `--format`, with each section only where it applies, it never prompts, and it asks
  the instance nothing unless there is a workboard or a hint to look up. A hint naming no
  project is listed with its problem rather than dropped, and hints are left out, with the
  reason, when phabfive talks to another instance than the repository names.
  `maniphest create` names the hinted tags a new task lacks on stderr, in a dry run too
  and for every task of a spec given to `--with` or `phabfive apply -f`, and never adds one. For a program,
  `Phabfive.repository_config()` returns the repository's `.arcconfig` as a
  `RepositoryConfig`, a constructed app holds it as `repository`, `Phabfive.arcrc_hosts()`
  lists the instances in `~/.arcrc` without their tokens, and `Maniphest.tag_hints()` looks
  the hints up
* **`phabfive export` writes a task as a spec, and `phabfive apply -f` applies it back.**
  What `show` prints is for a person - `Status: Resolved`, `Visible To: All Users`, no
  tags and no subscribers - and cannot be typed back in. `phabfive export T123` writes the
  same task in the spelling a spec takes: a status by its key, a project by its hashtag,
  a policy by its keyword. Edit the file and `phabfive apply -f` sends the difference.
  `--as create` writes a create spec instead, for a new task like the old one, and
  monograms can be piped in from a search: `phabfive maniphest search --tag=x | phabfive
  export`. Tasks only, for now. See [Exporting and Editing with Specs](docs/edit-specs.md)
* **A third kind of spec, `kind: edit`, changes objects that already exist.** A create
  spec can never touch an existing object, by design; an edit spec is the counterpart.
  Each item names its task with `task: T123` and states what it should be. A key that is
  absent is left alone, so `{task: T123, status: resolved}` is a whole edit. A list is
  the full set, or a delta of `+name` and `-name` entries. Only the difference is sent,
  through the engine `phabfive edit` uses, so a task that already matches is left alone
  and applying a file twice changes nothing the second time. An item carrying
  `modified:` - an export writes one - is refused as `stale` when the task was modified
  after it and the item would change it; `apply --force` overrides. Every item is planned
  before any is applied, and a problem with one refuses the file. `kind: edit` is never
  inferred, so a file that loses the line is refused rather than applied as a create.
  `phabfive.edit` gains `plan_edit` and `apply_edit_plan` for a program
* **`phabfive apply -f -` and `phabfive spec validate -` read the spec from standard
  input**, so `phabfive export T123 | phabfive apply -f - --dry-run` works. The
  serialization is told from the content
* **A spec can switch interpolation off with `interpolate: false`.** Every string in a
  spec is a Jinja2 template, so a task description or paste that only quotes one -
  `{{ .Values.tag }}` in a Helm example - was refused as an undefined variable, and no
  escape survived both the check and the render. With `interpolate: false` in the
  envelope every string is sent exactly as written, in a create and a search spec
  alike. Such a spec takes no variables: a `variables:` section or a `--set` is the new
  problem code `interpolation-off`

## Bug Fixes

* **A task search of more than one page works on Phorge before 2023.49.** Run on PHP 8.1
  or newer, those versions fail every `maniphest.search` page after the first with
  `strlen(): Passing null to parameter #1` (upstream T15604). phabfive now sends the
  cursor in a form those versions read, only after the server has failed in exactly
  that way, so a server without the bug gets the requests it always did
* **`--column` with several tags judges a task on its own boards.** Each board searched
  was checked, and on a board the task is not on it has no column, so `not:in:Icebox` or
  `never:Done` was true there and kept the task whatever column it sat in on its own
  boards. `--tag a,b --column not:in:Icebox` therefore dropped a task only when it sat in
  Icebox on every board searched.
  A task is now kept when a board it is on matches, and `Metadata.MatchedBoards` names
  only such boards
* **`Metadata.Query` names the transition filters.** `--show-metadata` recorded the
  tag, the dates and the rest of the search, but not `--column`, `--priority` or
  `--status`, so a reader of `MatchedBoards` could not tell whether a column filter had
  run. They are recorded as written, `column: not:in:Icebox`
* **`--column` asks for a board's columns once per search.** It asked once for every task
  on the board. A search of 568 tasks on ten boards took seven minutes with
  `not:in:Icebox`, and now takes as long as the same search without it, under a minute
* **`MatchedBoards` is in alphabetical order**, as `Boards` is and as the documentation
  said. It came from a set, so the same search answered in a different order each run
* **`--column in:X` and `not:in:X` fetch no history.** The column a task is in now comes
  with the search, yet every column filter asked for each task's transactions, one
  request per task. Only `from:`, `to:`, `been:`, `never:`, `forward` and `backward`
  still do
* **A list of Spaces names every one that was not found.** `--space=S1,S5,S6,S8`, and
  `space:` in a search spec, stopped at the first Space the viewer cannot see, so a
  restricted token learned about S6 and S8 one failed run at a time. They are named
  together now, as they were written; a single missing Space keeps its sentence
* **`maniphest create --tag` takes a `#hashtag`.** The `#` is optional everywhere else,
  `maniphest edit` included, but create looked the name up with it and answered "Project(s)
  not found", so a workboard written as `#name` in `.arcconfig` failed every create
* **`.arcconfig` is found in a git worktree and in a submodule.** phabfive looked for a
  `.git` directory to find the repository root, and in both of those `.git` is a file,
  so the repository's `.arcconfig` was silently ignored there. `phabfive user setup`
  had the same blind spot when it offered to create one
* **A milestone is named by its name, not as a hashtag made of its ID.** Where phabfive
  names a project for a policy, `--show-policy` printed a milestone as `#13`: a milestone
  has no hashtag, and the number was its ID. It reads `Development (Sprint 1)` now, as
  Phorge itself names it

## Upgrade Notes

* **Python 3.10 is no longer supported; phabfive needs Python 3.11 or newer.** The tools
  phabfive is tested with have moved on from 3.10 - tox, coverage and the fixed releases
  of filelock all need 3.11 - so that version could no longer be tested, or given
  security updates in the development environment. `pip` on 3.10 keeps installing 0.12.
  The standalone executables and the container image carry their own Python and are not
  affected. `tomli` is no longer a dependency: `tomllib` is in the standard library from
  3.11 on

# 0.12.0 (2026-11-08)

## Upgrade Notes

* **phabfive is configured with `PHORGE_HOST` and `PHORGE_TOKEN`.** `PHORGE_HOST` is the
  instance, `phorge.example.com` or `https://phorge.example.com` - a bare host is reached
  over https, and a pasted `/api/` endpoint is forgiven - and it is both the Conduit
  endpoint phabfive calls, at `PHORGE_HOST/api/`, and the root of every link it returns.
  Every other setting moved with them: `PHORGE_SPACE`, `PHORGE_FALLBACK`, `PHORGE_CACHE`,
  `PHORGE_CACHE_TTL`, `PHORGE_CACHE_DIR`, `PHORGE_RETRY`, `PHORGE_BACKOFF_MAX` and
  `PHORGE_PACE`, in the environment, in the yaml files and in a program's `config`.
  **The old names still work:** `PHAB_URL` is read as `PHORGE_HOST`, `PHAB_TOKEN` as
  `PHORGE_TOKEN` and `PHAB_X` as `PHORGE_X`, each with a deprecation warning naming the
  successor - once per run, and never during shell completion. The new name wins when
  both are given. The token in `~/.arcrc` and the completion cache stay keyed by the
  endpoint, so nothing already stored is orphaned by the rename.
  `Phabfive.has_explicit_phab_url()` is now `has_explicit_host()`; the old name still
  answers

* **Breaking change: `passphrase show` hides the secret unless `--show-secret` (`-s`) is
  given.** It used to print it unless `--no-secret` was, which put a secret into
  scrollback, screen shares and agent transcripts by default. Without `--show-secret`
  the secret is not even fetched, yaml and json leave the `Secret` key out, rich and tree
  say it is hidden, and `--format=value` is refused. `--no-secret` and its `-n` are gone,
  and `--no-public-key` lost its `-P`. Write `phabfive K1 -s`, or
  `phabfive --format=value K1 -s` to pipe the secret, the same `--show-secret` that
  `passphrase search` takes

* **Breaking change: `--has-parents` and `--has-subtasks` are gone.** Write
  `--parent=@some` and `--subtask=@some`, and in a search spec `parent: "@some"` for
  `has-parents: true` and `parent: "@none"` for `has-parents: false`. A spec that still
  uses the old keys is refused with the replacement named

* **Breaking change: `maniphest show` fetches relations only with `--show-relations`
  (`-R`).** Like `--show-history` and `--show-policy`. The records `create`, `edit` and
  `comment` answer a machine-readable format with still carry them

* **Breaking change: `Parents`, `Subtasks` and `Commits` are left out of a task's record
  unless relations were asked for.** They used to be published as empty lists, which
  says the task has none. With `--show-relations` all three are there, and `[]` means
  none; a failed lookup leaves them out again, with a warning

* **Breaking change: `user whoami` reports a failed host's `Error` as a mapping.** It
  holds `Message` and, when the failure has one, `Code` - a Conduit error code such as
  `ERR-INVALID-AUTH`, or an HTTP status such as `HTTP 503` - instead of one string, so a
  program no longer has to split `Bad response status: 503` itself

* **`diffusion repo list` takes `--status=active|inactive|any`, and the positional
  `STATUS` argument is deprecated (#425).** It is the option, and the `any` spelling,
  that `maniphest search` and `project search` use. The positional still works, hidden,
  and warns `the STATUS argument is deprecated, use --status=<value> instead.`; `all`
  is a deprecated spelling of `any`, as `--status=all` too. A value the command does not
  know is now refused with exit status 1 instead of listing the active repositories, and
  the positional and `--status` cannot disagree

* **`maniphest edit --tag` adds the tag.** `--tag` on `maniphest edit` and `phabfive
  edit` was only the board for `--column`, so `--tag` alone fell through to `$EDITOR` and
  changed nothing. It now tags the task, is repeatable and comma-separated, and its first
  value is still the board `--column` moves the card on. #514

* **`maniphest comment T123 -` reads the comment from stdin.** It used to post `-` as
  the comment. Omitting the text opens `$EDITOR`, as on `paste comment`. #535

* **`maniphest search --tag` naming no project exits 1.** It logged `Project 'nosuch'
  not found` and exited 0 with nothing on stdout, which a script cannot tell from a
  search that found nothing - also inside a pattern, `--tag a,nosuch` or `a+nosuch`. A
  search spec exits 2, its status for a reference that does not resolve. #523

* **An empty search prints `[]` with `--format=json` or `yaml`.** It wrote nothing, which
  is not a JSON document and is what a failed command prints, so `jq length` failed
  rather than answering 0. `jsonl` and the terminal formats still print nothing on stdout.
  #522

* **An unknown key on a create item in a spec is refused.** A task written with `tags:`
  instead of `projects:` passed `spec validate` and was then created attached to nothing.
  It is now `unknown-key`, offline and online, and a key spelled like a field's CLI flag
  suggests that field: `tags` points at `projects`. #518

* **The container image has no `pip`.** The Python under `/opt/phabfive/python` no
  longer carries `pip`, its launchers or the wheel `ensurepip` installs it from, since
  they vendor a CA bundle that `uv.lock` does not update. phabfive never ran it. An image
  that installed packages with `/opt/phabfive/python/*/bin/pip` needs a Python of its
  own; `python -m venv` still works with `--without-pip`

## New Features

* **`--untag` removes a tag from a task or paste (#514).** On `maniphest edit`,
  `phabfive edit` and `paste edit`, repeatable and comma-separated, with hidden
  `--add-tag` and `--remove-tag` aliases. Tags resolve exactly, never by wildcard, and
  only a change is sent. A project both added and removed is refused before anything is
  sent, and so is untagging the board `--column` moves the task on

* **`--assigned=@none` finds unassigned tasks (#513).** `@none` is a keyword like `@me`,
  also as `assigned:` in a search spec, and mixes with users as OR:
  `--assigned=@none,@me` is unassigned or mine. `--assign=@none` on `maniphest edit` and
  `phabfive edit` clears the owner, the same as `--unassign`. Every other option that
  takes a user refuses `@none`; the bare `none` is a user called that

* **`--profile` records where a command's time went.** `phabfive --profile
  <command>`, or `PHORGE_PROFILE` for every command, saves a Firefox Profiler profile:
  start-up, configuration, each Conduit call, retry backoff, `PHORGE_PACE` and repository
  waits, prompts and `$EDITOR`, cache lookups and every log record. `phabfive profile`
  opens the latest in the profiler at `PHORGE_PROFILER_ORIGIN`, `--summary` sums it up in
  the terminal and `--list` lists what is saved; `PHORGE_PROFILE_KEEP` (20) and
  `PHORGE_PROFILE_DIR` say how many and where. Tokens, descriptions, comments and other
  written text are left out of a profile. See `docs/profiling.md`

* **`PHORGE_API_HOST` and `PHORGE_WEB_HOST` split the endpoint from the links (#540).**
  Behind an ingress or split-horizon DNS, the address phabfive reaches Conduit at and the
  one a reader's browser opens can differ. Set both, or neither: half a pair is refused,
  since the missing half cannot be derived. The token in `~/.arcrc` and the completion
  cache are keyed by the endpoint

* **Phabricator is supported, and `docs/support-matrix.md` says what works where.**
  Every Phorge release from 2022.37 and Phabricator as Phacility left it are tested in
  CI, and the support matrix lists which versions phabfive works with and the few gaps
  on older ones

* **`maniphest stats` counts tasks created and closed per period (#598).**
  `phabfive maniphest stats --tag Development --since 2026-07-01` prints one row per ISO
  week - `--period month` or `quarter` for calendar months or quarters, in local time -
  with the tasks `Created` and `Closed`, the `Net` change, `PointsAdded` and
  `PointsCompleted` where the instance has points, and the median and 85th percentile of
  the days to close. `--by owner|project|subtype|closer` splits each period into groups.
  It takes the filters `maniphest search` takes, and makes two searches over the whole
  range, one by creation date and one by close date, rather than one per period. A task
  in several matched projects counts once. `Closed` counts only the instance's default
  closed status, so Invalid, Duplicate and Wontfix do not inflate the throughput;
  `--all-closed` counts them all. `yaml`, `json` and `jsonl` publish one record per
  period. A search spec runs the same count as a `type: task-stats` item, and
  `specs/search/weekly-throughput.yaml` is one

* **Every time filter takes an absolute date.** `--created-after 2026-07-01`,
  `--closed-before "2026-07-01 09:30"` and `created-after: 2026-07-01` in a spec name that
  moment in local time, beside the relative `7d` and `2w`, which are unchanged. On
  `maniphest search`, `paste search` and `user search`, and in the offline validator and
  the published JSON Schema alike. An unquoted date in YAML or TOML is accepted too

* **`project show` lists a project's workboard columns.** In board order, each with the
  `Name` that `--column` takes, its `Sequence`, whether it is `Hidden`, whether it is the
  `Default` column new tasks land in, and the milestone or subproject it stands for as
  `Proxy`. `--columns` picks which: `active` (the default) the ones the board shows,
  `hidden`, `any`, or `none` to leave them out and skip the request. A project with no
  workboard has `Columns: null`. Every project shown shares one request. On Phabricator
  and Phorge before 2023.32, which do not report them, `Sequence`, `Hidden` and `Default`
  are null, the columns are in creation order, `active` lists every column with a warning
  and `hidden` is refused. `phabfive
  --skill` tells agents to look a board's columns up before moving a task to a named one,
  rather than guess. #588

* **`--title` (`-t`) shows in the help of `maniphest create/edit` and `paste create/edit`,
  and `phabfive edit` takes it too.**
  It was hidden, so `--help` gave no sign that a task or a paste can be renamed, nor a way
  to set a title that looks like a monogram: `maniphest edit T5 T6` edits two tasks, while
  `maniphest edit T5 --title=T6` renames T5. With `--title`, the one positional argument of
  `paste create` is the file. `phabfive --skill` says how to rename. #580

* **`maniphest search` takes `-P` for `--show-policy`.** `-P` now means `--show-policy`
  on every command that has the flag

* **`--show-relations` on `maniphest search` and `maniphest show`.** Fills each task's
  `Parents`, `Subtasks` and `Commits`, also as `show-relations: true` in a search spec,
  for the whole result in a fixed number of calls: one `edge.search`, one
  `maniphest.search` for related tasks outside the result and one `phid.query` for the
  commits. #542

* **`--parent` and `--subtask` take `@some` and `@none`, and `--commit` is new.**
  `--parent=@some` is the tasks that have a parent and `--parent=@none` the ones that
  have none, and the same for `--subtask`, alongside the task ids both still take.
  `--commit=@some` and `--commit=@none` filter on attached commits; `maniphest.search`
  cannot, so one `edge.search` over the matching tasks answers it, before `--limit`

* **`maniphest create --parent` creates a task as a subtask.** Takes a task monogram or
  PHID, repeatable and comma-separated. The link is a `parents.add` in the request that
  creates the task, so the parent is not edited and keeps its subtasks, and every parent
  is looked up first: an unknown one is refused and nothing is created. #545

* **`maniphest edit` links tasks that already exist.** `--parent` and `--subtask` add a
  parent or a subtask, `--unparent` and `--unsubtask` remove one, also on `phabfive
  edit`. Repeatable and comma-separated like `--attach` and `--detach`, and only a change
  is sent. Every task named is looked up once for the batch before anything is sent,
  since `maniphest.edit` accepts an edge to a task that does not exist, and a task named
  as its own parent or subtask is refused before the server answers with a graph cycle.
  #548

* **`diffusion repo nudge` asks Phorge to update repositories now.** What Update Now on
  a repository's Manage → Status page does, through `diffusion.looksoon`: Phorge checks
  a repository that rarely changes less and less often, so a new commit or observe URI
  can otherwise take a while to be imported. Takes one or more repositories, each looked
  up first, so an unknown one is refused and nothing is nudged. The update is only
  scheduled; `repo show`'s `Importing` says when it has finished. #556

* **`diffusion repo nudge --wait` and `--commit` wait for the import.** `--wait` waits
  until each repository's initial import has finished, which is what a new repository
  or observe URI goes through. `--commit <hash>` waits until every commit named is
  imported into the one repository named - found and fully imported, so Diffusion can
  show it. It is repeatable and comma-separated, and one search a round answers for all
  of them, since the commits of a push are imported independently.
  `--timeout` (300 seconds by default) bounds either, and running out exits 1 naming
  what was still pending. A repository that is inactive, or deactivated during the
  wait, fails it at once, since no daemon updates it. A program gets the same from `Diffusion.wait_for_import` and
  `wait_for_commits`, which raise the new `PhabfiveTimeoutException`. #557

* **`maniphest comment` and `paste comment` take `--dry-run`.** A comment notifies the
  subscribers as soon as it lands and takes an admin to remove, and these were the only
  write commands that could not be previewed. The text is read as usual - argument, `-`
  for stdin or `$EDITOR` - and the task or paste is looked up, so a missing one still
  exits 1, and then it is printed as it would be posted, on stderr under a
  machine-readable format so that stdout stays empty. With the monogram shortcut the flag
  goes after the text: `phabfive T123 "text" --dry-run`. #577

## Bug Fixes

* **The container image no longer trusts the compromised emSign root CA.** Every
  `ghcr.io/dynamist/phabfive` image up to and including `0.11.0` held two CA bundles
  that trust `emSign ECC Root CA - G3`, whose intermediate CA keys are compromised
  ([GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)): the
  `certifi` 2026.2.25 from `uv.lock`, which phabfive verifies a server's TLS certificate
  against, and the one vendored in the bundled Python's own `pip`. The lock now holds
  `certifi` 2026.10.23, and `pip` is gone from the image. The wheel and the standalone
  executables were not affected: they install without the lock, so they took the newest
  `certifi` when they were built or installed. An existing `pip install phabfive` has
  whatever `certifi` its environment resolved; `pip install -U certifi` updates it

* **`project search`, `show` and `audit` work on Phabricator and Phorge before 2025.51
  (#433, #434).** Those have no status constraint on `project.search` and report no
  project status, and the commands failed there. phabfive still sends the constraint, and
  when it is refused filters on the client, reading which projects are archived from
  `project.query`

* **`maniphest search --tag a,b` and `--tag a+b` find tasks of projects without a
  workboard (#519).** Membership was read off the workboards, so every task of a
  board-less project was dropped, and two tags that found 3 tasks each found none
  together

* **A policy that would lock you out is explained on every version.** Phabricator and
  Phorge before 2025.51 word the refusal differently, and phabfive passed theirs on raw.
  `project edit`, `diffusion repo edit` and `maniphest edit` now end it with `Nothing was
  changed; choose a policy that still includes you.` everywhere

* **`maniphest create --with` accepts a spec under typer 0.26 and later.** Every option
  counted as given, so any spec was refused

* **An empty `diffusion repo list` or `diffusion uri list` says so on stderr (#395).**
  They printed nothing there, so "the repository has no URIs", "every URI was filtered
  away" and "the command did nothing" looked the same. Like `maniphest search`,
  `paste search` and `project search`, they now say `No URIs found` or `No repositories
  found` on stderr, and which case it is: `R1 has none`, or `R3 has 2, none matching
  the filters given`. stdout and the exit status `0` are unchanged. For the library,
  `Diffusion.uri_list()` and `Diffusion.repo_list()` also answer with `total`, the
  count before filtering

* **`diffusion repo list any` no longer lists only the active repositories (#425).**
  The positional status fell back to `active` for any value but `inactive` and `all`, so
  `any` - the word every other command uses for every status - and a typo such as
  `inactiv` both listed the active repositories without a word. `any` now means both,
  and an unknown value is refused

* **`diffusion uri edit --uri` says when Phorge clears the URI's credential.** Moving a
  URI to another host or protocol makes Phorge drop its credential, and the preview and
  the result reported only the URI changing - so a repository that authenticated a
  moment ago stopped fetching with no line saying why. Both now add
  `Credential: K3 → (none)   [cleared: the host changed]`. A path change keeps the
  credential and says nothing. And `--uri` with `--cred` naming the credential the URI
  already had used to lose it, because Phorge drops a credential that is no change
  before the new URI clears it: phabfive now sends the credential in a second request
  after the URI, whenever an edit sets both. #409

* **`--show-relations` no longer loses parent and subtask edges on large results.**
  `edge.search` pages by when an edge was created, to the second, and skips the edges
  of a tie that did not fit on the page - and one edit that sets many subtasks creates
  all their edges in the same second. So a search with more than 100 edges could report
  an edge from one end and not the other in the same response, a different one each
  time. phabfive now asks for each page from just above the last edge of the one
  before and drops the repeats, so `search --show-relations`, `show --show-relations`
  and the `--parent`, `--subtask` and `--commit` filters see every edge. This works
  around the server on every Phorge and Phabricator version. #547

* **`maniphest search --tag` refuses an empty project name next to `+` or `,`.** It
  skipped one, so `--tag "team+"` - say `--tag "$TEAM+$SPRINT"` with `$SPRINT` unset -
  searched every task of `team` rather than the tasks in `team` and something else, with
  exit status 0 and an answer that looked right. Now `team+`, `+team`, `a++b` and the
  stray commas in `a,`, `,a` and `a,,b` all fail with one line and exit status 1, one
  rule for both operators. A project whose name contains `+`, such as `C++`, was
  silently read as `C`; it is refused too, and has to be named by its hashtag or ID.
  In a search spec, `tag:` follows the same rule. #526

* **`passphrase show --show-secret` fails on a secret Phorge does not return.** A
  credential without Conduit access printed `[Access denied - enable Conduit access in
  web UI]` as its secret, and a note printed an empty one, both with exit status 0, so
  `phabfive --format=value K1 -s > token` stored the error text, or nothing, as the
  credential. Now `Secret` is `null` in yaml, json and jsonl, rich and tree say it is
  unavailable, `--format=value` prints nothing for it, and the reason goes to stderr
  with the credential's URL and the exit status is 1 - also when other credentials
  asked for in the same command were printed. A note's text is never returned:
  `passphrase.query` has no material for that type on any Phorge or Phabricator, so it
  can only be read in the web UI. A locked or destroyed credential fails the same way.
  `passphrase search --show-secret` warns about each one instead of failing. In the
  library, `get_secret()` raises `PhabfiveDataException`, and `get_passphrases()`
  gives such a credential `secret: None` and the reason in `secret_error`. #593

* **`passphrase show` prints the credential's `Description`, and whether it allows
  Conduit access.** Both in the `Credential` block in every format, neither needs
  `--show-secret`: `Description` (empty when there is none) and `ConduitAccess`
  (`true` or `false`; rich and tree print `ConduitAccess: disabled` only when it is
  off). `Username` was already shown when the credential has one. `passphrase search`
  carries both too. A legacy SSH private key file credential now shows its secret, the
  path on disk Phorge sends it as, rather than an empty one. #592

* **`--column=forward` and `backward` step over hidden and milestone columns.** They
  stepped by `Sequence` through every column, so `forward` from the last column went
  into a hidden one, and on from there into a milestone's column, which moves the task
  into the milestone and off the board. They now step only through the columns the
  board shows of its own, in board order, where a milestone's columns come last; any
  column can still be named. A `--column` not on the board lists the visible columns in
  board order rather than newest first, and points to `project show`.
  Shell completion offers the columns in board order and without the hidden ones.
  Phabricator and Phorge before 2023.32 do not report column order, and there
  `forward`/`backward` never moved the task and said nothing; it is now refused, naming a
  column still works. #588

* **A write that is not idempotent no longer warns `FutureWarning`.** Its retry was
  built with an empty `allowed_methods`, which urllib3 2.x reads as "retry any method"
  and warns will mean the opposite in v3. It was never sent twice, since its read and
  status retries were already 0, but a read timeout came back wrapped as if it had been
  retried. It now allows only GET, which Conduit never sends. #582

* **A positional title and a different `--title` are refused.** The positional one won and
  `--title` was dropped without a word; now the command exits 1 naming both. #580

* **`paste comment -` keeps the leading indentation of its text.** It stripped
  whitespace from both ends of what it read from stdin, so a comment opening with an
  indented line lost the remarkup code block it started. It now only trims the end, as
  `maniphest comment` does, and trims text written in `$EDITOR` the same way. #577

* **A hosted repository is reported as hosted on Phabricator and Phorge before
  2025.51.** Their `diffusion.repository.search` has no `isHosted`, and phabfive read a
  repository without a read-write URI as not hosted - which a hosted repository that
  answers with no URIs is. `Repository.Hosted` now comes from the frozen
  `repository.query` there, which reports the same stored flag, and is empty (`null` in
  JSON) when that cannot answer either, rather than `false`. `Can Push` is then shown as
  stored, and `repo edit --can-push` warns that hosting is unknown

* **`--column` moves the card on every board `--tag` names.** A task has a position on
  each board it is on, so a move says which boards it applies to: none needed when the
  task is on exactly one, and one `--tag` per board otherwise. `--tag=A,B --column=Done`
  lands the card in Done on both, in a single `column` transaction, and `--column=forward`
  advances it a column on each. Previously the first `--tag` was the board and the rest
  were tagged but not moved on. The error for a task on several boards now suggests the
  one edit that covers them all, before the per-board commands. Fixes #515

* **A server that fails is named.** With several hosts in `~/.arcrc`, a retry warning
  did not say which one it was retrying, and an HTTP error read `Failed to connect to
  Phabricator API: Bad response status: 503`. The warning is now `conduit.query on
  phorge.localhost: HTTP 503 Service Unavailable, retry 1 of 3 in 0.1s` and the error
  `phorge.localhost answered HTTP 503 Service Unavailable`. `PhabfiveConnectionException`
  carries the `host` and the `status` for a program to read

## Other Notes

* `make up VERSION=local` runs the local Phorge from the Phorge and Arcanist checkouts on
  disk, `../phorge` and the `arcanist` next to it unless `PHORGE_CHECKOUT` or
  `ARCANIST_CHECKOUT` say otherwise, with their uncommitted changes and new files but
  without what their `.gitignore` excludes, so a change to Phorge can be tried on the
  shared instance before it goes upstream. `make creds` names the checkouts, their commits
  and how many files they had not committed

* The local Phorge seeds a bot account, `dynatron`, with its own permanent API token,
  `PHORGE_DYNATRON_TOKEN` in `k8s/base/secret.env`, so Dynatron's standup page no longer
  has to call Conduit with the admin's token. The account is a bot and nothing more, not
  an admin, which is enough for `user.whoami` and `maniphest.search`. `make creds`
  prints its token beside the admin's

* The local Phorge's admin SSH key is a known key, committed as
  `k8s/base/ssh/phabfive-insecure` the way the API token is, instead of one `make deploy`
  generated into whichever worktree deployed. Every worktree can now use git over SSH,
  and run `tests/k8s/test_ssh.py`, against the one shared instance, and `make reset`
  keeps the key. ssh refuses a private key others can read, so `make deploy` and
  `make ssh-forward` copy it to `.k8s/phabfive-insecure` with mode 0600. A running
  instance picks the new key up on its next start, next to the old one. `make creds`
  prints the whole `GIT_SSH_COMMAND`, with `StrictHostKeyChecking=accept-new`, since every
  `make reset` brings a new host key

* The local Phorge seeds a hidden column, "Won't Do", on the Development board, and
  creates the column of each milestone on its parent's board, which Phorge otherwise
  creates only when the board is first opened in a browser. #588

* Every Dynatron instance in the shared cluster reaches the local Phorge's Conduit port,
  not only the `dynatron` namespace, and only from the pods that call it. Dynatron runs
  one instance per git worktree, in `dynatron-<slug>`, so the NetworkPolicy
  `phorge-from-dev-apps` now admits the `dynatron` and `worker` pods
  (`app.kubernetes.io/name`) of any namespace labelled `app.kubernetes.io/part-of:
  dynatron`, instead of the whole namespace named `dynatron`. A running instance needs
  only that policy reapplied, or the next `make deploy`

* The local Phorge's API token no longer disappears when nobody uses it in the first
  hour. The seeder made it a `cli` token, which Phorge expires an hour after it is
  created unless it is used, and the daemons then deleted it, so `make up` followed by
  an idle hour left `api-supersecr3tapikeyfordevelop1` rejected. The seed now makes it
  permanent, as the bash scripts before it did, and makes an existing one permanent on
  the next start; `make down && make up` repairs an instance that already lost it

* The test suite no longer passes or fails depending on the terminal it runs in.
  `tests/conftest.py` sets `TYPER_USE_RICH=0` before any test module imports typer, and
  drops `FORCE_COLOR`, `TTY_COMPATIBLE`, `TTY_INTERACTIVE`, `COLUMNS`, `LINES` and a
  `TERM` of `dumb`, so five tests that assert on rendered help and records stop failing
  locally under a shell that sets one of them, and a single-file run agrees with a full
  one. CI never saw it, its environment set none of them. #414

* The skill `phabfive --skill` prints says to build comment and description text with a
  quoted heredoc (`<<'EOF'`). Remarkup writes inline code in backticks, and an agent that
  used `<<EOF` had the shell run them: one comment got a test run's output pasted into
  it, another lost every inline-code word, and neither can be deleted through phabfive.
  It names the options that read `-` from stdin and the ones that do not (`--comment=-`
  posts a dash), and no longer says `comment` lacks `--dry-run`. The heredoc examples in
  the skill, `docs/` and the readme are now run in bash by the tests, against a stand-in
  `phabfive`, and fail unless their text arrives unchanged; an unquoted heredoc fails too


# 0.11.0 (2026-09-24)

## Upgrade Notes

* **Breaking change for Python callers: `SEARCH_TEMPLATE_KEYS` is gone from
  `phabfive.constants`.** The keys a search spec may use are derived from one `Field`
  declaration per key in `phabfive.spec.registry`; ask `spec_keys("task", "search")`.
  The old constant and the CLI's reader were two hand-maintained lists that had to agree
  and did not - six parameters the command read were refused by the loader, two of them
  documented as supported

* **An undefined variable in a spec is now an error.** Jinja2's default renders it as the
  empty string, so `{{ sprint_numbr }}` silently produced `"Sprint  planning"` and
  created the task anyway. It now names the variable and offers the three remedies.
  Write `{{ x | default("...") }}` where a variable is genuinely optional

* **`maniphest create --with` refuses the options it used to ignore.** `--tag`,
  `--assign`, `--priority`, `--space`, `--status`, `--column`, `--subscribe`,
  `--visible-to`, `--editable-by`, `--yes` and `--interactive` were accepted alongside a
  template and silently dropped. They are now refused, naming the offending option, before
  anything is sent. Put the values in the spec. `--dry-run` and the global `--format` are
  honoured and still work

* **The example corpus moved from `templates/` to `specs/`**, with `create/` and
  `search/` rather than `task-create/` and `task-search`, since it is no longer
  task-only. The files are renamed purpose-first and carry the new envelope. Nothing
  installed changes - it was never packaged - but a script pointing at the old paths
  needs updating

* **Breaking change: `diffusion branch list` is gone.** `diffusion repo show <repo>
  --show-branches` lists a repository's branches, and `--show-tags` its tags, which nothing
  could reach before. The command is removed rather than deprecated, so the old spelling is
  a parse error and not a warning
* **Breaking change: the `R` monogram shows the repository.** `phabfive R5` expanded to
  `diffusion branch list R5`; it now expands to `diffusion repo show R5`. `R` was the only
  monogram that did not stand for a `show` command. The branches it used to print are
  `phabfive R5 --show-branches`
* **Breaking change: `diffusion uri edit` lost its short flags.** `-n`, `-i`, `-d` and `-c`
  are gone; spell out `--uri`, `--io`, `--display` and `--cred`. `-i` now means
  `--interactive`, as it does on every other edit command
* **Breaking change: `diffusion uri edit --new-uri` is now `--uri`.** It sets the URI to the
  given value; the old spelling is not accepted
* **Confirmation now depends on how many tasks you edit, not which field.** One task applies
  without asking - the single-task title/description prompt, and its
  `--force required for non-interactive mode` error, are gone. Two or more are reviewed one
  at a time at a terminal. `--dry-run` still previews anything
* **`--force` is deprecated in favour of `--yes`.** It still works, hidden, and warns
* **`+` between `maniphest create --tag` or `--subscribe` values is deprecated.** Use a
  comma, as every other list option does: `--tag=Backend,QA`. `--tag=Backend+QA` still
  names two projects, and warns on stderr. `+` is the AND of the search-filter grammar,
  which a list of values to add has no use for. `Maniphest.create_task` no longer splits
  on `+` at all: its `tags` and `subscribers` are split on commas, so a project named
  `C++` reaches it whole
* **`@me` is a keyword and always means you, even where an account is named `me`.**
  It is resolved in one place for every option that takes a user - `--assigned`,
  `--author`, `--assign`, `--subscribe`, `--member`, `--add-member`, `--remove-member`
  and the policy options - so they no longer disagree about what it means. The `@` is
  what makes it a keyword, and this is the one place in phabfive where the sigil decides
  anything: `alice` and `@alice` are the same user everywhere else, so the account called
  `me` is named by writing it without the sigil. A policy value is the exception, because
  its grammar has never accepted an unprefixed name - name that account by PHID there
* **The `~/.config/phabfive.yaml` credentials deprecation is a log message.** It reads
  `WARNING - ~/.config/phabfive.yaml contains ...` rather than `WARNING: ...`, and `-q`
  now silences it
* **Breaking change for Python callers: `Edit.edit_objects` is gone.** It returned an exit
  code and printed; `Edit.plan()` and `Edit.apply()` replace it for a program, and the
  command's flow is `phabfive.cli.edit_flow.run_edit`. `phabfive.editor` moved to
  `phabfive.cli.editor`, `Maniphest.edit_task_by_id` lost its `preview` parameter and
  prints nothing, and `Maniphest.add_task_comment` and `Maniphest.get_task_info` return
  their result rather than `(True, result)`
* **`phabfive.init_logging` moved to `phabfive.cli.log_setup`.** Configuring the root
  logger is the command's decision, not the library's, so the package root no longer
  offers it
* **`--format=simple` is now `--format=value`.** The old spelling still works - it is
  rewritten in argv the way `strict` and `ndjson` are - so no script has to change. Only
  `value` is offered by `--help` and by shell completion
* **A bare search exits 2 and prints its help.** `maniphest search`, `paste search` and
  `passphrase search` given nothing to search for printed a two-line usage stub and exited
  0, which a script could not tell from an empty result. They now print the command's full
  help on stderr and exit 2, as a bare command group does. Still nothing is searched
* **Breaking change to machine-readable output: `paste search` and `paste show` emit one
  record, shaped like a task's.** `paste search` emitted `{"id": "P1", "title": ...}` and
  `paste show` a flat `{"Link", "Name", "Author", ...}`. Both now emit
  `{"Link": ..., "Paste": {"Name", "Author", "Language", "Status", "Created",
  "Modified"}, "Space": ...}`, `show` adding `Content` inside the `Paste` section, so
  `jq '.title'` and `jq '.Name'` become `jq '.Paste.Name'`. This covers `json`, `jsonl`,
  `yaml` and the records `paste create/edit/comment` answer with (#450). The human
  formats follow: `paste search` prints the record for `rich` and `tree` rather than
  `P1 title` lines, and its `table` has the Paste fields as columns. `--format=value`
  still prints a paste's content, and prints its monogram when it has no content to
  give - every `paste search` result, and `paste show --no-content` - one per line as
  `passphrase search` does, so `paste search | xargs paste show` works
* **Breaking change: `passphrase show` and `passphrase search` records have a `Credential`
  section.** With `--format=yaml`, `json` or `jsonl` a record is now `Link` and a
  `Credential` section holding `Name`, `Type`, `Username`, `Secret`, `PublicKey`, `Created`
  and `Modified`, the way a task is `Link` and `Task`. `jq '.Secret'` becomes
  `jq '.Credential.Secret'`, and `.Name` becomes `.Credential.Name`. Which secrets are
  printed, and when, is unchanged; `--format=value`, `rich` and `tree` are unchanged too.
  Closes #451

* **A write whose answer is lost is no longer sent again.** The `phabricator` library
  retried every request after a read timeout, and Conduit is always POST, so a slow
  `maniphest comment` could post its comment twice. Such a write now fails with an error
  saying it may have been applied, and is not repeated. So does one answered with a 5xx,
  which from a gateway usually means the server carried on working. An edit that only sets fields -
  status, priority, policies and the like - is still retried, since arriving twice changes
  nothing (#422)

## New Features

### The Phorge Spec Format

* **One declarative file creates and searches every object phabfive reaches.** The two
  YAML template systems - one for `maniphest create --with`, one for `maniphest search
  --with` - shared nothing: different loaders, different root keys, one of them
  validating its keys and the other silently ignoring them, both Maniphest-only and both
  YAML-only. They are now one format, `spec: phorge/v1alpha1`, named after the domain
  rather than the tool, and documented for someone who is not using phabfive in
  `docs/phorge-spec.md`

* **`phabfive apply -f FILE` and `phabfive search -f FILE`** run a spec whatever it
  holds. A top-level verb is what makes one file able to create a project *and* the
  tasks tagged into it, which does not belong under `maniphest create`. Each dispatches
  on the spec's `kind:` and points at the other when handed the wrong one

* **YAML, JSON, JSONL and TOML all load**, and the same spec in any of them produces the
  same plan. Multi-document works in every format - `---` in YAML, one object per line
  in JSONL, an explicit list key everywhere - so no format is second-class. Three
  limitations are documented rather than worked around: YAML anchors are YAML-only
  sugar, JSON and JSONL have no comments, and TOML has no null

* **A spec creates tasks, projects and pastes**, with `$local-id` references between
  them, so one document can create a project and tag tasks into it in one run, applied
  in dependency order. Passphrases are refused, offline, naming the reason: Phorge
  exposes no `passphrase.edit` endpoint, so this is a fact about the API rather than
  unfinished work

* **A link to an object that already exists is never a rewrite.** `parents:` and
  `subtasks:` used to emit `parents.set` and `subtasks.set`, which is harmless on a task
  the spec creates and silent data loss on one it does not - `subtasks.set` on `T123`
  discards every subtask `T123` already had. Every link to an existing object is now
  `.add`, and apply refuses a transaction carrying `objectIdentifier` outright, so the
  rule cannot be broken by a later edit that forgets it

* **Validation happens in two layers, and a plan is the proof both passed.** Offline
  settles everything a schema and a static read can - unknown keys, wrong types,
  undeclared and circular variables, dangling `$local-id`s - with no token, no URL and no
  configuration file, so a repository of specs is checkable in CI on a machine that has
  never seen a Phorge. Online settles what only an instance can answer - users, projects,
  Spaces, statuses, priorities, columns - and reports **every** unresolvable reference in
  one run rather than one per run

* **`phabfive spec validate FILE`** reports problems as records, with `--offline` for the
  first layer alone and an exit code per layer: `0` clean, `1` offline, `2` a reference
  that does not resolve, `3` an instance that could not be asked

* **Specs are usable from a program.** `Spec.from_data(mapping)` takes a dict rather than
  a path, validation returns records rather than printing, and a plan is inspectable and
  serializable before anything is written - so a web frontend can show a user what would
  happen, and apply yields one record per object as it goes

* **`--with` still works, on all seven commands that take a spec, and is deprecated on
  all seven.** It is declared once now: it had drifted into three different help strings,
  a claim that only YAML is read, and tab completion on two of the seven

* **`specs/` replaces `templates/`** - one corpus, thirty-one files, every one validated
  offline on every test run. The old corpus was never loaded by the suite at all, which
  is how its beginner example sat unloadable for however long it had a `tickets:` root
  key where the code required `tasks:`

### Using phabfive as a Library
* **The library surface is exported from the top level** - `from phabfive import
  Maniphest` works without knowing the module layout. `__all__` is the supported
  promise: `Phabfive`, `Maniphest`, `Paste`, `Diffusion`, `Passphrase`, `Project`,
  `User`, the five exception types and `__version__`. Each module also declares its own
  `__all__`; a name listed there but not at the top level is public and importable from
  its module, just not part of the narrower promise. Existing submodule imports are
  unchanged. Closes #438
* **`import phabfive` is lazy** - every public name is resolved on first use (PEP 562),
  so the import loads no third-party module and costs about 2ms rather than 75ms, and
  nothing that merely touches an attribute on `phabfive` can reach the CLI or its
  `TYPER_USE_RICH` environment variable
* **`phabfive.__version__`** - read on first access, and falls back to `0.0.0+unknown`
  on a source tree that was never installed rather than raising
* **`py.typed`** - the package is marked as typed for consumers' type checkers
* **Configure a class from arguments** - `Maniphest(url=..., token=...)`, with the other
  settings in `config={...}`, configures an instance from those alone and discovers
  nothing, so a program behaves the same whoever runs it and wherever. With no arguments
  the configuration is discovered as before. Closes #439
* **Constructing makes no request** - the Conduit client is built on the first call, which
  used to cost two round trips per instance and four for `Diffusion` and `Edit`, which
  each built a second app. `verify=True` checks the connection at once; the command always
  asks for that, so it still fails before doing anything. Apps used internally now share
  their parent's client
* **Plan an edit, then apply it** - `Edit.plan("T1,T2", status="resolved")` returns an
  `EditPlan` of `TaskEdit`s (the transactions and the changes each would make) and
  `EditFailure`s, and changes nothing; `Edit.apply()` makes one edit. Validation is all or
  nothing and raises `PhabfiveValidationException` naming every task that failed.
  `Maniphest.create_tasks_from_config()` creates from a creation template held as data.
  Closes #442
* **Errors a program can catch without the client's libraries** - Conduit errors are
  `PhabfiveAPIException`, with the `.code` and `.message` of the `phabricator.APIError`
  they replace, and an unreachable server is `PhabfiveConnectionException`; both are
  `PhabfiveRemoteException`s. A bad argument value is `PhabfiveInputException`, also a
  `ValueError`, and an object that does not exist is `PhabfiveNotFoundException`, also a
  `LookupError`. Nothing phabfive raises on purpose is a bare `ValueError` any more.
  Closes #440, #441
* **The library never prompts, prints or writes the environment** - choosing between
  several `~/.arcrc` hosts goes through a `select_host` callback, which the command answers
  with its prompt; reading the configuration no longer rewrites `XDG_CONFIG_DIRS`; building
  an instance no longer sets the process-wide `PHAB_FALLBACK` format; returned records hold
  plain strings rather than `rich` hyperlinks; and `rich` is not imported until something
  displays

### Showing Repositories
* **`diffusion repo show`** - Diffusion had no show command. `diffusion repo show R5 R6`
  answers with the repository and a link to it, and - only when asked for -
  `--show-uris`, `--show-branches`, `--show-tags`, `--show-metadata` and
  `--show-policy`. It takes several repositories, space- or comma-separated, and a
  repository that does not exist is a failed lookup rather than an empty result, the
  rule `maniphest show` follows
* **`--show-tags`** - A repository's tags were unreachable: the branch listing asked
  `diffusion.branchquery` and then dropped every ref that was not a branch, and nothing
  called `diffusion.tagsquery` at all

### Repository Policies
* **`diffusion repo edit --visible-to`, `--editable-by` and `--can-push`** - phabfive
  had no policy handling anywhere, in any app, while every search response carried the
  policies and discarded them. Each option takes a keyword (`public`, `users`, `admin`,
  `no-one`), a `#project`, an `@user` or a PHID, and is named after the capability it
  sets. A value outside that grammar is refused before a call is made: Conduit reads one
  it does not recognise as a policy nobody satisfies, so `--visible-to=nonsense` would
  otherwise be answered as a permissions error rather than a spelling one
* **Policy PHIDs are resolved to names** - `repo show` and `repo list` printed a raw
  `PHID-PROJ-...` where a policy named a project. Both now name it under
  `--show-policy` / `-P`, in the same spelling the options take, so what a policy is
  shown as can be typed straight back in. They are
  reported under `Visible To`, `Editable By` and `Can Push` - Phorge's own labels, which
  come from one rule rather than from wherever a label happened to be read off a page.
  `AphrontFormPolicyControl` special-cases exactly three capabilities into the `-able By`
  family, `CAN_VIEW`, `CAN_EDIT` and `CAN_JOIN`, and names every other one after the
  capability itself. Push is not one of the three, so `DiffusionPushCapability` names it
  and that is `Can Push`. `Pushable By` is a label `DiffusionRepositoryPoliciesManagementPanel`
  applies to its own row and nothing else in Phorge uses. It is the same rule that makes a
  task's third policy `Can Interact`
* **A push policy on a repository Phorge does not host says so** - a repository that
  follows a remote stores a push policy that nothing ever consults, and phabfive printed
  it as though it were in force. `repo show --show-policy` and
  `repo list --show-policy` now report it as
  `Not a Hosted Repository`, which is the sentence Phorge's own Policies panel prints in
  place of the value. It is that string in every format rather than a null or a dropped
  key, so every repository carries the same keys and the value reads the same way in a
  terminal as in JSON; `Repository.Hosted`, in the same record, is the boolean to test.
  `--can-push` still sets a policy there - Phorge permits it, and a repository can be
  made hosted later - but warns on stderr that nothing will consult it yet
* **A self-lockout is a sentence, not a traceback** - Phorge refuses a policy that would
  stop you seeing or editing the repository yourself, and `repo edit` now reports the
  sentence it answered with
* **The `Policy` section is opt-in, in both apps** - `--show-policy` / `-P` on
  `diffusion repo show`, `diffusion repo list` and `maniphest show`, and
  `--show-policy` on `maniphest search`, which puts policy in the same `--show-*`
  family as branches, tags, URIs, metadata, history and comments rather than leaving
  it the one optional section nobody could decline. It is also what it costs: naming a
  policy that points at a project, a user or a custom rule is a `phid.query`, which
  `repo list` was paying once for a whole instance to render a section most callers
  never asked for. The gate is in the record builder rather than in each renderer, so
  every format agrees by construction, and it covers the resolution as well as the
  rendering - without the flag no `phid.query` is made at all. Setting a policy is
  unaffected: `--visible-to`, `--editable-by` and `--can-push` need no `--show-policy`

### Task Policies
* **`maniphest show --show-policy` reports a task's policies** - Every search response
  carried them and every display builder discarded them. Asked for, the record holds a
  `Policy` section with all three: `Visible To`, `Editable By` and `Can Interact`. Those
  are Phorge's own labels rather than the API's field names, and a policy naming a
  project or a user is shown in the same spelling the options take, so what a policy is
  shown as can be typed straight back in. `maniphest search` takes the flag too
* **`maniphest edit` and `maniphest create` take `--visible-to` and `--editable-by`** -
  Named after the labels Phorge's own form uses, and taking the same grammar repository
  policies take, from the same module: a keyword, a `#project`, an `@user` or a PHID,
  refused client-side when it is none of those. `phabfive edit` takes them too, so a
  `maniphest show | phabfive edit` pipeline can set a policy
* **There is no `--can-interact`, deliberately** - `Can Interact` is readable and worth
  reading, but a task does not store it. `ManiphestTask::getPolicy` derives it from the
  view policy, answering `No One` while the task's status locks comments, and
  `maniphest.edit` has no interact transaction in any spelling. So `Can Interact`
  differing from `Visible To` is how a locked task says so, and the way to move it is the
  task's status
* **A policy change needs `--yes` in a batch without a terminal** - It joins title and
  description behind that guard rather than applying unreviewed. It is the more
  consequential of the two and the harder to notice: a retitled task is still where it
  was, while one whose view policy has narrowed has simply gone, for everybody the new
  policy leaves out
* **A self-lockout is a sentence, not a traceback** - As for repositories, and
  `maniphest edit` was not translating it at all

### Reviewing Edits
* **Per-task review for batch edits** - Editing two or more tasks at a terminal shows each
  task's changes and asks `[y,n,a,q,?]`: apply it, skip it, apply all the rest, or quit.
  Skipping and quitting are not failures, and nothing skipped is touched
* **`--yes` / `-y`** - Apply without confirming. Replaces `--force`
* **`--interactive` / `-i`** - Review the change and confirm, for a single task or for input
  piped from `maniphest search`, where it reads `/dev/tty`. With no terminal to show the
  changes on it fails rather than applying unreviewed
* **`diffusion uri edit --dry-run`** - The command could rewrite a URI, flip its I/O mode,
  disable it or swap its SSH credential with no preview and no confirmation. It now has
  `--dry-run`, `--yes` and `--interactive`, and reports each value it would change and what
  it would change it from. A credential is named by its monogram; its secret is never printed

### Bare Values
* **`--format=value`** - The format that prints values with no keys, no header and no
  decoration, for piping. It is what `--format=simple` has always been; `simple` named
  nothing, while `rich`, `tree` and `table` name a shape and `yaml`, `json` and `jsonl`
  name a syntax
* **Which value is the command's choice** - `passphrase show` prints the secret,
  `passphrase search` one monogram per line, and `paste show` the content - or, for a
  paste without content, as from `paste search`, its monogram. No other app
  has a bare value to offer, so `value` falls back to `rich` there, which `--help` says.
  Like `table` it is a human format and is not accepted for `PHAB_FALLBACK`
* **`--format=simple`** - Kept as a spelling of `value`, alongside `strict` for `yaml` and
  `ndjson` for `jsonl`

### Table Output
* **`--format=table`** - A grid, one row per record and one column per field, for the
  commands whose answer is a list: `diffusion repo list`, `diffusion uri list`,
  `maniphest search`, `maniphest parents`, `maniphest subtasks` and `paste search`. A
  `show` command has one record and no grid to make of it, so `--format=table` falls
  back to `rich` there, which `--help` says
* **Columns come from the records, not from the command** - A nested section
  contributes its leaves (`Repository: {Name: ...}` is a `Name` column), a list
  becomes one comma-joined column, a column empty in every row is dropped, and a
  `Link` becomes the row's terminal hyperlink rather than a column of URLs. So an app
  adopting the format writes no column list. Selecting columns with `--columns` is
  not implemented
* **One row is one line** - Cells are cut to 60 characters, and on a terminal the
  table is fitted to its width by shrinking the widest column first. Piped, every
  cell arrives whole. `table` is a human format and is deliberately not accepted for
  `PHAB_FALLBACK`

### Text Search Hints
* **An empty text search explains itself** - `maniphest search igrat` found
  nothing and printed nothing, because Phorge's full-text search matches whole
  words and "igrat" is only part of one. `maniphest search`, `paste search` and
  `project search` now say on stderr that nothing was found, that text matches
  whole words, and suggest the query with `~` in front of each plain word - `~igrat`
  - which is Phorge's own operator for part of a word. The text is still sent as it
  stands, so the operators the web UI takes (`~word`, `"a phrase"`, `-word`,
  `title:word`) work here too. stdout stays empty

### Users
* **`user search`** - phabfive could not list users (#428). `user search` answers
  with `Username`, `Name` and `Roles` for each one, the record
  `project show --show-members` gives for a member, so the two compare directly.
  `--role` keeps users with every role named and `--not-role` drops users with any
  of them; `--not-role=bot,list,disabled` is every person who can use the instance.
  `bot`, `disabled`, `list` and `admin` are filtered by `user.search` itself, the
  rest on the records it returns. The text argument finds any part of a username
  or real name, ignoring case, so `user search holm` finds rholm and hholm.
  `--username` and `--realname` each search one of the two fields alone. A bare
  `user search` prints its help and exits 2 rather than reading every user on the
  instance; `--role=any` lists them all on purpose
* The local Phorge seed has a bot, deploy.bot, and a disabled account,
  former.employee
* **Every option that takes a user takes a username, `@username`, `@me` or a user
  PHID.** `maniphest search --assigned/--author`, `maniphest create/edit` and `edit`
  `--assign/--subscribe`, and `paste search --author` took a bare username or `@me` only:
  `--assigned=@admin` and `--assigned=PHID-USER-...` both failed with `User ... not
  found`. They now resolve through one place, as `project --member` already did, so the
  PHIDs the `@me` ambiguity error lists can be pasted into any of them. A PHID is looked
  up rather than passed through, so a mistyped one is `No such user` instead of a search
  that quietly matches nothing, and a preview names the user rather than printing the
  PHID. `paste create/edit --subscribe` now refuses an unknown user before anything is
  sent

### Projects
* **`project show`, `project search`, `project create` and `project edit`** - phabfive
  had no way to manage a project (#418). A project is named by `#hashtag`, bare
  hashtag, ID, PHID or exact name; a name two projects share, as every team's
  "Sprint 1" milestone does, is refused with the ID of each rather than one being
  picked
* **`--show-members`** - Lists each member with their `Username`, `Name` and
  `Roles`, the roles passed through from Phorge unchanged - `bot`, `admin`,
  `disabled` - which is what lets a script tell a bot account from a person
* **Subprojects and milestones** - `project create --parent` and `--milestone-of`,
  and `project search --parent`, `--ancestor` and `--milestones`
* **Project policies** - `--visible-to`, `--editable-by` and `--joinable-by` on
  `project create` and `project edit`, in the shared policy grammar, and
  `--show-policy` reports them as `Visible To`, `Editable By` and `Joinable By`
* **Auditing every project** - `phabfive --format=jsonl project search --status=any
  --space='*' --show-policy -l 0` lists every project on the instance with its
  policies, one per line, at the cost of one extra lookup for the whole listing.
  `project search` looks in `PHAB_SPACE` unless `--space` says otherwise, as
  `maniphest search` does, and `--status` takes `active`, `archived` or `any`
* **Hashtags are kept** - `project edit --add-slug` reads the full list of hashtags
  before adding one, because Phorge's hashtag transaction replaces the list and
  `project.search` reports only the primary one
* **Repeatable and comma-separated** - `--member @a,@b --member @c` names three
  members, and every list option on the project commands reads that way.
  `maniphest edit --subscribe` goes through the same rule, and now drops a name
  given twice
* **`--icon` completion** - Offers Phorge's stock icons plus every icon in use on
  the instance, cached for a week in the new `project-icons` namespace, since the
  icon set is instance configuration no Conduit method reports. A project write
  drops the cached project names, so a new or renamed project completes at once
* **A misspelled `--icon` is warned about** - `project search` and a `project create`
  or `edit --dry-run` warn about an icon that Phorge does not ship and no project on
  the instance carries, since a search answers it with nothing and a dry run never
  reaches the server. A warning, not an error: a configured icon no project uses yet
  looks the same. The icons come from the `project-icons` cache completion fills,
  and with caching off nothing is checked, rather than fetching every project on
  every run (#421)
* A project cannot be archived, unarchived or deleted through Conduit, so none of
  these commands can

### Remembered Task Statuses
* **The status map is cached for a week** - `maniphest create`, `edit` and `search`
  and `phabfive edit` asked `maniphest.querystatuses` on every run, so a script
  editing in a hundred batches asked a hundred times. The answer is now kept in the
  new `status-map` cache namespace, and every run after the first saves the round
  trip. A status the remembered map does not know is asked of the server once more
  before it is refused, so a newly configured status can be set at once;
  `phabfive cache clear status-map` refreshes the rest. A failed lookup still falls
  back to the standard statuses, and those are never written down. Only the command
  caches: a program using phabfive as a library asks every time (#421)

### Newline-Delimited JSON Output
* **`--format=jsonl`** - Emits one JSON object per line with no wrapping array
  ([JSON Lines](https://jsonlines.org/)), written and flushed per record. Works
  everywhere `--format=json` does: `maniphest show`/`search`, `paste show`/`search`,
  `passphrase show`/`search`, `user whoami` and `cache info`
* **`--format=ndjson`** - Accepted as a spelling of `jsonl`, the same way `strict`
  is accepted for `yaml`
* **`PHAB_FALLBACK=jsonl`** - The non-TTY default format now accepts `jsonl` alongside
  `yaml` and `json`

### Retries and Pacing
* **Failed Conduit calls are retried with backoff** - A connection error, timeout, HTTP 429
  or 5xx is tried again after an exponential backoff with full jitter, and a `Retry-After`
  is honoured. Every retry is announced on stderr with the wait it chose, e.g.
  `WARNING - maniphest.search: HTTP 503, retry 1 of 3 in 0.2s`. A call that succeeds
  costs nothing extra; with the defaults a failing one waits under two seconds in total
* **Reads are retried freely, writes only when that is safe** - `*.search`, `*.query`,
  `phid.lookup`, `user.whoami` and the other reads are retried on any of those failures. A
  write is retried only when the connection was never made, unless it sets fields of an
  existing object; `maniphest edit` marks its edits that way whenever they carry no comment
* **A paged search resumes from the page that failed** - One bad page of a
  `maniphest search --status=any -l 0` used to fail the whole command; the page is now asked
  for again with the same cursor, and no page already read is fetched twice
* **`PHAB_RETRY` and `PHAB_BACKOFF_MAX`** - How often a failed call is retried (default
  3, `0` turns retrying off) and the longest single wait in seconds (default 5, which caps
  `Retry-After` too). A bulk job that should ride out a restart can raise both. They and
  `PHAB_PACE` are checked when an app is constructed, so a value that is not a finite,
  non-negative number fails before any work is done
* **`PHAB_PACE`** - Seconds to keep between the writes of a batch edit, so a batch does
  not carry on at full speed against a struggling server. Off by default. See
  [Retries](docs/retries.md)

## Bug Fixes

* **`maniphest create --with` ignored `assignment`, and took subscribers only as exact
  usernames among the first 100 users.** A template's `assignment` now sets the task's
  owner; it was documented but never sent. `assignment` and `subscribers` take a
  username, `@username`, `@me` or a user PHID, case-insensitively, as every option that
  takes a user does. Only the users the template names are looked up - it used to fetch one
  unpaged page of every user - and all of them before any task is created, so an unknown
  user in the last task leaves nothing half made. Both are rendered with the template's
  variables, as the documented examples assumed, and `--dry-run` shows each task's
  assignee and subscribers. Fixes #461
* **A bare search exited 1 with a traceback on typer 0.27.** `maniphest search`, `paste search`,
  `passphrase search` and `user search` with nothing to search for raised click's
  `NoArgsIsHelpError`, which typer 0.27 no longer catches because its `Context` is its own
  vendored click. They now print the help on stderr and exit 2 on every typer version
* **Errors past the first request printed a traceback.** A token the server refuses,
  a server that stops answering mid-command and a malformed `--created-after`
  value all ended in Python tracebacks. Each is now one line on stderr and exit
  status 1, e.g. `Error: ERR-INVALID-AUTH: API token "..." is not valid.`
* **`diffusion uri edit` printed a traceback when Phorge rejected the edit.** It now
  reports the validation error as `ERROR: ...` and exits 1, like every other apply path.
  Fixes #394
* **A batch dry run said "Edited N/N tasks".** It now says `Would edit N/N tasks (dry run)`,
  and in any run a task already at the target is counted apart, as `N already at target`.
  Closes #423
* **`--tag` and `--subscribe` split differently from one command to the next.**
  `--subscribe=@a,@b` meant two people on `maniphest edit`, a user named `@a,@b` on
  `maniphest create`, and `paste create --tag=a,b` added one project named `a,b`. Every
  option that adds values is now repeatable and comma-separated, through
  `phabfive.options.split_list_option`: `maniphest create --tag/--subscribe` and
  `paste create/edit --tag/--subscribe` join `maniphest edit --subscribe` and the
  `project` options. Search filters keep their own grammar, where `,` is OR and `+` is
  AND. Tab completion follows: these options complete the value after the last comma,
  and `maniphest create --tag=Development,QA --column=<TAB>` offers the Development
  board's columns, where it offered none. Fixes #429
* **`maniphest create --with` exited 0 when the template file did not exist.** It is an
  error now, and exits 1
* **Interrupting phabfive printed a traceback of its own.** `cli_entrypoint` raised
  `typer.Exit` outside click's main loop; it exits 130 now
* **`passphrase show` and `passphrase search` ignored `--hyperlink` and `--ascii`.** They
  never applied the output options every other command does
* **`diffusion repo edit` understated which built-in URIs a rename rewrites.** The
  warning is the only signal that a rename breaks existing clones, and it was wrong
  three ways: it fired only on `--short-name`, although Phorge builds the clone URIs
  from the *name* of a repository that has no short name, so `--name` moved them
  silently; it rendered an absent short name as the literal `None`, printing
  `/source/None.git`; and it named one URI where a repository carries up to three -
  `/source/<name>.git`, `/diffusion/<id>/<name>.git` and, with a callsign,
  `/diffusion/<callsign>/<name>.git`, the form most likely to be in somebody's git
  remote. It is now read off the built-in URIs the repository actually carries and
  names each one's current and new address. A repository whose view policy hides its
  URIs is told that rather than given a list that is quietly short

* **`@me` in a policy option looked up a user called "me".** `--visible-to`,
  `--editable-by`, `--can-push` and `--joinable-by` - on `maniphest search`, on the
  create and edit commands of tasks, repositories and projects, and on `edit` - answered
  `@me` with `User '@me' does not exist`. It now resolves to you, through `user.whoami`,
  as `--assigned=@me` does, and the help text lists it and tab completion offers it. An
  account whose username is `me` does not take the keyword; name that account by PHID in
  a policy. Fixes #435, #496

## Other Notes

* mypy now type checks `phabfive/`, in the `Tests` lint step and in the pre-commit hook.
  The hook matched `^(app/|cli/|lib/)`, which is no path in this repository, so it had
  never checked a file and the `py.typed` marker promised types nothing verified. It now
  runs `uv run mypy` against `[tool.mypy]` in `pyproject.toml`, with
  `no_implicit_reexport` - what a consumer's mypy applies to `from phabfive import X` - so
  the public API's `TYPE_CHECKING` block is checked too. The 30 errors it found were
  missing annotations, two internal re-exports that did not say so, and code mypy
  could not follow; fixing them changed no behaviour
* `--format=rich` now quotes the values YAML would quote. Diffusion's rich output is
  YAML-shaped and is read back as YAML, and it printed every scalar bare - so a value
  like `#security` read back as an empty field followed by a comment, and one like
  `@admin` failed to parse at all. Reachable with ordinary data once a policy could
  name a project or a user. The helper moved to `phabfive/display.py` when
  Maniphest's `Policy` section became its second caller; the older task fields around
  that section still print bare, so a task's rich output is not YAML in general
* `scripts/smoke.py --venv` now also imports phabfive as a library in the venv's own
  interpreter, and asserts every `__all__` name resolves without pulling in the CLI. Both
  that check and `--version` reject the `0.0.0+unknown` fallback, so a release artifact
  that lost its dist-info still fails - a fallback matches the version pattern, and would
  otherwise pass a run given no `--expect-version`. The PyInstaller builds copy
  phabfive's metadata explicitly
* All JSON serialization now goes through `phabfive/json_output.py`, so `json` and
  `jsonl` are built from the same record builders and cannot drift apart
* Paste and passphrase JSON output gained builder/printer splits, matching what
  maniphest and user already had
* The dev Phorge instance seeds its sample data with `phorge/seed/`, a PHP seeder
  that writes through Phorge's own editors and Conduit rather than raw SQL, in
  place of the bash scripts in `phorge/lib/`. One module and one JSON data file
  per kind of data, selected with `PHORGE_SEED`, documented in
  [docs/phorge-setup.md](docs/phorge-setup.md#sample-data)
* The dev Phorge now has eight teams and ten Spaces, most of them readable only
  by their team. The admin token still sees S1, S3 and S10, but the gaps between
  them are access rules rather than skipped numbers, which is what probing for
  Spaces meets on a real instance
* The dev Phorge banner (`make creds`) printed `phabfive whoami`, which is not a
  command - it now prints `phabfive user whoami`. Its user, project and space
  lists are read from the database instead of the static arrays in
  `phorge/lib/common.sh`, so they describe the instance that is running rather
  than what the current branch would seed

# 0.9.0 (2026-05-04)

## Prelude

This release completes the unified create/edit command UX for both Maniphest and Paste applications. Single task creation is now feature complete with consistent patterns across all object types.

## New Features

### Unified Edit Command
* **Batch editing** - Edit multiple tasks at once with comma-separated IDs (e.g., `phabfive maniphest edit T123,T124,T125 --status=resolved`)
* **Description editing** - New `--description` option with `$EDITOR` support, unified diff display, and confirmation prompts
* **Title editing** - Positional title argument for quick renames (e.g., `phabfive maniphest edit T123 "New Title"`) with diff display
* **Subscriber management** - New `--subscribe` option to add subscribers during edit (`--subscribe=@me`)
* **Diff confirmation** - All text changes (title, description, content) show unified diffs and prompt for confirmation

### Shell Completion Enhancements
* **Context-aware column completion** - `--column` completion fetches actual column names from the board specified by `--tag`
* **Tag completion** - `--tag` option now completes project names from API
* **Pattern prefix support** - Completions support filter prefixes like `in:`, `not:in:`, `from:`, `to:`

### Paste App Modernization
* **Edit command** - New `phabfive paste edit P1` with `--content`, `--language`, `--tag`, `--subscribe` options
* **Comment command** - New `phabfive paste comment P1 "text"` for adding comments
* **Free-text search** - `phabfive paste search "query"` searches paste titles
* **Positional title** - Quick title changes with `phabfive paste edit P1 "New Title"`

### UX Improvements
* **Unified dry-run output** - Consistent `[DRY RUN]` format across create and edit commands
* **Editor temp file prefixes** - Temp files use descriptive prefixes (e.g., `description-T123.remarkup`)
* **Graceful error handling** - API connection errors show clean messages without tracebacks

## Bug Fixes

* Fix priority value comparison using shared constants
* Handle statusMap values that can be strings or dicts
* Remove traceback output for user-facing errors

## Other Notes

* Restructured `edit.py` into `edit/` package for better organization
* Removed deprecated `paste list` command (use `paste search` instead)
* Added pre-commit checks documentation to AGENTS.md
* Various dependency updates via Dependabot


# 0.8.0 (2026-03-30)

## Prelude

Major release featuring a migration from docopt-ng to Typer for the CLI framework, Arcanist-compatible configuration, and numerous new features including shell completion, JSON output, parent/subtask support, and search metadata embedding.

## Upgrade Notes

* **Breaking change:** Configuration now uses Arcanist-compatible `.arcrc` format. Existing `~/.config/phabfive.yaml` configurations need to be migrated. Run `phabfive user setup` for guided setup.
* **CLI framework migrated from docopt-ng to Typer** - Command syntax is unchanged, but help output and error messages may differ.
* **`--format=strict` renamed to `--format=yaml`** - The `strict` alias is still accepted for backwards compatibility.

## New Features

### CLI & Shell Completion
* **Typer-based CLI** - Migrated from docopt-ng to Typer for better argument parsing, type safety, and help output
* **Smart shell completion** - Tab completion for `--priority`, `--status`, `--column` values, and all other option values
* **JSON output format** - New `--format=json` option for machine-readable output

### Maniphest Enhancements
* **Multi-task show** - `maniphest show` now accepts multiple task IDs (e.g., `phabfive maniphest show T123 T456`)
* **Parents and subtasks** - New `maniphest parents` and `maniphest subtasks` commands, plus Parents/Subtasks fields in task output
* **Search metadata Query embedding** - `--show-metadata` now includes a `Query` section with original search parameters, enabling downstream tools to access search context without duplicate arguments

### Configuration
* **Arcanist-compatible configuration** - Reads credentials from `.arcrc` files, compatible with Arcanist/Phorge tooling
* **Interactive server selector** - When multiple hosts are configured in `.arcrc`, presents an interactive selection prompt

### Other
* **Passphrase structured output** - `passphrase show` now outputs structured data
* **Optional ptpython REPL** - Enhanced REPL experience when ptpython is installed

## Bug Fixes

* Fix JSON output producing invalid JSON array for multiple tasks
* Fix monogram shortcuts not working with global options
* Improve error handling and standardize error format
* Fix passphrase show subcommand for monogram shortcuts
* Fix PyInstaller entry point for Typer CLI package structure
* Fix insecure temp file reuse vulnerability in requests (upgrade to 2.33.0)

## Other Notes

* Replaced flake8 with ruff for linting
* Updated license to SPDX identifier format
* Removed unused MANIFEST.in
* Updated pre-commit hooks
* Cleaned up constants.py
* Added `exclude-newer` to `[tool.uv]` for supply chain protection


# 0.7.1 (2026-03-07)

## Bug Fixes

* Fix standalone executables exiting silently without output


# 0.7.0 (2026-03-07)

## Prelude

This release adds interactive first-run configuration, standalone executables for all major platforms, and improved developer experience with Sigstore-signed releases.

## New Features

### Interactive Setup
* **First-run configuration** - New `phabfive user setup` command guides users through initial configuration with interactive prompts
* **Secure token input** - API token input is masked with dots for security
* **Smart reconfiguration** - Warns before overwriting existing working configuration

### Release Artifacts
* **Standalone executables** - Pre-built binaries for Linux, macOS, and Windows (AMD64 and ARM64)
* **Sigstore signing** - All executables are cryptographically signed for verification
* **RC tag support** - Release candidates skip PyPI for testing the release process

## Bug Fixes

* Fix Rich markup escaping for square brackets in user content
* Fix project lookup failing when more than 100 projects exist

## Other Notes

* Version now sourced solely from `pyproject.toml` using `importlib.metadata`
* Added `AGENTS.md` for AI coding agent guidance
* Removed unused `__author__`, `__email__`, `__url__` module attributes


# 0.6.0 (2026-03-07)

## Prelude

This release brings significant internal refactoring, new search filters, and automated release infrastructure. The codebase has been restructured with maniphest, diffusion, and transitions modules converted to package structure for better maintainability.

## Upgrade Notes

* **Breaking change:** Closed tasks are now hidden by default in `maniphest search`. Use `--all` to include closed tasks.

## New Features

### Search Enhancements
* **Space filtering** - New `--space` flag for filtering tasks by Phabricator Space
* **Assignee filtering** - New `--assigned` filter with `@me` shortcut and OR logic support (comma-separated values)
* **Date range filters** - New `--created-before` and `--updated-before` filters
* **Time unit support** - Date filters now accept time units (h, d, w, m, y) e.g., `--created-after 2d`
* **Auto-detect strict format** - `--format=strict` is automatically enabled when output is piped (#131)

### Configuration
* **Arcanist support** - Added support for reading configuration from `.arcrc` files
* **IPv6 and port support** - `PHAB_URL` validation now accepts IPv6 addresses and port numbers

### User Experience
* **Syntax hints** - Helpful hints displayed for invalid `--status`, `--priority`, and `--column` values

## Bug Fixes

* Fix project lookup failing when more than 100 projects exist (#140)
* Fix Rich markup issues with square brackets in user content
* Handle deleted working directory gracefully
* Handle KeyboardInterrupt gracefully in CLI
* Improve Conduit access denied error message for passphrase
* Fix formatting issues on readthedocs.io
* Skip permission checks on Windows

## Refactoring

* Convert maniphest module to package structure
* Convert diffusion module to package structure
* Consolidate transition modules into package
* Move display logic from library to CLI layer
* Improve method naming across modules
* Rename TransitionPattern to ColumnPattern for consistency

## Other Notes

* Added GitHub Actions workflow for automated PyPI releases using trusted publishing (OIDC)
* Applied ruff formatting across codebase


# 0.5.0 (2026-01-10)

## Prelude

Feature release focused on improved output formatting, enhanced task management, and better user experience. This release introduces multiple output formats, clickable hyperlinks, CLI-based task creation, and search templates.

## Upgrade Notes

* **New dependency:** `rich>=13.0.0` added for enhanced terminal output formatting

## New Features

### Output Formatting
* **Multiple output formats** - New `--format` option supporting `rich` (default), `tree`, and `strict` modes
* **Clickable hyperlinks** - Terminal hyperlinks for task IDs, column names, assignees, and board names with `--hyperlink` option
* **ASCII mode** - Use `--ascii` flag for terminals without Unicode support (uses hyphens instead of bullets)

### Maniphest Enhancements
* **CLI-based task creation** - Create tasks directly from command line with `maniphest create`
* **Show task comments** - New `--show-comments` flag to display comments when viewing tasks
* **Comment shorthand** - Simplified syntax for adding comments to tasks
* **Assignee display** - Task views now show assignee information and history
* **YAML search templates** - Define reusable search queries with multi-document YAML support
* **Enhanced free-text search** - More flexible filtering options for task searches

### Developer Experience
* **Modernized Phorge environment** - Updated Docker development setup with configurable environment variables
* **Improved Makefile** - Added `lock` and `upgrade` targets for dependency management

## Bug Fixes

* Fixed comments not displaying in task show output
* Fixed ASCII bullet character (now uses hyphen instead of asterisk)
* Fixed input validation and logging configuration issues
* Improved UX and logging for maniphest search command
* Enhanced error handling and code clarity

## Other Notes

* Normalized error message format to use "ERROR - " prefix consistently
* Updated CLI option style from `--option=<style>` to `--option=STYLE` for consistency with docopt conventions
* Improved test coverage for maniphest task search functionality


# 0.4.0 (2025-11-12)

## Prelude

Major feature release focused on significantly expanding Maniphest capabilities and modernizing the project infrastructure. This release introduces advanced task filtering, search patterns, template v2 system, and comprehensive developer tooling with Phorge Docker setup.

## Upgrade Notes

* **Python support bumped to minimum version 3.10** (adds support for 3.13 and 3.14)
* **Project management migrated to modern `pyproject.toml`** - replaced `setup.py` with PEP 621 compliant configuration
* **Switched to `uv` for dependency management** - faster, more reliable package management
* **Dependency updates:**
  - `docopt` → `docopt-ng` for improved Python 3 support
  - Added `ruamel-yaml>=0.18.16`
  - Updated `mkdocs>=1.6.1`

## New Features

### Maniphest Enhancements
* **Advanced filtering system** - Filter tasks by status, priority, and projects with complex logic
* **Wildcard project search** - Search and resolve projects using pattern matching
* **Search negation support** - Exclude items from search results with negation patterns
* **Pagination for large result sets** - Automatically handles API pagination for projects and tasks
* **Template v2 system** - Complete rewrite with variable dependency resolution and improved structure
* **Task transition management** - Advanced filtering for status, priority, and project transitions
* **Project column inspection** - Query project boards to see columns and associated tasks
* **Monogram support** - View tasks using T123 format directly from CLI
* **YAML output improvements** - Proper formatting using yaml libraries

### Developer Experience
* **Phorge Docker environment** - Automated local Phorge setup for testing and development
* **Enhanced Makefile** - Dependency checks, Phorge management commands, improved build targets
* **REPL tab completion** - Navigate commands more efficiently in interactive mode
* **Comprehensive documentation:**
  - Detailed maniphest CLI guide (`docs/maniphest-cli.md`)
  - Phorge setup instructions (`docs/phorge-setup.md`)
  - Release process documentation (`docs/releasing.md`)
* **ReadTheDocs integration** - Hosted documentation at readthedocs.org

### Testing & Quality
* **Windows CI support** - Cross-platform testing in CI matrix

## Bug Fixes
* Fixed logging output to use stderr instead of stdout
* Improved URL validation and parsing logic
* Corrected YAML output formatting issues

## Other Notes
* Added `.editorconfig` for consistent code style
* Enhanced `.flake8` configuration
* Added `dependabot` support for automated dependency updates


# 0.3.0 (2023-01-13)

## Prelude

Maintenance release where we focus more on updating the current code and less on new features

The main new features to look for is the updated docker-compose.yml solution

Second major feature is the new maniphest app where we can query, add comment and create a batch of tasks from config file


## Upgrade notes

* Python support bumped up to minimum version of python 3.9


## New features

* Add in dependabot support to check for new python packages
* [#51](https://github.com/dynamist/phabfive/pull/51) - Add support for rendering a batch of tickets and bulk create tickets at one time
* Update support and logging feature to be more modern and better configurable from CLI
* Added new dependency jinja2


# 0.2.0 (2022-03-17)

## Prelude

Update to accommodate new Python versions and updated dependencies.

## Upgrade Notes

* Python 2.7 support has been dropped. The minimum version of Python now supported by Phabfive is version 3.8.

## Bug Fixes

* [#40](https://github.com/dynamist/phabfive/pull/40) - Update to anyconfig API >= 0.10.0

# 0.1.0 (2019-11-01)

## Prelude

Initial release of Phabfive.

Supported Phabricator app endpoints:

 - passphrase
 - diffusion
 - paste
 - user

## New Features

* [#23](https://github.com/dynamist/phabfive/pull/23) - Function to get clone uri(s) from repo
* [#22](https://github.com/dynamist/phabfive/pull/22) - Functionality to create Paste
* [#21](https://github.com/dynamist/phabfive/pull/21) - Raise exception when Conduit access is not accepted for Passphrase
* [#20](https://github.com/dynamist/phabfive/pull/20) - Add functionality to edit URI
* [#19](https://github.com/dynamist/phabfive/pull/19) - Feature/edit uri
* [#16](https://github.com/dynamist/phabfive/pull/16) - Feature/observe repositories
* [#14](https://github.com/dynamist/phabfive/pull/14) - Print data from user.whoami
* [#12](https://github.com/dynamist/phabfive/pull/12) - Errors now print to stderr
* [#11](https://github.com/dynamist/phabfive/pull/11) - Default to only listing active repositories
* [#10](https://github.com/dynamist/phabfive/pull/10) - Adding shortName
* [#9](https://github.com/dynamist/phabfive/pull/9) - Feature/get specified paste
* [#8](https://github.com/dynamist/phabfive/pull/8) - Repositories can now be created
* [#6](https://github.com/dynamist/phabfive/pull/6) - Avoid string default
* [#5](https://github.com/dynamist/phabfive/pull/5) - Pastes can now be listed, sort based on title
* [#3](https://github.com/dynamist/phabfive/pull/3) - Added Paste app

## Other Notes

* [#24](https://github.com/dynamist/phabfive/pull/24) - Enable RTD build and docs updates
* [#18](https://github.com/dynamist/phabfive/pull/18) - Add code coverage to tox
* [#17](https://github.com/dynamist/phabfive/pull/17) - Proper flake8 with Black
* [#4](https://github.com/dynamist/phabfive/pull/4) - Add encrypted notification config to .travis.yml
* [#2](https://github.com/dynamist/phabfive/pull/2) - Black-linting
* [#1](https://github.com/dynamist/phabfive/pull/1) - Added travis
