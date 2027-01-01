# ebus-devicekit

[![PyPI](https://img.shields.io/pypi/v/ebus-devicekit)](https://pypi.org/project/ebus-devicekit/)
[![CI](https://github.com/electrification-bus/python-devicekit/actions/workflows/ci.yaml/badge.svg)](https://github.com/electrification-bus/python-devicekit/actions/workflows/ci.yaml)
[![Python versions](https://img.shields.io/pypi/pyversions/ebus-devicekit.svg)](https://pypi.org/project/ebus-devicekit/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Build [Electrification Bus (eBus)](https://ebus.energy) Homie 5 device trees from declarative data: profiles that select capability properties by name, vendored spec catalogs that supply their types, and mapping descriptors that place them in a tree.

## Install

```bash
uv add ebus-devicekit     # or: pip install ebus-devicekit
```

Requires Python 3.11+ and brings `ebus-sdk` with it. The import package is `ebus_devicekit`.

## What this is, and what it is not

Any eBus implementation in Python, device-role or controller-role, almost certainly wants [`ebus-sdk`](https://github.com/electrification-bus/python-sdk). It implements the specification: `$description`/`$state`, retained topics, value encoding, the Last Will, `/set` decode. It is the dependency you cannot do without, and a fully conformant eBus publisher can be written against it alone.

This package is narrower, and most implementations do not want it. It is for a device-role publisher that would rather **describe** its device than **construct** it: one whose capabilities, properties, node placement and topic shape are declared in JSON and YAML that the package reads, instead of assembled in Python that a developer writes and maintains per device.

That trade is worth making when the description is the thing that changes. A profile selects capability properties by name and the vendored spec catalogs supply their types, so adding a property is an edit to data rather than to code, and a selection cannot drift from the specification by hand-copying a datatype. It is not worth making for a device whose tree is small, fixed, or best expressed directly; for that, build the `Device` yourself and skip this entirely.

Nothing here is normative, and nothing here is protocol. It is one way of building a publisher, held in one place so that several publishers share it.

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

**Bringing your own MQTT client means owning the reconnect republish.** `build_graph` takes either `mqtt_cfg`, where the SDK builds and owns a client, or `mqttc`, where you inject one it never starts or stops. On the second path the SDK's own on-connect handler never runs, so nothing re-announces the retained tree after a broker reconnect, and you wire `graph.devices[graph.root_id].refresh_tree()` into your own handler. Omitting it fails silently in the worst direction: the first connect publishes correctly, and a broker that later restarts without persistence serves an empty retained store while your publisher believes it has already said everything. An ordinary outage reaches the same loss without the broker restarting at all: the transport holds what you publish while the link is down, that hold is bounded and evicts its oldest entries, and a tree large enough to overflow it comes back missing whatever it dropped. One wiring answers both. The specification requires the republish on every successful connection rather than only the first, and for a publish-only capability with no query surface, an empty store reads as a value the issuer never sent rather than as missing data.

**You declare your instances with this package's types.** `DeviceInstance` and `DeviceManifest` come from `ebus_devicekit.manifest`, and `build_graph` takes them; there is no protocol or duck-typed shape to implement instead. Each instance carries a free-form `metadata` dict, which is where your own commissioning facts live and what the seams below are handed when they answer a question about one instance.

**Every id this package composes must be a Homie topic id.** A device id is an instance's `instance_id`, a node id is a profile's capability key or a rendered `node_id_template`, and a property id is a profile's property key. The specification allows lowercase `a-z`, `0-9` and the hyphen in each, and a value outside that set raises `ProfileValidationError` or `ManifestValidationError` naming the profile file, the instance or the template it came from. `homie_id_problem` is exported for an id you derive at commissioning from a serial or a MAC, and `ebus_sdk.sanitize_homie_id` coerces a rejected value into an accepted one. An instance placed as a node on its parent publishes no device topic of its own, so its `instance_id` is free of this.

**A `SetterHandler` runs on the MQTT client's network thread.** A `/set` arrives on the transport's loop, so your handler is concurrent with the thread calling `Publisher.publish` and with whatever state that thread reads; guard anything both touch. An exception raised by the handler is logged and swallowed, because propagating it would tear down the thread the transport runs on. Which thread a callback arrives on is the transport's to state, and `ebus-mqtt-client`'s README carries a per-mode table for it.

**`Publisher.publish` returns the keys `set_value` accepted**, not the keys it attempted. Two things make them differ: a value whose datatype or `$format` the SDK refuses, which is how a value outside a declared `$format` arrives, and any value offered through a root whose client was never started or has been stopped. A key that fails is deliberately not committed, so it is retried on the next round and logged each time, rather than cached as published and silently going stale. A publish issued while a started client's link is down is held by `ebus-mqtt-client` and flushed on the next connect, so an outage appears among the returned keys.

**Import this package's types from this package.** Re-exporting `ProfileTable` or `MappingTable` through your own module fails `mypy --strict` with "does not explicitly export attribute", and the fix is the better architecture anyway, since re-exporting them claims an ownership you do not have. Note that a `src`-scoped mypy run will not catch it if the re-export is only reached from your tests.

## Releases

See [CHANGELOG.md](CHANGELOG.md). 0.2.0 refreshed the package from the publisher it was extracted from and contains breaking changes to `build_graph` and `load_profiles`; read that entry before upgrading from 0.1.x.

## Releasing

The version has a single source of truth: `__version__` in `src/ebus_devicekit/__init__.py`. `pyproject.toml` reads it dynamically via `[tool.hatch.version]`, so the two cannot drift. To cut a release:

1. Bump `__version__` in `src/ebus_devicekit/__init__.py` (the only place), and finalize the `CHANGELOG.md` entry under a matching `## [X.Y.Z]` heading.
2. Commit it: `git commit -am "release: X.Y.Z"`.
3. Tag it to match, `v`-prefixed: `git tag vX.Y.Z`.
4. Push the tag: `git push origin vX.Y.Z` (a plain `git push` does not trigger a release).

Pushing a `v*` tag runs the publish workflow, which re-runs the full gate set against the tag, verifies the tag equals `v` + `__version__` (a mismatch fails the run before anything is published), builds the sdist and wheel, asserts the wheel carries every module and `py.typed`, publishes to PyPI via Trusted Publishing, and mirrors the release to GitHub Releases using the tag's changelog section.

Verifying the release may need the cache cleared rather than refreshed. For a minute or two after the tag a fresh resolve can serve the previous release, and `--refresh` is not enough. Clear the one package and lock again, `uv cache clean ebus-devicekit --force` then a plain `uv lock`, or resolve with `--no-cache`, which bypasses every package's cache for that run. The `--force` proceeds without waiting for the cache lock, which matters while other `uv` processes are running. The two PyPI indexes disagree during that window, in either direction, so check `https://pypi.org/simple/ebus-devicekit/` and retry rather than reading it as a failed publish.

Moving the `ebus-sdk` floor is a release in itself and is held to evidence: run the gates against the version the floor names, at both ends of the supported Python range, before raising it. The range carries no upper bound, because a cap on a library binds every consumer for the life of the release, and a consumer that must hold an older `ebus-sdk` pins it in its own lock.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to file Discussions, Issues and pull requests. Protocol behavior belongs in [`ebus-sdk`](https://github.com/electrification-bus/python-sdk), and device lifecycle with it; normative behavior tracks the [Electrification Bus specification](https://github.com/electrification-bus/specification). Nothing here may carry a consumer's vocabulary.

## License

MIT License. Copyright (c) 2026 Bill Flood, Clark Communications Corporation. See [LICENSE](LICENSE).
