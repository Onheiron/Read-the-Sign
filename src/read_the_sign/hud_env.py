"""Where you are and how it feels (Carlo: "a tab with the current state and how it acts on my character: light and
sight, warmth, pressure, humidity, the air, the season and how long it lasts, the days of this world, winds").

Everything here is read from the simulation (climate.py, clock.py, the planet, survival), never made up for the page:
the journal's Now tab lays it out as a sheet, the HUD's header shows the few things you need at a glance."""

from __future__ import annotations

from . import climate, clock, items, marks, survival
from .ui.frame import wrap

Row = list[tuple[str, str]]
ARROW_FROM = {"north": "↓", "northeast": "↙", "east": "←", "southeast": "↖", "south": "↑", "southwest": "↗", "west": "→",
              "northwest": "↘"}  # where a wind blows to, from where it comes


def light_word(lit: float) -> str:
    for limit, word in ((0.05, "dark"), (0.2, "dim"), (0.45, "grey"), (0.75, "soft")):
        if lit < limit:
            return word
    return "bright"


def hours(h: float) -> str:
    """A span of hours as you would say it: "5h", "2 days 4h" (days of 24 hours, as your body counts them)."""
    h = max(0, round(h))
    if h < 48:
        return f"{h}h"
    d, r = divmod(h, 24)
    return f"{d} days" + (f" {r}h" if r else "")


def next_change(turn: int) -> tuple[str, int]:
    """What the light does next (dawn, day, dusk, night) and in how many hours."""
    now = clock.moment(turn).period
    for h in range(1, 4 * clock.day_length()):
        p = clock.moment(turn + h).period
        if p != now:
            return p, h
    return now, 0


def season_info(turn: int, event_seed: int) -> tuple[str, float, float, str]:
    """(this season, its length in hours, hours left of it, the next one)."""
    planet = clock._planet
    if planet is not None:
        from .alien import SEASONS

        year_h = planet.year_days * planet.day_hours
        s = ((planet.year(turn, clock._offset) + 0.125) % 1.0) * 4
        length = year_h / 4
        return SEASONS[int(s)], length, (1 - s % 1) * length, SEASONS[(int(s) + 1) % 4]
    name = clock.season(turn, event_seed)
    m = clock.moment(turn)
    length = clock.SEASON_DAYS * 24
    into = ((m.day - 1) % clock.SEASON_DAYS) * 24 + m.hour
    return name, length, length - into, clock.SEASONS[(clock.SEASONS.index(name) + 1) % 4]


class Env:
    """Everything about here and now, read once."""

    def __init__(self, ws) -> None:
        st, world, pos = ws.state, ws.world, tuple(ws.pos)
        self.ws, self.turn = ws, st.turn
        self.planet = world.planet
        self.weather = ws._weather()
        self.moment = clock.moment(st.turn)
        self.period = self.moment.period
        self.light = climate.light(st.turn, self.weather)
        self.temp = ws.temp_at(pos)
        self.feel = climate.feel(self.temp)
        self.real = climate.real(world, self.temp)  # the thermometer's degrees (on a world of another liquid they differ)
        self.past = getattr(self.planet, "genesis", None)
        self.humidity = climate.humidity(world, pos, self.weather)
        self.pressure = climate.pressure(world, pos)
        self.wind, self.wind_from = climate.wind(world, pos, st.turn, st.event_seed, self.weather)
        self.height = climate.height(world, pos)
        self.biome = world.biome_at(*pos)
        self.sight = ws._radius()
        self.season, self.season_h, self.season_left, self.next_season = season_info(st.turn, st.event_seed)
        self.change, self.change_in = next_change(st.turn)
        self.gravity = self.planet.gravity if self.planet is not None else 1.0

    def suns(self) -> list[str]:
        if self.planet is None:
            return ["the sun"] if self.period in ("day", "dawn", "dusk") else []
        return [str(s.name) for s in self.planet.suns_up(self.turn, clock._offset)]

    def moons(self) -> list[str]:
        return [str(m.name) for m in self.planet.moons_up(self.turn)] if self.planet is not None else []

    def effects(self) -> list[tuple[str, str]]:
        """How all this acts on you right now: (what, what it does), only what the rules really do."""
        ws, st = self.ws, self.ws.state
        out = []
        period = self.period
        if period == "night" and self.planet is not None and self.planet.second_light(self.turn):
            period = "dusk"
        if clock.SIGHT_PENALTY.get(period):
            out.append((f"{period.capitalize()}", f"you see {clock.SIGHT_PENALTY[period]} tiles less far"))
        if clock.SIGHT_PENALTY.get(self.weather):
            out.append((self.weather.capitalize(), f"you see {clock.SIGHT_PENALTY[self.weather]} tiles less far"))
        if self.period in ("night", "dusk") and items.bonus(st.inventory, "lantern"):
            out.append(("Lantern", f"you see {items.bonus(st.inventory, 'lantern')} tiles further in the dark"))
        elif self.period not in ("night", "dusk") and items.bonus(st.inventory, "spyglass"):
            out.append(("Spyglass", f"you see {items.bonus(st.inventory, 'spyglass')} tiles further"))
        if self.gravity > 1.25:
            out.append(("Heavy gravity", "Agility -1; every step tires you more; falls hurt"))
        elif self.gravity < 0.75:
            out.append(("Light gravity", "Agility +1"))
        from .scenes import ROUGH

        if self.biome in ROUGH:
            out.append((f"Rough ground ({self.biome})", "walking it tires you more"))
        if climate.frosty(self.temp):
            out.append(("Frost", "the plants curl tight; little is open to gather"))
        for why, table in survival.causes(st):
            out.append((why.capitalize(), ", ".join(f"{s} {v:+d}" for s, v in table.items())))
        if ws.state.unsure:
            out.append(("Lost", "you are not sure where you are: ways take longer, you may stray"))
        return out


def _rule(title: str, width: int) -> Row:
    return [(title + " ", "t"), ("─" * max(0, width - len(title) - 1), "d")]


def gauge(v: float, top: float, width: int, style: str, low: float = 0.0) -> Row:
    n = round(width * max(0.0, min(v - low, top - low)) / max(1e-9, top - low))
    return [("█" * n, style), ("░" * (width - n), "d")]


def day_bar(turn: int, width: int) -> tuple[Row, Row]:
    """One day of this world as a strip (night, dawn, day, dusk) and a mark under now."""
    length = clock.day_length()
    hour = clock.moment(turn).hour
    start = turn - hour
    look = {"day": ("█", "S"), "dawn": ("▓", "a"), "dusk": ("▓", "a"), "night": ("░", "D")}
    strip: Row = []
    for i in range(width):
        g, s = look.get(clock.moment(start + int(i * length / width)).period, ("░", "d"))
        strip.append((g, s))
    at = min(width - 1, int(hour / length * width))
    return strip, [(" " * at, ""), ("▲ now", "b")]


def season_bar(env: Env, width: int) -> tuple[Row, Row]:
    """The year in four seasons, and where in it you are."""
    order = clock.SEASONS
    if env.planet is not None:
        from .alien import SEASONS as order
    quarter = max(4, width // 4)
    strip: Row = []
    style = {"spring": "Mg", "summer": "S", "autumn": "a", "winter": "Mi"}
    for name in order:
        strip.append(((name + " " + "▬" * quarter)[:quarter - 1] + " ", style.get(name, "")))
    i = order.index(env.season)
    into = 1 - env.season_left / max(1, env.season_h)
    at = min(4 * quarter - 1, int((i + into) * quarter))
    return strip, [(" " * at, ""), ("▲ now", "b")]


def now_rows(ws, width: int) -> list[Row]:
    """The Now tab: here, the light, the warmth, the air, the time and the season, and what all that does to you."""
    if ws is None:
        return [[("Nothing yet.", "d")]]
    e = Env(ws)
    st = ws.state
    bar = max(8, min(26, width - 46))
    rows: list[Row] = []
    title = marks.plain(ws.place_title())
    when = e.moment.label() + (" of this world" if e.planet is not None else "")
    rows.append([(title, "b"), (f"  {e.biome}, {e.height} m above the sea", "d"),
                 (" " * max(2, width - len(title) - len(e.biome) - len(str(e.height)) - 21 - len(when)), ""), (when, "b")])
    rows.append([])

    def line(label: str, g: Row, value: str, word: str, wstyle: str = "d") -> Row:
        return [(f"{label:<11}", "")] + g + [(f" {value}".ljust(9), "b"), (word, wstyle)]

    rows.append(_rule("Light and sight", width))
    up = [("☀ " + s, "S") for s in e.suns()] + [("☾ " + m, "t") for m in e.moons()]
    sky: Row = []
    for piece in up:
        sky += [piece, ("  ", "")]
    rows.append(line("Light", gauge(e.light, 1, bar, "S"), f"{round(e.light * 100)}%", light_word(e.light), "b") + [("   ", "")] + sky)
    rows.append([(f"{'':<11}", ""), (f"{e.period.capitalize()}", "b"), (f", {e.weather}", "d"),
                 (f" · {e.change} in {hours(e.change_in)}" if e.change_in else "", "d")])
    from .perception import sight_radius

    base = max(1, sight_radius(ws.world, ws.pos, ws.character))
    tiles = f"{e.sight} tile" + ("s" if e.sight != 1 else "")
    rows.append(line("Sight", gauge(e.sight, max(base, e.sight), bar, "t"), tiles,
                     f"of {max(base, e.sight)} on a clear day · about {hours(e.sight * 2)} of walking"))
    rows.append([])

    rows.append(_rule("Warmth", width))
    tstyle = "Mi" if e.temp < 0 else "t" if e.temp < 15 else "g" if e.temp < 25 else "a" if e.temp < 32 else "Mk"
    body = f"{e.feel}, to a body made for {e.past.liquid_word()}" if e.past is not None and e.past.liquid not in ("", "water") else e.feel
    rows.append(line("Warmth", gauge(e.temp, 45, bar, tstyle, low=-25), f"{round(e.real)}°C", body, "b"))
    rows.append([])

    rows.append(_rule("Air and weather", width))
    rows.append(line("Pressure", gauge(e.pressure, 2, bar, "Mr"), f"{e.pressure:.2f}",
                     "bar" + (f" ({e.planet.air} air)" if e.planet is not None else "")))
    wet = "dry" if e.humidity < 0.3 else "fresh" if e.humidity < 0.55 else "damp" if e.humidity < 0.8 else "dripping"
    rows.append(line("Humidity", gauge(e.humidity, 1, bar, "Mr"), f"{round(e.humidity * 100)}%", wet))
    blow = climate.WINDS[e.wind] + ("" if e.wind == 0 else f" from the {e.wind_from}")
    rows.append(line("Wind", gauge(e.wind, len(climate.WINDS) - 1, bar, "Mm"), ARROW_FROM[e.wind_from] if e.wind else "·", blow))
    grav = "heavy" if e.gravity > 1.25 else "light" if e.gravity < 0.75 else "as at home"
    rows.append(line("Gravity", gauge(e.gravity, 2, bar, "Mh"), f"{e.gravity:.2f} g", grav))
    if e.past is not None:  # what the air is (genesis.py)
        for text in wrap(f"Air: {e.past.air_words(4)}. The cradle grew you lungs for it.", width - 11):
            rows.append([(f"{'':<11}", ""), (text, "d")])
    if e.planet is not None:
        for text in wrap(f"The air smells of {e.planet.smell}; there is {e.planet.sound}.", width - 11):
            rows.append([(f"{'':<11}", ""), (text, "d")])
    rows.append([])

    rows.append(_rule("Time and season", width))
    strip, mark = day_bar(st.turn, bar + 9)
    rows.append([(f"{'Day':<11}", "")] + strip + [(f"  {clock.day_length()} hours a day", "d")])
    rows.append([(f"{'':<11}", "")] + mark)
    sstrip, smark = season_bar(e, bar + 9)
    rows.append([(f"{'Year':<11}", "")] + sstrip)
    rows.append([(f"{'':<11}", "")] + smark)
    year = f"{e.planet.year_days} days of this world" if e.planet is not None else f"{4 * clock.SEASON_DAYS} days"
    rows.append([(f"{'Season':<11}", ""), (e.season.capitalize(), "b"), (f": lasts {hours(e.season_h)}, ", "d"),
                 (f"{e.next_season} in {hours(e.season_left)}", "b"), (f" · a year is {year}", "d")])
    left = survival.days_left(st) if getattr(ws, "cycle", False) else None
    if left is not None:
        rows.append(line("Your days", gauge(left, survival.LIFESPAN, bar, "g" if left > 10 else "a"),
                         f"{left}/{survival.LIFESPAN}", "days of 24 hours this body has left"))
    rows.append([])

    rows.append(_rule("What it does to you", width))
    fx = e.effects()
    if not fx:
        rows.append([("Nothing here holds you back.", "d")])
    for what, does in fx:
        rows.append([("• ", "a"), (f"{what}: ", "b"), (does, "")])
    return rows


def header(ws, words: bool = True) -> tuple[Row, Row, Row, Row]:
    """The HUD's lines about you and here: (the place), (time, season, warmth, weather, sky) and (your gauges, with the
    light) and (the days this body has left); `words` names each gauge when there is room."""
    e = Env(ws)
    st, c = ws.state, survival.current(ws.state)
    place: Row = [(marks.plain(ws.place_title()), "L")]
    sky = [("☀", "S")] * len(e.suns()) + [("☾", "t")] * len(e.moons())
    top: Row = [(e.moment.label(), "T"), (" · ", "d"), (e.season, "b"), (" · ", "d"), (f"{round(e.real)}°C {e.feel}", "b"),
                (" · ", "d"), (e.weather, "")]
    if sky:
        top += [(" · ", "d")] + sky

    def g(sym: str, sstyle: str, word: str, bar: Row, value: str) -> Row:
        return [(sym + " ", sstyle)] + ([(word + " ", "")] if words else []) + bar + [(f" {value}  ", "b")]

    gauges = g("♥", "Mk", "Health", gauge(st.hp, c.hp_max, 8 if words else 6, "g" if st.hp * 2 > c.hp_max else "Mk"), f"{st.hp}/{c.hp_max}")
    if getattr(ws, "survive", False):
        gauges += g("◒", "a", "Food", gauge(st.food, survival.FULL, 5, "g" if st.food > 3 else "a"), str(st.food))
        gauges += g("ϟ", "t", "Energy", gauge(st.energy, survival.FULL, 5, "g" if st.energy > 3 else "a"), str(st.energy))
    gauges += g("◉", "U", "Attention", gauge(st.attention, c.attention_max, 4, "U"), str(st.attention))
    gauges += g("☀", "S", "Light", gauge(e.light, 1, 5, "S"), light_word(e.light))
    from . import needs

    low = needs.least(st)  # M31: the gear that runs out first, or a need nothing answers
    if low is not None:
        name, hours = low
        gauges += [("▣ ", "Mk" if hours < 8 else "U")] + ([(name.split()[-1] + " ", "")] if words else []) + \
            [(f"{round(hours)}h  " if hours else "none!  ", "Mk" if hours < 8 else "b")]
    days: Row = []
    if getattr(ws, "cycle", False):  # the days this body has left on the planet
        left = survival.days_left(st)
        days = [("⧗ ", "a" if left <= 10 else "d"), (f"{left} days left" if words else f"{left}d", "a" if left <= 10 else "b")]
    return place, top, gauges, days
