# -*- coding: utf-8 -*-

"""Build the display record for a Herald rule.

The one place that reads what ``herald.rule.search`` answers with, so the
method's field names are spelled here and nowhere else.
"""

from phabfive.maniphest.utils import format_timestamp

PHID_PREFIX = "PHID-"
USER_PHID_PREFIX = "PHID-USER-"


def _is_set(value):
    """Whether one of the method's flags is on.

    ``isDisabled`` and ``conditionMatchAll`` arrive as the strings ``"0"``
    and ``"1"``, which is how the database hands a number to PHP and how
    the method passes it on. ``"0"`` is a true value in Python, so the flag
    is read by what it says rather than by whether it is empty - and a
    server that one day answers with a real boolean reads the same.
    """
    return str(value).strip().lower() in ("1", "true")


def _phids_in(value):
    """Every PHID inside a condition's value or an action's target.

    Either is whatever the rule editor stored for that field: text, one
    PHID, a list of them, nothing at all, or - for a field an extension
    added - a mapping. So it is walked rather than assumed.
    """
    if isinstance(value, str):
        return {value} if value.startswith(PHID_PREFIX) else set()

    if isinstance(value, dict):
        return _phids_in(list(value)) | _phids_in(list(value.values()))

    if isinstance(value, (list, tuple)):
        return set().union(*(_phids_in(item) for item in value))

    return set()


def rule_phids(rules):
    """Every PHID a set of rules would show: authors, and what the rules name.

    Parameters
    ----------
    rules : list
        herald.rule.search result items

    Returns
    -------
    list
        The distinct PHIDs, sorted, for one lookup that names them all
    """
    phids = set()

    for rule in rules:
        fields = rule.get("fields", {})

        phids |= _phids_in(fields.get("authorPHID"))

        for condition in fields.get("conditions") or []:
            phids |= _phids_in(condition.get("value"))

        for action in fields.get("actions") or []:
            phids |= _phids_in(action.get("target"))

    return sorted(phids)


def _named(value, names):
    """A value or a target with each PHID in it replaced by its name.

    A PHID nobody could name - an object the viewer may not see, or one
    that was destroyed after the rule was written - is left as it is.
    """
    if isinstance(value, str):
        return names.get(value, value)

    if isinstance(value, dict):
        return {names.get(key, key): _named(item, names) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [_named(item, names) for item in value]

    return value


def build_herald_display_data(url, format_link_func, rules, names=None):
    """
    Build the display record for each Herald rule.

    One record per rule, nested and capitalized the way a task or a paste
    is, with Link first. Every format renders this same dict, and `herald
    show` and `herald search` both answer with it, so a jq filter written
    for one works on the other.

    What a rule is made of is shown the way Herald stores it: the field a
    condition reads is ``maniphest.task.title`` and not "Title", the test is
    ``contains``, and an action is ``subscribers.add``. Those are the names
    the Phorge source and every extension use, and a table mapping them to
    the web UI's labels would be out of date with the first field an
    instance adds. What a person cannot read is a PHID, so those are named.

    Parameters
    ----------
    url : str
        Instance base URL
    format_link_func : callable
        Phabfive.format_link, for the clickable link
    rules : list
        herald.rule.search result items
    names : dict, optional
        PHID to what to show for it, as `phabfive.policy.resolve_policy_names`
        answers: ``@username``, ``#hashtag``, or the object's own name, a
        monogram for most. A PHID missing from it stands in for itself.

    Returns
    -------
    list
        One display dict per rule
    """
    names = names or {}

    records = []

    for rule in rules:
        fields = rule.get("fields", {})
        monogram = f"H{rule['id']}"
        link_url = f"{url}/{monogram}"

        author_phid = fields.get("authorPHID")
        author = names.get(author_phid, author_phid)
        # An author is a username wherever phabfive shows one, without the
        # sigil that tells a user from a project inside a list of both
        if author and (author_phid or "").startswith(USER_PHID_PREFIX):
            author = author.removeprefix("@")

        records.append(
            {
                "_url": link_url,
                "_link": format_link_func(link_url, monogram),
                "_monogram": monogram,
                "Rule": {
                    "Name": fields.get("ruleName", ""),
                    # All the method reports is whether a rule was switched
                    # off. A personal rule whose author's account has been
                    # disabled does not run either, and still reads Active
                    # here; `herald search --status=active` asks the server,
                    # which knows.
                    "Status": "Disabled"
                    if _is_set(fields.get("isDisabled"))
                    else "Active",
                    "Rule Type": fields.get("ruleType", ""),
                    "Content Type": fields.get("contentType", ""),
                    "Author": author,
                    "Match": "all"
                    if _is_set(fields.get("conditionMatchAll"))
                    else "any",
                    "Repeat": fields.get("actionRepetitionPolicy", ""),
                    "Created": format_timestamp(fields["dateCreated"])
                    if fields.get("dateCreated")
                    else None,
                    "Modified": format_timestamp(fields["dateModified"])
                    if fields.get("dateModified")
                    else None,
                },
                "Conditions": [
                    {
                        "Field": condition.get("field", ""),
                        "Condition": condition.get("condition", ""),
                        "Value": _named(condition.get("value"), names),
                    }
                    for condition in fields.get("conditions") or []
                ],
                "Actions": [
                    {
                        "Action": action.get("action", ""),
                        "Target": _named(action.get("target"), names),
                    }
                    for action in fields.get("actions") or []
                ],
            }
        )

    return records


__all__ = ["build_herald_display_data", "rule_phids"]
