"""The Homie 5 topic-id rule, stated here rather than asked of ``ebus-sdk``.

A device, node or property id occupies one topic level, which the specification
restricts to lowercase ``a``-``z``, the digits and the hyphen, with ``$`` reserved for
attributes. ``ebus-sdk`` refuses an id outside that set from 0.31.0 and warned about one
before it, so a consumer on the oldest release this package accepts and a consumer on
the newest would otherwise meet the same bad id at different moments and in different
words. Restating the rule gives every consumer in range one message, and one that names
the profile, instance or template the id came from; the SDK's own message carries the id
and a problem code.

The problem words match the SDK's, so a consumer grepping for ``invalidCharacter`` finds
both. A rule here that falls behind a stricter SDK leaves that SDK to refuse the id
itself, which is what happens today; a rule stricter than the SDK's would refuse an id
the specification allows, which is why this one is the specification's and nothing more.

``ebus_sdk.sanitize_homie_id`` coerces an id derived from vendor data, and is not this
predicate: it also collapses runs of hyphens and strips a leading or trailing hyphen,
which the specification permits, so comparing a value with its sanitized form rejects
``a--b`` and ``-a``.
"""

from __future__ import annotations

import re

# One topic level: lowercase a-z, the digits and the hyphen, per the convention's
# topic-ids rule. `$` introduces an attribute, so it is outside the set.
_HOMIE_ID = re.compile(r"[a-z0-9-]+", re.ASCII)


def homie_id_problem(value: object) -> str | None:
    """Why ``value`` cannot be a Homie topic id, or None when it can.

    Exported so a consumer deriving an id from commissioning data, a serial or a MAC can
    check it before a tree exists. ``ebus_sdk.sanitize_homie_id`` turns a rejected value
    into an accepted one.
    """
    if not isinstance(value, str) or not value:
        return "empty"
    if value.startswith("$"):
        return "reservedDollar"
    if not _HOMIE_ID.fullmatch(value):
        return "invalidCharacter"
    return None


def id_rule(problem: str) -> str:
    """The tail every message about a rejected id shares, so the rule is written once."""
    return (
        f"which is not a Homie topic id ({problem}); the specification allows lowercase "
        "a-z, 0-9 and the hyphen"
    )
