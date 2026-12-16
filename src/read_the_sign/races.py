"""Procedural races for a planet: a name, a look, and the stats they lean toward.

A race does not fix an avatar's stats: it leans the odds (`modifiers` = tendencies, +2..-1). Its look is built from
those tendencies, so what you read matches what you get: a people that hears well has ears that show it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import rng
from .lang import Language

# the same order as character.STATS (kept here so races do not import the character)
STATS = ["Vigor", "Endurance", "Agility", "Stealth", "Perception", "Hearing", "Smell", "Instinct", "Intellect",
         "Memory", "Tongues", "Craft", "Presence", "Empathy", "Courage", "Calm", "Luck", "Attention"]

# a shape, by the body stat they lean toward most (or none)
SHAPES = {
    "Vigor": ["broad and heavy", "thick-limbed and massive", "hulking and slow-moving"],
    "Endurance": ["deep-chested and sturdy", "squat and barrel-bodied", "rangy and long-winded"],
    "Agility": ["long and lithe", "small and springy", "slender, with long jointed legs"],
    "Stealth": ["low and narrow", "small and soft-bodied", "lean and close to the ground"],
    None: ["tall and narrow", "short and round", "stooped and long-armed", "upright and spare", "long-necked and narrow",
           "squat and wide-hipped", "tall and thin-boned", "compact and neat"],
}
COVERINGS = ["skin like river stone", "fine {c} fur", "overlapping {c} scales", "a down of {c} feathers", "a soft {c} hide",
             "plates like bark", "smooth {c} skin", "a hard {c} shell on the back", "a coat of {c} bristles", "translucent skin",
             "{c} skin dusted with spots", "{c} skin ringed with darker bands"]
COLOURS = ["grey", "ochre", "blue-black", "copper", "pale green", "rust-red", "bone-white", "violet", "sand-coloured",
           "slate-blue", "amber", "mottled brown", "silver", "deep green"]
# what shows a gift, per stat
FEATURES = {
    "Vigor": ["heavy hands", "a thick neck"], "Endurance": ["a deep, slow breath", "a broad chest"],
    "Agility": ["long, quick fingers", "springing legs"], "Stealth": ["padded feet", "a body that folds small"],
    "Perception": ["large dark eyes", "eyes set wide on the head"], "Hearing": ["tall ears that turn at every sound", "wide ear-fans"],
    "Smell": ["a long, wet nose", "slit nostrils that flare and taste the air"],
    "Instinct": ["whiskers that twitch before danger", "a crest that bristles at threat"],
    "Intellect": ["a high, domed head", "quick, darting eyes"], "Memory": ["patterned scars they read like a diary", "slow, knowing eyes"],
    "Tongues": ["a throat that can make any sound", "a double tongue"], "Craft": ["six fine fingers", "small, precise hands"],
    "Presence": ["a crest that rises when they speak", "a voice that carries"], "Empathy": ["faces that show every feeling", "soft, watchful eyes"],
    "Courage": ["a straight, unflinching gaze", "battle-scars worn with pride"], "Calm": ["a slow heartbeat you can see", "still, folded hands"],
    "Luck": ["a lucky mark on the brow", "eyes of two colours"], "Attention": ["an unblinking stare", "a head that stays still while the eyes move"],
}
# how a people is told: gift words (their stats at "quite a lot") and failings (at "little")
GIFTS = {
    "Vigor": "strong", "Endurance": "tireless", "Agility": "quick", "Stealth": "silent-footed", "Perception": "keen-eyed",
    "Hearing": "sharp of hearing", "Smell": "keen-nosed", "Instinct": "quick to sense danger", "Intellect": "sharp-minded",
    "Memory": "long of memory", "Tongues": "quick with tongues", "Craft": "clever with their hands", "Presence": "commanding",
    "Empathy": "warm to strangers", "Courage": "bold", "Calm": "steady", "Luck": "strangely lucky", "Attention": "patient and watchful",
}
FAILINGS = {
    "Vigor": "frail", "Endurance": "quick to tire", "Agility": "clumsy", "Stealth": "loud", "Perception": "short-sighted",
    "Hearing": "dull of hearing", "Smell": "dull of smell", "Instinct": "blind to danger", "Intellect": "slow of thought",
    "Memory": "forgetful", "Tongues": "slow with words", "Craft": "awkward with tools", "Presence": "easy to overlook",
    "Empathy": "cold to others", "Courage": "timid", "Calm": "hot-tempered", "Luck": "unlucky", "Attention": "easily distracted",
}
BODY = ("Vigor", "Endurance", "Agility", "Stealth")


@dataclass
class Race:
    name: str
    body: str
    traits: list[str]
    weakness: str
    modifiers: dict[str, int] = field(default_factory=dict)  # tendencies: +2, +1 lean up, -1 leans down
    sight_bonus: int = 0

    def description(self) -> str:
        gifts = self.traits
        told = ", ".join(gifts[:-1]) + f" and {gifts[-1]}" if len(gifts) > 1 else gifts[0]
        return f"The {self.name} are {self.body}. They are {told}, but {self.weakness}."


def generate_races(seed: int, language: Language, count: int = 3, languages: list[Language] | None = None) -> list[Race]:
    r = rng.stream(seed, "races")
    taken: set[str] = set()
    races = []
    for i in range(count):
        # three gifts nobody else on the planet has, two failings among the rest
        ups = r.sample([s for s in STATS if s not in taken], 3)
        taken.update(ups)
        downs = r.sample([s for s in STATS if s not in ups], 2)
        mods = {ups[0]: 2, ups[1]: 1, ups[2]: 1, downs[0]: -1, downs[1]: -1}
        shape_by = next((s for s in ups if s in BODY), None)
        shape = r.choice(SHAPES[shape_by])
        cover = r.choice(COVERINGS).format(c=r.choice(COLOURS))
        feature = r.choice(FEATURES[ups[0]])
        body = f"{shape}, with {cover} and {feature}"
        races.append(Race(
            name=(languages[i] if languages else language).name(r, 2, 3),
            body=body,
            traits=[GIFTS[s] for s in ups],
            weakness=" and ".join(FAILINGS[s] for s in downs),
            modifiers=mods,
            sight_bonus=1 if "Perception" in ups else 0,
        ))
    return races
