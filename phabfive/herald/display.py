# -*- coding: utf-8 -*-
"""Display functions for Herald rules.

A rule record is a plain nested dict, so it is rendered by the generic
renderers in ``phabfive.record_display``, the same ones that render a paste
or a project. What is left here is ``value``.
"""

from phabfive.display import display_empty, render_records
from phabfive.record_display import display_records


def display_rules(result, output_format, phabfive_instance, tabular=False):
    """Display `herald show` and `herald search` results.

    Parameters
    ----------
    result : dict
        Result from Herald.show() or Herald.search(), containing 'rules'
    output_format : str
        One of 'rich', 'tree', 'yaml', 'json', 'jsonl', 'table' or 'value'
    phabfive_instance : Phabfive
        Instance to access formatting helpers
    tabular : bool, optional
        True from `herald search`, which is list-shaped. `herald show`
        leaves it False and gets rich for `--format=table`.
    """
    if not result:
        return

    if not result.get("rules"):
        display_empty(output_format)
        return

    records = result["rules"]

    def _values():
        # A rule has no one value the way a paste has its content, so it
        # answers with its monogram, as a paste search does: what
        # `herald search | xargs phabfive herald show` needs.
        for record in records:
            print(record["_monogram"])

    render_records(
        output_format,
        {
            "value": _values,
            "rich": lambda: display_records(
                records, output_format, phabfive_instance, tabular=tabular
            ),
        },
    )
