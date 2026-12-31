"""Public exception hierarchy for ebus-devicekit.

One root so a consumer can catch everything this layer raises without catching
``Exception``, and distinct leaves so the common authoring mistakes are
distinguishable at the call site rather than by matching message text.

Only what this layer actually raises lives here. Device lifecycle errors belong
to whoever owns the lifecycle, which is the consumer and (for teardown and
transport ownership) ``ebus-sdk``.
"""

from __future__ import annotations


class WireError(Exception):
    """Root of every error the wire layer raises."""


class ManifestValidationError(WireError):
    """The manifest is missing a required field, names an entity class no mapping
    descriptor covers, or is structurally impossible (no root device, more than
    one, a child whose parent does not exist). Raised at build time rather than at
    first publish, so a malformed manifest fails before anything reaches a broker."""


class ProfileValidationError(WireError):
    """A profile selects a capability or property the vendored catalogs do not
    declare, a catalog is malformed, or a hydrated property is missing something
    the specification requires. This is the guard that keeps a profile a list of
    names: if a selection could silently carry its own datatype, a profile would be
    free to drift from the specification."""


class MissingSetterError(WireError):
    """A profile declares a settable property with no registered handler. Raised at
    construction, because the alternative is discovering it when an operator sends
    the first ``/set`` and nothing happens.

    ``missing`` carries the offending ``(entity_class, property_path)`` pairs, so a
    caller can act on them rather than parse the message."""

    def __init__(self, missing: list[tuple[str, str]]) -> None:
        self.missing = missing
        rendered = ", ".join(f"({c!r}, {p!r})" for c, p in missing)
        super().__init__(f"Settable properties without registered handlers: {rendered}")
