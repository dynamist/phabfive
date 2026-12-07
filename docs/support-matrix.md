# Support Matrix

Which Phorge and Phabricator versions phabfive works with, and what does not work where. Every row here comes from running phabfive's test suites against that version, see [How This Is Tested](#how-this-is-tested).

Last measured on [2026-12-07](https://github.com/dynamist/phabfive/actions/runs/47844970587).

## Versions

| Version | PHP it runs on | phabfive |
|---------|----------------|----------|
| Phorge `master` | 8.5 | Supported |
| Phorge `stable` | 8.5 | Supported, except listing Herald rules ([T16842](https://we.phorge.it/T16842)) |
| Phorge 2026.27 | 8.5 | Supported, except listing Herald rules ([T16842](https://we.phorge.it/T16842)) |
| Phorge 2025.51 | 8.5 | Supported, except creating milestones ([T16605](https://we.phorge.it/T16605)) and listing Herald rules ([T16842](https://we.phorge.it/T16842)) |
| Phorge 2025.18 | 8.4 | Supported, except creating milestones ([T16605](https://we.phorge.it/T16605)) and listing Herald rules ([T16842](https://we.phorge.it/T16842)) |
| Phorge 2023.32 to 2024.35 | 8.3 | Supported, except creating milestones ([T16605](https://we.phorge.it/T16605)) and listing Herald rules ([T16842](https://we.phorge.it/T16842)) |
| Phorge 2022.37 to 2023.23 | 8.0 | Supported, except creating milestones ([T16605](https://we.phorge.it/T16605)) and listing Herald rules ([T16842](https://we.phorge.it/T16842)) |
| Phabricator (`stable` and `master`, as Phacility left it in 2022) | 8.0 | Supported, except creating milestones ([T16605](https://we.phorge.it/T16605)) and listing Herald rules ([T16842](https://we.phorge.it/T16842)) |

Phacility still hosts Phabricator for some customers. The `phabricator-stable` version tested here is its public `stable` branch, and a hosted instance answers the same Conduit methods with the same constraints, but may carry patches that were never published.

## Known Gaps

What fails, on which versions, and why. Everything not listed works on every version above: tasks (search, show, create, edit, batch edit), projects (search, show, audit), repositories (list, show), pastes, users, passphrase, spaces, specs, and every output format.

Phabricator and Phorge before 2025.51 have no `status` constraint on `project.search` or `diffusion.repository.search`, and report no status in a `project.search` result. For projects, phabfive sends the constraint all the same, and when it is refused remembers that for the rest of the run and filters on the client instead, reading which projects are archived from `project.query`. A project search that asks for one status may then read every project rather than stop at its limit. Repositories are always filtered on the client, on the `status` every version reports, so they never send the constraint.

| What | Fails on | Why |
|------|----------|-----|
| `herald search`, `herald show` | Phabricator, and every Phorge but `master`: `stable` and all releases through 2026.27 | There is no `herald.rule.search` Conduit method, the only one Herald has. Phorge `master` gained it in November 2026 ([T16842](https://we.phorge.it/T16842), [D27316](https://we.phorge.it/D27316)), so the releases after 2026.27 will have it. Both commands answer with one line saying so, and exit status 1, the same line a current Phorge gives when Herald is uninstalled or closed to the account. A Phorge updated from `master` between 2026-11-12 and 2026-11-23 has the method as it was first added, which fails on every rule ([T16963](https://we.phorge.it/T16963), fixed by [D27491](https://we.phorge.it/D27491)), and phabfive says that instead |
| `project create --milestone-of` | Phabricator, Phorge before 2026.27 | Phorge answers HTTP 500, [T16605](https://we.phorge.it/T16605), fixed upstream in 2026.27 |
| A repository's link is `/source/<name>/` | Phabricator, Phorge before 2026.27 | There is no `browseUri` field, and phabfive links `/R<id>` instead, which works the same |
| A task title over 255 characters is refused | Phabricator, Phorge before 2024.35 | These versions accept it, so a create spec that relies on the refusal creates the task |
| Workboard column order, and which column is hidden or the default | Phabricator, Phorge before 2023.32 | `project.column.search` reports no `sequence`, `isHidden` or `isDefaultColumn` (added in Phorge 2023.32). `project show` lists the columns in the order they were created, milestones last, with `Sequence`, `Hidden` and `Default` empty (`null` in JSON), and lists hidden columns too, with a warning on stderr. `phabfive hints` lists a workboard's `Columns` in that same creation order, hidden ones included. `--columns=hidden` is refused. `--column=forward`/`backward` on `edit` is refused, naming a column works. `maniphest search --column` patterns that ask for a direction (`forward`, `backward`, `from:X:forward`) never match |

A repository's `Hosted` works everywhere, by another route before 2025.51: those versions have no `isHosted` in `diffusion.repository.search`, so phabfive asks the frozen `repository.query`, which reports the same stored flag. Were that ever unavailable, `Hosted` is empty (`null` in JSON) rather than `false`.

## How This Is Tested

The `Kubernetes` workflow deploys a Phorge, or Phabricator, built from upstream at a branch or tag, on the newest PHP it runs on, and runs the `tests/k8s` and `tests/e2e` suites against it. Each version uploads its JUnit results as the artifact `test-results-<version>`. [Phorge Setup](phorge-setup.md#phorge-versions) explains how the versions are built.

- Every pull request tests `stable`, or the versions of its `ci:phorge-*` and `ci:phabricator-*` labels.
- The weekly run, every Monday, is a full measurement: `stable`, `master`, every Phorge release, found when the run starts, `phabricator-stable` and `phabricator-master`.

`scripts/support_matrix.py` turns a run into a grid of the tests that do not pass on every version, and shows the end of the log of any version that did not deploy. This page is written from that grid:

```bash
python3 scripts/support_matrix.py <run id>
```

When the weekly run is done, the `Support matrix` workflow compares it with the run this page cites. If every version deployed, nothing failed, no known gap closed and the same versions were tested, it moves "Last measured on" to the new run. Otherwise it leaves the page alone and opens an issue with the grid, since what changed has to be written here by hand. A full measurement can also be started by hand, and read the same way once it completes:

```bash
gh workflow run k8s.yml
gh workflow run support-matrix.yml -f run_id=<run id> -f dry_run=false
```

A test that fails on an older version because that version lacks something is expected to fail there, through `missing_before()` in `tests/phorge_versions.py`, rather than skipped, so a gap that closes shows up as an unexpected pass. What only `master` has is marked with `unreleased()` instead, which expects the test to fail on every other version, `stable` included. The release that carries it then shows up as an unexpected pass on `stable`, and that is when the mark becomes a `missing_before()` naming the release.
