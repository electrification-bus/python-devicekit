# ebus-devicekit

[![PyPI](https://img.shields.io/pypi/v/ebus-devicekit.svg)](https://pypi.org/project/ebus-devicekit/)
[![CI](https://github.com/electrification-bus/python-devicekit/actions/workflows/ci.yaml/badge.svg)](https://github.com/electrification-bus/python-devicekit/actions/workflows/ci.yaml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Build [Electrification Bus (eBus)](https://ebus.energy) Homie 5 device trees from declarative data: profiles that select capability properties by name, vendored spec catalogs that supply their types, and mapping descriptors that place them in a tree.

## Install

```bash
uv add ebus-devicekit     # or: pip install ebus-devicekit
```

Requires Python 3.11+ and brings `ebus-sdk` with it. The import package is `ebus_devicekit`.

## What this is, and what it is not

[`ebus-sdk`](https://github.com/electrification-bus/python-sdk) implements the specification: `$description`/`$state`, retained topics, value encoding, the LWT, `/set` decode. **You need it. You do not need this.**

`ebus-devicekit` sits on top and supplies one particular *way* of building a publisher, from declarative data rather than hand-written Python. It is house style, not protocol. A perfectly conformant eBus publisher can be written against the SDK alone.

## What it gives you

| | |
| --- | --- |
| **Profiles + vendored catalogs** | A profile selects capability properties *by name*; the vendored spec catalogs supply datatype, unit, `$format` and settability. A selection cannot drift from the specification by hand-copying a datatype, and per-phase patterns (`voltage-{a,b,c}`, `current-{a,b,c,n}`) expand from the catalog rather than being enumerated by hand. |
| **Mapping descriptors** | Declare whether an entity class is the root device or a child, and how node ids and topics render. |
| **Graph builder** | Walks manifest + mappings + profiles into an SDK `Device` tree. Opens no socket. |
| **Diff-only publishing** | A property bag and differ, so a tick republishes only what changed. |
| **`/set` routing** | A setter registry, coverage checking that fails loudly at construction when a settable property has no handler, and per-datatype payload coercion. |

## What is deliberately absent

**Device lifecycle**: connect, teardown, transport ownership, the will. That belongs to `ebus-sdk`; see [python-sdk#46](https://github.com/electrification-bus/python-sdk/issues/46). Putting it here would propagate a workaround to every consumer instead of removing the need for one.

**Domain knowledge.** No circuits, no meters, no relays. The resolver table that maps a device's own state onto wire properties stays with the device.

**The catalogs themselves.** Each consumer vendors its own and passes the directory explicitly. That is what keeps their specification-reconciliation cadences independent, and it is why `load_profiles` has no default paths: a module-relative default would resolve inside *this* library and silently load nothing.

## Usage

```python
from pathlib import Path

from ebus_devicekit import (
    DeviceInstance,
    DeviceManifest,
    Publisher,
    PropertyBag,
    build_graph,
    load_mapping_table,
    load_profiles,
)

profiles = load_profiles(
    Path("my_publisher/profiles"),
    catalog_dir=Path("my_publisher/catalogs"),
    overlays=("acme",),      # optional vendor deviations in profiles/acme/*.json
)
mapping = load_mapping_table(Path("my_publisher/mapping"))
mapping.validate_against(profiles)

manifest = DeviceManifest(
    instances=(DeviceInstance(entity_class="meter", instance_id="m1", display_name="Meter"),)
)

graph = build_graph(
    manifest,
    mapping,
    profiles,
    instance_locks={},       # see below: required, and empty is a real answer
    mqtt_cfg={"host": "127.0.0.1", "port": 1883},
)
# Connecting and tearing down are the SDK's, reached through the devices it built.
# `stop()` and the Last Will are `ebus_sdk.Device`'s; read its docs, not these.
graph.devices[graph.root_id].start_mqtt_client()

publisher = Publisher(graph)
bag = PropertyBag(values={})
bag.set("meter", "m1", "meter/active-power", 1234.5)
publisher.publish(bag)
```

`overlays` is a sequence of plain strings rather than an enum, and the order is yours: a shared library must not carry one vendor's vocabulary in the type signature of every consumer that imports it.

## Five things that catch consumers

**`instance_locks` is required, and `{}` is a real answer.** A profile says whether a capability's property *may* be settable; a lock answers it for one instance, from that instance's commissioning metadata. The narrowing only ever removes `$settable`, so a table that is accidentally empty publishes a writable property that should be read-only, which is wrong on the wire and silent. Requiring the argument makes forgetting it a `TypeError` instead. A device with no per-instance rules passes `{}` deliberately.

**Bringing your own MQTT client means owning the reconnect republish.** `build_graph` takes either `mqtt_cfg`, where the SDK builds and owns a client, or `mqttc`, where you inject one it never starts or stops. On the second path the SDK's own on-connect handler never runs, so nothing re-announces the retained tree after a broker reconnect, and you wire `graph.devices[graph.root_id].refresh_tree()` into your own handler. Omitting it fails silently in the worst direction: the first connect publishes correctly, and a broker that later restarts without persistence serves an empty retained store while your publisher believes it has already said everything. The specification requires the republish on every successful connection rather than only the first, and for a publish-only capability with no query surface, an empty store reads as a value the issuer never sent rather than as missing data.

**The manifest types are this package's.** `DeviceInstance` and `DeviceManifest` live in `ebus_devicekit.manifest`, not only the modules a consumer thinks of as "the wire layer". A consumer adopting this package deletes its own copies of them too.

**`Publisher.publish` returns what reached the broker**, not what it attempted. The two differ exactly when the SDK refuses a value, which is how a value outside a declared `$format` arrives. A refused key is deliberately not committed, so it is retried on the next round and logged each time, rather than cached as published and silently going stale.

**Import this package's types from this package.** Re-exporting `ProfileTable` or `MappingTable` through your own module fails `mypy --strict` with "does not explicitly export attribute", and the fix is the better architecture anyway, since re-exporting them claims an ownership you do not have. Note that a `src`-scoped mypy run will not catch it if the re-export is only reached from your tests.

## License

MIT. See [LICENSE](https://github.com/electrification-bus/python-devicekit/blob/main/LICENSE).
