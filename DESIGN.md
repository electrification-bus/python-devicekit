# Extracting the wire layer out of ebus-panel-sim

## Direction

`ebus-panel-sim`'s `src/ebus_panel_sim/wire/` is the live copy and this repo is the stale one. python-devicekit's history is two commits, `1fcbb3d` and `8b7128e`, both from an August extraction experiment; DES's wire layer has moved on through `5bf5d6b`, and the drift is one-directional because nothing imports `ebus_devicekit` anywhere. The work is therefore a refresh of this repo from DES, followed by DES deleting what it sent, not DES adopting what is here.

Nothing constrains the refresh to be incremental. This repo is unpublished, has no remote, and has no consumer, so the moved modules can arrive in whatever shape is right rather than in whatever shape preserves an API.

`utility-meter-simulator`'s `DESIGN.md` records the opposite decision, to "copy nothing yet, and do not wait on a shared library", and names the condition under which to revisit it: the moment two implementations exist rather than one plus a guess. That decision is superseded, and the condition it named has been overtaken, because the simulators are now a series rather than a pair. An API derived from one implementation was the risk it priced; an API that every later simulator inherits by default is the larger one, which is why the seams below are stated as decisions to settle with DES now rather than to discover per consumer.

## What gates consumption, before any code moves

**The SDK pin is unsatisfiable against DES.** `pyproject.toml` here floors `ebus-sdk>=0.19,<0.20`; DES floors `>=0.20.1,<0.23` and `utility-meter-simulator` floors `>=0.20.1,<0.21`. No version satisfies both this repo and either consumer, so `uv add ebus-devicekit` fails in DES today whatever the code says. Every repo moves to the latest SDK, 0.28.0, which carries `ebus-mqtt-client` to 0.8.0 with it. A library's cap binds harder than an application's: DES's own comment on its cap makes that point, that the bound is "what pins anything depending on ebus-panel-sim", so after the refresh this repo's cap pins every simulator in the series and wants choosing deliberately rather than inheriting.

**There is no repository.** `electrification-bus/python-devicekit` does not exist on GitHub, and this checkout has no git remote. The PyPI name `ebus-devicekit` is unclaimed.

**There is no publish path.** `.github/workflows/` holds `ci.yaml` and no `publish.yml`. DES's and UMS's publish workflows are the template, including the wheel assertion that exists because `ebus-panel-sim` shipped four releases before anyone noticed its wheel had never built.

These three are independent of every question below and gate all of them.

## The publisher commits values the SDK refused to publish

This is a defect in a module the plan moves, it is byte-identical in both copies, and 0.28.0 is what makes it bite. Fixing it is the extraction's first job, not a follow-up.

`Publisher.publish` discards `set_value`'s return and commits the whole diff regardless (`publisher.py:33-35`, with `property_bag.py:53-56`). `Property.set_value` has returned `bool` since before 0.20.1, so the discard was always there; what changed is that 0.28.0 refuses an outbound value the datatype cannot represent rather than coercing it through `str()`. A refused value is therefore not published, and `commit()` writes it into `last_published` anyway, so the differ believes the broker holds it. The next tick carrying the same value produces no diff and publishes nothing.

Probed against the installed 0.28.0 on a panel-plus-circuit tree, with `cloud_connection="DISCONNECTED"` and `door_state="AJAR"`, each outside its declared `$format`: the retained topics keep their previous values, a second identical bad tick publishes nothing at all, and from a cold start four consecutive bad ticks never publish either topic once and log exactly two warnings, both on the first tick. After that the broker holds a stale value that a consumer reads as current, and nothing says so on the wire or in the log.

The bug is not new; its symptom inverted. Through 0.22 the SDK coerced an out-of-format value through `str()` and published it, which is a conformance defect and a visible one. From 0.28 it refuses and the publisher goes quiet, which is a correctness defect and a silent one. So the SDK bump did not introduce this, it changed what it looks like, and the fix therefore wants to land on top of DES's bump rather than before it.

DES confirmed the reproduction on a live tree and inventoried the exposure, which is two producer-supplied tick fields and no others: `door_state` and `cloud_connection`, both declared as plain `str`, both reaching a base-profile enum, so all three variants are affected identically. Every other enum property is derived from state the emitter controls or is already constrained, and `wifi_ssid` is correctly free text. `DISCONNECTED` against a declared `UNKNOWN,UNCONNECTED,CONNECTED` is the shape of the trap: the natural English word is the wrong one, so a careful producer falls in by writing the obvious thing.

The fix is two layers, and neither makes the other redundant. Here, commit only the keys whose `set_value` returned `True` and log the rest, which turns a permanent silence into a retry plus a warning every tick; this belongs here rather than in the DES copy because the same loop serves every simulator in the series. In DES, constrain the two tick fields the way it already constrains a third: `BESSCommunication` is a `Literal` whose members `emitter.py` derives with `get_args` and validates at runtime, raising rather than publishing. The pattern exists and was applied to one enum input out of three. With the tick boundary refusing bad values, the commit bug becomes unreachable from DES's tick path while still mattering for anything a profile or catalog change could introduce.

## The SDK migration ran first, and it is done in DES

The extraction's acceptance test is that DES's goldens did not move, so the extraction could not be the change that also moved the SDK: a golden that shifts under a combined change has two candidate causes and no way to tell them apart. DES bumped on its own, at `21ceb28`, and the extraction lands against that baseline.

Two things the bump established, both load-bearing here.

**The harness.** `ebus-mqtt-client` 0.4.0 to 0.8.0 holds every publish issued before the link is up and flushes it on connect, so paho's replay of what it still held cannot overwrite the tree the SDK republishes; the gate is `MqttClient._link_ready`, deliberately distinct from paho's `is_connected()`, and set only inside that flush. A `MagicMock` stores the `on_connect` assignment and never calls it, so every publish stayed in the hold: 278 of 975 DES tests failed, every one a `KeyError` on a retained topic that was never published. DES's fixture now delivers CONNACK itself (`tests/conftest.py:92-102`), guarded on `on_connect` no longer being the mock's own auto-created child, because `MqttClient.__init__` binds the real handler after construction.

This repo's `tests/conftest.py` patches the same path with a bare `MagicMock` and delivers no CONNACK, and so does `utility-meter-simulator`'s. Neither currently fails, because this repo has no tests and UMS's suite does not publish, and subscribes are not gated, so `rec.subscribed` keeps filling while nothing reaches `rec.published`. The harness that arrives with the moved tests has to be DES's version, not this repo's.

**The goldens came through byte-identical, and the reason matters more than the result.** 0.25.0 changed `$description` content in four ways that move published bytes by construction: `version` becomes the top 52 bits of the SHA-256 of the document without `version`, where it was epoch milliseconds; `type` is omitted for a device or node that has none, where it was `"type": null`; a property's `retained` is always a boolean; and a `json` property whose `format` is a dict publishes it as a JSON string rather than a nested object.

The first is invisible to the captures by construction: `test_reference_capture_publishes.py` pops `version` before digesting, precisely because epoch milliseconds were never stable. So byte-identity across the bump is not evidence about `version`. It is evidence about the other three, since the digest covers the rest of each document and did not move, which says nothing here ever published a null `type`, no `retained` was ever non-boolean, and no `json` property carries a dict format.

The version hash is what makes the gate after it meaningful. Under epoch milliseconds the goldens could never be stable across a republish; under a content hash an unchanged document keeps its version, so byte-identity becomes a property of the wire rather than an accident of timing, and the extraction can be held to it.

One API change arrives with the bump and touches only DES: the `Controller` property-changed callback now takes `new: str | None`, an annotation change following the removal-before-notify behavior.

Three further changes in range land on surface this plan concentrates. 0.28.0 raises `ValueError` for the producer input 0.25.0 warned about, from `homie.Property`'s constructor and therefore from `Node.add_property_from_dict()`, which is what `make_property` calls: `propertyRetainedNull`, `propertyDatatypeMissing`, `propertyDatatypeUnknown`, `propertyFormatMissing`, `propertyEnumFormatEmptyValue`, `propertyEnumFormatDuplicate` and `propertyColorFormatInvalid`. 0.22.0 makes `Device.__init__` raise when a child's id equals an ancestor's or a sibling's, where 0.20.1 appended with no check, which is a constraint `build_graph` now has to satisfy by construction. And 0.21.0 inserted `homie_domain` into `Device.__init__` ahead of `qos`, with no keyword-only marker, so a positional caller binds a QoS to a topic prefix and publishes under a wrong domain without raising; both call sites here pass by keyword.

## The validation gap sits across two repos

The two input-validation failures 0.28.0 introduces cannot be found by either repo's tests alone. This library ships no catalogs, no profiles and no manifests, so nothing here can feed `make_property` the input that now raises. DES ships exactly that data, and its suite exercises whichever shapes its own captures happen to cover. So the guard and the data that would trip it live in different repos, and the guards belong here before DES depends on the package rather than after.

## The boundary, module by module

The handoff's reading was that `graph_builder`, `profile_loader` and `mapping_loader` "need decoupling first". Reading them, the panel coupling is narrower than the import list suggests and sits in four named places, not throughout.

| Module | Destination | What has to change |
| --- | --- | --- |
| `property_bag` | python-devicekit | Nothing. The two copies are identical. |
| `publisher` | python-devicekit | Import paths. |
| `set_router` | python-devicekit | Import paths. |
| `mapping_loader` | python-devicekit | Import paths, and the required-directory argument this repo already decided on. |
| `literal` | python-devicekit | Import paths. It reaches only `re`, `dataclasses`, `decimal` and `typing`, and `profile_loader` now depends on it, so it cannot be left behind. |
| `profile_loader` | python-devicekit | The variant and release machinery becomes an overlay sequence. |
| `graph_builder` | python-devicekit | Three caller-supplied hooks, below. |
| `bag_builder` | split | The engine generalizes; the resolver table is the panel. |
| `_sdk_seam` | split | `make_property` to `graph_builder`; the lifecycle pair stays. |
| `manifest` | python-devicekit | Carry `description_name` and `published_name` across. |
| `exceptions` | python-devicekit | DES aliases `EmitterError` to `WireError`. |

`publisher`, `set_router` and `mapping_loader` differ from this repo's copies only in the import prefix and in the default-directory decision already recorded in the CHANGELOG, so the refresh for those three is the already-extracted file plus whatever DES has since changed, which for these is nothing.

## The seams `graph_builder` needs

DES's `build_graph` reaches `manifest_physics` for `EVSE_MIN_CHARGE_CURRENT_A`, `main_breaker_rating`, `priority_locked` and `relay_locked`. All four arrive through three module-level tables, each of which is already the right shape to be a parameter:

- `_INSTANCE_LOCKS` maps `(capability, property)` to a predicate over an instance's metadata, deciding whether that instance publishes the property as settable. `build_graph` already copies it per call and already mutates the copy for `priority_locked_by_relay`, so it already plumbs a caller's table everywhere it is read. Promote it to `instance_locks:`, and `priority_locked_by_relay` disappears: a caller that wants it composes `lambda md: priority_locked(md) or relay_locked(md)` itself, which is the line `build_graph` writes today.
- `_INSTANCE_FORMATS` maps `(capability, property)` to a function deriving that instance's `$format`. Its single entry is the EVSE charge-current ceiling. Promote it to `instance_formats:`.
- `_omitted_root_capabilities` is the only one that is not already a table. It asks two panel questions, whether any BESS is commissioned and whether the root has a main breaker rating, and answers with the capabilities to leave off the root device. Promote it to a caller-supplied `omit_root_capabilities(manifest, root_instance) -> frozenset[str]`.

With those three parameterized, `graph_builder`'s remaining non-SDK imports are the manifest types and the exceptions, both of which come along.

`instance_locks` is a required argument, and the table replaces rather than merges. Two defects in the current code argue for both. `graph_builder.py:342` reads `locks or _INSTANCE_LOCKS`, which is harmless while `:117` always passes a populated dict and a trap the moment the parameter is public, because `instance_locks={}` is precisely what a utility meter passes and falsiness would hand it SPAN's circuit locks. And merging would leave the library carrying one panel vendor's vocabulary as a standing default, so "which locks are in effect" would be a question answered in two repos. Replacing has a cost in the silent direction, since `_settable_for` only narrows and a dropped lock therefore reads as settable and publishes a writable property that should be read-only. Requiring the argument converts that from a quiet wrong answer into a `TypeError` at construction, which costs one line in each consumer and removes the failure mode rather than relying on someone reading the `$settable` hunk of a golden diff.

`description_name` needs no seam. It reaches the wire only as `DeviceInstance.published_name`, so it rides along inside the manifest types, and the panel-specific part is one comment recording that the MAIN 32 capture on r202639 carries each child device's id there: the comment is rewritten generically here and the observation stays in DES. `graph_builder.py:431`'s `_render_node_id` uses `display_name` rather than `published_name`, which is node-id templating and a different concept; substituting one for the other would change published node ids.

`_to_sdk_datatype`'s raise-rather-than-guess behavior is drift worth taking rather than reconciling. This repo still carries the hand-maintained name table with the silent `string` fallback that DES replaced; DES resolves by enum value and raises `ProfileValidationError` on a datatype the SDK does not model. Take DES's.

## The seam `profile_loader` needs

`load_profiles` here takes `overlay: str | None`, which was the right generalization and is now not quite enough. DES composes its overlay list from two sources, the variant's own overlays and the ones the panel's release build adds, and merges them in order: `overlays = (*_OVERLAYS[variant], *release_overlays(variant, release))`. A single optional overlay name cannot express that. The parameter becomes `overlays: Sequence[str] = ()`, and the consumer keeps both its `Variant` literal and its release-overlay mapping, which are panel vocabulary and belong in DES. The `firmware` import then has nowhere to be, which also removes the cycle in which `firmware` imports `Variant` from `profile_loader` while `profile_loader` imports `release_overlays` from `firmware`.

Everything else in `profile_loader`'s drift is behavior to take unchanged: `literal` and `unvalued` on `ProfileProperty`, overlay `null` removing a base capability or property per RFC 7396, and the guard against an overlay that empties a capability instead of removing it.

## `bag_builder` splits

The handoff put `bag_builder` on the probably-stays side and flagged that being wrong about it would change the plan's shape. It is partly wrong, and the shape does change, but not in a way that blocks anything.

The module is a panel-specific resolver table wrapped around a device-agnostic engine. The table is the bulk of it, is `EbusPanelSnapshot` accessors end to end, and stays in DES. The engine is the `Resolver` alias, `_panel_resolver`, `_constant`, `_BoundProperty`, the coverage check, the unvalued filter, the literal binding and the `build` loop. That engine is precisely the "mechanical and complete" property the module's docstring credits with killing a silent-drop defect, and it is what a second simulator most wants and would otherwise reimplement. `_panel_resolver` goes with it and is renamed: it adapts a getter that ignores the per-instance id, which is a root-or-singleton adapter with nothing panel about it.

The engine is already device-agnostic, not merely separable. Its only use of `snapshot` is the one line that hands it to a resolver, so `build(snapshot: EbusPanelSnapshot)` is a pass-through and the annotation is the whole of the coupling. DES proved it rather than argued it, by driving the unmodified `BagBuilder` against a hand-built meter snapshot with a three-entry `doe` resolver table: the coverage check, the unvalued skip, commissioning constants, `1dp` literal formatting and the `None`-skip all worked with no edit to the class.

Generalizing it means making `BagBuilder` generic in the snapshot type and turning four things into parameters. The resolver table is the first and is not a constructor argument today: `_RESOLVERS` is a module global that `__init__` merges into a local, which is what made the engine look injectable when it is not. Then the constant-valued paths that `WIRE_VALUE_PATHS` names and `wire_values` supplies; and the literal override, as its own parameter rather than as a consequence of the resolver choice, because `bess_meter_frame == "enclosure"` currently drives both through one argument and the engine must not know the word `bess`. DES then passes its table, its `WIRE_VALUE_PATHS`, and both overrides, keeping every panel decision on its side of the call.

One piece of the table generalizes with the engine. The per-collection resolver factories are byte-identical to each other except for which snapshot collection they index, so a single `collection_field(getter, field)` here replaces all of them, and a flat-device simulator wants it as much as a tree-shaped one does.

`bess_meter_frame` is the only resolver-shaped firmware convention, and the reason it will stay that way is worth recording as a rule rather than as a conclusion. DES carries three firmware conventions across three layers: one that changes a value, which is a snapshot problem; one that changes which properties exist, which is a profile-overlay problem; and only one that changes which frame the same quantity is published in, which is the resolver problem. The third is rare because it needs two defensible readings of one measurement, so a plain parameter is right and a selection mechanism is not.

This is the only piece with design risk, because it is the only one that needs a type parameter and the only one whose parameter list is not already written. It is also the only piece no consumer needs on day one, so it belongs after the first release rather than in it.

## `_sdk_seam` splits, and the two halves have different homes

`make_property` belongs in `graph_builder`. This repo's CHANGELOG already argued it is not a no-op wrapper, because its conditional key omission is the profile-to-SDK adapter and an absent unit has to be missing from the spec dict rather than present as `None`, and then inlined it. DES extracted it instead, for a reason local to DES: so `emitter.py` can name the injection point's type without importing `ebus_sdk`. That is a DES preference about DES's import graph, not a library concern, and this repo's `graph_builder` already imports `MqttDeviceTransport` from `ebus_sdk` directly.

`owned_client` and `will_for_root_id` stay in DES. Both are device lifecycle, which this repo's README names as deliberately absent on the grounds that carrying it here would propagate a workaround to every consumer instead of removing the need for one. Both exist because `Device` models three teardowns and implements one, which is filed as python-sdk#46. UMS will want the same two functions, and that wanting is the argument for closing python-sdk#46, not for moving them here.

## The catalogs stay with each consumer, and the spec pins prove it

The handoff read `catalogs/` as eBus-generic. They are generic in content and consumer-specific in revision, and the revision is what matters.

Each repo pins its own spec commit in `.ebus-spec.json` and guards the vendored copies against it. DES pins `7ee7ca9`, framework 0.9. UMS pins `4254526`, framework 0.7. For the four capabilities both declare, they are on different revisions:

| Capability | DES | UMS |
| --- | --- | --- |
| `info` | 0.3 | 0.2 |
| `meter` | 0.4 | 0.2 |
| `status` | 0.1 | 0.1 |
| `grid` | 0.2 | 0.1 |

UMS also declares four capabilities DES has no catalog for, `doe`, `price`, `demand` and `power-quality`. A catalog directory shipped from python-devicekit would force one spec pin on both consumers and make every spec reconciliation in either a release of this library. Keeping them out is what `load_profiles` having no default paths is for, and the README already says so. DES keeps `catalogs/`, `mapping/` and `profiles/` exactly where they are.

DES's `tests/test_catalog_drift.py` stays in DES with the catalogs it guards. UMS's `.ebus-spec.json` already records the intent to add a guard in its shape.

## Verification

DES's reference captures are the net, and they are better than a review. `src/ebus_panel_sim/reference_captures/` holds golden device trees per release and `tests/reference_capture_publishes.json` holds the expected publishes, so the question "did the extraction change the wire" has a mechanical answer: the goldens are byte-identical across the switch, or they are not. Run them before DES's `wire/` is touched and after it imports `ebus_devicekit`, and accept no diff. Nothing in this plan should be merged on the strength of the modules looking equivalent.

This repo needs its own tests, and it has none: `tests/` holds `__init__.py` and a `conftest.py` whose paho harness no test uses. The split of DES's wire tests follows the same rule as the code, that tests of the machinery move and tests of the data stay.

`tests/wire/` is not the boundary, and the direction of surprise runs opposite to the directory layout. Most of what sits inside it moves verbatim, needing nothing beyond the import prefix, because each file builds its own fixtures: `test_property_bag.py`, `test_sdk_seam.py`, `test_set_router.py`, `test_profile_overlay_remove.py` and `test_graph_builder_topology.py`. Almost everything outside it stays, being panel behavior, and the files that drive `wire/` from outside that directory are the larger body of code by far: `test_wire_units.py`, `test_variant.py`, `test_literal_form.py`, and the end-to-end `test_span_alpha_test_b2_variant.py` and `test_shared_meter.py`.

Three files split rather than move: `test_profile_mapping_validation.py`, whose `tmp_path` cross-check is generic while its assertions about the shipped table's entity classes are panel; `test_circuit_energy_frame.py`; and `test_literal_form.py`, whose parse and format cases are synthetic while its `WIRE_VALUE_PATHS` assertion is DES's. `test_graph_builder.py` stays, loading the panel's own profiles and mappings from the default directories.

`test_catalog_drift.py` is the file an import survey cannot find: it asserts about `wire/catalogs/*.json` without importing `ebus_panel_sim` at all, and it is the only guard on the vendored copies. It stays in DES with the catalogs, which is where the pin it checks lives.

Four things about the harness, all of which change how this is sequenced.

`tests/conftest.py` is duplicated, not moved. Many DES test files depend on `mock_paho`, `PahoRecorder` and `effective_retained`, so it has to stay there and also arrive here. Take the version that delivers CONNACK, not the one that predates DES's SDK bump, or the moved tests inherit the silent-publish failure described above.

There is no `tests/wire/conftest.py`, so the autouse `mock_paho` reaches every test in that directory whether it needs a transport or not, and only `test_sdk_seam.py` touches MQTT at all.

`test_sdk_seam.py`'s docstring is wrong about its own dependency: it claims to be broker-free via the autouse fixture, and copied to a directory with no `conftest.py` its tests pass, constructing a real client that never connects. The extraction does not have to sequence the harness ahead of that file.

Two repo-relative path constructions break the moment this package is a dependency rather than a sibling: `test_wire_units.py` and `test_catalog_drift.py` each build a catalogs path by walking up from the test file. Both want the catalogs located through `importlib.resources` off the package that owns them, which given that the catalogs stay is a DES-side fix, and the kind that only surfaces after the move. `test_wire_units.py`'s shipped-profile helper also hardcodes DES's three variant names, so moving its conversion half means injecting a profile corpus rather than calling `load_profiles` per variant.

One test this repo should have that DES cannot provide: the standalone check its CHANGELOG already claims. The entry says the extraction was "verified standalone: builds a real device tree with `ebus_panel_sim` imports blocked by a `sys.meta_path` hook", and nothing in the repo reproduces that. Make it a test, so that the next panel-domain import fails in CI rather than in a review.

## Phases and their gates

**DES reaches 0.28.0.** Done, at `21ceb28`, with the goldens byte-identical.

**The package is installable.** Create the GitHub repository, push, add `publish.yml` from DES's, and claim the PyPI name with a trusted publisher. DES's wheel assertion names the files it expects in the archive, which there are its wire data and reference captures; here the equivalent is the modules and `py.typed`, since this package ships no data. No release yet, because releasing now would publish the stale copy. Gate: CI green on the pushed repository, and a dry-run build that produces a wheel.

**The pin.** Set the floor against the measured behavior of the bump rather than against the changelog, with a cap chosen deliberately. Gate: `uv add ebus-devicekit` resolves in both consumers against their own pins.

**The modules that move, move.** Everything in the table above except `bag_builder`, with the `graph_builder` and `profile_loader` seams, the publisher's commit-on-success fix, DES's CONNACK-delivering fixture in place of this repo's, plus the moved tests and the import-guard test. Gate: `mypy --strict` clean over `src` and `tests`, the moved tests passing against this repo alone, and a test that a refused value is neither committed nor silently dropped. Then release.

**DES consumes it.** DES deletes the moved modules from `wire/`, imports `ebus_devicekit`, passes its own locks, formats, root-capability omission, overlays and data directories, and aliases `EmitterError` to `WireError` so that `test_all_exceptions_subclass_emitter_error` and `except EmitterError` keep meaning what they mean. Gate: the reference-capture goldens byte-identical against the regenerated baseline, and DES's full suite passing.

UMS is unblocked at the end of that phase. It gets catalog-driven profile hydration, including the per-phase pattern expansion its DESIGN.md singles out as "precisely this device's defining shape", the graph builder, diff-only publishing and `/set` routing, and it vendors its own catalogs against its own spec pin.

**The bag builder engine.** Generalize the engine, leave the table in DES, and let UMS supply a resolver table instead of writing a publish loop. Gate: the reference-capture goldens byte-identical again.

## What is still open

Four questions belong to the SDK rather than to either simulator, and are with the `python-sdk` session: whether a library on the SDK should express a range at all and what floor it should carry; the supported connect-path idiom for a test fixture with no live broker, since DES's 278 failures come from 0.8's pre-CONNACK hold against a MagicMocked paho and every later simulator will copy whichever fixture emerges; the supported pattern for a producer that builds a `Device` and then populates it, after 0.27.0 stopped a bare `Device(...)` being `ready`; and whether 0.25.0's four `$description` content changes are the complete set that moves bytes on the wire, which is what the enumerated golden diff is sized against.

Two measurements are DES's, and both are in flight there. A per-file classification of which assertions in its suite are generic mechanics and which are panel behavior, which the test split below is rewritten from rather than guessed at again. And a sweep of its vendored catalogs and profiles for the four shapes 0.28.0 now raises on, which answers whether the library inherits a data defect or a clean input contract: clean data is evidence for the contract, and unclean data is a bug this repo would otherwise receive at the switch.

## Errata

`pyproject.toml`'s wheel comment says `packages` carries "the YAML/JSON wire data (profiles, mapping, catalogs)". This package ships none of that and, per its own README, should not. The lesson the comment records about `force-include` is worth keeping; the parenthesis is not.
