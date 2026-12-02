# -*- coding: utf-8 -*-
"""Core Herald functionality for phabfive.

Herald rules are read-only here, and not by choice: `herald.rule.search` is
the only Herald method Conduit has. There is no `herald.rule.edit`, so a rule
is still created, changed and disabled in the web UI.

The method itself is new. Phorge gained it in November 2026, so it is in the
releases after 2026.27 and in nothing older, Phabricator included - which is
why every call here goes through :meth:`Herald.require_rule_search` first.
"""

# python std lib
import logging

# phabfive imports
from phabfive.constants import (
    HERALD_ORDER_DEFAULT,
    HERALD_ORDER_DIRECTIONS,
    HERALD_ORDER_FIELDS,
    HERALD_ORDER_SUGGESTIONS,
    HERALD_RULE_TYPES,
    HERALD_STATUS_ACTIVE,
    HERALD_STATUS_CHOICES,
    HERALD_STATUS_DISABLED,
)
from phabfive.core import Phabfive
from phabfive.exceptions import (
    PhabfiveAPIException,
    PhabfiveInputException,
    PhabfiveNotFoundException,
    PhabfiveUnsupportedException,
)
from phabfive.herald.formatters import build_herald_display_data, rule_phids
from phabfive.options import value_list
from phabfive.ordering import parse_order, sort_records
from phabfive.pagination import search_all_pages
from phabfive.policy import PHID_PREFIX, resolve_policy_names

log = logging.getLogger(__name__)


#: The one Herald method Conduit has.
RULE_SEARCH = "herald.rule.search"

#: ``(field, direction)`` to what ``herald.rule.search`` is sent as its order.
#:
#: HeraldRuleQuery declares no order of its own, so these are the two every
#: cursor-paged query has. A rule's creation order is its H number.
HERALD_API_ORDERS = {
    ("created", "desc"): "newest",
    ("created", "asc"): "oldest",
}

#: The client-side key per order field, which tie-breaks what the server
#: already ordered.
HERALD_SORT_KEYS = {"created": lambda rule: rule.get("id") or 0}

#: What a server that does not list the method is told. It names no release,
#: because the first one to carry the method had not been cut when this was
#: written. And it gives both reasons, because the method list cannot tell
#: them apart: `conduit.query` leaves out the methods of an application that
#: is uninstalled, or that the caller may not use, exactly as though the
#: server had never heard of them.
NO_RULE_SEARCH = (
    f"Cannot list Herald rules: this server does not offer {RULE_SEARCH}, the "
    "only Conduit method Herald has. Phorge gained it in November 2026, so it "
    "is in the releases after 2026.27 and in nothing older, Phabricator "
    "included. A Phorge that has it leaves it out when Herald is uninstalled, "
    "or when your account may not use Herald."
)

#: What Phorge answers every `herald.rule.search` that finds a rule with,
#: when it runs the method as it first landed: the method read a rule's
#: conditions through an accessor that had just been removed. Fixed upstream
#: eleven days later, so only an instance updated in between has it.
_BROKEN_RULE_SEARCH = "Unable to resolve method 'loadConditions'"

BROKEN_RULE_SEARCH = (
    f"Cannot list Herald rules: this server's {RULE_SEARCH} fails on every "
    "rule. That is a bug in the Phorge it runs, which has the method as it was "
    "first added on 2026-11-12 and not the fix that followed on 2026-11-23. "
    "Updating Phorge is what fixes it."
)


def herald_id_list(value, option="--ids"):
    """Herald rule monograms as the integers ``herald.rule.search`` constrains on.

    Accepts ``"H12,H13"``, ``["H12", 13]`` and a bare number, which is what
    a flag and a script between them produce.

    Raises
    ------
    PhabfiveInputException
        For anything that is not a rule monogram. Another application's
        monogram is not a rule, so ``T45`` is refused by name rather than
        sent as the id 45.
    """
    entries = value_list(value)

    if not entries:
        return None

    ids = []

    for entry in entries:
        monogram = entry[1:] if entry[:1] in ("H", "h") else entry

        if not monogram.isdigit():
            raise PhabfiveInputException(
                f"Invalid Herald rule ID '{entry}' for {option}. Expected format: H123"
            )

        ids.append(int(monogram))

    return ids


def build_herald_search_constraints(
    author_phids=None,
    ids=None,
    phids=None,
    rule_types=None,
    content_types=None,
    status=None,
    affected_phids=None,
):
    """The ``herald.rule.search`` constraints one search asks for.

    Library code, so every value is checked here rather than in the
    command. There is no text constraint to build: a rule is not in the
    fulltext index, so ``herald.rule.search`` has no ``query``.

    Parameters
    ----------
    author_phids : list, optional
        Already-resolved user PHIDs; rules any of them wrote
    ids : str, int or list, optional
        Rule monograms or numbers, see :func:`herald_id_list`
    phids : str or list, optional
        Rule PHIDs
    rule_types : str or list, optional
        Any of ``global``, ``personal`` and ``object``
    content_types : str or list, optional
        What the rules apply to, as Herald stores it: ``differential``,
        ``commit``, ``HeraldManiphestTaskAdapter``. An instance's
        extensions add their own, so the value is passed through rather
        than checked against a list phabfive would guess at.
    status : str, optional
        ``active`` for the rules that run - not disabled and, for a
        personal rule, written by an account that still is active -
        ``disabled`` for the ones switched off, ``any`` or None for both
    affected_phids : list, optional
        Already-resolved PHIDs; rules with an action that names any of
        them, such as the project a rule subscribes

    Returns
    -------
    dict
        The constraints, with nothing absent left in

    Raises
    ------
    PhabfiveInputException
        If an id, a rule type or the status is not one
    """
    constraints = {}

    if author_phids:
        constraints["authorPHIDs"] = list(author_phids)

    id_list = herald_id_list(ids)
    if id_list:
        constraints["ids"] = id_list

    phid_list = value_list(phids)
    if phid_list:
        constraints["phids"] = phid_list

    type_list = value_list(rule_types)
    if type_list:
        unknown = [one for one in type_list if one not in HERALD_RULE_TYPES]
        if unknown:
            raise PhabfiveInputException(
                f"Unknown Herald rule type {', '.join(repr(u) for u in unknown)}, "
                f"expected one of: {', '.join(HERALD_RULE_TYPES)}"
            )
        constraints["ruleTypes"] = type_list

    content_list = value_list(content_types)
    if content_list:
        constraints["contentTypes"] = content_list

    if status not in (None, *HERALD_STATUS_CHOICES):
        raise PhabfiveInputException(
            f"Unknown Herald rule status {status!r}, "
            f"expected one of: {', '.join(HERALD_STATUS_CHOICES)}"
        )
    if status == HERALD_STATUS_ACTIVE:
        constraints["active"] = True
    elif status == HERALD_STATUS_DISABLED:
        constraints["disabled"] = True

    if affected_phids:
        constraints["affectedPHIDs"] = list(affected_phids)

    return constraints


class Herald(Phabfive):
    def require_rule_search(self):
        """Refuse a server that does not offer ``herald.rule.search``.

        Asked of the method list rather than found out by calling: the
        client routes a method it was never told about to a different one,
        so the error that comes back names ``rule.search`` and reads like a
        bug in phabfive. One `conduit.query` per client answers it, however
        many searches follow.

        The list is the caller's own: it holds no method of an application
        that is uninstalled or that the caller may not use. So this refuses
        an old server, and equally a current one with Herald switched off.

        Raises
        ------
        PhabfiveUnsupportedException
            If the server does not list the method
        """
        if not self.supports_method(RULE_SEARCH):
            raise PhabfiveUnsupportedException(NO_RULE_SEARCH)

    def get_rules(self, constraints=None, limit=None, order=None):
        """Every Herald rule a search matches, as ``herald.rule.search`` gives them.

        Follows the result cursor to the end. `limit` is how many rules to
        return in total, None for all of them, and `order` is a builtin
        order name, omitted to leave the order to the server.

        Raises
        ------
        PhabfiveUnsupportedException
            If the server does not offer ``herald.rule.search``, or has the
            one that fails on every rule
        """
        self.require_rule_search()

        kwargs = {}

        if order:
            kwargs["order"] = order

        try:
            return search_all_pages(
                self.phab.herald.rule.search,
                limit=limit,
                queryKey="all",
                constraints=constraints or {},
                **kwargs,
            )
        except PhabfiveAPIException as e:
            if _BROKEN_RULE_SEARCH in str(e):
                raise PhabfiveUnsupportedException(BROKEN_RULE_SEARCH) from e
            raise

    def resolve_affected(self, values, option="--affects"):
        """The PHIDs of the objects a search asks "which rules act on this?" of.

        Takes whatever Phorge names an object by - ``#project``, ``@user``,
        ``T12``, ``rCALLSIGN`` - and a PHID as it stands. One `phid.lookup`
        resolves every name.

        Returns
        -------
        list
            PHIDs, in the order given

        Raises
        ------
        PhabfiveNotFoundException
            If a name is not an object, naming every one that is not.
            Phorge answers an object the viewer may not see the same way.
        """
        entries = value_list(values)

        if not entries:
            return []

        names = [entry for entry in entries if not entry.startswith(PHID_PREFIX)]
        found = {}

        if names:
            result = self.phab.phid.lookup(names=names) or {}
            found = {
                name: data["phid"]
                for name, data in result.items()
                if hasattr(data, "get") and data.get("phid")
            }

        missing = [name for name in names if name not in found]

        if missing:
            raise PhabfiveNotFoundException(
                f"No such object for {option}: {', '.join(missing)}. Name it the "
                "way Phorge does: #project, @user, a monogram such as T12, or a PHID"
            )

        return [found.get(entry, entry) for entry in entries]

    def show(self, rule_ids):
        """Show one or more Herald rules, as display records.

        Parameters
        ----------
        rule_ids : list
            Rule IDs, as integers without the H prefix

        Returns
        -------
        dict or None
            'rules', the records build_herald_display_data builds, in the
            order asked for, and 'missing_ids'; None when no rule was found
        """
        rules = self.get_rules(constraints={"ids": list(rule_ids)})

        by_id = {rule["id"]: rule for rule in rules}
        missing_ids = [rule_id for rule_id in rule_ids if rule_id not in by_id]

        for rule_id in missing_ids:
            log.error(f"Herald rule H{rule_id} not found")

        if not rules:
            return None

        # Let the caller tell a partial result from a complete one
        return {
            "rules": self._display_data(
                [
                    by_id[rule_id]
                    for rule_id in dict.fromkeys(rule_ids)
                    if rule_id in by_id
                ]
            ),
            "missing_ids": missing_ids,
        }

    def search(self, constraints=None, limit=None, order=None):
        """Search Herald rules, as the records `show` answers with.

        Parameters
        ----------
        constraints : dict, optional
            herald.rule.search constraints, as
            :func:`build_herald_search_constraints` builds them; None for
            every rule
        limit : int, optional
            How many rules to return in total; None for all of them
        order : str, optional
            Result ordering as "<field>[:asc|:desc]", e.g. "created:asc".
            The server does the ordering, so a limit keeps the first N of
            it. Defaults to newest first, which is what herald.rule.search
            answers with when it is given no order at all.

        Returns
        -------
        dict
            {"rules": [...]}, in the order asked for

        Raises
        ------
        PhabfiveConfigException
            If the order is not one of HERALD_ORDER_FIELDS
        PhabfiveUnsupportedException
            If the server cannot list Herald rules
        """
        # Resolved before anything is fetched, so a bad --order fails fast
        order_field, order_direction = parse_order(
            order,
            HERALD_ORDER_FIELDS,
            HERALD_ORDER_DIRECTIONS,
            HERALD_ORDER_DEFAULT,
            suggestions=HERALD_ORDER_SUGGESTIONS,
        )
        log.info(f"Ordering results by '{order_field}:{order_direction}'")

        rules = self.get_rules(
            constraints=constraints,
            limit=limit,
            order=HERALD_API_ORDERS[(order_field, order_direction)],
        )

        # The server already ordered these; this settles the ties
        rules = sort_records(rules, order_field, order_direction, HERALD_SORT_KEYS)

        return {"rules": self._display_data(rules)}

    def _display_data(self, rules):
        """The display records for a set of rules, in one PHID lookup.

        A rule names its author, and its conditions and actions name users,
        projects, repositories and other rules, all by PHID. Every one of
        them across the whole set is named by the same lookup, rather than
        by one per rule. Best effort: a PHID that could not be named stands
        in for the name.
        """
        return build_herald_display_data(
            self.url,
            self.format_link,
            rules,
            names=resolve_policy_names(self.phab, rule_phids(rules)),
        )


__all__ = [
    "BROKEN_RULE_SEARCH",
    "HERALD_API_ORDERS",
    "HERALD_SORT_KEYS",
    "Herald",
    "NO_RULE_SEARCH",
    "RULE_SEARCH",
    "build_herald_search_constraints",
    "herald_id_list",
]
