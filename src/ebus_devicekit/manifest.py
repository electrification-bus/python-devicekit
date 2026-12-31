"""The consumer-supplied declaration of which entity instances exist.

Frozen and immutable: a consumer builds one and hands it to ``build_graph``, which
validates it against the mapping descriptors and profiles. There is no live mutation
API, so changing the set of instances means building a new tree.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DeviceInstance:
    entity_class: str
    instance_id: str
    display_name: str
    metadata: dict[str, str] = field(default_factory=dict)
    # The device's ``$description.name`` where it differs from ``display_name``.
    # A device may publish a human label for itself and still announce a different
    # name on its ``$description``, so the two are separate fields rather than one.
    description_name: str | None = None

    @property
    def published_name(self) -> str:
        """The ``$description.name`` the device publishes."""
        return self.display_name if self.description_name is None else self.description_name


@dataclass(frozen=True, slots=True)
class DeviceManifest:
    instances: tuple[DeviceInstance, ...]

    def get(self, entity_class: str, instance_id: str) -> DeviceInstance:
        for inst in self.instances:
            if inst.entity_class == entity_class and inst.instance_id == instance_id:
                return inst
        raise KeyError(
            f"No DeviceInstance with entity_class={entity_class!r}, instance_id={instance_id!r}"
        )

    def of_class(self, entity_class: str) -> tuple[DeviceInstance, ...]:
        return tuple(i for i in self.instances if i.entity_class == entity_class)
