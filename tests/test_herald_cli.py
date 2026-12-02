# -*- coding: utf-8 -*-

"""Tests for `phabfive herald search` and `phabfive herald show`.

The command runs against a real Herald app over a faked client, the one
tests/test_herald.py builds, so what is asserted here is what a person
would see: the constraints a flag turns into, the records on stdout, and
the one line a server that cannot list rules is answered with.
"""

import json
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from phabfive.cli import app, preprocess_monograms
from phabfive.core import Phabfive
from phabfive.exceptions import PhabfiveAPIException
from phabfive.herald.core import BROKEN_RULE_SEARCH, NO_RULE_SEARCH
from tests.test_herald import ADMIN, SOC, TOMMY, VIOLA, _herald

runner = CliRunner()


@pytest.fixture(autouse=True)
def restore_output_format():
    """`--format` sets a class-level default; put it back after the test."""
    original = Phabfive._output_format
    try:
        yield
    finally:
        Phabfive._output_format = original


def _run(herald, *argv):
    with patch("phabfive.cli.herald._get_herald_app", return_value=herald):
        return runner.invoke(app, list(argv))


def _constraints(herald):
    return herald.phab.herald.rule.search.call_args.kwargs["constraints"]


def _monograms(result):
    return [record["Link"].rsplit("/", 1)[-1] for record in json.loads(result.stdout)]


class TestSearch:
    def test_a_bare_search_lists_every_rule(self):
        """Disabled ones included: a listing that hid them is a poor audit."""
        herald = _herald()

        result = _run(herald, "--format=json", "herald", "search")

        assert result.exit_code == 0
        assert _constraints(herald) == {}
        assert _monograms(result) == ["H4", "H3", "H2", "H1"]

    def test_a_record_is_published_link_first(self):
        result = _run(_herald(), "--format=json", "herald", "search")

        [record] = [
            one
            for one in json.loads(result.stdout)
            if one["Link"] == "https://phorge.example.com/H3"
        ]

        assert list(record) == ["Link", "Rule", "Conditions", "Actions"]
        assert record["Rule"]["Status"] == "Disabled"
        assert record["Actions"] == [
            {"Action": "email.other", "Target": ["@mikael.wallin"]},
            {"Action": "nothing", "Target": None},
        ]

    def test_each_flag_is_a_constraint(self):
        herald = _herald()
        herald.phab.phid.lookup.return_value = {"#soc": {"phid": SOC}}

        result = _run(
            herald,
            "herald",
            "search",
            "--status=active",
            "--rule-type=global,object",
            "--rule-type=personal",
            "--content-type=commit",
            "--affects=#soc",
            f"--affects={TOMMY}",
            "--ids=H1,2",
            "--phids=PHID-HRUL-a",
        )

        assert result.exit_code == 0
        assert _constraints(herald) == {
            "ids": [1, 2],
            "phids": ["PHID-HRUL-a"],
            "ruleTypes": ["global", "object", "personal"],
            "contentTypes": ["commit"],
            "active": True,
            "affectedPHIDs": [SOC, TOMMY],
        }

    def test_authors_are_resolved_to_phids(self):
        herald = _herald()
        herald.phab.user.whoami.return_value = {"phid": ADMIN, "userName": "admin"}
        herald.phab.user.search.return_value = {
            "data": [{"phid": VIOLA, "fields": {"username": "viola.larsson"}}]
        }

        result = _run(herald, "herald", "search", "--author=@me,viola.larsson")

        assert result.exit_code == 0
        assert _constraints(herald) == {"authorPHIDs": [ADMIN, VIOLA]}

    def test_the_limit_and_the_order_reach_the_server(self):
        herald = _herald()

        _run(herald, "herald", "search", "--order=created:asc", "--limit=2")

        kwargs = herald.phab.herald.rule.search.call_args.kwargs
        assert (kwargs["order"], kwargs["limit"]) == ("oldest", 2)

    def test_limit_zero_is_every_rule(self):
        herald = _herald()

        _run(herald, "herald", "search", "--limit=0")

        assert "limit" not in herald.phab.herald.rule.search.call_args.kwargs

    def test_value_is_the_monograms(self):
        result = _run(
            _herald(), "--format=value", "herald", "search", "--order=created:asc"
        )

        assert result.stdout == "H1\nH2\nH3\nH4\n"

    def test_a_table_has_one_row_per_rule(self):
        result = _run(_herald(), "--format=table", "herald", "search")

        lines = result.stdout.strip().splitlines()

        assert len(lines) == 5
        assert lines[0].split()[:2] == ["Name", "Status"]
        assert "subscribers.add" in result.stdout

    @pytest.mark.parametrize(
        ("output_format", "stdout"), [("json", "[]\n"), ("yaml", "[]\n"), ("jsonl", "")]
    )
    def test_nothing_found_is_an_empty_document(self, output_format, stdout):
        result = _run(_herald([]), f"--format={output_format}", "herald", "search")

        assert result.exit_code == 0
        assert result.stdout == stdout
        assert "No Herald rules found" in result.stderr

    @pytest.mark.parametrize(
        ("argv", "message"),
        [
            (["--rule-type=bogus"], "Unknown Herald rule type 'bogus'"),
            (["--status=inactive"], "Unknown Herald rule status 'inactive'"),
            (["--ids=T5"], "Invalid Herald rule ID 'T5'"),
            (["--order=name"], "Invalid order 'name'"),
        ],
    )
    def test_a_bad_value_is_refused_before_any_search(self, argv, message):
        herald = _herald()

        result = _run(herald, "herald", "search", *argv)

        assert result.exit_code == 1
        assert message in result.stderr
        assert result.stdout == ""
        herald.phab.herald.rule.search.assert_not_called()

    def test_an_object_that_does_not_exist_is_named(self):
        herald = _herald()
        herald.phab.phid.lookup.return_value = {}

        result = _run(herald, "herald", "search", "--affects=nosuch")

        assert result.exit_code == 1
        assert "No such object for --affects: nosuch" in result.stderr
        herald.phab.herald.rule.search.assert_not_called()


class TestShow:
    def test_rules_in_the_order_asked_for(self):
        herald = _herald()

        result = _run(herald, "--format=json", "herald", "show", "H3,H1")

        assert result.exit_code == 0
        assert _constraints(herald) == {"ids": [3, 1]}
        assert _monograms(result) == ["H3", "H1"]

    def test_a_missing_rule_fails_and_shows_the_rest(self):
        herald = _herald(_herald().phab.herald.rule.search.return_value["data"][:1])

        result = _run(herald, "--format=json", "herald", "show", "H1", "H99")

        assert result.exit_code == 1
        assert _monograms(result) == ["H1"]

    def test_no_rule_found_prints_nothing(self):
        """None is a failure, and `[]` for it would look like an answer."""
        result = _run(_herald([]), "--format=json", "herald", "show", "H99")

        assert result.exit_code == 1
        assert result.stdout == ""

    @pytest.mark.parametrize("rule_id", ["T1", "1", "H", "h1"])
    def test_anything_but_a_rule_monogram_is_refused(self, rule_id):
        herald = _herald()

        result = _run(herald, "herald", "show", rule_id)

        assert result.exit_code == 1
        assert f"Invalid Herald rule ID '{rule_id}'" in result.stderr
        herald.phab.herald.rule.search.assert_not_called()


class TestAServerThatCannotListRules:
    @pytest.mark.parametrize("argv", [["search"], ["show", "H1"]])
    def test_without_the_method_it_says_so_in_one_line(self, argv):
        herald = _herald(methods=("conduit.query", "maniphest.search"))

        result = _run(herald, "--format=json", "herald", *argv)

        assert result.exit_code == 1
        assert result.stderr == f"ERROR: {NO_RULE_SEARCH}\n"
        assert result.stdout == ""
        herald.phab.herald.rule.search.assert_not_called()

    def test_it_is_said_before_a_username_is_looked_up(self):
        herald = _herald(methods=("conduit.query",))

        result = _run(herald, "herald", "search", "--author=nobody")

        assert NO_RULE_SEARCH in result.stderr
        herald.phab.user.search.assert_not_called()

    @pytest.mark.parametrize("argv", [["search"], ["show", "H1"]])
    def test_with_the_method_as_it_first_landed(self, argv):
        herald = _herald()
        herald.phab.herald.rule.search.side_effect = PhabfiveAPIException(
            "ERR-CONDUIT-CORE", "Unable to resolve method 'loadConditions'."
        )

        result = _run(herald, "herald", *argv)

        assert result.exit_code == 1
        assert result.stderr == f"ERROR: {BROKEN_RULE_SEARCH}\n"


class TestMonogram:
    def test_a_rule_monogram_is_herald_show(self):
        assert preprocess_monograms(["phabfive", "H12"]) == [
            "phabfive",
            "herald",
            "show",
            "H12",
        ]

    def test_several_are_shown_together(self):
        assert preprocess_monograms(["phabfive", "--format=json", "H1", "H2"]) == [
            "phabfive",
            "--format=json",
            "herald",
            "show",
            "H1",
            "H2",
        ]

    def test_text_after_one_is_not_a_comment(self):
        """A rule takes no comment over Conduit, so there is no shortcut."""
        assert preprocess_monograms(["phabfive", "H1", "hello"]) == [
            "phabfive",
            "herald",
            "show",
            "H1",
            "hello",
        ]

    def test_editing_one_is_no_such_command(self):
        """As for a credential or a repository: Phorge has no method for it."""
        assert preprocess_monograms(["phabfive", "edit", "H1"]) == [
            "phabfive",
            "herald",
            "edit",
            "H1",
        ]

        result = runner.invoke(app, ["herald", "edit", "H1"])

        assert result.exit_code == 2
        assert "No such command 'edit'" in result.output + result.stderr

    def test_a_rule_is_not_a_spec_reference(self):
        """H is a shortcut, and not yet a name any spec key takes."""
        from phabfive.spec.references import is_monogram

        assert not is_monogram("H12")
        assert is_monogram("T12")
