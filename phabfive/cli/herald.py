# -*- coding: utf-8 -*-
"""Herald commands for phabfive CLI."""

import re
from typing import List, Optional

import typer

from phabfive.cli.agents import AgentFooterGroup
from phabfive.cli.completers import complete_user_list_filter
from phabfive.cli.output import (
    _get_output_format,
    _setup_output_options,
)
from phabfive.constants import (
    HERALD_MONOGRAM,
    HERALD_ORDER_DEFAULT,
    HERALD_ORDER_DIRECTIONS,
    HERALD_ORDER_FIELDS,
    HERALD_RULE_TYPES,
    HERALD_STATUS_ANY,
    HERALD_STATUS_CHOICES,
)
from phabfive.exceptions import PhabfiveConfigException, PhabfiveDataException
from phabfive.options import split_list_option
from phabfive.ordering import complete_order_value

herald_app = typer.Typer(
    cls=AgentFooterGroup, help="The herald app", no_args_is_help=True
)


def complete_herald_order(incomplete: str) -> List[str]:
    """Complete `herald search --order`: fields first, directions after ":"."""
    return complete_order_value(
        incomplete, HERALD_ORDER_FIELDS, HERALD_ORDER_DIRECTIONS
    )


def complete_herald_status(incomplete: str) -> List[str]:
    """Complete `herald search --status`."""
    return [status for status in HERALD_STATUS_CHOICES if status.startswith(incomplete)]


def complete_herald_rule_type(incomplete: str) -> List[str]:
    """Complete `herald search --rule-type`: the three kinds of rule."""
    return [kind for kind in HERALD_RULE_TYPES if kind.startswith(incomplete)]


def _get_herald_app():
    """Get Herald app instance with config error handling."""
    from phabfive.cli.apps import get_app
    from phabfive.herald import Herald

    return get_app(Herald)


@herald_app.command()
def search(
    ctx: typer.Context,
    author: Optional[List[str]] = typer.Option(
        None,
        "--author",
        help="Rules any of these users wrote (@user, @me or user PHID; "
        "repeatable, or comma-separated)",
        autocompletion=complete_user_list_filter,
    ),
    rule_type: Optional[List[str]] = typer.Option(
        None,
        "--rule-type",
        help="Rules of any of these types: "
        + ", ".join(HERALD_RULE_TYPES)
        + " (repeatable, or comma-separated; default: all)",
        autocompletion=complete_herald_rule_type,
    ),
    content_type: Optional[List[str]] = typer.Option(
        None,
        "--content-type",
        help="Rules that apply to any of these, spelled as a rule's Content "
        "Type reads, e.g. commit or differential (repeatable, or "
        "comma-separated)",
    ),
    status: Optional[str] = typer.Option(
        None,
        "--status",
        help="Which rules by status: active (the ones that run), disabled, "
        f"or any  [default: {HERALD_STATUS_ANY}]",
        autocompletion=complete_herald_status,
    ),
    affects: Optional[List[str]] = typer.Option(
        None,
        "--affects",
        help="Rules with an action that names any of these objects: #project, "
        "@user, a monogram or a PHID (repeatable, or comma-separated)",
    ),
    ids: Optional[List[str]] = typer.Option(
        None,
        "--ids",
        help="Only these rules (H123 or 123), with every other filter still "
        "applied (repeatable, or comma-separated)",
    ),
    phids: Optional[List[str]] = typer.Option(
        None,
        "--phids",
        help="Only these rule PHIDs, with every other filter still applied "
        "(repeatable, or comma-separated)",
    ),
    limit: int = typer.Option(
        100, "--limit", "-l", help="Maximum results to return, 0 for all"
    ),
    order: Optional[str] = typer.Option(
        None,
        "--order",
        "-o",
        help="Sort results by " + "|".join(HERALD_ORDER_FIELDS) + ", optionally "
        f"suffixed with :asc or :desc  [default: {HERALD_ORDER_DEFAULT}]",
        autocompletion=complete_herald_order,
    ),
) -> None:
    """Search and list Herald rules.

    With no filter at all it lists every rule, disabled ones included: an
    instance has tens of them, not thousands, and a listing that left the
    disabled ones out would be a poor audit. Each rule comes with its
    conditions and its actions.

    Herald has no text search, so a rule cannot be found by a word in its
    name; list the rules and filter the output instead.

    Needs a Phorge with the herald.rule.search Conduit method, which the
    releases after 2026.27 have. Rules are read-only: Phorge has no method
    that creates or changes one.

    \b
    Examples:
        phabfive herald search
        phabfive herald search --status=active
        phabfive herald search --rule-type=global,object
        phabfive herald search --author=@me
        phabfive herald search --content-type=commit
        phabfive herald search --affects='#security'
        phabfive herald search --ids=H12,H13
        phabfive herald search --order=created:asc --limit=0
        phabfive --format=json herald search --status=disabled
    """
    from phabfive.display import display_empty
    from phabfive.herald.core import build_herald_search_constraints
    from phabfive.herald.display import display_rules
    from phabfive.users import resolve_user_phids

    _setup_output_options(ctx)

    herald = _get_herald_app()

    try:
        # Asked first, so a server that cannot list rules says so before a
        # misspelled username is looked up on it
        herald.require_rule_search()

        authors = split_list_option(author)
        author_phids = [
            phid
            for phid, _ in resolve_user_phids(
                herald.phab, authors, option="--author"
            ).values()
        ]

        # The constraints are built and checked in the library, so a program
        # and a flag are answered by the same check with the same message
        constraints = build_herald_search_constraints(
            author_phids=author_phids,
            ids=split_list_option(ids),
            phids=split_list_option(phids),
            rule_types=split_list_option(rule_type),
            content_types=split_list_option(content_type),
            status=status,
            affected_phids=herald.resolve_affected(split_list_option(affects)),
        )

        # A limit is how many rules to return, not the page size to ask
        # for, and 0 - like every other search - means every match
        result = herald.search(
            constraints=constraints if constraints else None,
            limit=limit if limit > 0 else None,
            order=order,
        )
    # PhabfiveInputException is a PhabfiveConfigException, and a server
    # without the method is a PhabfiveDataException; see phabfive/exceptions.py.
    except (PhabfiveConfigException, PhabfiveDataException) as e:
        typer.echo(f"ERROR: {e}", err=True)
        raise typer.Exit(1)

    if not result["rules"]:
        typer.echo("No Herald rules found", err=True)
        display_empty(_get_output_format(ctx))
        return

    # The record `herald show` answers with, so a filter written against
    # one command works on the other
    display_rules(result, _get_output_format(ctx), herald, tabular=True)


@herald_app.command()
def show(
    ctx: typer.Context,
    rule_ids: List[str] = typer.Argument(
        ..., help="Herald rule monogram(s) (e.g., H1 H2 or H1,H2)"
    ),
) -> None:
    """Show one or more Herald rules, with their conditions and actions.

    A condition and an action are shown the way Herald stores them - the
    field maniphest.task.title, the test contains, the action
    subscribers.add - with the users, projects and other rules they name
    spelled out instead of their PHIDs.

    \b
    Examples:
        phabfive herald show H1
        phabfive herald show H1 H2
        phabfive herald show H1,H2
        phabfive H1
        phabfive --format=yaml herald show H1
    """
    from phabfive.herald.display import display_rules

    _setup_output_options(ctx)
    herald = _get_herald_app()

    # Space- or comma-separated, like every other show command
    all_ids = split_list_option(rule_ids)

    pattern = f"^{HERALD_MONOGRAM}$"
    ids = []
    for rule_id in all_ids:
        if not re.match(pattern, rule_id):
            typer.echo(
                f"Invalid Herald rule ID '{rule_id}'. Expected format: H123",
                err=True,
            )
            raise typer.Exit(1)
        ids.append(int(rule_id[1:]))

    try:
        result = herald.show(ids)
    except PhabfiveDataException as e:
        typer.echo(f"ERROR: {e}", err=True)
        raise typer.Exit(1)

    display_rules(result, _get_output_format(ctx), herald)

    # A rule that does not exist is a failed lookup, not an empty result.
    # Exit non-zero even when some of the rules asked for were shown, so a
    # script can tell a partial result from a complete one.
    if result is None or result.get("missing_ids"):
        raise typer.Exit(1)
