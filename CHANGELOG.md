# Changelog

## [Unreleased]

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
