"""A value the SDK refuses is not committed, so it is retried rather than lost.

`Publisher` caches what it last published so that an unchanged value is not republished.
If a refused value entered that cache, the cache would claim the broker holds something
it does not, and the next round carrying the same value would diff to nothing and
publish nothing: the topic would keep a stale value indefinitely, with one log line at
the first refusal and silence after it.

The refusal is produced here the way a real one arises, by publishing a value outside a
property's declared `$format` and letting the SDK reject it, rather than by stubbing
`set_value`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from ebus_devicekit import (
    DeviceInstance,
    DeviceManifest,
    PropertyBag,
    Publisher,
    build_graph,
    load_mapping_table,
    load_profiles,
)
from tests.conftest import PahoRecorder

_STATE = ("thing", "t1", "status/state")


@pytest.fixture
def published(tmp_path: Path) -> Publisher:
    """A one-device tree whose single property is an enum of three values."""
    catalogs, profiles_dir, mapping_dir = (tmp_path / d for d in ("c", "p", "m"))
    for directory in (catalogs, profiles_dir, mapping_dir):
        directory.mkdir()
    (catalogs / "status.json").write_text(
        json.dumps(
            {
                "capability": "status",
                "properties": {
                    "state": {
                        "name": "State",
                        "datatype": "enum",
                        "format": "UNKNOWN,OPEN,CLOSED",
                    }
                },
            }
        )
    )
    (profiles_dir / "thing.json").write_text(
        json.dumps(
            {
                "$version": 1,
                "type": "energy.ebus.device.thing",
                "capabilities": {"status": {"type": "status", "properties": {"state": {}}}},
            }
        )
    )
    (mapping_dir / "thing.yaml").write_text(
        "entity_class: thing\nprofile: thing\nprofile_version: 1\n"
        "placement:\n  kind: root-device\n"
        "wire:\n  device_id_source: self\n  property_path_template: '{capability}/{property}'\n"
        "display:\n  name_template: '{display_name}'\n  fallback_name_template: '{instance_id}'\n"
        "discovery:\n  $description_owner: self\n  state_owner: self\n"
    )
    profiles = load_profiles(profiles_dir, catalog_dir=catalogs)
    mapping = load_mapping_table(mapping_dir)
    manifest = DeviceManifest(
        instances=(DeviceInstance(entity_class="thing", instance_id="t1", display_name="Thing"),)
    )
    graph = build_graph(manifest, mapping, profiles, instance_locks={}, mqtt_cfg={})
    # ebus-mqtt-client holds every publish issued before the link is up and flushes it
    # on connect, so a tree whose client was never started publishes nothing at all.
    graph.devices[graph.root_id].start_mqtt_client()
    return Publisher(graph)


def _bag(value: str) -> PropertyBag:
    bag = PropertyBag(values={})
    bag.set(*_STATE, value)
    return bag


def _topic(rec: PahoRecorder) -> str | None:
    return rec.retained.get("ebus/5/t1/status/state")


def test_a_declared_value_publishes(published: Publisher, rec: PahoRecorder) -> None:
    assert published.publish(_bag("OPEN")) == [_STATE]
    assert _topic(rec) == "OPEN"


def test_a_refused_value_is_not_published_and_not_returned(
    published: Publisher, rec: PahoRecorder
) -> None:
    published.publish(_bag("OPEN"))
    assert published.publish(_bag("AJAR")) == []
    assert _topic(rec) == "OPEN", "the broker must keep the last value it accepted"


def test_a_refused_value_is_retried_rather_than_cached(
    published: Publisher, rec: PahoRecorder, caplog: pytest.LogCaptureFixture
) -> None:
    """The regression: committing a refusal makes the second attempt a no-op, which is
    what turns a loud failure into a permanently stale topic."""

    def ours() -> int:
        # The SDK logs its own refusal, so count only this package's records.
        return sum(r.name == "ebus_devicekit.publisher" for r in caplog.records)

    published.publish(_bag("OPEN"))
    with caplog.at_level(logging.WARNING):
        published.publish(_bag("AJAR"))
        assert ours() == 1
        published.publish(_bag("AJAR"))
        assert ours() == 2, "a repeated refusal must warn every round, not only the first"


def test_a_refusal_does_not_block_the_next_good_value(
    published: Publisher, rec: PahoRecorder
) -> None:
    published.publish(_bag("OPEN"))
    published.publish(_bag("AJAR"))
    assert published.publish(_bag("CLOSED")) == [_STATE]
    assert _topic(rec) == "CLOSED"


def test_an_unchanged_value_is_not_republished(published: Publisher) -> None:
    """The diff-only guarantee the cache exists for, which the fix must not weaken."""
    assert published.publish(_bag("OPEN")) == [_STATE]
    assert published.publish(_bag("OPEN")) == []
