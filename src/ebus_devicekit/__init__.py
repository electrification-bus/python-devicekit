"""ebus-devicekit: building eBus Homie 5 device trees from declarative data.

`ebus-sdk` implements the specification: `$description`/`$state`, retained topics,
value encoding, the LWT, `/set` decode. This package sits on top of it and supplies
one particular *way* of building a publisher, from declarative data rather than from
hand-written Python:

- **Profiles + vendored catalogs.** A profile selects capability properties by name;
  the vendored spec catalogs supply datatype, unit, `$format` and settability. A
  selection therefore cannot drift from the specification by hand-copying a datatype,
  and per-phase patterns (`voltage-{a,b,c}`, `current-{a,b,c,n}`) expand from the
  catalog rather than being enumerated by the consumer.
- **Mapping descriptors.** Declare whether an entity class is the root device or a
  child, and how its node ids and topics are rendered.
- **Graph builder.** Walks a manifest plus mappings plus profiles and produces the
  SDK `Device` tree. Opens no socket.
- **Diff-only publishing.** A property bag and differ so a tick republishes only
  what changed.
- **`/set` routing.** A setter registry, coverage checking that fails loudly at
  construction when a settable property has no handler, and per-datatype payload
  coercion.

None of this is normative. A conformant eBus publisher can be written against
`ebus-sdk` alone; this is house style, held in one place rather than copied per
consumer. Consumers vendor their own spec catalogs and pass the directories
explicitly, which keeps their specification reconciliation cadences independent.

Deliberately NOT here: device lifecycle (connect, teardown, transport ownership,
the will), which belongs to `ebus-sdk` (see python-sdk#46), and any domain
knowledge about a particular device class.
"""

from __future__ import annotations

from ebus_devicekit.exceptions import (
    ManifestValidationError,
    MissingSetterError,
    ProfileValidationError,
    WireError,
)
from ebus_devicekit.graph_builder import (
    BuiltGraph,
    InstanceFormats,
    InstanceLocks,
    OmitRootCapabilities,
    PropertyKey,
    build_graph,
    root_entity_class,
    root_instance_of,
)
from ebus_devicekit.homie_id import homie_id_problem
from ebus_devicekit.literal import LiteralForm, LiteralKind, format_literal, parse_literal_form
from ebus_devicekit.manifest import DeviceInstance, DeviceManifest
from ebus_devicekit.mapping_loader import MappingDescriptor, MappingTable, load_mapping_table
from ebus_devicekit.profile_loader import (
    Profile,
    ProfileCapability,
    ProfileProperty,
    ProfileTable,
    load_profiles,
)
from ebus_devicekit.property_bag import PropertyBag, PropertyDiffer
from ebus_devicekit.publisher import Publisher
from ebus_devicekit.set_router import (
    SetterHandler,
    SetterRegistry,
    check_setter_coverage,
    make_set_callback,
)

# Single source of truth for the distribution version: pyproject reads it from here
# via `[tool.hatch.version]`, and publish.yml refuses to release when the git tag
# disagrees. Bump it in this one place.
__version__ = "0.3.0"

__all__ = [
    "BuiltGraph",
    "DeviceInstance",
    "DeviceManifest",
    "InstanceFormats",
    "InstanceLocks",
    "LiteralForm",
    "LiteralKind",
    "ManifestValidationError",
    "MappingDescriptor",
    "MappingTable",
    "MissingSetterError",
    "OmitRootCapabilities",
    "Profile",
    "ProfileCapability",
    "ProfileProperty",
    "ProfileTable",
    "ProfileValidationError",
    "PropertyBag",
    "PropertyDiffer",
    "PropertyKey",
    "Publisher",
    "SetterHandler",
    "SetterRegistry",
    "WireError",
    "__version__",
    "build_graph",
    "check_setter_coverage",
    "format_literal",
    "homie_id_problem",
    "load_mapping_table",
    "load_profiles",
    "make_set_callback",
    "parse_literal_form",
    "root_entity_class",
    "root_instance_of",
]
