# ebus-devicekit

[![CI](https://github.com/electrification-bus/python-devicekit/actions/workflows/ci.yaml/badge.svg)](https://github.com/electrification-bus/python-devicekit/actions/workflows/ci.yaml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

The producer-side **wire layer** for building [Electrification Bus (eBus)](https://ebus.energy) Homie 5 device trees from declarative data.

> **Status: extraction draft.** Lifted from [`ebus-panel-sim`](https://github.com/electrification-bus/distribution-enclosure-simulator), where this code has been in production use. Not yet published.

## What this is, and what it is not

[`ebus-sdk`](https://github.com/electrification-bus/python-sdk) implements the specification: `$description`/`$state`, retained topics, value encoding, the LWT, `/set` decode. **You need it. You do not need this.**

`ebus-devicekit` sits on top and supplies one particular *way* of building a producer, from declarative data rather than hand-written Python. It is house style, not protocol. A perfectly conformant eBus producer can be written against the SDK alone.

It exists because two simulators wanted the same machinery, and the alternative to sharing it was two copies that drift. That has already happened once: a retained-view helper was reimplemented in a second place and the copy omitted the retraction rule.

## What it gives you

| | |
| --- | --- |
| **Profiles + vendored catalogs** | A profile selects capability properties *by name*; the vendored spec catalogs supply datatype, unit, `$format` and settability. A selection cannot drift from the specification by hand-copying a datatype, and per-phase patterns (`voltage-{a,b,c}`, `current-{a,b,c,n}`) expand from the catalog rather than being enumerated by hand. |
| **Mapping descriptors** | Declare whether an entity class is the root device or a child, and how node ids and topics render. |
| **Graph builder** | Walks manifest + mappings + profiles into an SDK `Device` tree. Opens no socket. |
| **Diff-only publishing** | A property bag and differ, so a tick republishes only what changed. |
| **`/set` routing** | A setter registry, coverage checking that fails loudly at construction when a settable property has no handler, and per-datatype payload coercion. |

## What is deliberately absent

**Device lifecycle** — connect, teardown, transport ownership, the will. That belongs to `ebus-sdk`; see [python-sdk#46](https://github.com/electrification-bus/python-sdk/issues/46). Putting it here would propagate a workaround to every consumer instead of removing the need for one.

**Domain knowledge.** No circuits, no meters, no relays. The resolver table that maps a device's own state onto wire properties stays with the device.

**The catalogs themselves.** Each consumer vendors its own and passes the directory explicitly. That is what keeps their specification-reconciliation cadences independent, and it is why `load_profiles` has no default paths: a module-relative default would resolve inside *this* library and silently load nothing.

## Usage

```python
from pathlib import Path
from ebus_devicekit import build_graph, load_mapping_table, load_profiles

profiles = load_profiles(
    Path("my_sim/wire/profiles"),
    catalog_dir=Path("my_sim/wire/catalogs"),
    overlay="acme",          # optional vendor deviations in profiles/acme/*.json
)
mapping = load_mapping_table(Path("my_sim/wire/mapping"))
mapping.validate_against(profiles)

graph = build_graph(manifest, mapping, profiles, mqtt_cfg={"host": "127.0.0.1", "port": 1883})
```

`overlay` is a plain string rather than an enum on purpose: a shared library must not carry one vendor's name in the type signature of every consumer that imports it.

## Licence

MIT. See [LICENSE](https://github.com/electrification-bus/python-devicekit/blob/main/LICENSE).
