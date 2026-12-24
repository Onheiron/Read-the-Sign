"""The fact store: entities with attributes, indexed for lookups.

An entity id is ``"<kind>:<n>"``. Every attribute is a fact ``(entity, attr, value)``;
hashable values are indexed so ``where(attr, value)`` is a dictionary lookup. Iteration
order is always insertion order (no sets), so the game is the same on every run.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator
from typing import Any


class Store:
    def __init__(self) -> None:
        self._facts: dict[str, dict[str, Any]] = {}
        self._index: dict[tuple[str, Hashable], dict[str, None]] = {}
        self._count: dict[str, int] = {}

    # writing -----------------------------------------------------------------
    def new(self, kind: str, **attrs: Any) -> str:
        n = self._count.get(kind, 0)
        self._count[kind] = n + 1
        eid = f"{kind}:{n}"
        self.put(eid, kind=kind, **attrs)
        return eid

    def put(self, eid: str, **attrs: Any) -> None:
        if eid not in self._facts:
            self._facts[eid] = {}
            if "kind" not in attrs:
                attrs = {"kind": eid.split(":", 1)[0], **attrs}
        for attr, value in attrs.items():
            self.set(eid, attr, value)

    def set(self, eid: str, attr: str, value: Any) -> None:
        facts = self._facts[eid]
        if attr in facts:
            self._unindex(eid, attr, facts[attr])
        facts[attr] = value
        if isinstance(value, Hashable):
            self._index.setdefault((attr, value), {})[eid] = None

    def drop(self, eid: str, attr: str) -> None:
        facts = self._facts[eid]
        if attr in facts:
            self._unindex(eid, attr, facts.pop(attr))

    def _unindex(self, eid: str, attr: str, value: Any) -> None:
        if isinstance(value, Hashable):
            bucket = self._index.get((attr, value))
            if bucket is not None:
                bucket.pop(eid, None)

    # reading -----------------------------------------------------------------
    def __contains__(self, eid: object) -> bool:
        return eid in self._facts

    def __iter__(self) -> Iterator[str]:
        return iter(self._facts)

    def get(self, eid: str, attr: str, default: Any = None) -> Any:
        return self._facts.get(eid, {}).get(attr, default)

    def attrs(self, eid: str) -> dict[str, Any]:
        return dict(self._facts[eid])

    def where(self, attr: str, value: Hashable) -> list[str]:
        return list(self._index.get((attr, value), {}))

    def of_kind(self, kind: str) -> list[str]:
        return self.where("kind", kind)

    # saving ------------------------------------------------------------------
    def dump(self) -> dict[str, Any]:
        return {"facts": self._facts, "count": self._count}

    @classmethod
    def load(cls, data: dict[str, Any]) -> Store:
        store = cls()
        for eid, facts in data["facts"].items():
            store.put(eid, **facts)
        store._count = dict(data["count"])
        return store
