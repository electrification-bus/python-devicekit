"""The diff-only publish loop over the SDK device tree.

A consumer hands the publisher a ``PropertyBag`` holding this round's full property
values. The publisher diffs against the previous round and, for each changed property,
calls its ebus-sdk ``Property.set_value``: the SDK encodes the value and publishes the
retained topic through the root device's shared MQTT client.

Encoding and topic construction are the SDK's. This module owns the diff-only guarantee
(only changed properties are re-published), the fan-out, and the rule that the cache
records only what ``set_value`` accepted.
"""

from __future__ import annotations

import logging

from ebus_devicekit.graph_builder import BuiltGraph
from ebus_devicekit.property_bag import PropertyBag, PropertyDiffer, PropertyKey

_LOG = logging.getLogger(__name__)


class Publisher:
    """Owns the diff/publish loop. Consumers hand it a ``PropertyBag``; it computes the
    delta against the previous round and publishes each change via ``set_value``."""

    def __init__(self, graph: BuiltGraph) -> None:
        self._graph = graph
        self._differ = PropertyDiffer(all_keys=tuple(graph.properties.keys()))

    def publish(self, bag: PropertyBag) -> list[PropertyKey]:
        """Publish every property changed since the last call, and return the keys
        ``set_value`` accepted.

        Only a property whose ``set_value`` reported success is committed to the diff
        cache. Committing an unpublished value would record that the broker holds
        something it does not, and because the cache is what the next diff compares
        against, the next round carrying that same value would produce no diff and
        publish nothing: the topic would keep a stale value indefinitely, with one log
        line at the moment of the first failure and silence afterwards. Leaving the key
        uncommitted means the next round retries it and logs again, so a persistent
        failure is persistently visible.

        ``set_value`` returns False for more than one reason. The SDK refuses a value
        its datatype or ``$format`` cannot represent, and it also returns False when it
        has no transport to publish through, such as a root whose client was never
        started or has been stopped. The bool does not distinguish them, so the warning
        below claims only that the value was not published; the SDK logs its own
        ``reason=`` naming the specific cause.

        A link that drops under a started client still reports success.
        ``ebus-mqtt-client`` holds a publish issued while the link is down, newest value
        per retained topic, and flushes it on the next connect, so the key is committed
        and returned while the payload is still in the hold. Delivery across an outage is
        the transport's. The hold is bounded and evicts its oldest entries, so a tree
        large enough to overflow it across one outage depends on the reconnect
        republish: the SDK forces that from its own on-connect handler, and a caller
        who passed ``mqttc`` wires it (see ``build_graph``).
        """
        changes = self._differ.diff(bag)
        published: list[tuple[PropertyKey, object]] = []
        for key, value in changes:
            if self._graph.properties[key].set_value(value):
                published.append((key, value))
            else:
                entity_class, instance_id, property_path = key
                _LOG.warning(
                    "not published: entity_class=%s instance_id=%s property_path=%s "
                    "value=%r; not committed, so it is retried next round",
                    entity_class,
                    instance_id,
                    property_path,
                    value,
                )
        self._differ.commit(published)
        return [key for key, _ in published]
