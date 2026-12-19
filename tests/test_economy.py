"""M22: money of each people, prices from the town, a market to buy, sell and change in."""

import pytest

from read_the_sign import economy, system, tech
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


def _ws(test):
    for sd in range(8500, 8530):
        for b in system.system(sd).bodies:
            for site in b.sites if b.peoples else []:
                w = World(site.seed, site)
                towns = [lm for lm in w.landmarks.values() if lm.kind in ("village", "town") and lm.peoples and test(w.cultures[lm.peoples[0]])]
                if towns:
                    scene = start_scene(RunState(build_seed=site.seed, event_seed=11, site=site.ref), lambda _t: None)
                    scene = scene.actions()[0].run() or scene
                    ws = scene.actions()[0].run()
                    ws.write = lambda *_a: None
                    lm = towns[0]
                    return ws, lm, ws.world.cultures[lm.peoples[0]]
    pytest.skip("no such town")


def test_money_has_a_name_and_a_form_by_age():
    _w, _lm, c = _ws(lambda c: tech.level(c) >= 2)
    assert economy.form(c) in [f[1] for p in economy.FORMS.values() for f in p]
    assert economy.word(c).isalpha() and economy.money(c, 1).endswith(economy.form(c, 1))
    assert 0.3 < economy.rate(c) < 3


def test_buy_sell_and_change_in_a_market():
    ws, lm, c = _ws(lambda c: tech.level(c) >= economy.CHANGER)
    st = ws.state
    st.pos = list(lm.pos)
    st.inventory.append({"id": "rope", "rarity": "rare", "uses": 3})
    m = economy.MarketScene(st, ws.write, ws, lm, c)
    sell = next(a for a in m.actions() if a.plain.startswith("Sell your") and "rope" in a.plain)
    sell.run()
    got = st.money.get(str(c.index), 0)
    assert got > 0 and not any(i["id"] == "rope" for i in st.inventory)
    st.inventory.append({"id": "rope", "rarity": "rare", "uses": 3})
    again = next(a for a in m.actions() if a.plain.startswith("Sell your") and "rope" in a.plain)
    assert int(again.plain.split(" for ")[1].split()[0]) <= got  # selling the same thing twice: it sells for less
    st.money[str(c.index)] = 500
    buy = next(a for a in m.actions() if a.plain.startswith("Buy "))
    before = len(st.inventory)
    buy.run()
    assert st.money[str(c.index)] < 500 and (len(st.inventory) > before or st.vehicle or st.mount)
    other = next((o for o in ws.world.cultures if o.index != c.index), None)
    if other is not None:
        st.money[str(other.index)] = 40
        change = next(a for a in m.actions() if a.plain.startswith("Change your"))
        change.run()
        assert st.money[str(other.index)] == 0
    assert m.actions()[0].plain == "Leave the market"


def test_a_trouble_makes_its_needs_dear_and_fares_take_money():
    ws, lm, c = _ws(lambda c: True)
    st = ws.state
    food = {"id": "food", "name": "bread", "food": 6, "safe": True}
    plain = economy.price(ws, lm, c, food)
    economy.NEEDS["_test"] = ("nutritious",)
    ws.saga.saga.problem.key = ("_test",) + tuple(ws.saga.saga.problem.key[1:])
    ws.saga.saga.problem.place = str(lm.name)
    assert economy.price(ws, lm, c, food) > plain
    del economy.NEEDS["_test"]
    st.money = {str(c.index): 100}
    n = economy.fare(c, "train", [(0, 0)] * 10)
    assert economy.can_pay(ws.world, st, c, n)
    economy.spend(ws.world, st, c, n)
    assert st.money[str(c.index)] == 100 - n
    assert economy.take_half(st) > 0
