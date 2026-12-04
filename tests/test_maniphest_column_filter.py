# -*- coding: utf-8 -*-

"""A column filter is judged on the boards a task is on, from what it costs.

Two things are pinned here.

* **Only the task's own boards.** `--column` with several `--tag`s checks
  each board searched. On a board the task is not on it has no column, so
  a negated condition - `not:in:Icebox`, `never:Done` - is true there, and the
  task was kept whatever column it sat in on its own boards. Searching ten
  boards for `not:in:Icebox` therefore dropped almost nothing.
* **No history for `in:`.** Where a task is now is in the search's own
  `columns` attachment. Only `from:`, `to:`, `been:`, `never:`, `forward`
  and `backward` need its transactions, which cost one request per task.
"""

from unittest.mock import MagicMock, patch

import pytest

from phabfive.maniphest import filters
from phabfive.maniphest.core import Maniphest
from phabfive.maniphest.filters import (
    column_patterns_need_history,
    task_matches_any_pattern,
)
from phabfive.transitions import parse_column_patterns
from tests.test_maniphest_search_constraints import (
    BACKLOG,
    _maniphest,
    _run,
    _task,
)

ALPHA = "PHID-PROJ-alpha"
BETA = "PHID-PROJ-beta"
ICEBOX = "PHID-PCOL-icebox"
ALPHA_BACKLOG = "PHID-PCOL-alpha-backlog"
BETA_BACKLOG = "PHID-PCOL-beta-backlog"

COLUMNS = {
    ALPHA: {
        ICEBOX: {"name": "Icebox", "sequence": 0},
        ALPHA_BACKLOG: {"name": "Backlog", "sequence": 1},
    },
    BETA: {BETA_BACKLOG: {"name": "Backlog", "sequence": 0}},
}


def _on(**columns):
    """A task on the boards given, in the column given on each."""
    return {
        "attachments": {
            "columns": {
                "boards": {
                    board: {"columns": [{"phid": column}]}
                    for board, column in columns.items()
                }
            }
        }
    }


def _match(task, pattern, boards=(ALPHA, BETA)):
    """`(matches, matched boards)` for one task, with no history fetched."""
    matches, _, matched = task_matches_any_pattern(
        None,
        task,
        "PHID-TASK-1",
        parse_column_patterns(pattern),
        list(boards),
        None,
        transactions={"columns": []},
    )

    return matches, matched


@pytest.fixture
def _columns(monkeypatch):
    """Column names per board, as project.column.search would answer."""
    monkeypatch.setattr(filters, "get_column_info", lambda phab, board: COLUMNS[board])


@pytest.mark.usefixtures("_columns")
class TestOnlyTheTasksOwnBoards:
    def test_a_task_in_the_excluded_column_is_dropped(self):
        """It used to match on Beta, a board it is not on."""
        assert _match(_on(**{ALPHA: ICEBOX}), "not:in:Icebox") == (False, set())

    def test_a_task_elsewhere_on_one_of_its_boards_is_kept_for_that_board(self):
        task = _on(**{ALPHA: ICEBOX, BETA: BETA_BACKLOG})

        assert _match(task, "not:in:Icebox") == (True, {BETA})

    def test_a_task_outside_the_column_matches_its_own_board_only(self):
        assert _match(_on(**{ALPHA: ALPHA_BACKLOG}), "not:in:Icebox") == (
            True,
            {ALPHA},
        )

    def test_a_task_on_none_of_the_boards_searched_does_not_match(self):
        """Reached through a subproject or milestone, say: no column to judge."""
        assert _match(_on(), "not:in:Icebox") == (False, set())

    def test_a_positive_condition_is_unchanged(self):
        """`in:` never matched on a board without the task, so nothing moves."""
        task = _on(**{ALPHA: ICEBOX, BETA: BETA_BACKLOG})

        assert _match(task, "in:Icebox") == (True, {ALPHA})
        assert _match(task, "in:Backlog") == (True, {BETA})


@pytest.mark.usefixtures("_columns")
class TestNoHistoryForInConditions:
    @pytest.mark.parametrize(
        "pattern, needed",
        [
            ("in:Icebox", False),
            ("not:in:Icebox", False),
            ("in:Backlog,not:in:Icebox", False),
            ("in:Backlog+not:in:Icebox", False),
            ("been:Icebox", True),
            ("never:Icebox", True),
            ("from:Icebox", True),
            ("to:Icebox", True),
            ("forward", True),
            ("not:backward", True),
            ("in:Backlog+been:Icebox", True),
        ],
    )
    def test_which_patterns_need_history(self, pattern, needed):
        assert column_patterns_need_history(parse_column_patterns(pattern)) is needed

    def test_no_patterns_need_no_history(self):
        assert column_patterns_need_history(None) is False
        assert column_patterns_need_history([]) is False

    def test_the_matcher_fetches_nothing_for_in(self):
        with patch.object(filters, "fetch_task_transactions") as fetch:
            matches, _, _ = task_matches_any_pattern(
                MagicMock(),
                _on(**{ALPHA: ALPHA_BACKLOG}),
                "PHID-TASK-1",
                parse_column_patterns("not:in:Icebox"),
                [ALPHA],
                None,
            )

        assert matches is True
        fetch.assert_not_called()

    def test_the_matcher_still_fetches_for_history(self):
        with patch.object(filters, "fetch_task_transactions", return_value=[]) as fetch:
            task_matches_any_pattern(
                MagicMock(),
                _on(**{ALPHA: ALPHA_BACKLOG}),
                "PHID-TASK-1",
                parse_column_patterns("been:Icebox"),
                [ALPHA],
                None,
            )

        fetch.assert_called_once()


@patch("phabfive.maniphest.core.Phabfive.__init__", return_value=None)
class TestTheSearchFetchesNoHistoryForIn:
    def test_not_in_fetches_no_transactions(self, mock_init):
        maniphest = _maniphest([_task(1, column=BACKLOG)])

        kept = _run(
            maniphest, tag="proj", column_patterns=parse_column_patterns("not:in:Done")
        )

        assert kept == [1]
        maniphest._fetch_all_transactions.assert_not_called()

    def test_history_is_still_fetched_when_shown(self, mock_init):
        maniphest = _maniphest([_task(1, column=BACKLOG)])

        _run(
            maniphest,
            tag="proj",
            column_patterns=parse_column_patterns("in:Backlog"),
            show_history=True,
        )

        maniphest._fetch_all_transactions.assert_called_once()

    def test_a_history_condition_still_fetches(self, mock_init):
        maniphest = _maniphest([_task(1, column=BACKLOG)])

        _run(maniphest, tag="proj", column_patterns=parse_column_patterns("never:Done"))

        maniphest._fetch_all_transactions.assert_called_once()


@patch("phabfive.maniphest.core.Phabfive.__init__", return_value=None)
class TestTheQueryRecordsTheFilter:
    """`Metadata.Query` says a column filter ran, so `MatchedBoards` can be read."""

    def _query(self, maniphest, **kwargs):
        with patch.object(Maniphest, "_build_task_display_data") as build:
            maniphest.task_search(show_metadata=True, **kwargs)

        return build.call_args[1]["search_params"]

    def test_the_column_filter_is_in_the_query(self, mock_init):
        maniphest = _maniphest([_task(1, column=BACKLOG)])

        query = self._query(
            maniphest,
            tag="proj",
            column_patterns=parse_column_patterns("not:in:Icebox"),
        )

        assert query["column"] == "not:in:Icebox"

    def test_no_filter_no_key(self, mock_init):
        maniphest = _maniphest([_task(1, column=BACKLOG)])

        query = self._query(maniphest, tag="proj")

        assert "column" not in query
        assert "priority" not in query
        assert "status" not in query


@patch("phabfive.maniphest.core.Phabfive.__init__", return_value=None)
class TestABoardsColumnsAreFetchedOncePerSearch:
    """A board's columns cost one request per search, not one per task on it."""

    def test_three_tasks_on_one_board_ask_for_its_columns_once(self, mock_init):
        maniphest = _maniphest([_task(n, column=BACKLOG) for n in (1, 2, 3)])

        kept = _run(
            maniphest, tag="proj", column_patterns=parse_column_patterns("not:in:Done")
        )

        assert sorted(kept) == [1, 2, 3]
        assert maniphest.phab.project.column.search.call_count == 1


def test_matched_boards_are_in_alphabetical_order():
    """The same search answers the same way every time."""
    from phabfive.maniphest.formatters import build_metadata_section

    names = {"PHID-PROJ-b": "zulu", "PHID-PROJ-a": "Alpha-Docs"}
    metadata = build_metadata_section(
        1, {1: {"PHID-PROJ-b", "PHID-PROJ-a"}}, {}, {}, names
    )

    assert metadata["MatchedBoards"] == ["Alpha-Docs", "zulu"]
