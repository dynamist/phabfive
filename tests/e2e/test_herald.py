# -*- coding: utf-8 -*-
"""End-to-end tests for `phabfive herald`, against the rules the seed creates.

`herald.rule.search` is the only Herald method Conduit has, and it is in
Phorge master and in no release yet. So every test that lists a rule is
expected to fail everywhere else - strictly, which is what will say so the
day `stable` gains the method - and one test runs only where the method is
missing, for what phabfive says there instead.

The rules come from phorge/seed/data/herald.json, which every version is
seeded with: creating a rule needs no Conduit method, only listing one does.
"""

# python std lib
import json
import time
from pathlib import Path

# 3rd party imports
import pytest

# phabfive imports
from tests.phorge_versions import unreleased

SEEDED = json.loads(
    (Path(__file__).parents[2] / "phorge/seed/data/herald.json").read_text(
        encoding="utf-8"
    )
)

NEEDS_RULE_SEARCH = unreleased("Conduit has no herald.rule.search")


def _monogram(record):
    return record["Link"].rsplit("/", 1)[-1]


@pytest.fixture(scope="session")
def has_rule_search(conduit):
    """Whether the server lists the method, asked of the server itself."""
    return "herald.rule.search" in conduit("conduit.query")


@NEEDS_RULE_SEARCH
def test_search_lists_the_seeded_rules_in_order(phabfive):
    rules = phabfive(
        "herald", "search", "--order=created:asc", "--limit=0", json_output=True
    )

    seeded = {record["name"]: record for record in SEEDED}
    found = [rule for rule in rules if rule["Rule"]["Name"] in seeded]

    # H1 to H4 on a fresh instance, in data file order on any
    assert [rule["Rule"]["Name"] for rule in found] == list(seeded)

    for rule in found:
        record = seeded[rule["Rule"]["Name"]]

        assert rule["Rule"]["Rule Type"] == record["type"]
        assert rule["Rule"]["Content Type"] == record["content"]
        assert rule["Rule"]["Match"] == record["match"]
        assert rule["Rule"]["Repeat"] == record["repeat"]
        assert rule["Rule"]["Status"] == (
            "Disabled" if record.get("disabled") else "Active"
        )
        assert rule["Rule"]["Author"] == record.get("author", "admin")
        assert [one["Field"] for one in rule["Conditions"]] == [
            one["field"] for one in record["conditions"]
        ]
        assert [one["Action"] for one in rule["Actions"]] == [
            one["action"] for one in record["actions"]
        ]


@NEEDS_RULE_SEARCH
def test_show_names_what_a_rule_refers_to(phabfive):
    """Users, projects and other rules by name, and text left as written."""
    rules = phabfive("herald", "search", "--limit=0", json_output=True)
    by_name = {rule["Rule"]["Name"]: rule for rule in rules}

    subscribe = by_name["Subscribe the SOC to security incidents"]
    flag = by_name["Flag incidents assigned to me"]
    mail = by_name["Mail the manager about work-in-progress revisions"]

    [shown] = phabfive("herald", "show", _monogram(subscribe), json_output=True)
    assert shown == subscribe

    assert subscribe["Conditions"] == [
        {
            "Field": "maniphest.task.title",
            "Condition": "contains",
            "Value": "[incident]",
        },
        {"Field": "projects", "Condition": "any", "Value": ["#soc"]},
    ]
    assert subscribe["Actions"] == [
        {"Action": "subscribers.add", "Target": ["#soc", "@tommy.svensson"]}
    ]

    # One rule naming another reads as that rule's monogram
    assert flag["Conditions"][1] == {
        "Field": "rule",
        "Condition": "conditions",
        "Value": _monogram(subscribe),
    }
    assert flag["Actions"] == [{"Action": "flag", "Target": "4"}]

    # And an action that takes no target has none
    assert mail["Actions"][1] == {"Action": "nothing", "Target": None}


@NEEDS_RULE_SEARCH
def test_a_monogram_is_herald_show(phabfive):
    [first] = phabfive(
        "herald", "search", "--order=created:asc", "--limit=1", json_output=True
    )

    assert phabfive(_monogram(first), json_output=True) == [first]


@NEEDS_RULE_SEARCH
@pytest.mark.parametrize(
    ("argv", "names"),
    [
        (
            ["--status=disabled"],
            ["Mail the manager about work-in-progress revisions"],
        ),
        (["--rule-type=personal"], ["Flag incidents assigned to me"]),
        (["--author=viola.larsson"], ["Flag incidents assigned to me"]),
        (["--content-type=commit"], ["Audit hotfix commits to the firmware"]),
        (
            ["--rule-type=global,object", "--status=active"],
            [
                "Subscribe the SOC to security incidents",
                "Audit hotfix commits to the firmware",
            ],
        ),
    ],
)
def test_search_filters(phabfive, argv, names):
    seeded = {record["name"] for record in SEEDED}

    rules = phabfive(
        "herald", "search", "--order=created:asc", "--limit=0", *argv, json_output=True
    )

    assert [
        rule["Rule"]["Name"] for rule in rules if rule["Rule"]["Name"] in seeded
    ] == names


@NEEDS_RULE_SEARCH
def test_search_by_what_a_rule_acts_on(phabfive):
    """The rules with an action naming a project, found by the project.

    Phorge writes what a rule acts on into its search index, which the
    daemons build after the rule is saved, so a freshly seeded instance
    answers this a moment later than everything else here.
    """
    expected = [
        "Subscribe the SOC to security incidents",
        "Audit hotfix commits to the firmware",
    ]
    seeded = {record["name"] for record in SEEDED}
    deadline = time.monotonic() + 120

    while True:
        rules = phabfive(
            "herald",
            "search",
            "--affects=#soc",
            "--order=created:asc",
            "--limit=0",
            json_output=True,
        )
        names = [
            rule["Rule"]["Name"] for rule in rules if rule["Rule"]["Name"] in seeded
        ]

        if names == expected or time.monotonic() > deadline:
            break

        time.sleep(3)

    assert names == expected


@NEEDS_RULE_SEARCH
def test_a_rule_that_does_not_exist_fails_and_shows_the_rest(phabfive_raw):
    result = phabfive_raw("--format=json", "herald", "show", "H1", "H999999")

    assert result.returncode == 1
    assert [_monogram(record) for record in json.loads(result.stdout)] == ["H1"]
    assert "H999999 not found" in result.stderr


@NEEDS_RULE_SEARCH
def test_value_is_the_monograms(phabfive, phabfive_raw):
    rules = phabfive("herald", "search", "--limit=0", json_output=True)

    result = phabfive_raw("--format=value", "herald", "search", "--limit=0")

    assert result.stdout.split() == [_monogram(rule) for rule in rules]


@pytest.mark.parametrize("argv", [["herald", "search"], ["H1"]])
def test_a_server_without_the_method_is_told_so(phabfive_raw, has_rule_search, argv):
    """One line naming the method, nothing on stdout, and exit status 1."""
    if has_rule_search:
        pytest.skip("this Phorge has herald.rule.search")

    result = phabfive_raw("--format=json", *argv)

    assert result.returncode == 1
    assert result.stdout == ""
    assert "does not offer herald.rule.search" in result.stderr
    assert "Traceback" not in result.stderr
    assert len(result.stderr.strip().splitlines()) == 1
