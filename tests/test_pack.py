import json
from collections import Counter
from datetime import date

import pytest

from tools import pack as P

START = date(2026, 12, 20)


def test_next_pack_start_is_the_coming_sunday():
    assert P.next_pack_start(date(2026, 12, 17)) == START  # Thursday draft
    assert P.next_pack_start(date(2026, 12, 19)) == START  # Saturday publish
    assert P.next_pack_start(START) == date(2026, 12, 27)


def test_themes(cfg):
    assert P.choose_theme(cfg, START, []) == ("winter", None)  # holiday wins
    feb = date(2027, 2, 7)
    assert P.choose_theme(cfg, feb, []) == (None, None)
    published = [{"pack_id": f"2027-01-{d:02d}"} for d in (3, 10, 17)]
    assert P.choose_theme(cfg, feb, published)[0] == cfg["themes"]["rotation"][0]  # every 4th pack
    cfg["themes"]["force"] = "birds"
    assert P.choose_theme(cfg, feb, []) == ("birds", "birds")
    assert P.choose_theme(cfg, feb, [{"pack_id": "2027-01-31", "forced": "birds"}]) == (None, None)  # used once
    cfg["themes"]["mode"] = "off"
    assert P.choose_theme(cfg, START, []) == (None, None)


def test_select_fills_the_mix(cfg, state):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    counts = Counter(c["type"] for c in rec["cards"])
    assert counts == {"art": 12, "quote": 5, "word": 4, "history": 6, "calendar": 1}
    assert [c["slot"] for c in rec["cards"]] == list(range(1, 29))
    assert len({(c["type"], c["id"]) for c in rec["cards"]}) == 28
    days = [c["id"][:5] for c in rec["cards"] if c["type"] == "history"]
    assert len(set(days)) == len(days)  # one event per day
    assert all("12-20" <= d <= "12-26" for d in days)


def test_select_is_reproducible(cfg, state):
    a = P.select(cfg, START, [], date(2026, 12, 17))
    b = P.select(cfg, START, [], date(2026, 12, 17))
    assert a["cards"] == b["cards"]


def test_slot_order_is_not_regular(cfg, state):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    types = [c["type"] for c in rec["cards"]]
    assert types != sorted(types)
    # Odd and even slots (the LCG's alternating low bit) both get art.
    assert "art" in types[0::2] and "art" in types[1::2]


def test_no_repeats_until_the_pool_runs_out(cfg, state):
    first = P.select(cfg, START, [], date(2026, 12, 17))
    usage = {c["id"]: [first["start"]] for c in first["cards"] if c["type"] == "art"}
    (state / "art_usage.json").write_text(json.dumps(usage))
    second = P.select(cfg, date(2026, 12, 27), [first], date(2026, 12, 24))
    a1 = {c["id"] for c in first["cards"] if c["type"] == "art"}
    a2 = {c["id"] for c in second["cards"] if c["type"] == "art"}
    assert not a1 & a2


def test_filters_are_never_loosened(cfg, state, monkeypatch):
    monkeypatch.setattr(P, "eligible_art", lambda cfg: [])
    with pytest.raises(P.PackError, match="art: 0 of 12"):
        P.select(cfg, START, [], date(2026, 12, 17))


def test_vetoes_swap_only_vetoed_items(cfg, state, tmp_path, monkeypatch):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    art_ids = [c["id"] for c in rec["cards"] if c["type"] == "art"]
    monkeypatch.setattr(P, "vetoed", lambda: {art_ids[0]})
    before = json.loads(json.dumps(rec))
    after, swapped = P.apply_vetoes(rec, cfg)
    assert len(swapped) == 1
    changed = [(a, b) for a, b in zip(before["cards"], after["cards"]) if a != b]
    assert len(changed) == 1 and changed[0][0]["id"] == art_ids[0]
    assert changed[0][1]["id"] not in art_ids


def test_render_pack_validates_every_card(cfg, state):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    out = list(P.render_pack(rec, cfg))
    assert len(out) == 28
    assert all(len(data) == 96070 for _, _, data in out)


def test_forced_theme_applies_once_per_setting(cfg, state):
    feb = date(2027, 2, 7)
    cfg["themes"]["force"] = "birds"
    p1 = {"pack_id": "2027-01-31", "forced": "birds", "force_seen": "birds"}
    p2 = {"pack_id": "2027-02-07", "forced": None, "force_seen": P.force_seen(cfg, [p1], None)}
    assert p2["force_seen"] == "birds"
    # Not every other pack: the pack after the unforced one stays unforced too.
    assert P.choose_theme(cfg, date(2027, 2, 14), [p1, p2])[1] is None
    # Cleared, then set again: it applies again.
    cfg["themes"]["force"] = None
    p3 = {"pack_id": "2027-02-14", "forced": None, "force_seen": P.force_seen(cfg, [p1, p2], None)}
    cfg["themes"]["force"] = "birds"
    assert P.choose_theme(cfg, date(2027, 2, 21), [p1, p2, p3]) == ("birds", "birds")
    # A holiday pre-empts it: still pending for the pack after.
    hol = {"pack_id": "2026-12-20", "forced": None, "force_seen": P.force_seen(cfg, [], None)}
    assert hol["force_seen"] is None
    assert P.choose_theme(cfg, date(2027, 1, 3), [hol]) == ("birds", "birds")


def test_unseen_art_comes_before_the_artist_spread(cfg, state):
    """Six packs of 12: no work repeats while unseen ones remain."""
    from tools import publish
    published, seen, start = [], set(), START
    assert len(P.eligible_art(cfg)) >= 72
    for _ in range(6):
        rec = P.select(cfg, start, published, start)
        art = {c["id"] for c in rec["cards"] if c["type"] == "art"}
        assert not art & seen, start
        seen |= art
        published.append(rec)
        publish.record_usage(rec)
        start = date.fromordinal(start.toordinal() + 7)


def test_history_vetoes_keep_one_card_per_day(cfg, state, monkeypatch):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    hist = [c["id"] for c in rec["cards"] if c["type"] == "history"]
    monkeypatch.setattr(P, "vetoed", lambda: set(hist[:5]))
    after, swapped = P.apply_vetoes(rec, cfg)
    assert len(swapped) == 5
    recs = [P.history_item(c["id"]) for c in after["cards"] if c["type"] == "history"]
    days = [r["id"][:5] for r in recs]
    assert len(set(days)) == len(days) == 6
    assert sum(r["kind"] == "birth" for r in recs) <= 3
    assert not set(hist[:5]) & {r["id"] for r in recs}


def test_record_pins_render_settings(cfg, state):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    assert rec["render"]["captions"] is True
    cfg["display"]["art_captions"] = False
    assert P.settings(rec, cfg)["captions"] is True  # a later config edit doesn't reach it
    P.seal(rec, cfg)
    _, changed = P.changed_cards(rec, cfg)
    assert changed == [] and all(len(c["sha256"]) == 64 for c in rec["cards"])


def test_standard_preset_year_keeps_theme_labels_honest(cfg, state):
    """Standard (42 cards) for 14 weeks: every pack fills, and a pack carries a theme label
    only when at least a quarter of its art has that theme."""
    from tools import publish
    cfg["preset"] = "standard"
    published, start = [], START
    pool = P.art_pool()
    for _ in range(14):
        rec = P.select(cfg, start, published, start)
        assert len(rec["cards"]) == 42
        art = [c["id"] for c in rec["cards"] if c["type"] == "art"]
        if rec["theme"]:
            assert 4 * sum(rec["theme"] in pool[a]["themes"] for a in art) >= len(art)
        published.append(rec)
        publish.record_usage(rec)
        start = date.fromordinal(start.toordinal() + 7)


def test_upcoming_theme_works_are_kept_in_reserve(cfg, state):
    pool = eligible = P.eligible_art(cfg)
    tags = {r["id"]: r["themes"] for r in pool}
    order = P.art_candidates(cfg, "2027-01-03", None, {}, reserve={"maps"})
    maps = [i for i, a in enumerate(order) if "maps" in tags[a]]
    others = [i for i, a in enumerate(order) if "maps" not in tags[a]]
    assert min(maps) > max(others)  # unseen maps come after every other unseen work
    assert len(eligible) == len(order)


def test_holiday_themes_are_reserved_all_year(cfg):
    """A holiday's works stay in reserve months before the holiday (it comes back to back);
    themes off reserves nothing; the 12-pack horizon still covers rotation themes."""
    cfg = {**cfg, "themes": {"mode": "auto", "every_n_packs": 4, "rotation": ["maps", "birds"],
                             "holidays": [{"name": "winter", "from": "12-01", "to": "12-31"}],
                             "force": None}}
    june = P.reserved_themes(cfg, date(2027, 6, 6), [])
    assert "winter" in june and P.THEME_HORIZON == 12 and {"maps", "birds"} <= june
    assert P.reserved_themes({**cfg, "themes": {**cfg["themes"], "mode": "off"}}, date(2027, 6, 6), []) == set()


def test_reserve_holds_once_every_work_has_been_used(cfg):
    # After the pool cycles, ordinary packs still leave an upcoming theme's works alone.
    pool = P.eligible_art(cfg)
    tags = {r["id"]: r["themes"] for r in pool}
    usage = {r["id"]: ["2026-12-20"] for r in pool}
    order = P.art_candidates(cfg, "2027-06-06", None, usage, reserve={"maps"})
    maps = [i for i, a in enumerate(order) if "maps" in tags[a]]
    others = [i for i, a in enumerate(order) if "maps" not in tags[a]]
    assert maps and min(maps) > max(others)


def test_themed_quota_keeps_the_no_repeat_rule(cfg):
    ids = [r["id"] for r in P.eligible_art(cfg)]
    birds = [i for i in ids if "birds" in P.art_pool()[i]["themes"]]
    # Plenty of unseen art: only unseen birds may jump the queue.
    usage = {b: ["2027-01-03"] for b in birds[:3]}
    quota = P.themed_quota(ids, usage, "birds", "2027-04-04", 21)
    assert set(quota) == set(birds[3:])
    # Everything seen: birds used 6+ weeks ago may (as many as the pack's 21), last week's may not.
    usage = {i: ["2026-12-20"] for i in ids}
    usage[birds[0]] = ["2027-03-28"]
    quota = P.themed_quota(ids, usage, "birds", "2027-04-04", 21)
    assert len(quota) == 21 and set(quota) <= set(birds[1:])
    assert P.themed_quota(ids, usage, None, "2027-04-04", 21) == []


def test_artist_cap_does_not_cost_a_theme_its_label(cfg, state, monkeypatch):
    # Every bird is by one artist: the cap of two would leave a birds pack unlabelled.
    pool = {k: dict(v) for k, v in P.art_pool().items()}
    for r in pool.values():
        if "birds" in r["themes"]:
            r["artist"] = "One Hand"
    monkeypatch.setattr(P, "art_pool", lambda: pool)
    cfg["themes"]["holidays"] = []
    cfg["themes"]["force"] = "birds"
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    art = [c["id"] for c in rec["cards"] if c["type"] == "art"]
    assert rec["theme"] == "birds"
    assert sum("birds" in pool[a]["themes"] for a in art) == P.label_quota(len(art))


def test_themed_pack_reuses_its_theme_first(cfg):
    ids = [r["id"] for r in P.eligible_art(cfg)]
    birds = [i for i in ids if "birds" in P.art_pool()[i]["themes"]]
    usage = {i: ["2026-12-20"] for i in ids}  # everything seen 15 weeks before
    usage[birds[0]] = ["2027-03-28"]           # one bird used last week: not reused yet
    order = P.art_candidates(cfg, "2027-04-04", "birds", usage)
    assert set(order[:len(birds) - 1]) == set(birds[1:])
    assert birds[0] not in order[:len(ids) - 1]


def test_theme_label_needs_a_quarter_of_the_art():
    pool = P.art_pool()
    birds = [i for i in pool if "birds" in pool[i]["themes"]][:3]
    plain = [i for i in pool if not pool[i]["themes"]][:9]
    assert P.theme_label("birds", birds + plain) == "birds"
    assert P.theme_label("birds", birds[:2] + plain) is None
    assert P.theme_label(None, plain) is None
    # Standard's 21 works: a quarter is 6 (5 is 23.8%).
    birds = [i for i in pool if "birds" in pool[i]["themes"]][:6]
    plain = [i for i in pool if not pool[i]["themes"]][:16]
    assert P.theme_label("birds", birds[:5] + plain) is None
    assert P.theme_label("birds", birds + plain[:15]) == "birds"


def test_vetoes_recheck_the_theme_label(cfg, state, monkeypatch):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    assert rec["theme"] == "winter"
    winter = {i for i, r in P.art_pool().items() if "winter" in r["themes"]}
    monkeypatch.setattr(P, "vetoed", lambda: winter)  # every winter work vetoed
    after, swapped = P.apply_vetoes(rec, cfg)
    art = [c["id"] for c in after["cards"] if c["type"] == "art"]
    assert not set(art) & winter
    assert after["theme"] is None and after["theme_dropped"] == "winter"
    assert any(line.startswith("theme label winter → none") for line in swapped)


def test_veto_replacements_prefer_the_theme(cfg, state, monkeypatch):
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    pool = P.art_pool()
    first = next(c["id"] for c in rec["cards"] if c["type"] == "art" and "winter" in pool[c["id"]]["themes"])
    before = {k["id"] for k in rec["cards"]}
    monkeypatch.setattr(P, "vetoed", lambda: {first})
    after, _ = P.apply_vetoes(rec, cfg)
    new = next(c["id"] for c in after["cards"] if c["type"] == "art" and c["id"] not in before)
    assert "winter" in pool[new]["themes"] and after["theme"] == "winter"


@pytest.mark.parametrize("n_art", [0, 1, 2])
def test_small_custom_mix_takes_exactly_its_art(cfg, state, n_art):
    """A themed pack wants three theme works for its label, but never more art than the mix
    asks for (a negative remainder once took the whole pool)."""
    cfg["preset"] = "custom"
    cfg["custom_mix_per_week"] = {"art": n_art, "quote": 1, "word": 1, "history": 1, "calendar": 1}
    rec = P.select(cfg, START, [], date(2026, 12, 17))  # a winter pack
    assert sum(c["type"] == "art" for c in rec["cards"]) == n_art
    assert rec["theme"] is None and rec["theme_dropped"] == "winter"
    assert P.pick_art(["a"], {}, 0, Counter()) == [] and P.pick_art(["a"], {}, -3, Counter()) == []


def test_themed_quota_reuses_only_the_shortfall(cfg):
    """With 20 unseen works for a 21-work pack, the quota may add one repeat, not more."""
    ids = [r["id"] for r in P.eligible_art(cfg)]
    pool = P.art_pool()
    birds = [i for i in ids if "birds" in pool[i]["themes"]]
    plain = [i for i in ids if "birds" not in pool[i]["themes"]]
    usage = {i: ["2026-12-20"] for i in ids}
    for i in plain[:20]:
        del usage[i]  # 20 unseen works, none of them birds
    quota = P.themed_quota(ids, usage, "birds", "2027-04-04", 21)
    assert len(quota) == 1 and quota[0] in birds
    for i in plain[:21]:
        usage.pop(i, None)  # enough unseen works: no repeats at all
    assert P.themed_quota(ids, usage, "birds", "2027-04-04", 21) == []


def test_veto_replacement_keeps_the_label_over_the_artist_cap(cfg, state, monkeypatch):
    """Every winter work by one artist: a veto replacement takes another winter work over the
    cap, as select does, rather than drop the label."""
    pool = {k: dict(v) for k, v in P.art_pool().items()}
    for r in pool.values():
        if "winter" in r["themes"]:
            r["artist"] = "One Hand"
    monkeypatch.setattr(P, "art_pool", lambda: pool)
    rec = P.select(cfg, START, [], date(2026, 12, 17))
    art = [c["id"] for c in rec["cards"] if c["type"] == "art"]
    winter = [a for a in art if "winter" in pool[a]["themes"]]
    assert rec["theme"] == "winter" and len(winter) == P.label_quota(len(art))
    monkeypatch.setattr(P, "vetoed", lambda: {winter[0]})
    after, swapped = P.apply_vetoes(rec, cfg)
    new = [c["id"] for c in after["cards"] if c["type"] == "art" and c["id"] not in art]
    assert len(new) == 1 and "winter" in pool[new[0]]["themes"]
    assert after["theme"] == "winter" and not any("theme label" in s for s in swapped)


def test_a_holiday_pack_reuses_old_theme_works_for_its_label(cfg):
    """With unseen works left but no unseen winter ones, a winter (holiday) pack may reuse
    winter works 6+ weeks old up to its label quota; a rotation theme may not."""
    ids = [r["id"] for r in P.eligible_art(cfg)]
    pool = P.art_pool()
    winter = [i for i in ids if "winter" in pool[i]["themes"]]
    birds = [i for i in ids if "birds" in pool[i]["themes"]]
    usage = {i: ["2027-06-06"] for i in winter + birds}  # every winter and bird work seen, the rest unseen
    quota = P.themed_quota(ids, usage, "winter", "2027-12-05", 21, holiday=True)
    assert len(quota) == P.label_quota(21) and set(quota) <= set(winter)
    assert P.themed_quota(ids, usage, "birds", "2027-12-05", 21) == []
    general = [i for i in ids if i not in usage][:21]
    for size, available in [(2, 6), (21, 5)]:
        assert not P.themed_quota(general + winter[:available], usage, "winter",
                                  "2027-12-05", size, holiday=True)
    assert P.is_holiday(cfg, "winter", START)
    assert not P.is_holiday(cfg, "birds", START)
    assert not P.is_holiday(cfg, None, START)


def test_rotation_with_a_holiday_name_still_observes_no_repeat(cfg):
    cfg["themes"]["holidays"].append({"name": "botanical", "from": "04-15", "to": "04-30"})
    assert P.is_holiday(cfg, "botanical", date(2027, 4, 18))
    assert not P.is_holiday(cfg, "botanical", date(2027, 5, 2))


def test_simulation_restores_state_after_error(state, monkeypatch):
    import sys
    from tools import simulate
    original = P.source_commit

    def fail(start, weeks):
        assert P.STATE != state
        assert simulate.pub.PACKS.parent == P.STATE
        raise RuntimeError("simulation stopped")

    monkeypatch.setattr(simulate, "simulate", fail)
    monkeypatch.setattr(sys, "argv", ["simulate"])
    with pytest.raises(RuntimeError, match="simulation stopped"):
        simulate.main()
    assert P.STATE == state and simulate.pub.PACKS == state / "packs.json"
    assert P.source_commit is original


def test_large_reserved_series_is_spread_before_the_cycle_ends(cfg, monkeypatch):
    # Three 12-art packs left, including six works by one illustrator. Saving
    # all six until the end would force a pack over the two-per-artist cap.
    cfg["preset"] = "light"
    works = {str(i): dict(id=str(i), artist="Illustrator" if i < 6 else str(i),
                          themes=["botanical"] if i < 6 else [], layout="portrait")
             for i in range(36)}
    monkeypatch.setattr(P, "art_pool", lambda: works)
    monkeypatch.setattr(P, "vetoed", lambda: set())
    usage = {}
    for day in ("2027-02-07", "2027-02-14", "2027-02-21"):
        ids = P.art_candidates(cfg, day, None, usage, reserve={"botanical"})
        artists = Counter()
        selected = P.pick_art(ids, usage, 12, artists)
        assert artists["Illustrator"] == 2
        assert not usage.keys() & set(selected)
        usage.update({i: [day] for i in selected})
    assert len(usage) == len(works)
