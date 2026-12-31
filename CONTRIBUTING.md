# Contributing to python-devicekit

Thanks for your interest. This project (`ebus-devicekit`) builds [Electrification Bus (eBus)](https://ebus.energy) [Homie 5](https://homieiot.github.io) device trees from declarative data: profiles that select capability properties by name, vendored spec catalogs that supply their types, mapping descriptors that place them in a tree, diff-only publishing and `/set` routing.

It sits on top of [`ebus-sdk`](https://github.com/electrification-bus/python-sdk), which implements the specification. **You need the SDK. You do not need this.** A conformant eBus publisher can be written against the SDK alone; this package is one way of building one, from data rather than from hand-written Python.

## How to contribute

- Use [Discussions](https://github.com/electrification-bus/python-devicekit/discussions) for open-ended design questions, and [Issues](https://github.com/electrification-bus/python-devicekit/issues) for defects and concrete proposals.
- For substantive changes (public API surface, the profile or mapping schema, what the graph builder accepts), open a Discussion or Issue first so we can align on scope before you invest the effort.
- **Nothing here knows its consumers.** This package is shared between publishers that model different devices, so a device's vocabulary must not reach it: not in a type, not in a default, not in an example, not in a docstring. Where behavior varies per device, the variation arrives as an argument. The test suite asserts the import half of this rule; the prose half is a review matter, and it is the half that has slipped before.
- **Spec conformance is the north star for what reaches the wire.** When a change is normative (datatypes, `$format`, settability, topic structure), point to the specification section it implements. If the spec is ambiguous or wrong, file an Issue against the spec repo first and reference it here.
- **A library's dependency range binds every consumer** for the life of the release, so changing one is a deliberate act with its own justification, not a routine bump.
- **Keep comments to a minimum.** Self-explanatory code, with comments reserved for the non-obvious *why*: a spec quirk, a Homie nuance, a deliberate deviation. Do not add comments that restate the code.
- One commit per logical change is fine; we do not require squash or any particular branch naming.

## What "done" means

This package is published to PyPI, and a PyPI upload can never be replaced. An increment that lands behavior and leaves its documentation for later is not a smaller version of the change: it is a release whose docs contradict its code, and the correction costs another release.

A change is done when, in the same PR:

- **Prose it invalidates is fixed.** If a change makes a sentence in the README, `DEVELOPER.md` or a docstring untrue, that sentence is part of the change. A docstring describing a parameter the signature no longer has is the common case, and it has shipped here before.
- **Types its signatures name are reachable.** A public parameter annotated with a type a caller cannot import from `ebus_devicekit` forces them to depend on `ebus_sdk` directly, which is what a seam exists to spare them.
- **It carries its `CHANGELOG.md` entry**, under `[Unreleased]` or a version heading.
- **New behavior has a test that fails without it.** Say so in the PR, and say which. A test that passes against the previous commit is not evidence.
- **A test asserts the wire, not the model.** A publish that the SDK refused is invisible to an assertion that stops at the publisher's own state, which is precisely how a silently stale topic survives a green suite.
- **Caller obligations are written down where the caller will look.** If correct use requires the caller to do something, a `#` comment in our source does not reach them.

## Local development

Python >= 3.11 (developed and CI-tested on 3.11 and 3.14), managed with [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev                            # create .venv, install runtime + dev deps
uv run pre-commit install                      # install the pre-commit hooks
uv run pytest                                  # tests
uv run ruff check --fix src tests              # lint
uv run ruff format src tests                   # format
uv run mypy --strict src tests                 # type check (strict)
```

Every commit is validated by pre-commit, which runs the same gates CI runs. The mypy hook deliberately runs from the project venv rather than a pre-commit-managed one, so it resolves `ebus-sdk`'s real types instead of silently checking less than CI does.

## Releases

`ebus-devicekit` is published to [PyPI](https://pypi.org/project/ebus-devicekit/). Releases are tag-triggered: pushing a `v*` tag runs `.github/workflows/publish.yml`, which re-runs the gates against the tag, builds, asserts the built wheel carries every module and `py.typed`, uploads via PyPI trusted publishing (OIDC, no stored token), and mirrors the release to GitHub Releases using the tag's `CHANGELOG.md` section.

A release-worthy change bumps `__version__` in `src/ebus_devicekit/__init__.py`, the single source of truth, and adds a `CHANGELOG.md` entry under a matching `## [x.y.z]` heading. Do not restate the version in `pyproject.toml`; `[tool.hatch.version]` reads it. The publish workflow refuses to upload when the tag and `__version__` disagree, because a PyPI upload can never be replaced.

## Code of conduct

Be decent. Assume good faith, keep criticism about the code, and take disagreements to the evidence: the specification, the wire, or a failing test.
