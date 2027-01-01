# Changelog

## [Unreleased]

## [0.3.0] - 2026-12-31

### Changed

- **Breaking: every id this package composes is checked against the Homie topic-id rule before a tree is built**, and a value outside lowercase `a-z`, `0-9` and the hyphen raises `ProfileValidationError` or `ManifestValidationError` naming where the id came from. A profile's capability key and property keys are checked at `load_profiles`, naming the profile file; an instance id is checked where it becomes a device id, naming the entity class and the instance; a rendered node id is checked after the template and the capability name are joined, naming both. `ebus-sdk` refuses such an id from 0.31.0 and logged a warning before it, so a consumer on this package's floor and one on the newest SDK met the same bad id at different moments and in different words; its message also carries the id alone, while a rendered node id appears in no file the consumer wrote. An instance placed as a node on its parent, or one whose entity class no mapping descriptor covers, publishes no device topic of its own, so its instance id is not checked.

### Added

- `homie_id_problem(value)` returns why a value cannot be a Homie topic id, or None, for a consumer deriving an id at commissioning from a serial or a MAC. `ebus_sdk.sanitize_homie_id` coerces a rejected value; it is not a predicate, because it also collapses runs of hyphens and strips a leading or trailing hyphen, which the specification permits, so comparing a value with its sanitized form rejects `a--b` and `-a`.

### Fixed

- A mapping descriptor whose `node_id_template` names a field this package does not supply raised a bare `KeyError` from inside graph building. It now raises `ManifestValidationError` naming the entity class, the template and the fields that exist.

## [0.2.3] - 2026-12-31

### Fixed

- The bring-your-own-transport republish obligation was motivated through a broker restarting without persistence alone, in the README and on `build_graph`'s `mqttc` parameter, which reads as an operator event. An ordinary outage loses the same retained topics with the broker's store intact: the transport holds what is published while the link is down, that hold is bounded and evicts its oldest entries, and a tree large enough to overflow it comes back missing whatever the hold dropped. Both cases are answered by the same `refresh_tree()` wiring, which is what the obligation already asked for.

## [0.2.2] - 2026-12-31

### Fixed

- Documentation claimed that `set_value` returns False for a transport that is not connected, and credited the uncommitted-key retry with getting a value published across an outage. `ebus-mqtt-client` sets `is_running` in `start()` and clears it in `stop()`, so a link that drops under a started client leaves the SDK's gate open: the client holds the publish, newest value per retained topic, flushes it on the next connect, and `set_value` reports success. An outage therefore appears among `Publisher.publish`'s returned keys rather than among its warnings, and the keys it returns are the ones `set_value` accepted rather than the ones the broker holds. Affected `Publisher.publish`'s docstring, the module docstring, the README and the 0.2.0 entry below, each corrected here and pinned by tests that fail if a dropped link reaches the publisher as a failure.

### Changed

- **Requires `ebus-sdk` 0.30, with no upper bound** (`>=0.30`), where it required `>=0.29,<0.30`. A cap on a library propagates to every application beneath it, so this one decided whether a downstream publisher could take an SDK release whatever its own pins said, and it made this package unsatisfiable on each `ebus-sdk` minor: the release that unblocked one minor was also the next block. The suite and `mypy --strict` were run against 0.30.0 at both ends of the supported Python range before the floor moved. A consumer that must hold an older `ebus-sdk` pins it in its own lock, where the choice binds nobody else. 0.30.0 removes an unsynchronized `is_running` check in both `start_mqtt_client()` methods, drops a non-UTF-8 `$description` rather than raising inside the Controller's inbound handler, and moves the `ebus-mqtt-client` floor to 0.10.0.
- `Publisher.publish`'s docstring states that the transport's hold is bounded and evicts its oldest entries, so a tree large enough to overflow it across one outage depends on the reconnect republish: the SDK forces that from its own on-connect handler, and a caller who passed `mqttc` wires it.
- `Publisher.publish`'s warning for a value that did not reach the broker reads "not published" where it read "publish refused". `set_value` returns False both for a value whose datatype or `$format` refuses it and for one it has no transport to publish through, such as a root whose client was never started or has been stopped, and the bool does not distinguish the two. Naming refusal described a producer error once per unsent value per tick in the case where the producer has nothing to fix; the SDK logs its own `reason=` naming the specific cause.

## [0.2.1] - 2026-12-31

### Changed

- **Requires `ebus-sdk` 0.29** (`>=0.29,<0.30`), where it required 0.28. The previous cap excluded 0.29 for no recorded reason, under a comment saying the cap was a convention rather than a recorded incompatibility, and that was enough to make this package unsatisfiable alongside a publisher needing 0.29's teardown API. A cap on a library binds every consumer for the life of the release, so it is worth only what it records: the suite, `ruff` and `mypy --strict` were run against 0.28.0 and 0.29.0 before this moved. Nothing 0.29 changed is surface this package touches, which alters `Device.stop()`, `declare_lost()` and the `Controller`'s handling of an empty `$description`.

## [0.2.0] - 2026-12-30

Refreshed from the sibling publisher this package was extracted from, whose copy had moved on, and every device-specific decision that copy carried is now an argument.

### Fixed

- **`Publisher.publish` committed values the SDK refused to publish.** It discarded `set_value`'s return and committed the whole diff. The return has been a bool since before `ebus-sdk` 0.20.1, so the discard was always latent; 0.28 is what makes it bite, because it refuses an outbound value its datatype cannot represent instead of coercing it through `str()`. Committing a refused value recorded that the broker held something it did not, and because the cache is what the next diff compares against, the next round carrying that value published nothing: the topic kept a stale value indefinitely, with one log line at the first refusal and silence afterwards. A refused key is now left uncommitted and logged, so it is retried every round and a persistent refusal is persistently visible.

### Changed

- **Breaking: `build_graph` requires `instance_locks`.** It replaces rather than merges, and there is no default. The narrowing only ever removes `$settable`, so a table that is quietly empty publishes a writable property that should be read-only: wrong on the wire, and silent. A device with no per-instance settability rules passes `instance_locks={}`.
- **Breaking: `build_graph` loses `priority_locked_by_relay`.** It copied the lock table and overrode one key, which is the composed predicate a caller now writes itself.
- **Breaking: `load_profiles` takes `overlays: Sequence[str]`** in place of `overlay: str | None`. Overlays merge in the order given, so a caller composing its list from more than one source can express that; previously only one overlay was reachable.
- **Breaking: `Publisher.publish` returns the keys `set_value` accepted**, where it returned the keys it attempted. They differ for a value whose datatype or `$format` the SDK refuses, and for any value offered through a root whose client was never started or has been stopped.
- A profile selecting a `$datatype` the SDK does not model now raises `ProfileValidationError` instead of publishing it as `string`. `$datatype` is a required Homie 5 attribute that consumers validate payloads against, so guessing produces a tree that is confidently wrong rather than obviously broken. An unmodeled *unit* still degrades to omission, which is the behavior Homie allows.

### Added

- `build_graph` takes `instance_formats`, deriving a `$format` that depends on the instance rather than on the capability, and `omit_root_capabilities`, answering which capabilities the root device leaves off for a capability a device publishes only when something else is present. Both are optional.
- `ebus_devicekit.literal`: the literal form of a published number, declared per property, so the published text is a property of the declaration rather than of whatever float the caller computed. A profile property may carry `literal` (`"integer"`, `"<n>dp"` or `"shortest"`) and `unvalued`.
- `DeviceInstance.description_name`, for a device whose `$description.name` differs from the label it publishes for itself, with `published_name` resolving the two.
- An overlay may remove a base capability or property with `null`, per RFC 7396. Removing one the base lacks, or every property of a capability, is an error.

## [0.1.0] - 2026-12-30

### Added

- First release. Profile loading with spec-catalog hydration, mapping descriptors, device-graph building onto an `ebus-sdk` `Device` tree, diff-only publishing, `/set` routing with coverage checking, the manifest types, and the exception hierarchy.
- `load_profiles` takes a plain `overlay: str | None` rather than an enum of named overlays, so no consumer carries one vendor's vocabulary in its own type signatures.
- `load_profiles` and `load_mapping_table` both require their data directories. A module-relative default resolves inside *this* library, so a consumer that omitted the argument would load an empty table and fail far downstream with "mapping table must have exactly one root-device descriptor", which is the symptom of an empty table rather than of a bad one.
- `make_property` is part of `graph_builder` rather than a public seam over the SDK. Its conditional key omission is the profile-to-SDK adapter, not a wrapper around `Node.add_property_from_dict`: an absent unit has to be missing from the spec dict rather than present as `None`, or the device declares an attribute it does not have.
- Every import in the package is asserted to resolve to the standard library, to the package itself, or to a declared dependency, checked over the AST so that it holds whatever happens to be installed.

### Deliberately absent

- Device lifecycle: connect, teardown, transport ownership, the will. That belongs to `ebus-sdk`; see [python-sdk#46](https://github.com/electrification-bus/python-sdk/issues/46). Carrying it here would propagate a workaround to every consumer instead of removing the need for one.
- Domain knowledge. Nothing here knows what a device measures: the table mapping a device's own state onto wire properties stays with the device.
- The spec catalogs themselves. Each consumer vendors its own and passes the directory, which is what keeps their specification-reconciliation cadences independent.
