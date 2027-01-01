"""Every id this package composes is refused here, naming where the id came from.

`ebus-sdk` refuses an invalid device, node or property id from 0.31.0 and warned about
one before it, so the version a consumer resolves decides whether a bad id raises, warns
or publishes. These tests pin that this package answers the same way across that range,
and that it refuses only what actually reaches a topic: an instance placed as a node on
its parent, and one whose entity class no descriptor covers, publish no device topic of
their own, so their instance ids are not device ids and are not refused.
"""

from __future__ import annotations

import json
from pathlib import Path

import ebus_sdk
import pytest

from ebus_devicekit import (
    BuiltGraph,
    DeviceInstance,
    DeviceManifest,
    ManifestValidationError,
    ProfileValidationError,
    build_graph,
    homie_id_problem,
    load_mapping_table,
    load_profiles,
)

LEGAL = ["t1", "panel-1", "000010024176", "a--b", "-a", "a-", "x"]
ILLEGAL = {
    "Panel_1": "invalidCharacter",
    "84FEDC538C72": "invalidCharacter",
    "a_b": "invalidCharacter",
    "a.b": "invalidCharacter",
    "a b": "invalidCharacter",
    "a/b": "invalidCharacter",
    "$x": "reservedDollar",
    "": "empty",
}


@pytest.mark.parametrize("value", LEGAL)
def test_the_specification_s_own_set_is_accepted(value: str) -> None:
    """A run of hyphens and a leading or trailing hyphen are legal, which is why
    `sanitize_homie_id` is not the predicate: it rewrites all three."""
    assert homie_id_problem(value) is None


@pytest.mark.parametrize(("value", "problem"), sorted(ILLEGAL.items()))
def test_what_cannot_be_a_topic_id_says_why(value: str, problem: str) -> None:
    assert homie_id_problem(value) == problem


@pytest.mark.parametrize("value", [*LEGAL, *ILLEGAL])
def test_the_rule_agrees_with_the_installed_sdk(value: str) -> None:
    """Pinned against whatever `ebus-sdk` is resolved, so a rule that drifts from the
    protocol fails here rather than in a consumer's build. Skipped on an SDK that does
    not refuse ids, where the comparison has nothing to say."""
    try:
        ebus_sdk.Node(id="Panel_1")
    except ValueError:
        pass
    else:
        pytest.skip("this ebus-sdk warns about an invalid id rather than refusing it")
    refused_by_sdk = False
    try:
        ebus_sdk.Node(id=value)
    except ValueError:
        refused_by_sdk = True
    assert (homie_id_problem(value) is not None) is refused_by_sdk


@pytest.mark.parametrize("value", [*LEGAL, *ILLEGAL])
def test_the_rule_agrees_with_the_sdk_s_own_predicate(value: str) -> None:
    """`ebus-sdk` promoted its private predicate to a public one returning these same
    problem words. Two copies of one rule drift in silence, so they are compared for as
    long as both exist, by asking for the export rather than for a version: a consumer
    resolves the SDK, and this package's floor accepts releases that predate it."""
    sdk_predicate = getattr(ebus_sdk, "homie_id_problem", None)
    if sdk_predicate is None:
        pytest.skip("this ebus-sdk exports no homie_id_problem to compare with")
    assert sdk_predicate(value) == homie_id_problem(value)


def _tree(
    root: Path,
    *,
    capabilities: tuple[str, ...] = ("status",),
    property_key: str = "state",
    node_id_template: str | None = None,
    child: bool = False,
) -> tuple[Path, Path, Path]:
    """Write a catalog, one profile per entity class, and the mapping descriptors."""
    catalogs, profiles, mappings = (root / d for d in ("c", "p", "m"))
    for directory in (catalogs, profiles, mappings):
        directory.mkdir()
    (catalogs / "status.json").write_text(
        json.dumps(
            {
                "capability": "status",
                "properties": {property_key: {"name": "S", "datatype": "string"}},
            }
        )
    )
    for entity_class in ("panel", "circuit"):
        (profiles / f"{entity_class}.json").write_text(
            json.dumps(
                {
                    "$version": 1,
                    "type": f"energy.ebus.device.{entity_class}",
                    "capabilities": {
                        name: {"type": "status", "properties": {property_key: {}}}
                        for name in capabilities
                    },
                }
            )
        )
    common = (
        "wire:\n  device_id_source: self\n  property_path_template: '{capability}/{property}'\n"
        "display:\n  name_template: '{display_name}'\n"
        "  fallback_name_template: '{instance_id}'\n"
    )
    (mappings / "panel.yaml").write_text(
        "entity_class: panel\nprofile: panel\nprofile_version: 1\n"
        "placement:\n  kind: root-device\n"
        + common
        + "discovery:\n  $description_owner: self\n  state_owner: self\n"
    )
    if child:
        template = f"  node_id_template: '{node_id_template}'\n" if node_id_template else ""
        (mappings / "circuit.yaml").write_text(
            "entity_class: circuit\nprofile: circuit\nprofile_version: 1\n"
            f"placement:\n  kind: node-on-parent\n{template}"
            + common
            + "discovery:\n  $description_owner: parent\n  state_owner: parent\n"
        )
    return catalogs, profiles, mappings


def _build(
    root: Path,
    instances: tuple[DeviceInstance, ...],
    *,
    capabilities: tuple[str, ...] = ("status",),
    property_key: str = "state",
    node_id_template: str | None = None,
    child: bool = False,
) -> BuiltGraph:
    catalogs, profiles, mappings = _tree(
        root,
        capabilities=capabilities,
        property_key=property_key,
        node_id_template=node_id_template,
        child=child,
    )
    return build_graph(
        DeviceManifest(instances=instances),
        load_mapping_table(mappings),
        load_profiles(profiles, catalog_dir=catalogs),
        instance_locks={},
        mqtt_cfg={},
    )


def _panel(instance_id: str = "p1") -> DeviceInstance:
    return DeviceInstance(entity_class="panel", instance_id=instance_id, display_name="Panel")


def _circuit(instance_id: str, display_name: str) -> DeviceInstance:
    return DeviceInstance(
        entity_class="circuit", instance_id=instance_id, display_name=display_name
    )


def test_a_capability_key_that_cannot_be_a_node_id_names_the_profile(tmp_path: Path) -> None:
    with pytest.raises(ProfileValidationError, match="capability key 'power_meter'"):
        _build(tmp_path, (_panel(),), capabilities=("power_meter",))


def test_a_property_key_that_cannot_be_a_property_id_names_the_profile(tmp_path: Path) -> None:
    with pytest.raises(ProfileValidationError, match="property key 'real_power'"):
        _build(tmp_path, (_panel(),), property_key="real_power")


def test_a_root_instance_id_that_cannot_be_a_device_id_names_the_instance(
    tmp_path: Path,
) -> None:
    with pytest.raises(ManifestValidationError, match="'panel' instance '84FEDC538C72'"):
        _build(tmp_path, (_panel("84FEDC538C72"),))


def test_a_composed_node_id_names_the_template_and_the_capability(tmp_path: Path) -> None:
    """The id a consumer cannot find in any file they wrote: human text from one source,
    a capability name from another, joined by this package."""
    with pytest.raises(ManifestValidationError) as excinfo:
        _build(
            tmp_path,
            (_panel(), _circuit("c1", "Main Panel")),
            capabilities=("status", "meter"),
            child=True,
            node_id_template="{display_name}",
        )
    message = str(excinfo.value)
    assert "'Main Panel-status'" in message
    assert "node_id_template '{display_name}'" in message
    assert "instance 'c1'" in message


def test_a_node_id_template_naming_an_unknown_field_says_which_fields_exist(
    tmp_path: Path,
) -> None:
    with pytest.raises(ManifestValidationError, match="names 'serial'"):
        _build(
            tmp_path,
            (_panel(), _circuit("c1", "Kitchen")),
            child=True,
            node_id_template="{serial}",
        )


def test_an_instance_published_as_a_node_keeps_its_own_id(tmp_path: Path) -> None:
    """Its instance id is not a device id, so the specification's set does not bind it."""
    graph = _build(
        tmp_path,
        (_panel(), _circuit("CIRCUIT_12", "kitchen")),
        child=True,
        node_id_template="{display_name}",
    )
    assert sorted(graph.devices) == ["p1"]
    assert "kitchen" in graph.devices["p1"].nodes()


def test_an_instance_no_descriptor_covers_keeps_its_own_id(tmp_path: Path) -> None:
    """Nothing builds it, so nothing of it reaches a topic."""
    graph = _build(
        tmp_path,
        (_panel(), DeviceInstance(entity_class="ghost", instance_id="Bad_Id", display_name="G")),
    )
    assert sorted(graph.devices) == ["p1"]
