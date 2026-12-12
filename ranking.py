"""Poker hand ranking and the leaderboard.

Cards are rank + suit strings like "AS" or "TH" (T = ten), same as draw.py.
A boat's score is its best 5 card poker hand. With more than 5 cards (more
than 5 checkpoints) the best 5 of the cards held are used. Suits never break
ties, so exactly equal hands share a position.

leaderboard(data) returns:
    {"ranked":     [ {position, tied, boat_id, boat, count, cards, best, name, description} ... ],
     "collecting": [ {boat_id, boat, count, cards} ... ],   # fewer than 5 cards so far
     "total": number of checkpoints}
"""
from collections import Counter
from itertools import combinations

RANK_VALUE = {r: v for v, r in enumerate("23456789TJQKA", start=2)}
SINGULAR = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight",
            9: "Nine", 10: "Ten", 11: "Jack", 12: "Queen", 13: "King", 14: "Ace"}
PLURAL = {2: "Twos", 3: "Threes", 4: "Fours", 5: "Fives", 6: "Sixes", 7: "Sevens", 8: "Eights",
          9: "Nines", 10: "Tens", 11: "Jacks", 12: "Queens", 13: "Kings", 14: "Aces"}

HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)

CATEGORY_NAMES = {
    HIGH_CARD: "High card", PAIR: "Pair", TWO_PAIR: "Two pair", TRIPS: "Three of a kind",
    STRAIGHT: "Straight", FLUSH: "Flush", FULL_HOUSE: "Full house",
    QUADS: "Four of a kind", STRAIGHT_FLUSH: "Straight flush",
}


def evaluate(cards):
    """Score exactly 5 cards. Returns (category, tiebreak tuple); bigger tuple = better hand."""
    values = [RANK_VALUE[c[0]] for c in cards]
    flush = len({c[1] for c in cards}) == 1

    uniq = sorted(set(values), reverse=True)
    straight_high = 0
    if len(uniq) == 5:
        if uniq[0] - uniq[4] == 4:
            straight_high = uniq[0]
        elif uniq == [14, 5, 4, 3, 2]:  # ace low straight (the wheel)
            straight_high = 5

    # Ranks grouped by how often they appear, biggest group first, then highest rank.
    groups = sorted(Counter(values).items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    shape = [n for _, n in groups]
    order = tuple(v for v, _ in groups)

    if straight_high and flush:
        return STRAIGHT_FLUSH, (straight_high,)
    if shape == [4, 1]:
        return QUADS, order
    if shape == [3, 2]:
        return FULL_HOUSE, order
    if flush:
        return FLUSH, order
    if straight_high:
        return STRAIGHT, (straight_high,)
    if shape == [3, 1, 1]:
        return TRIPS, order
    if shape == [2, 2, 1]:
        return TWO_PAIR, order
    if shape == [2, 1, 1, 1]:
        return PAIR, order
    return HIGH_CARD, order


def describe(key):
    """Human description of a score, e.g. 'Pair of Kings' or 'Full house, Kings over Fours'."""
    cat, tb = key
    if cat == STRAIGHT_FLUSH:
        return "Royal flush" if tb[0] == 14 else f"Straight flush, {SINGULAR[tb[0]]} high"
    if cat == QUADS:
        return f"Four of a kind, {PLURAL[tb[0]]}"
    if cat == FULL_HOUSE:
        return f"Full house, {PLURAL[tb[0]]} over {PLURAL[tb[1]]}"
    if cat == FLUSH:
        return f"Flush, {SINGULAR[tb[0]]} high"
    if cat == STRAIGHT:
        return f"Straight, {SINGULAR[tb[0]]} high"
    if cat == TRIPS:
        return f"Three of a kind, {PLURAL[tb[0]]}"
    if cat == TWO_PAIR:
        return f"Two pair, {PLURAL[tb[0]]} and {PLURAL[tb[1]]}"
    if cat == PAIR:
        return f"Pair of {PLURAL[tb[0]]}"
    return f"{SINGULAR[tb[0]]} high"


def _display_order(five, key):
    """Order the five cards so pairs/trips come first, like a poker table would show them."""
    counts = Counter(RANK_VALUE[c[0]] for c in five)
    if key[0] in (STRAIGHT, STRAIGHT_FLUSH) and key[1][0] == 5:  # wheel: 5 4 3 2 A
        return sorted(five, key=lambda c: (RANK_VALUE[c[0]] if RANK_VALUE[c[0]] != 14 else 1), reverse=True)
    return sorted(five, key=lambda c: (counts[RANK_VALUE[c[0]]], RANK_VALUE[c[0]]), reverse=True)


def best_hand(cards):
    """Best 5 card hand from the cards held, or None if fewer than 5.
    Returns {"key", "category", "name", "description", "cards"}."""
    if len(cards) < 5:
        return None
    best_key, best_five = max(
        ((evaluate(five), five) for five in combinations(cards, 5)),
        key=lambda pair: pair[0],
    )
    return {
        "key": best_key,
        "category": best_key[0],
        "name": CATEGORY_NAMES[best_key[0]] if best_key != (STRAIGHT_FLUSH, (14,)) else "Royal flush",
        "description": describe(best_key),
        "cards": _display_order(list(best_five), best_key),
    }


def leaderboard(data):
    boats = {b["id"]: b for b in data.get("boats", [])}
    total = len(data.get("checkpoints", []))
    rows = []
    for boat_id, boat in boats.items():
        # Hand in checkpoint order (draw time is a fine proxy and survives renumbering).
        hand = sorted(data.get("hands", {}).get(boat_id, []), key=lambda d: d.get("time", ""))
        cards = [d["card"] for d in hand if d.get("card")]
        rows.append({"boat_id": boat_id, "boat": boat["name"], "count": len(cards), "cards": cards})

    ranked, collecting = [], []
    for row in rows:
        best = best_hand(row["cards"])
        if best:
            ranked.append({**row, "best": best, "name": best["name"], "description": best["description"]})
        else:
            collecting.append(row)

    ranked.sort(key=lambda r: (r["best"]["key"], ), reverse=True)
    keys = [r["best"]["key"] for r in ranked]
    for r in ranked:
        r["position"] = 1 + sum(1 for k in keys if k > r["best"]["key"])
        r["tied"] = keys.count(r["best"]["key"]) > 1
    collecting.sort(key=lambda r: (-r["count"], r["boat_id"]))
    return {"ranked": ranked, "collecting": collecting, "total": total}
