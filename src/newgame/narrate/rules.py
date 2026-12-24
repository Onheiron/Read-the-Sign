"""The rule database: every line the game says is a rule chosen by what the moment is.

A Rule belongs to a concept ("here", "land", "place"...) and names the facts it wants of
the moment (``when``). Of the rules whose facts all hold, the most specific one speaks;
a rule with no facts is the fallback every concept must have. Among a rule's lines the
narrator takes one it has not said yet. A ``once`` rule speaks once per run for each
``key`` of the moment.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .grammar import expand, symbols_in


@dataclass(frozen=True)
class Rule:
    concept: str
    say: tuple[str, ...]
    when: Mapping[str, Any] = field(default_factory=dict)
    once: bool = False
    id: str = ""

    def matches(self, query: Mapping[str, Any]) -> bool:
        for key, want in self.when.items():
            if key not in query:
                return False
            have = query[key]
            if callable(want):
                if not want(have):
                    return False
            elif isinstance(want, (tuple, frozenset, set)):
                if have not in want:
                    return False
            elif have != want:
                return False
        return True


# concept -> the facts a moment of that concept carries (for checking rules when the game starts)
CONCEPTS: dict[str, frozenset[str]] = {}
RULES: dict[str, list[Rule]] = {}


def concept(name: str, *keys: str) -> None:
    CONCEPTS[name] = frozenset(keys) | {"key"}


def rules(name: str, *entries: tuple[Mapping[str, Any], tuple[str, ...] | str] | Rule) -> None:
    out = RULES.setdefault(name, [])
    for i, entry in enumerate(entries):
        if isinstance(entry, Rule):
            rule = entry
        else:
            when, say = entry
            rule = Rule(name, (say,) if isinstance(say, str) else tuple(say), dict(when))
        out.append(Rule(rule.concept, rule.say, rule.when, rule.once, rule.id or f"{name}#{len(out)}.{i}"))


class Narrator:
    def __init__(self, words: Mapping[str, object], told: dict[str, float]) -> None:
        self.words = words
        self.told = told        # kept in Known: what was said, and when

    def say(self, concept_name: str, query: Mapping[str, Any], rng: random.Random, hour: float) -> str | None:
        found = [r for r in RULES.get(concept_name, ()) if r.matches(query)]
        key = str(query.get("key", ""))
        found = [r for r in found if not (r.once and f"once:{r.id}:{key}" in self.told)]
        if not found:
            return None
        top = max(len(r.when) for r in found)
        best = [r for r in found if len(r.when) == top]
        rule = rng.choice(best)
        fresh = [s for s in rule.say if f"line:{s}" not in self.told]
        line = rng.choice(fresh) if fresh else min(rule.say, key=lambda s: self.told.get(f"line:{s}", 0.0))
        self.told[f"line:{line}"] = hour
        if rule.once:
            self.told[f"once:{rule.id}:{key}"] = hour
        symbols = {**self.words, **{k: v for k, v in query.items() if isinstance(v, (str, list, tuple))}}
        return expand(line, symbols, rng)


def check(words: Mapping[str, object]) -> list[str]:
    """Every problem with the rules: a concept with no fallback, a symbol nothing fills."""
    problems = []
    for name, entries in RULES.items():
        if name not in CONCEPTS:
            problems.append(f"rules for undeclared concept {name!r}")
            continue
        if not any(not r.when for r in entries):
            problems.append(f"concept {name!r} has no fallback rule")
        for r in entries:
            for k in r.when:
                if k not in CONCEPTS[name]:
                    problems.append(f"{r.id}: wants {k!r}, which a {name!r} moment never has")
            for line in r.say:
                for sym in symbols_in(line):
                    if sym not in words and sym not in CONCEPTS[name]:
                        problems.append(f"{r.id}: #{sym}# is neither a word list nor a fact of {name!r}")
    for name in CONCEPTS:
        if name not in RULES:
            problems.append(f"concept {name!r} has no rules")
    return problems


Check = Callable[[Any], bool]
