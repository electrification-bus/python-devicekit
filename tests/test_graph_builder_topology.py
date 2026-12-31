"""Topology tests for ``build_graph``: ``parent_entity_class`` is honored for
``child-of-parent`` placements, including a grandchild, whose parent must therefore be
built before it.

The fixtures are synthetic mapping descriptors and placeholder profiles, built entirely
in this module, so the tests assert about the sort rather than about any consumer's
data.
"""

from __future__ import annotations

import pytest

from ebus_devicekit.exceptions import ProfileValidationError
from ebus_devicekit.graph_builder import build_graph
from ebus_devicekit.manifest import DeviceInstance, DeviceManifest
from ebus_devicekit.mapping_loader import (
    DiscoveryConfig,
    DisplayConfig,
    MappingDescriptor,
    MappingTable,
    Placement,
    WireConfig,
)
from ebus_devicekit.profile_loader import (
    Profile,
    ProfileCapability,
    ProfileProperty,
    ProfileTable,
)


def _minimal_profile(entity_class: str, type_str: str) -> Profile:
    """Single-property profile sufficient for graph construction."""
    return Profile(
        entity_class=entity_class,
        version=1,
        type=type_str,
        capabilities={
            "info": ProfileCapability(
                type="generic",
                properties={
                    "id": ProfileProperty(
                        name="ID",
                        datatype="string",
                        unit=None,
                        format=None,
                        settable=False,
                    )
                },
            )
        },
    )


def _descriptor(
    entity_class: str,
    *,
    placement: Placement,
    profile_filename: str,
) -> MappingDescriptor:
    return MappingDescriptor(
        entity_class=entity_class,
        profile=profile_filename,
        profile_version=1,
        placement=placement,
        wire=WireConfig(
            device_id_source="self",
            property_path_template="{capability}/{property_key}",
        ),
        display=DisplayConfig(
            name_template="{display_name}",
            fallback_name_template=f"{entity_class} {{instance_id_short}}",
        ),
        discovery=DiscoveryConfig(
            description_owner="self",
            state_owner="self",
        ),
    )


def _three_level_chain() -> tuple[DeviceManifest, MappingTable, ProfileTable]:
    """Synthetic alpha -> beta -> gamma topology.

    alpha: root device.
    beta:  child-of-parent (parent_entity_class=alpha).
    gamma:   child-of-parent (parent_entity_class=beta): the GAMMA-inside-BETA
           topology that the upcoming eBus migration requires.
    """
    mapping = MappingTable()
    mapping["alpha"] = _descriptor(
        "alpha",
        placement=Placement(kind="root-device", device_id_template="{instance_id}"),
        profile_filename="alpha.json",
    )
    mapping["beta"] = _descriptor(
        "beta",
        placement=Placement(
            kind="child-of-parent",
            parent_entity_class="alpha",
            device_id_template="{instance_id}",
        ),
        profile_filename="beta.json",
    )
    mapping["gamma"] = _descriptor(
        "gamma",
        placement=Placement(
            kind="child-of-parent",
            parent_entity_class="beta",
            device_id_template="{instance_id}",
        ),
        profile_filename="gamma.json",
    )

    profiles = ProfileTable()
    profiles["alpha"] = _minimal_profile("alpha", "ebus.alpha")
    profiles["beta"] = _minimal_profile("beta", "ebus.beta")
    profiles["gamma"] = _minimal_profile("gamma", "ebus.gamma")

    manifest = DeviceManifest(
        instances=(
            DeviceInstance(entity_class="alpha", instance_id="a1", display_name="Alpha"),
            DeviceInstance(entity_class="beta", instance_id="b1", display_name="Powerwall"),
            DeviceInstance(entity_class="gamma", instance_id="g1", display_name="GAMMA"),
        )
    )
    return manifest, mapping, profiles


def test_three_level_chain_parents_mid_under_bess() -> None:
    manifest, mapping, profiles = _three_level_chain()
    g = build_graph(manifest, mapping, profiles, instance_locks={}, mqtt_cfg={})

    # All three devices were created.
    assert set(g.devices.keys()) == {"a1", "b1", "g1"}

    # ebus-sdk maintains the parent->children topology (children_ids()).
    assert g.devices["a1"].children_ids() == ["b1"]
    assert g.devices["b1"].children_ids() == ["g1"]
    assert g.devices["g1"].children_ids() == []  # leaf

    # GAMMA was parented under BETA, not under the root alpha.
    mid_device = g.devices["g1"]
    bess_device = g.devices["b1"]
    assert mid_device.parent_id() == "b1"
    assert mid_device.root_id() == "a1"
    assert bess_device.parent_id() == "a1"
    assert bess_device.root_id() == "a1"

    # SDK child registration.
    assert "g1" in bess_device.children_ids()
    assert "b1" in g.devices["a1"].children_ids()


def test_descriptor_order_does_not_affect_result() -> None:
    """Topo sort must process beta before gamma even if mapping order is reversed."""
    manifest, mapping, profiles = _three_level_chain()

    # Reverse insertion order: gamma first, then beta, then alpha.
    reordered = MappingTable()
    reordered["gamma"] = mapping["gamma"]
    reordered["beta"] = mapping["beta"]
    reordered["alpha"] = mapping["alpha"]

    g = build_graph(manifest, reordered, profiles, instance_locks={}, mqtt_cfg={})
    assert g.devices["b1"].children_ids() == ["g1"]
    assert g.devices["g1"].parent_id() == "b1"


def test_cycle_in_parent_entity_class_raises() -> None:
    """Two non-root descriptors that name each other as parent must raise."""
    profiles = ProfileTable()
    profiles["alpha"] = _minimal_profile("alpha", "ebus.alpha")
    profiles["a"] = _minimal_profile("a", "ebus.a")
    profiles["b"] = _minimal_profile("b", "ebus.b")

    mapping = MappingTable()
    mapping["alpha"] = _descriptor(
        "alpha",
        placement=Placement(kind="root-device", device_id_template="{instance_id}"),
        profile_filename="alpha.json",
    )
    mapping["a"] = _descriptor(
        "a",
        placement=Placement(kind="child-of-parent", parent_entity_class="b"),
        profile_filename="a.json",
    )
    mapping["b"] = _descriptor(
        "b",
        placement=Placement(kind="child-of-parent", parent_entity_class="a"),
        profile_filename="b.json",
    )

    manifest = DeviceManifest(
        instances=(
            DeviceInstance(entity_class="alpha", instance_id="a1", display_name="Alpha"),
            DeviceInstance(entity_class="a", instance_id="a1", display_name="A"),
            DeviceInstance(entity_class="b", instance_id="b1", display_name="B"),
        )
    )

    with pytest.raises(ProfileValidationError, match="cycle"):
        build_graph(manifest, mapping, profiles, instance_locks={}, mqtt_cfg={})
