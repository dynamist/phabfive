# -*- coding: utf-8 -*-

"""Tests for the Herald app: the record, the constraints and old servers.

`herald.rule.search` is the only Herald method Conduit has, and Phorge
gained it in November 2026. So the app is read-only, and everything it does
is behind a check that the server has the method at all.

The items below are what a Phorge built from master answered for the four
rules phorge/seed/data/herald.json creates, PHIDs included. They are kept
as that server sent them because the shape is the thing under test: the two
flags arrive as the strings "0" and "1", a condition's value is text, one
PHID or a list of them, and an action's target may be null.
"""

from unittest.mock import MagicMock

import pytest

from phabfive.exceptions import (
    PhabfiveAPIException,
    PhabfiveConfigException,
    PhabfiveDataException,
    PhabfiveInputException,
    PhabfiveNotFoundException,
    PhabfiveUnsupportedException,
)
from phabfive.herald import Herald
from phabfive.herald.core import (
    BROKEN_RULE_SEARCH,
    NO_RULE_SEARCH,
    build_herald_search_constraints,
    herald_id_list,
)
from phabfive.herald.formatters import build_herald_display_data, rule_phids

ADMIN = "PHID-USER-7p26ihkbuhjjgza3k6wd"
VIOLA = "PHID-USER-3qfjn56sx3xwnqd5qrcy"
TOMMY = "PHID-USER-k6rekc4ygbttlz3tvbxx"
MIKAEL = "PHID-USER-4etqjspgdah7jonq2vly"
SOC = "PHID-PROJ-vqskc3eatbg3y6u6okzz"
H1 = "PHID-HRUL-x25rioiuilubzk26dwb5"


def _rule(id_, phid, name, **fields):
    return {
        "id": id_,
        "type": "HRUL",
        "phid": phid,
        "fields": {
            "ruleName": name,
            "isDisabled": "0",
            "ruleType": "global",
            "contentType": "HeraldManiphestTaskAdapter",
            "authorPHID": ADMIN,
            "conditionMatchAll": "1",
            "actionRepetitionPolicy": "every",
            "dateCreated": 1796209304,
            "dateModified": 1796209304,
            "policy": {"view": "users", "edit": "admin"},
            **fields,
        },
        "attachments": {},
    }


def _rules():
    return [
        _rule(
            1,
            H1,
            "Subscribe the SOC to security incidents",
            actionRepetitionPolicy="first",
            conditions=[
                {
                    "field": "maniphest.task.title",
                    "condition": "contains",
                    "value": "[incident]",
                },
                {"field": "projects", "condition": "any", "value": [SOC]},
            ],
            actions=[{"action": "subscribers.add", "target": [SOC, TOMMY]}],
        ),
        _rule(
            2,
            "PHID-HRUL-mm5uso6bii36ltqp3i7s",
            "Flag incidents assigned to me",
            ruleType="personal",
            authorPHID=VIOLA,
            conditions=[
                {
                    "field": "maniphest.task.assignee",
                    "condition": "isany",
                    "value": [VIOLA],
                },
                {"field": "rule", "condition": "conditions", "value": H1},
            ],
            actions=[{"action": "flag", "target": "4"}],
        ),
        _rule(
            3,
            "PHID-HRUL-sslll6tzl5vewksubmrk",
            "Mail the manager about work-in-progress revisions",
            isDisabled="1",
            contentType="differential",
            conditionMatchAll="0",
            conditions=[
                {
                    "field": "differential.revision.title",
                    "condition": "regexp",
                    "value": "@^(WIP|DRAFT)\\b@i",
                }
            ],
            actions=[
                {"action": "email.other", "target": [MIKAEL]},
                {"action": "nothing", "target": None},
            ],
        ),
        _rule(
            4,
            "PHID-HRUL-6tmfwv5ffiv2l2bcjixx",
            "Audit hotfix commits to the firmware",
            ruleType="object",
            contentType="commit",
            conditions=[
                {
                    "field": "diffusion.commit.message",
                    "condition": "contains",
                    "value": "[hotfix]",
                }
            ],
            actions=[{"action": "diffusion.auditors.add", "target": [SOC]}],
        ),
    ]


#: What phid.query answers for the objects the four rules name
HANDLES = {
    ADMIN: {"type": "USER", "name": "admin", "uri": "https://x/p/admin/"},
    VIOLA: {"type": "USER", "name": "viola.larsson", "uri": "https://x/p/viola/"},
    TOMMY: {"type": "USER", "name": "tommy.svensson", "uri": "https://x/p/tommy/"},
    MIKAEL: {"type": "USER", "name": "mikael.wallin", "uri": "https://x/p/mikael/"},
    SOC: {"type": "PROJ", "name": "SOC", "uri": "https://x/tag/soc/"},
    H1: {"type": "HRUL", "name": "H1", "uri": "https://x/H1"},
}


def _herald(items=None, methods=("conduit.query", "herald.rule.search")):
    """A Herald app over a faked client that has the given Conduit methods."""
    herald = Herald.__new__(Herald)
    herald.url = "https://phorge.example.com"
    herald.phab = MagicMock()
    herald.phab.conduit.query.return_value = {method: {} for method in methods}
    herald.phab.herald.rule.search.return_value = {
        "data": _rules() if items is None else items,
        "cursor": {"after": None},
    }
    herald.phab.phid.query.side_effect = lambda phids: {
        phid: HANDLES[phid] for phid in phids if phid in HANDLES
    }

    return herald


def _by_monogram(records):
    return {record["_monogram"]: record for record in records}


class TestRecordShape:
    def test_a_rule_is_one_nested_record(self):
        record = _by_monogram(_herald().search()["rules"])["H1"]

        assert record == {
            "_url": "https://phorge.example.com/H1",
            "_link": "https://phorge.example.com/H1",
            "_monogram": "H1",
            "Rule": {
                "Name": "Subscribe the SOC to security incidents",
                "Status": "Active",
                "Rule Type": "global",
                "Content Type": "HeraldManiphestTaskAdapter",
                "Author": "admin",
                "Match": "all",
                "Repeat": "first",
                "Created": record["Rule"]["Created"],
                "Modified": record["Rule"]["Modified"],
            },
            "Conditions": [
                {
                    "Field": "maniphest.task.title",
                    "Condition": "contains",
                    "Value": "[incident]",
                },
                {"Field": "projects", "Condition": "any", "Value": ["#soc"]},
            ],
            "Actions": [
                {
                    "Action": "subscribers.add",
                    "Target": ["#soc", "@tommy.svensson"],
                }
            ],
        }
        assert record["Rule"]["Created"].startswith("2026-")

    def test_the_flags_are_read_as_what_they_say(self):
        """ "0" is a true value in Python, and it is how the server says no."""
        records = _by_monogram(_herald().search()["rules"])

        assert records["H1"]["Rule"]["Status"] == "Active"
        assert records["H3"]["Rule"]["Status"] == "Disabled"
        assert records["H1"]["Rule"]["Match"] == "all"
        assert records["H3"]["Rule"]["Match"] == "any"

    @pytest.mark.parametrize(
        ("disabled", "status"),
        [
            ("1", "Disabled"),
            ("0", "Active"),
            (1, "Disabled"),
            (0, "Active"),
            (True, "Disabled"),
            (False, "Active"),
            (None, "Active"),
        ],
    )
    def test_a_flag_in_any_spelling(self, disabled, status):
        [record] = build_herald_display_data(
            "https://x",
            lambda url, text: url,
            [_rule(9, "PHID-HRUL-9", "r", isDisabled=disabled)],
        )

        assert record["Rule"]["Status"] == status

    def test_every_rule_carries_the_same_keys(self):
        records = _herald().search()["rules"]

        assert {tuple(record) for record in records} == {
            ("_url", "_link", "_monogram", "Rule", "Conditions", "Actions")
        }
        assert len({tuple(record["Rule"]) for record in records}) == 1

    def test_show_and_search_answer_with_the_same_record(self):
        herald = _herald()

        shown = herald.show([1, 2, 3, 4])["rules"]

        assert _by_monogram(shown) == _by_monogram(herald.search()["rules"])


class TestWhatARuleNamesIsNamed:
    def test_a_value_keeps_its_shape(self):
        records = _by_monogram(_herald().search()["rules"])

        # One PHID, where the list above it is several
        assert records["H2"]["Conditions"] == [
            {
                "Field": "maniphest.task.assignee",
                "Condition": "isany",
                "Value": ["@viola.larsson"],
            },
            {"Field": "rule", "Condition": "conditions", "Value": "H1"},
        ]
        # Text that is not a PHID is left exactly as it was written
        assert records["H2"]["Actions"] == [{"Action": "flag", "Target": "4"}]
        assert records["H3"]["Conditions"][0]["Value"] == "@^(WIP|DRAFT)\\b@i"
        # And an action that takes no target has none, rather than an
        # empty string that would read as one
        assert records["H3"]["Actions"][1] == {"Action": "nothing", "Target": None}

    def test_an_author_is_a_bare_username(self):
        records = _by_monogram(_herald().search()["rules"])

        assert records["H2"]["Rule"]["Author"] == "viola.larsson"

    def test_everything_is_named_in_one_lookup(self):
        herald = _herald()

        herald.search()

        herald.phab.phid.query.assert_called_once_with(
            phids=sorted([ADMIN, VIOLA, TOMMY, MIKAEL, SOC, H1])
        )

    def test_a_failed_lookup_leaves_the_phids(self):
        herald = _herald()
        herald.phab.phid.query.side_effect = PhabfiveAPIException("ERR", "nope")

        record = _by_monogram(herald.search()["rules"])["H1"]

        assert record["Rule"]["Author"] == ADMIN
        assert record["Actions"][0]["Target"] == [SOC, TOMMY]

    def test_what_nobody_could_name_stays_a_phid(self):
        """An object the viewer may not see, or one destroyed since."""
        gone = "PHID-PROJ-gonegonegonegonegone"
        rule = _rule(
            7,
            "PHID-HRUL-7",
            "r",
            conditions=[],
            actions=[{"action": "projects.add", "target": [SOC, gone]}],
        )

        [record] = _herald([rule]).search()["rules"]

        assert record["Actions"][0]["Target"] == ["#soc", gone]

    def test_a_mapping_is_walked_too(self):
        """A field an extension adds may store one, keyed by PHID or not."""
        rule = _rule(
            8,
            "PHID-HRUL-8",
            "r",
            conditions=[
                {
                    "field": "custom",
                    "condition": "is",
                    "value": {SOC: "x", "who": [TOMMY]},
                }
            ],
            actions=[],
        )

        assert rule_phids([rule]) == sorted([ADMIN, SOC, TOMMY])

        [record] = _herald([rule]).search()["rules"]

        assert record["Conditions"][0]["Value"] == {
            "#soc": "x",
            "who": ["@tommy.svensson"],
        }

    def test_a_rule_with_nothing_in_it(self):
        rule = _rule(5, "PHID-HRUL-5", "r")

        [record] = _herald([rule]).search()["rules"]

        assert record["Conditions"] == []
        assert record["Actions"] == []


class TestConstraints:
    def test_nothing_asked_is_no_constraint(self):
        assert build_herald_search_constraints() == {}

    def test_each_filter_is_its_own_constraint(self):
        assert build_herald_search_constraints(
            author_phids=[ADMIN],
            ids="H1,2",
            phids=[H1],
            rule_types="global,object",
            content_types=["commit"],
            affected_phids=[SOC],
        ) == {
            "authorPHIDs": [ADMIN],
            "ids": [1, 2],
            "phids": [H1],
            "ruleTypes": ["global", "object"],
            "contentTypes": ["commit"],
            "affectedPHIDs": [SOC],
        }

    @pytest.mark.parametrize(
        ("status", "constraints"),
        [
            ("active", {"active": True}),
            ("disabled", {"disabled": True}),
            ("any", {}),
            (None, {}),
        ],
    )
    def test_a_status_is_one_of_two_constraints(self, status, constraints):
        """They are two three-state filters upstream, not two values of one."""
        assert build_herald_search_constraints(status=status) == constraints

    def test_an_unknown_status_is_refused(self):
        with pytest.raises(PhabfiveInputException, match="active, disabled, any"):
            build_herald_search_constraints(status="inactive")

    def test_an_unknown_rule_type_is_refused(self):
        """The server answers one with no rules, which reads like there are none."""
        with pytest.raises(PhabfiveInputException, match="'bogus'.*global, personal"):
            build_herald_search_constraints(rule_types=["global", "bogus"])

    def test_a_content_type_is_passed_through(self):
        """An extension adds its own, so there is no list to check against."""
        assert build_herald_search_constraints(content_types="MyCustomAdapter") == {
            "contentTypes": ["MyCustomAdapter"]
        }

    @pytest.mark.parametrize(
        ("value", "ids"),
        [("H12,H13", [12, 13]), (["H12", 13], [12, 13]), ("h7", [7]), (5, [5])],
    )
    def test_rule_ids_however_they_are_written(self, value, ids):
        assert herald_id_list(value) == ids

    def test_another_monogram_is_not_a_rule(self):
        with pytest.raises(PhabfiveInputException, match="'T45'.*H123"):
            herald_id_list("T45")


class TestSearch:
    def test_every_rule_newest_first_by_default(self):
        herald = _herald()

        herald.search()

        herald.phab.herald.rule.search.assert_called_once_with(
            queryKey="all", constraints={}, order="newest"
        )

    def test_the_order_and_the_limit_are_the_servers(self):
        herald = _herald()

        herald.search(constraints={"active": True}, limit=2, order="created:asc")

        herald.phab.herald.rule.search.assert_called_once_with(
            queryKey="all", constraints={"active": True}, order="oldest", limit=2
        )

    def test_results_come_back_in_the_order_asked_for(self):
        herald = _herald()

        ascending = herald.search(order="created:asc")["rules"]
        descending = herald.search(order="created")["rules"]

        assert [r["_monogram"] for r in ascending] == ["H1", "H2", "H3", "H4"]
        assert [r["_monogram"] for r in descending] == ["H4", "H3", "H2", "H1"]

    def test_a_bad_order_fails_before_anything_is_asked(self):
        herald = _herald()

        with pytest.raises(PhabfiveConfigException, match="Valid fields: created"):
            herald.search(order="name")

        herald.phab.conduit.query.assert_not_called()
        herald.phab.herald.rule.search.assert_not_called()

    def test_every_page_is_read(self):
        herald = _herald()
        first, second = _rules()[:2], _rules()[2:]
        herald.phab.herald.rule.search.side_effect = [
            {"data": first, "cursor": {"after": "2"}},
            {"data": second, "cursor": {"after": None}},
        ]

        assert len(herald.search()["rules"]) == 4
        assert herald.phab.herald.rule.search.call_args.kwargs["after"] == "2"


class TestShow:
    def test_rules_come_back_in_the_order_asked_for(self):
        herald = _herald()

        result = herald.show([3, 1])

        herald.phab.herald.rule.search.assert_called_once_with(
            queryKey="all", constraints={"ids": [3, 1]}
        )
        assert [r["_monogram"] for r in result["rules"]] == ["H3", "H1"]
        assert result["missing_ids"] == []

    def test_a_missing_rule_is_reported_and_the_rest_shown(self, caplog):
        herald = _herald(_rules()[:1])

        result = herald.show([1, 99])

        assert [r["_monogram"] for r in result["rules"]] == ["H1"]
        assert result["missing_ids"] == [99]
        assert "Herald rule H99 not found" in caplog.text

    def test_nothing_found_is_none(self, caplog):
        herald = _herald([])

        assert herald.show([99]) is None
        assert "Herald rule H99 not found" in caplog.text


class TestAServerWithoutTheMethod:
    """Phabricator, and every Phorge release through 2026.27."""

    def test_a_search_is_refused_by_name(self):
        herald = _herald(methods=("conduit.query", "maniphest.search"))

        with pytest.raises(PhabfiveUnsupportedException) as error:
            herald.search()

        assert str(error.value) == NO_RULE_SEARCH
        assert "herald.rule.search" in NO_RULE_SEARCH

    def test_the_method_is_never_called(self):
        """The client would route it to `rule.search`, and report that."""
        herald = _herald(methods=("conduit.query",))

        with pytest.raises(PhabfiveUnsupportedException):
            herald.show([1])

        herald.phab.herald.rule.search.assert_not_called()

    def test_it_is_an_error_every_command_already_answers(self):
        assert issubclass(PhabfiveUnsupportedException, PhabfiveDataException)

    def test_the_method_list_is_read_once(self):
        herald = _herald()

        herald.search()
        herald.show([1])
        herald.require_rule_search()

        herald.phab.conduit.query.assert_called_once()


class TestAServerWithTheMethodAsItFirstLanded:
    """Phorge master between 2026-11-12 and 2026-11-23.

    It lists the method, so asking whether it is there says yes, and then
    fails on the first rule it finds: the method read a rule's conditions
    through an accessor that had been removed a month before.
    """

    def test_the_failure_is_explained(self):
        herald = _herald()
        herald.phab.herald.rule.search.side_effect = PhabfiveAPIException(
            "ERR-CONDUIT-CORE", "Unable to resolve method 'loadConditions'."
        )

        with pytest.raises(PhabfiveUnsupportedException) as error:
            herald.search()

        assert str(error.value) == BROKEN_RULE_SEARCH
        assert isinstance(error.value.__cause__, PhabfiveAPIException)

    def test_any_other_failure_is_reported_as_it_is(self):
        herald = _herald()
        herald.phab.herald.rule.search.side_effect = PhabfiveAPIException(
            "ERR-INVALID-AUTH", "API token is not valid."
        )

        with pytest.raises(PhabfiveAPIException, match="ERR-INVALID-AUTH"):
            herald.search()


class TestResolveAffected:
    def test_names_are_looked_up_once_and_phids_pass_through(self):
        herald = _herald()
        herald.phab.phid.lookup.return_value = {
            "#soc": {"phid": SOC},
            "@tommy.svensson": {"phid": TOMMY},
        }

        phids = herald.resolve_affected(["#soc", MIKAEL, "@tommy.svensson"])

        assert phids == [SOC, MIKAEL, TOMMY]
        herald.phab.phid.lookup.assert_called_once_with(
            names=["#soc", "@tommy.svensson"]
        )

    def test_only_phids_need_no_lookup(self):
        herald = _herald()

        assert herald.resolve_affected([SOC]) == [SOC]
        herald.phab.phid.lookup.assert_not_called()

    def test_nothing_asked_is_nothing(self):
        assert _herald().resolve_affected(None) == []

    def test_every_unknown_name_is_named(self):
        herald = _herald()
        herald.phab.phid.lookup.return_value = {"#soc": {"phid": SOC}}

        with pytest.raises(PhabfiveNotFoundException, match="nosuch, @nobody"):
            herald.resolve_affected(["nosuch", "#soc", "@nobody"])
