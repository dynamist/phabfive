# Herald CLI

`phabfive herald` reads Herald rules: the rules an instance runs when a task, a
revision or a commit changes, each one a list of conditions and the actions taken
when they match.

| Command | Does |
| --- | --- |
| `herald search` | Every rule, or the ones matching filters |
| `herald show` | One or more rules in full, as the same records |

Rules are read-only. Phorge has one Conduit method for Herald,
`herald.rule.search`, and none that creates, changes or disables a rule, so that
is still done in the web UI.

## Which servers have it

`herald.rule.search` is new. Phorge gained it in November 2026, so it is in the
`master` branch and in the releases after 2026.27. No older Phorge has it, and
neither does Phabricator. Against a server that does not offer it, both commands
answer with one line and exit status 1:

```
ERROR: Cannot list Herald rules: this server does not offer herald.rule.search, the only Conduit method Herald has. Phorge gained it in November 2026, so it is in the releases after 2026.27 and in nothing older, Phabricator included. A Phorge that has it leaves it out when Herald is uninstalled, or when your account may not use Herald.
```

The line gives two reasons because phabfive cannot tell them apart. A server
lists only the methods of applications that are installed and that the caller
may use, so a current Phorge with Herald uninstalled, or with Herald closed to
your account, answers exactly as an old one does.

A Phorge that was updated from `master` between 2026-11-12 and 2026-11-23 has the
method as it was first added, which fails on every rule. phabfive says so, and
updating Phorge is what fixes it. See the [Support Matrix](support-matrix.md).

## Showing a rule

A rule's monogram is `H` and its number, and a monogram on its own is `herald
show`:

```bash
phabfive herald show H1
phabfive H1
```

```
- Link: http://phorge.localhost/H1
  Rule:
    Name: Subscribe the SOC to security incidents
    Status: Active
    Rule Type: global
    Content Type: HeraldManiphestTaskAdapter
    Author: admin
    Match: all
    Repeat: first
    Created: '2026-12-02T12:01:44'
    Modified: '2026-12-02T12:01:44'
  Conditions:
  - Field: maniphest.task.title
    Condition: contains
    Value: '[incident]'
  - Field: projects
    Condition: any
    Value:
    - '#soc'
  Actions:
  - Action: subscribers.add
    Target:
    - '#soc'
    - '@tommy.svensson'
```

Several rules are space- or comma-separated: `phabfive herald show H1 H2` or
`phabfive herald show H1,H2`. A rule that does not exist is an error on stderr
and exit status 1, with the rules that do exist still shown.

### The Rule section

| Key | Holds |
| --- | --- |
| `Name` | The rule's name |
| `Status` | `Active` or `Disabled` |
| `Rule Type` | `global`, `personal` or `object` |
| `Content Type` | What the rule applies to, as Herald stores it: `HeraldManiphestTaskAdapter` for tasks, `differential` for revisions, `commit` for commits, and whatever an extension adds |
| `Author` | Who wrote the rule. A personal rule acts for this user |
| `Match` | `all` when every condition has to match, `any` when one is enough |
| `Repeat` | When the actions run: `every` time the rule matches, only the `first` time, or on each `change` from not matching to matching |
| `Created`, `Modified` | Timestamps |

`Status` is whether the rule was switched off, which is all the method reports.
A personal rule whose author's account has been disabled does not run either, and
still reads `Active`. `herald search --status=active` asks the server, which
knows, and leaves such a rule out.

An object rule hangs off one object, a repository say. The method does not report
which, so neither does phabfive; the rule's page in the web UI does.

### Conditions and actions

A condition is the `Field` it reads, the `Condition` it tests with and the `Value`
it tests against. An action is the `Action` and its `Target`. All of them are
shown the way Herald stores them: the field is `maniphest.task.title` rather than
"Title", the test is `contains`, the action is `subscribers.add`. Those are the
names Phorge's source and every extension use, so a rule reads the same here
whatever fields an instance has added.

What a value or a target *names* is spelled out instead of shown as a PHID:

| Shown as | Is |
| --- | --- |
| `@tommy.svensson` | A user |
| `#soc` | A project, by its hashtag |
| `H1` | Another Herald rule, for a condition on whether that rule matched |
| Any other name | Whatever Phorge calls the object, a monogram for most: `rGUNNAR`, `T12` |
| `PHID-...` | An object nobody could name: one you may not see, or one destroyed since the rule was written |

Everything else is left as it was written. Text is text, and a choice the rule
editor stores as a key stays that key, such as the flag colour `4`. A value is a
single string or a list depending on the field, and an action that takes no
target, such as `nothing`, has an empty `Target` (`null` in JSON).

Naming costs one lookup for a whole listing, however many rules it holds.

## Searching rules

With no filter, `herald search` lists every rule, disabled ones included, newest
first:

```bash
phabfive herald search
```

An instance has tens of rules rather than thousands, and a listing that left the
disabled ones out would be a poor audit. Each rule is the record `herald show`
gives.

| Filter | Finds rules |
| --- | --- |
| `--status active` | That run: not disabled, and for a personal rule, written by an account that still is active |
| `--status disabled` | That were switched off |
| `--rule-type global,object` | Of any of those types |
| `--content-type commit` | That apply to any of those, spelled as a rule's `Content Type` reads |
| `--author @me` | Any of those users wrote (`@user`, `@me` or a user PHID) |
| `--affects '#soc'` | With an action that names any of those objects |
| `--ids H12,H13` | With those monograms or numbers |
| `--phids PHID-HRUL-...` | With those PHIDs |

Every list filter is repeatable or comma-separated, and filters combine: a rule
has to pass all of them.

```bash
phabfive herald search --status=active --rule-type=global
phabfive herald search --author=@me
phabfive herald search --content-type=commit,differential
```

`--affects` answers "which rules act on this?". It takes whatever names an
object in Phorge: `#project`, `@user`, a monogram such as `T12` or `rGUNNAR`, or
a PHID. It finds the rules whose actions name it, such as the ones that subscribe
a project or mail a user:

```bash
phabfive herald search --affects='#soc'
phabfive herald search --affects=@tommy.svensson
```

Phorge keeps what a rule acts on in its search index, which the daemons update
after a rule is saved, so a rule changed a moment ago can be missing from this
one filter for a few seconds.

`--rule-type` and `--status` are checked before anything is asked. A
`--content-type` cannot be: extensions add their own, so a misspelled one finds
nothing rather than being refused.

Herald has no text search, so a rule cannot be found by a word in its name. List
the rules and filter the output instead. For example, to find the rules with
"incident" in their name:

```bash
phabfive --format=json herald search --limit=0 \
  | jq -r '.[] | select(.Rule.Name | test("incident"; "i")) | .Link'
```

### Ordering and limits

`--order created` is newest first and the default; `--order created:asc` is oldest
first, which is H1 upwards. That is every order `herald.rule.search` has. `--limit`
is 100 by default and `--limit 0` reads every rule.

## Output formats

Every `--format` prints the same record. `--format=table` is one row per rule,
with the fields its conditions read and the actions it takes in a column each:

```bash
phabfive --format=table herald search --status=active
```

`--format=value` prints monograms, one per line, for piping into another command:

```bash
phabfive --format=value herald search --status=disabled | xargs phabfive herald show
```

`--format=yaml`, `json` and `jsonl` are for programs. For example, to list every
user and project some rule acts on:

```bash
phabfive --format=jsonl herald search --limit=0 \
  | jq -r '.Actions[].Target | arrays | .[]' | sort -u
```

### Keeping the rules under version control

The web UI records who changed a rule and what changed, but not why. Writing the
rules to a file in a repository, oldest first so new rules are appended, gives
them a history and a review:

```bash
phabfive --format=yaml herald search --order=created:asc --limit=0 > herald-rules.yaml
```

The file is a record of what the instance holds. It cannot be applied back, since
Phorge has no method that writes a rule.

## See also

- [Support Matrix](support-matrix.md) - which servers have `herald.rule.search`
- [Project CLI](project-cli.md) - the projects a rule's `#hashtag` names
