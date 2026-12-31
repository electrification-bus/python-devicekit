"""A publish issued while the link is down is accepted, not retried.

`ebus-mqtt-client` sets `is_running` in `start()` and clears it in `stop()`, so a link
that drops under a started client leaves the SDK's publish gate open: the client holds
the publish and flushes it on the next connect, and `set_value` reports success. The
publisher therefore commits the key and returns it while the payload is still in the
hold, which is what `Publisher.publish`'s docstring and the README state.

The drop is produced the way a real one arises, by calling the handler the client bound
to paho's `on_disconnect`, rather than by stubbing `set_value` or the gate.
"""

from __future__ import annotations

import logging
from unittest.mock import MagicMock

import pytest

from ebus_devicekit import BuiltGraph, Publisher
from tests.conftest import STATE, PahoRecorder, bag, topic


@pytest.fixture
def dropped(graph: BuiltGraph, mock_paho: MagicMock) -> MagicMock:
    """The tree's link down: connected reports False and the client has seen the
    disconnect, while `start()` has never been undone by `stop()`."""
    mock_paho.is_connected.return_value = False
    mock_paho.on_disconnect(mock_paho, None, 7)
    mqttc = graph.devices[graph.root_id].get_mqtt_client()
    assert mqttc is not None and mqttc.is_running is True
    return mock_paho


def test_a_value_offered_during_an_outage_is_returned_as_accepted(
    published: Publisher, dropped: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    published.publish(bag("OPEN"))
    with caplog.at_level(logging.DEBUG, logger="ebus_devicekit.publisher"):
        assert published.publish(bag("CLOSED")) == [STATE]
    assert [r.getMessage() for r in caplog.records if r.name == "ebus_devicekit.publisher"] == []


def test_the_payload_waits_in_the_transport_rather_than_on_the_wire(
    published: Publisher, dropped: MagicMock, rec: PahoRecorder
) -> None:
    published.publish(bag("OPEN"))
    rec.reset()
    assert published.publish(bag("CLOSED")) == [STATE]
    assert topic(rec) is None, "the client holds it until the next connect"


def test_an_accepted_value_is_committed_rather_than_retried(
    published: Publisher, dropped: MagicMock
) -> None:
    """The consequence for the diff cache: the next round carrying the same value finds
    no diff, because delivery across the outage is the transport's rather than this
    loop's."""
    published.publish(bag("OPEN"))
    assert published.publish(bag("CLOSED")) == [STATE]
    assert published.publish(bag("CLOSED")) == []
