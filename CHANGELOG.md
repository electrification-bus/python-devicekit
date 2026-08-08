# Changelog

## [Unreleased]

### Added

- Initial extraction from `ebus-panel-sim`, where this code has been in production use across four releases. Eight modules: profile loading with spec-catalog hydration, mapping descriptors, device-graph building, diff-only publishing, `/set` routing, the manifest types, and the exception hierarchy. Verified standalone: builds a real device tree with `ebus_panel_sim` imports blocked by a `sys.meta_path` hook.
- Two changes made on the way out, both because a shared library has obligations a private module does not. `load_profiles` takes a plain `overlay: str | None` rather than a `Literal["span", "reference"]`, so no consumer imports one panel vendor's name in its type signature. `load_profiles` and `load_mapping_table` both require their data directories: a module-relative default would resolve inside *this* library, and the consumer would load nothing and fail far downstream (measured: 47 panel-sim tests reporting "mapping table must have exactly one root-device descriptor", which is the symptom of an empty table, not of a bad one).
- `make_property` was inlined into `graph_builder` as `_make_property` rather than carried across as a public seam. An earlier analysis called it a no-op wrapper over `Node.add_property_from_dict`; it is not. Its conditional key omission is the profile-to-SDK adapter, and an absent unit must be missing from the spec dict rather than present as `None`, or the device declares an attribute it does not have.

### Deliberately absent

- Device lifecycle: connect, teardown, transport ownership, the will. That belongs to `ebus-sdk`; see [python-sdk#46](https://github.com/electrification-bus/python-sdk/issues/46). Carrying it here would propagate a workaround to every consumer instead of removing the need for one.
- Domain knowledge. `bag_builder`'s resolver table and everything it resolves stays with the device that owns it.
- The spec catalogs themselves. Each consumer vendors its own and passes the directory, which is what keeps their specification-reconciliation cadences independent.
