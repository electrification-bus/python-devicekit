"""The three caller-supplied seams on `build_graph`.

A profile answers what a capability may do. Each of these answers what one instance
does, from that instance's own commissioning metadata, which is knowledge the consumer
holds and this package does not.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ebus_devicekit import (
    DeviceInstance,
    DeviceManifest,
    build_graph,
    load_mapping_table,
    load_profiles,
)


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A device with two capabilities: one settable property and one with a format."""
    catalogs, profiles_dir, mapping_dir = (tmp_path / d for d in ("c", "p", "m"))
    for directory in (catalogs, profiles_dir, mapping_dir):
        directory.mkdir()
    (catalogs / "switch.json").write_text(
        json.dumps(
            {
                "capability": "switch",
                "properties": {
                    "relay": {
                        "name": "Relay",
                        "datatype": "enum",
                        "format": "OPEN,CLOSED",
                        "settable": True,
                    }
                },
            }
        )
    )
    (catalogs / "config.json").write_text(
        json.dumps(
            {
                "capability": "config",
                "properties": {"ceiling": {"name": "Ceiling", "datatype": "integer"}},
            }
        )
    )
    (profiles_dir / "thing.json").write_text(
        json.dumps(
            {
                "$version": 1,
                "type": "energy.ebus.device.thing",
                "capabilities": {
                    "switch": {"type": "switch", "properties": {"relay": {}}},
                    "config": {"type": "config", "properties": {"ceiling": {}}},
                },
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
    return profiles_dir, catalogs, mapping_dir


def _manifest(**metadata: str) -> DeviceManifest:
    return DeviceManifest(
        instances=(
            DeviceInstance(
                entity_class="thing",
                instance_id="t1",
                display_name="Thing",
                metadata=dict(metadata),
            ),
        )
    )


def _build(inputs: tuple[Path, Path, Path], manifest: DeviceManifest, **seams: object) -> object:
    profiles_dir, catalogs, mapping_dir = inputs
    profiles = load_profiles(profiles_dir, catalog_dir=catalogs)
    mapping = load_mapping_table(mapping_dir)
    seams.setdefault("instance_locks", {})
    return build_graph(manifest, mapping, profiles, mqtt_cfg={}, **seams)  # type: ignore[arg-type]


def test_instance_locks_is_required(inputs: tuple[Path, Path, Path]) -> None:
    """Omitting it must be a TypeError, not an empty table.

    The narrowing only ever removes `$settable`, so a table that is quietly empty
    publishes a writable property that should be read-only: wrong on the wire, and
    silent. A required argument costs one line and removes the failure mode.
    """
    profiles_dir, catalogs, mapping_dir = inputs
    profiles = load_profiles(profiles_dir, catalog_dir=catalogs)
    mapping = load_mapping_table(mapping_dir)
    with pytest.raises(TypeError, match="instance_locks"):
        build_graph(manifest=_manifest(), mapping=mapping, profiles=profiles, mqtt_cfg={})  # type: ignore[call-arg]


def test_an_empty_lock_table_leaves_the_profile_s_answer_alone(
    inputs: tuple[Path, Path, Path],
) -> None:
    graph = _build(inputs, _manifest())
    assert graph.properties[("thing", "t1", "switch/relay")].settable() is True  # type: ignore[attr-defined]


def test_a_lock_removes_settable_for_the_instance_it_matches(
    inputs: tuple[Path, Path, Path],
) -> None:
    graph = _build(
        inputs,
        _manifest(controllable="no"),
        instance_locks={("switch", "relay"): lambda md: md.get("controllable") == "no"},
    )
    assert graph.properties[("thing", "t1", "switch/relay")].settable() is False  # type: ignore[attr-defined]


def test_a_lock_leaves_an_instance_it_does_not_match(inputs: tuple[Path, Path, Path]) -> None:
    graph = _build(
        inputs,
        _manifest(controllable="yes"),
        instance_locks={("switch", "relay"): lambda md: md.get("controllable") == "no"},
    )
    assert graph.properties[("thing", "t1", "switch/relay")].settable() is True  # type: ignore[attr-defined]


def test_a_lock_cannot_grant_settable(inputs: tuple[Path, Path, Path]) -> None:
    """The narrowing is one-way: a property the profile does not declare settable stays
    read-only whatever the table says."""
    graph = _build(
        inputs,
        _manifest(),
        instance_locks={("config", "ceiling"): lambda _md: False},
    )
    assert graph.properties[("thing", "t1", "config/ceiling")].settable() is False  # type: ignore[attr-defined]


def test_instance_formats_derives_a_format_from_the_instance(
    inputs: tuple[Path, Path, Path],
) -> None:
    graph = _build(
        inputs,
        _manifest(maximum="40"),
        instance_formats={("config", "ceiling"): lambda md: f"6:{md['maximum']}"},
    )
    assert graph.properties[("thing", "t1", "config/ceiling")].format() == "6:40"  # type: ignore[attr-defined]


def test_omit_root_capabilities_leaves_a_capability_off_the_root(
    inputs: tuple[Path, Path, Path],
) -> None:
    graph = _build(
        inputs,
        _manifest(),
        omit_root_capabilities=lambda _manifest, _root: frozenset({"config"}),
    )
    assert ("thing", "t1", "switch/relay") in graph.properties  # type: ignore[attr-defined]
    assert ("thing", "t1", "config/ceiling") not in graph.properties  # type: ignore[attr-defined]
