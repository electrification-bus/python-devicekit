"""Every import in the package resolves to the standard library, to itself, or to a
declared dependency.

A library's import graph is part of its contract: an import of something absent from
``[project] dependencies`` installs for whoever happens to have that package and
fails for everyone else. Stating the rule as a closed set, rather than as a list of
things not to import, is what makes it hold against imports nobody has thought of
yet, and it needs no package installed to be checked.

The check is over the AST rather than over a live import, because an import that
resolves on this machine proves only that the machine has the package.
"""

from __future__ import annotations

import ast
import sys
import tomllib
from importlib.metadata import packages_distributions
from pathlib import Path

import pytest

_PACKAGE = "ebus_devicekit"
_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src" / _PACKAGE


def _declared_distributions() -> set[str]:
    """The distribution names in ``[project] dependencies``, without their specifiers."""
    raw = tomllib.loads((_ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    return {
        name
        for spec in raw
        # A specifier is the name followed by version/extra/marker punctuation.
        if (name := spec.split(";")[0].strip().split("[")[0].strip("<>=!~ 0123456789.,"))
    }


def _importable_from(distributions: set[str]) -> set[str]:
    """The top-level modules the given distributions provide, as installed.

    ``packages_distributions`` maps module to distributions, so it is inverted here.
    Distribution and module names diverge often enough that assuming they match
    would make this check wrong for exactly the dependencies worth checking:
    ``pyyaml`` provides ``yaml``.
    """
    wanted = {d.lower().replace("_", "-") for d in distributions}
    return {
        module
        for module, dists in packages_distributions().items()
        if any(d.lower().replace("_", "-") in wanted for d in dists)
    }


def _top_level_imports(path: Path) -> set[str]:
    """The absolute top-level module names one module imports.

    A relative import (``level`` above zero) is internal by construction and carries
    no name to check.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def _modules() -> list[Path]:
    return sorted(_SRC.rglob("*.py"))


def test_the_package_has_modules_to_check() -> None:
    """Guard the guard: a walker that found nothing would pass every assertion."""
    assert _modules()
    assert any(_top_level_imports(p) for p in _modules())


def test_the_dependencies_resolve_to_installed_modules() -> None:
    """A declared dependency that provides no importable module means the check
    below is comparing against an empty allowed set and cannot fail."""
    declared = _declared_distributions()
    assert declared
    assert _importable_from(declared)


@pytest.mark.parametrize("module", _modules(), ids=lambda p: p.name)
def test_a_module_imports_only_what_is_declared(module: Path) -> None:
    allowed = (
        set(sys.stdlib_module_names)
        | _importable_from(_declared_distributions())
        | {_PACKAGE, "__future__"}
    )
    undeclared = sorted(_top_level_imports(module) - allowed)
    assert not undeclared, (
        f"{module.relative_to(_ROOT)} imports {undeclared}, which is neither the "
        f"standard library, this package, nor a dependency declared in pyproject.toml"
    )
