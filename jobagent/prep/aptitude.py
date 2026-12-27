"""Aptitude questions: number and reasoning questions are made fresh each time, verbal ones are written by hand.

Every maker takes (rng, level 1-4) and returns (topic, question, right answer, wrong answers, worked explanation)."""
from __future__ import annotations

import hashlib
import math
import random
from datetime import date, timedelta
from fractions import Fraction

NAMES = ["Asha", "Ravi", "Meera", "John", "Fatima", "Karan", "Lena", "Omar", "Priya", "Tom"]


def _rs(n) -> str:
    return f"Rs {n:,.0f}" if float(n).is_integer() else f"Rs {n:,.2f}"


def _near(right: int, *guesses, unit=str) -> list[str]:
    """Wrong answers from typical mistakes first, then close numbers."""
    out, step = [], max(1, round(abs(right) * 0.1))
    fill = [right + step, right - step, right + 2 * step, right + 3 * step]
    for g in [*guesses, *fill]:
        if g != right and g > 0 and float(g).is_integer() and unit(int(g)) not in out:
            out.append(unit(int(g)))
    return out[:3]


# -------------------------------------------------------------- numbers
def percent(r, d):
    if d == 1:
        p, n = r.choice([5, 10, 15, 20, 25, 40]), r.randrange(200, 2001, 100)
        right = n * p // 100
        return "Percentages", f"What is {p}% of {n:,}?", str(right), _near(right, n * (p + 5) // 100, n // p, n - right), f"1% of {n:,} is {n / 100:g}. {p} x {n / 100:g} = {right}."
    if d == 2:
        n, p = r.randrange(400, 4001, 200), r.choice([10, 15, 20, 25, 30, 35])
        right = n * (100 - p) // 100
        return "Percentages", f"A bag priced at {_rs(n)} is sold at a {p}% discount. What does it cost?", _rs(right), _near(right, n * p // 100, n - p, n * (105 - p) // 100, unit=_rs), \
            f"The discount is {p}% of {n:,} = {n * p // 100:,}. {n:,} - {n * p // 100:,} = {right:,}."
    up, down = r.choice([(10, 20), (20, 10), (20, 25), (25, 20), (30, 10), (40, 25), (50, 20), (25, 40), (30, 30), (20, 20)])
    after = (100 + up) * (100 - down) / 100
    say = lambda x: "No change" if x == 0 else f"{abs(x):g}% {'increase' if x > 0 else 'decrease'}"
    right, wrong = say(after - 100), []
    for g in (up - down, 100 - after, down - up, after - 100 + 5, after - 100 - 6, 0):
        if say(g) != right and say(g) not in wrong:
            wrong.append(say(g))
    return "Percentages", f"A price rises by {up}% and then falls by {down}%. What is the overall change?", right, wrong[:3], \
        f"Start with 100. After the rise it is {100 + up}. {down}% of {100 + up} is {(100 + up) * down / 100:g}, so it ends at {after:g}."


def profit(r, d):
    cost, p = r.randrange(200, 3001, 100), r.choice([10, 15, 20, 25, 30])
    if d <= 2:
        sell = cost * (100 + p) // 100
        return "Profit and loss", f"An item bought for {_rs(cost)} is sold for {_rs(sell)}. What is the profit percentage?", f"{p}%", _near(p, p + 5, p - 5, round(100 * (sell - cost) / sell), unit=lambda x: f"{x}%"), \
            f"The profit is {sell - cost:,}. {sell - cost:,} / {cost:,} = {p}%."
    sell = cost * (100 - p) // 100
    return "Profit and loss", f"Selling a chair for {_rs(sell)} gives a {p}% loss. What did it cost?", _rs(cost), _near(cost, sell * (100 + p) // 100, sell + p, cost + 100, unit=_rs), \
        f"{sell:,} is {100 - p}% of the cost. {sell:,} / {(100 - p) / 100:g} = {cost:,}."


def ratio(r, d):
    a, b = r.choice([(2, 3), (3, 4), (4, 5), (3, 5), (5, 7), (2, 7)])
    part = r.randrange(20, 100, 5) * d
    total, right = part * (a + b), part * b
    if d <= 2:
        return "Ratios", f"{_rs(total)} is shared between A and B in the ratio {a}:{b}. How much does B get?", _rs(right), _near(right, part * a, total // 2, part * (b + 1), unit=_rs), \
            f"There are {a} + {b} = {a + b} parts of {part} each. B gets {b} x {part} = {right:,}."
    diff = part * (b - a)
    return "Ratios", f"A and B share money in the ratio {a}:{b}. B gets {_rs(diff)} more than A. What is the total?", _rs(total), _near(total, right, diff * (a + b), part * a, unit=_rs), \
        f"The difference is {b - a} part{'s' if b - a > 1 else ''}, so one part is {part}. The total is {a + b} x {part} = {total:,}."


def average(r, d):
    n, avg = r.randint(4, 6 + d), r.randint(12, 40)
    if d <= 2:
        new = avg + r.randint(1, 4)
        right = new * (n + 1) - avg * n
        return "Averages", f"The average of {n} numbers is {avg}. When one more number is added, the average becomes {new}. What was added?", str(right), _near(right, new, new * n, right - n), \
            f"The total goes from {n} x {avg} = {n * avg} to {n + 1} x {new} = {(n + 1) * new}. The difference is {right}."
    wrong_no, extra = r.randint(20, 60), r.randint(2, 6)
    return "Averages", f"The average of {n} numbers was worked out as {avg}, but one number was read as {wrong_no} when it was really {wrong_no + extra * n}. What is the correct average?", \
        str(avg + extra), _near(avg + extra, avg - extra, avg + extra * n, avg), f"The total was {extra * n} too low. Spread over {n} numbers, that adds {extra}: {avg} + {extra} = {avg + extra}."


def work(r, d):
    if d <= 2:
        a, b, t = r.choice([(3, 6, 2), (6, 12, 4), (10, 15, 6), (20, 30, 12), (12, 24, 8), (5, 20, 4), (15, 30, 10), (9, 18, 6), (24, 40, 15), (21, 28, 12)])
        return "Time and work", f"{NAMES[0]} finishes a job in {a} days and {NAMES[1]} in {b} days. How long do they need together?", f"{t} days", _near(t, (a + b) // 2, b - a, a + b, unit=lambda x: f"{x} days"), \
            f"Each day they do 1/{a} + 1/{b} = 1/{t} of the job, so it takes {t} days."
    a, b, t = r.choice([(4, 6, 12), (6, 9, 18), (10, 15, 30), (3, 4, 12), (8, 12, 24), (12, 20, 30), (12, 15, 60), (15, 20, 60)])
    return "Time and work", f"One pipe fills a tank in {a} hours and another empties it in {b} hours. Both are open. How long does an empty tank take to fill?", f"{t} hours", \
        _near(t, a + b, b - a, a * b, unit=lambda x: f"{x} hours"), f"Each hour the tank gains 1/{a} - 1/{b} = 1/{t}, so it takes {t} hours."


def train(r, d):
    ms = r.randint(2, 6) * 5
    if d <= 2:
        t = r.randrange(6, 21, 2)
        return "Speed and distance", f"A train {ms * t} m long runs at {ms * 18 // 5} km/h. How long does it take to pass a pole?", f"{t} seconds", _near(t, t + 4, t * 2, t - 2, unit=lambda x: f"{x} seconds"), \
            f"{ms * 18 // 5} km/h is {ms} m/s. {ms * t} / {ms} = {t} seconds."
    t, length = r.randrange(12, 31, 2), r.randrange(100, 181, 20)
    platform = ms * t - length
    if platform < 50:
        t, platform = t + 20, ms * (t + 20) - length
    return "Speed and distance", f"A train {length} m long crosses a platform {platform} m long at {ms * 18 // 5} km/h. How long does it take?", f"{t} seconds", \
        _near(t, round(platform / ms), round(length / ms), t + 5, unit=lambda x: f"{x} seconds"), f"It covers {length} + {platform} = {length + platform} m at {ms} m/s, which takes {t} seconds."


def boat(r, d):
    s, w, h = r.randint(8, 16), r.randint(2, 4), r.randint(2, 5)
    down = r.random() < 0.5
    v = s + w if down else s - w
    return "Speed and distance", f"A boat moves at {s} km/h in still water and the stream flows at {w} km/h. How long does it take to go {v * h} km {'down' if down else 'up'}stream?", f"{h} hours", \
        _near(h, h + 1, h + 2, h - 1, unit=lambda x: f"{x} hours"), f"The speed is {s} {'+' if down else '-'} {w} = {v} km/h. {v * h} / {v} = {h} hours."


def interest(r, d):
    p, rate, y = r.randrange(2000, 20001, 1000), r.choice([5, 8, 10, 12]), r.randint(2, 4)
    if d <= 2:
        right = p * rate * y // 100
        return "Interest", f"What is the simple interest on {_rs(p)} at {rate}% a year for {y} years?", _rs(right), _near(right, right // y, right + p, p * rate * (y + 1) // 100, unit=_rs), \
            f"{p:,} x {rate} / 100 = {p * rate // 100:,} a year. For {y} years that is {right:,}."
    rate = r.choice([10, 20])
    right = p * (100 + rate) ** 2 // 10000 - p
    return "Interest", f"What is the compound interest on {_rs(p)} at {rate}% a year for 2 years, compounded yearly?", _rs(right), _near(right, 2 * p * rate // 100, right + p, p * rate // 100, unit=_rs), \
        f"{p:,} x {1 + rate / 100:g} x {1 + rate / 100:g} = {right + p:,}. Take away {p:,} and {right:,} is left."


def chance(r, d):
    if d <= 2:
        t = r.choice([4, 5, 6, 7, 8, 9, 10])
        n = sum(a + b == t for a in range(1, 7) for b in range(1, 7))
        right = Fraction(n, 36)
        wrong = [str(f) for f in dict.fromkeys([Fraction(n + 1, 36), Fraction(1, 11), Fraction(max(1, n - 1), 36), Fraction(t, 36), Fraction(7, 12)]) if f != right]
        return "Probability", f"Two fair dice are rolled. What is the probability that the total is {t}?", str(right), wrong[:3], f"{n} of the 36 equally likely pairs add up to {t}, so it is {n}/36" + (f" = {right}." if str(right) != f"{n}/36" else ".")
    red, blue = r.randint(3, 6), r.randint(3, 6)
    n = red + blue
    right = Fraction(red * (red - 1), n * (n - 1))
    wrong = [str(f) for f in dict.fromkeys([Fraction(red * red, n * n), Fraction(red, n), Fraction(2, n), Fraction(red * blue, n * (n - 1)), Fraction(5, 7)]) if f != right]
    return "Probability", f"A bag has {red} red and {blue} blue balls. Two are drawn without putting the first back. What is the probability that both are red?", str(right), wrong[:3], \
        f"{red}/{n} x {red - 1}/{n - 1} = {right}."


def series(r, d):
    s = r.randint(2, 12)
    if d == 1:
        k = r.randint(3, 9)
        seq, why = [s + k * i for i in range(6)], f"Each number is {k} more than the last."
    elif d == 2:
        k, g = r.randint(2, 5), r.randint(1, 3)
        seq = [s]
        for i in range(5):
            seq.append(seq[-1] + k + g * i)
        why = f"The steps grow by {g}: {', '.join(str(b - a) for a, b in zip(seq, seq[1:]))}."
    elif d == 3:
        m, a = r.choice([2, 3]), r.randint(-2, 4) or 1
        seq = [r.randint(2, 6)]
        for _ in range(5):
            seq.append(seq[-1] * m + a)
        why = f"Multiply by {m} and {'add' if a > 0 else 'take away'} {abs(a)}."
        if seq[1] <= seq[0]:
            return series(r, d)
    else:
        a, b, k, m = r.randint(2, 9), r.randint(20, 40), r.randint(2, 5), r.randint(2, 5)
        seq = [a, b, a + k, b - m, a + 2 * k, b - 2 * m]
        why = f"Two series take turns: one goes up by {k}, the other goes down by {m}."
    return "Series", f"What comes next: {', '.join(map(str, seq[:5]))}, ?", str(seq[5]), _near(seq[5], 2 * seq[4] - seq[3], seq[5] + 2, seq[5] - 1, seq[5] + 1), why


def ages(r, d):
    s, k = r.randint(6, 14), r.randint(3, 5)
    y = s * (k - 2)  # in y years the parent is twice as old
    return "Ages", f"A mother is {k} times as old as her daughter. In {y} years she will be twice as old. How old is the mother now?", str(k * s), _near(k * s, s, k * s + y, k * (s + 1), k * (s - 1)), \
        f"Let the daughter be x. {k}x + {y} = 2(x + {y}), so {k - 2}x = {y} and x = {s}. The mother is {k * s}."


def factors(r, d):
    if r.random() < 0.5:
        g = r.choice([6, 8, 12, 15, 18])
        a, b = r.choice([(2, 3), (3, 4), (3, 5), (4, 5), (5, 7), (4, 9)])
        return "Numbers", f"What is the highest common factor of {g * a} and {g * b}?", str(g), _near(g, g // 2 if g % 2 == 0 else g * 2, g * 2, g * a * b, 3), \
            f"{g * a} = {g} x {a} and {g * b} = {g} x {b}. {a} and {b} share nothing else, so it is {g}."
    a, b, c = r.choice([(6, 8, 12), (4, 6, 10), (5, 6, 15), (8, 10, 20), (9, 12, 18), (10, 12, 15)])
    m = math.lcm(a, b, c)
    at = lambda x: f"{9 + x // 60}:{x % 60:02d}"
    return "Numbers", f"Three bells ring every {a}, {b} and {c} minutes. They ring together at 9:00. When do they next ring together?", at(m), [x for x in dict.fromkeys(map(at, [m // 2, m + 12, a + b + c, m + 30])) if x != at(m)][:3], \
        f"The lowest common multiple of {a}, {b} and {c} is {m}, so after {m} minutes."


def choose(r, d):
    n, k = r.randint(5, 7 + d // 2), 2 if d <= 2 else 3
    right = math.comb(n, k)
    return "Arrangements", f"In how many ways can you choose {k} people from {n}?", str(right), _near(right, math.perm(n, k), n * k, right + n), \
        f"{' x '.join(str(n - i) for i in range(k))} = {math.perm(n, k)}, divided by {math.factorial(k)} because the order doesn't matter: {right}."


def clock(r, d):
    h, m = r.randint(1, 11), 0 if d == 1 else 30 if d == 2 else r.choice([10, 20, 40, 50])
    a = abs(30 * h + m / 2 - 6 * m)
    right = int(min(a, 360 - a))
    if right == 0 or a != int(a):
        return clock(r, d)
    naive = abs(30 * h - 6 * m)
    return "Clocks", f"What is the smaller angle between the hands of a clock at {h}:{m:02d}?", f"{right} degrees", _near(right, min(naive, 360 - naive), right + 15, right - 15, right + 30, unit=lambda x: f"{x} degrees"), \
        f"The hour hand is at {30 * h + m / 2:g} degrees and the minute hand at {6 * m}. The smaller gap is {right}."


def table(r, d):
    shops, months = ["North", "South", "East", "West"], ["Jan", "Feb", "Mar"]
    rows = {s: [r.randrange(20, 81, 5) for _ in months] for s in shops}
    text = "Units sold (Jan, Feb, Mar)\n" + "\n".join(f"{s}: {', '.join(map(str, v))}" for s, v in rows.items()) + "\n\n"
    if d <= 2:
        i = r.randrange(3)
        right = sum(v[i] for v in rows.values())
        return "Data reading", text + f"How many units did all four shops sell in {months[i]}?", str(right), _near(right, right - 10, right + 10, right + 5, sum(v[(i + 1) % 3] for v in rows.values())), \
            f"{' + '.join(str(v[i]) for v in rows.values())} = {right}."
    totals = {s: sum(v) for s, v in rows.items()}
    best = max(totals.values())
    if list(totals.values()).count(best) > 1:
        return table(r, d)
    if d == 3:
        top = max(totals, key=totals.get)
        return "Data reading", text + "Which shop sold the most over the three months?", top, [s for s in shops if s != top], "Totals: " + ", ".join(f"{s} {n}" for s, n in totals.items()) + "."
    s = r.choice(shops)
    rows[s][0], rows[s][2] = r.choice([(20, 25), (40, 50), (40, 60), (50, 60), (20, 35), (60, 75), (50, 80), (25, 40)])
    text = "Units sold (Jan, Feb, Mar)\n" + "\n".join(f"{x}: {', '.join(map(str, v))}" for x, v in rows.items()) + "\n\n"
    a, _, c = rows[s]
    right = 100 * (c - a) // a
    return "Data reading", text + f"By what percentage did {s} grow from January to March?", f"{right}%", _near(right, c - a, round(100 * (c - a) / c), right + 10, unit=lambda x: f"{x}%"), \
        f"It grew by {c - a} from {a}. {c - a} / {a} = {right}%."


# ------------------------------------------------------------ reasoning
_WORDS = "BOOK TREE LAMP FISH ROAD MILK BIRD SHIP GOLD WIND CARD DESK FARM HAND KING".split()


def coded(r, d):
    a, b = r.sample(_WORDS, 2)
    k = r.choice([1, 2, -1] if d <= 2 else [2, 3, -2, -3])
    move = lambda w, k: "".join(chr((ord(c) - 65 + k) % 26 + 65) for c in w)
    code = (lambda w, k: move(w, k)) if d <= 3 else (lambda w, k: move(w, k)[::-1])
    right = code(b, k)
    wrong = [w for w in dict.fromkeys([code(b, k + 1), code(b, -k), code(b, k)[::-1], code(b, k + 2), code(b, k - 1)]) if w != right]
    why = f"Each letter moves {abs(k)} place{'s' if abs(k) > 1 else ''} {'forward' if k > 0 else 'back'}" + (", and the result is written backwards." if d > 3 else ".")
    return "Codes", f"If {a} is written as {code(a, k)}, how is {b} written?", right, wrong[:3], why


def direction(r, d):
    a, b, c = r.choice([(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15)])
    if d <= 2:
        return "Directions", f"You walk {a} km north and then {b} km east. How far are you from the start in a straight line?", f"{c} km", _near(c, a + b, b - a, c + 1, c + 2, unit=lambda x: f"{x} km"), \
            f"The two legs form a right angle. {a}^2 + {b}^2 = {a * a + b * b}, and its square root is {c}."
    face, turns = r.randrange(4), [r.choice(["right", "left", "around"]) for _ in range(d)]
    names = ["north", "east", "south", "west"]
    end = (face + sum({"right": 1, "left": -1, "around": 2}[t] for t in turns)) % 4
    say = ", then ".join(f"turn {t}" for t in turns)
    path = [names[(face + sum({"right": 1, "left": -1, "around": 2}[t] for t in turns[:i + 1])) % 4] for i in range(d)]
    return "Directions", f"You face {names[face]}. You {say}. Which way do you face now?", names[end].capitalize(), [n.capitalize() for i, n in enumerate(names) if i != end], f"{names[face].capitalize()}, then {', then '.join(path)}."


def letters(r, d):
    start, step = r.randrange(0, 5), r.randint(1, 3)
    pos = [start]
    for i in range(4):
        pos.append(pos[-1] + step + (i if d >= 2 else 0))
    if pos[-1] > 25:
        return letters(r, d)
    L = lambda i: chr(65 + i % 26)
    right = L(pos[4])
    return "Series", f"Which letter comes next: {', '.join(L(p) for p in pos[:4])}, ?", right, [L(pos[4] + k) for k in (1, -1, 2)], \
        f"The steps are {', '.join(str(b - a) for a, b in zip(pos, pos[1:]))}."


def row(r, d):
    p, q = r.randint(5, 15), r.randint(5, 15)
    n = p + q - 1
    if d <= 2:
        who = r.choice(NAMES)
        return "Order", f"{who} is number {p} from the left and number {q} from the right in a row. How many people are in the row?", str(n), _near(n, p + q, p + q + 1, abs(p - q) or 3), f"{who} is counted twice, so it is {p} + {q} - 1 = {n}."
    gap = r.randint(3, 8)
    a, b = r.sample(NAMES, 2)
    n = p + q + gap
    return "Order", f"{a} is number {p} from the left, {b} is number {q} from the right, and {gap} people stand between them. {a} is to the left of {b}. How many people are in the row?", str(n), _near(n, n + 1, n - 1, p + q - gap), \
        f"{p} up to {a}, {gap} between and {q} from {b} on: {p} + {gap} + {q} = {n}."


def ranking(r, d):
    n = 4 if d <= 2 else 5
    order = r.sample(NAMES, n)
    clues = [f"{a} is taller than {b}." for a, b in zip(order, order[1:])]
    r.shuffle(clues)
    i = r.choice([0, n - 1] if d <= 2 else [1, 2, 3])
    ask = "the tallest" if i == 0 else "the shortest" if i == n - 1 else {1: "the second tallest", 2: "in the middle", 3: "the second shortest"}[i]
    right = order[i]
    return "Order", " ".join(clues) + f" Who is {ask}?", right, r.sample([x for x in order if x != right], 3), "From tall to short: " + ", ".join(order) + "."


_KINDS = [("painters", "singers", "dancers"), ("pens", "tools", "gifts"), ("roses", "plants", "gifts"), ("coders", "readers", "runners"), ("maps", "books", "records"), ("cups", "bowls", "toys")]


def logic(r, d):
    a, b, c = r.choice(_KINDS)
    form = r.randrange(3 if d >= 2 else 1)
    if form == 0:
        s, right, wrong = f"All {a} are {b}. All {b} are {c}.", f"All {a} are {c}", [f"All {c} are {a}", f"No {a} are {c}", f"Only {a} are {c}"]
        why = f"Every one of the {a} is among the {b}, and all of those are among the {c}. The other way round need not hold."
    elif form == 1:
        s, right, wrong = f"Some {a} are {b}. All {b} are {c}.", f"Some {a} are {c}", [f"All {a} are {c}", f"No {a} are {c}", f"All {c} are {a}"]
        why = f"The {a} that are {b} must also be {c}. Nothing is said about the rest."
    else:
        s, right, wrong = f"No {a} are {b}. All {c} are {a}.", f"No {c} are {b}", [f"Some {c} are {b}", f"All {b} are {c}", f"All {a} are {c}"]
        why = f"All the {c} are among the {a}, and none of those are {b}."
    return "Logic", f"{s} Which must be true? Go only by these sentences.", right, wrong, why


def analogy(r, d):
    a, b = r.sample(range(3, 13), 2)
    f, why = r.choice([(lambda x: x * x, "The second number is the first times itself."), (lambda x: x * x + 1, "Square the number and add 1."),
                       (lambda x: x * 3 - 1, "Multiply by 3 and take away 1.")] if d >= 2 else [(lambda x: x * 4, "Multiply by 4."), (lambda x: x * x, "The second number is the first times itself.")])
    c = next(x for x in range(3, 14) if x not in (a, b))
    straight = f(a) + (f(c) - f(a)) * (b - a) / (c - a)  # a straight line through both pairs also fits, so it can't be an option
    wrong = [g for g in (f(b) + 1, f(b) - 1, b * a, f(b) + b, f(b) + 2) if g != straight]
    return "Series", f"{a} goes with {f(a)}, and {c} goes with {f(c)}. What goes with {b}?", str(f(b)), _near(f(b), *wrong), why


def weekday(r, d):
    start, n = date(2024, 1, 1) + timedelta(r.randrange(7)), r.randint(20, 60) if d <= 2 else r.randint(100, 400)
    day = lambda k: (start + timedelta(k)).strftime("%A")
    return "Calendar", f"Today is {day(0)}. Which day will it be in {n} days?", day(n), [day(n + k) for k in (1, -1, 2)], \
        f"{n} = {n // 7} x 7 + {n % 7}, so it is " + (f"{n % 7} day{'s' if n % 7 > 1 else ''} after {day(0)}." if n % 7 else "the same day.")


# --------------------------------------------------------------- verbal
_VERBAL = """
1 | Word meaning | Which word is closest in meaning to "brief"? | Short | Bright | Early | Serious | A brief talk doesn't take long.
1 | Word meaning | Which word is closest in meaning to "assist"? | Help | Attend | Order | Refuse | To assist someone is to help them.
1 | Word meaning | Which word is closest in meaning to "vacant"? | Empty | Busy | Large | Clean | A vacant seat has nobody in it.
2 | Word meaning | Which word is closest in meaning to "reluctant"? | Unwilling | Relaxed | Eager | Careless | A reluctant person would prefer not to.
2 | Word meaning | Which word is closest in meaning to "concise"? | Short and clear | Exact and long | Rude | Hidden | A concise note says much in few words.
2 | Word meaning | Which word is closest in meaning to "abundant"? | Plentiful | Rare | Left behind | Heavy | Abundant means there is more than enough.
3 | Word meaning | Which word is closest in meaning to "meticulous"? | Very careful | Very tired | Friendly | Strict | A meticulous person checks every detail.
3 | Word meaning | Which word is closest in meaning to "mitigate"? | Make less severe | Make public | Delay | Copy | You mitigate a risk by making it smaller.
4 | Word meaning | Which word is closest in meaning to "ubiquitous"? | Found everywhere | One of a kind | Out of date | Very fast | Phones are ubiquitous: you see them everywhere.
4 | Word meaning | Which word is closest in meaning to "equivocal"? | Unclear | Equal | Loud | Final | An equivocal answer can be read in two ways.
1 | Opposites | Which word is the opposite of "expand"? | Shrink | Extend | Explain | Open | To expand is to grow.
1 | Opposites | Which word is the opposite of "accept"? | Refuse | Receive | Agree | Take | To accept is to say yes.
2 | Opposites | Which word is the opposite of "temporary"? | Permanent | Recent | Quick | Partial | Temporary things last for a short time.
2 | Opposites | Which word is the opposite of "scarce"? | Common | Scary | Small | Costly | Scarce things are hard to find.
3 | Opposites | Which word is the opposite of "candid"? | Secretive | Honest | Sweet | Direct | A candid person speaks openly.
4 | Opposites | Which word is the opposite of "frugal"? | Wasteful | Careful | Poor | Simple | A frugal person spends little.
1 | Grammar | Which sentence is correct? | She doesn't like coffee. | She don't like coffee. | She not like coffee. | She doesn't likes coffee. | After "doesn't" the verb has no s.
1 | Grammar | Which sentence is correct? | I have lived here since 2019. | I live here since 2019. | I am living here since 2019. | I have lived here for 2019. | Use the present perfect with "since" and a starting point.
2 | Grammar | Which sentence is correct? | Each of the students has a book. | Each of the students have a book. | Each of the student has a book. | Each of the students having a book. | "Each" is singular, so it takes "has".
2 | Grammar | Which sentence is correct? | If I had known, I would have called. | If I would have known, I had called. | If I knew, I would have call. | If I have known, I would called. | A past condition uses "had" plus the participle.
2 | Grammar | Which sentence is correct? | Neither answer is right. | Neither answer are right. | Neither answers is right. | Neither of answer is right. | "Neither" takes a singular noun and verb.
3 | Grammar | Which sentence is correct? | The list of items is on the desk. | The list of items are on the desk. | The lists of item is on the desk. | The list of items were on the desk. | The verb belongs to "list", not to "items".
3 | Grammar | Which sentence is correct? | He is one of the best players who have joined us. | He is one of the best player who has joined us. | He is one of best players who have joined us. | He is one of the best players who has join us. | "Who" stands for "players", so the verb is plural.
4 | Grammar | Which sentence is correct? | Hardly had we started when it rained. | Hardly we had started when it rained. | Hardly had we started than it rained. | Hardly did we started when it rained. | "Hardly" at the start swaps the subject and "had", and pairs with "when".
1 | Fill the gap | The meeting is ___ Monday ___ 10 a.m. | on, at | in, on | at, in | on, in | Use "on" with days and "at" with clock times.
1 | Fill the gap | She is interested ___ design. | in | on | for | at | The phrase is "interested in".
2 | Fill the gap | We must finish ___ Friday, and no later. | by | until | since | during | "By" gives the latest moment for a finished action.
2 | Fill the gap | The new rule will ___ everyone in the office. | affect | effect | infect | defect | "Affect" is usually the verb and "effect" the noun.
2 | Fill the gap | Please remind me ___ the file. | to send | sending | send | of send | "Remind someone to do something".
3 | Fill the gap | ___ the rain, the match went on. | Despite | Although | Because | However | "Despite" is followed by a noun.
3 | Fill the gap | The team was praised for ___ work under pressure. | its | it's | their's | there | "It's" means "it is". The team is one group here.
4 | Fill the gap | The results ___ what we had expected. | bear out | bear in | bear with | bear down | To bear out is to confirm.
2 | Reading | "The shop opens at nine on weekdays. At weekends it opens two hours later and closes at six." When does it open on Sunday? | 11 a.m. | 9 a.m. | 10 a.m. | 6 p.m. | Two hours later than nine is eleven.
2 | Reading | "Sales rose in every region except the south, where a storm closed two shops for a week." Why did sales not rise in the south? | Shops were closed | Prices went up | Customers moved | Staff left | The storm closed two shops for a week.
3 | Reading | "The trial helped most patients, but the group was small and all were under thirty." What is the best conclusion? | Promising, but more people should be tested | It works for everyone | It does not work | Older people should start now | A small, young group can't speak for everyone.
3 | Reading | "Remote staff sent more messages but held fewer meetings, and projects ended on time as often as before." What does this support? | Deadlines were met as often as before | Remote work is faster | Meetings are useless | Messages cause delays | It is the only claim that the text makes about results.
4 | Reading | "Critics call the bridge a waste. Yet it cut the trip to the hospital from fifty minutes to twelve." What is the writer's view? | The bridge has real value | The bridge was a waste | Hospitals need more staff | Critics are always wrong | "Yet" introduces the writer's answer to the critics.
4 | Reading | "No supplier that missed two deadlines was kept. Arno was kept." What follows? | Arno did not miss two deadlines | Arno missed one deadline | Arno never missed a deadline | Arno missed two deadlines | It may have missed one or none, so only this is certain.
2 | Family | A man says of a photo, "Her mother is my mother's only daughter." He is speaking of whom? | His niece | His mother | His sister | His daughter | His mother's only daughter is his sister, and the girl is her child.
3 | Family | Ravi's father is the only son of Meera's father. How is Meera related to Ravi? | Aunt | Sister | Mother | Cousin | Meera's father has one son, who is Ravi's father, so Meera is that son's sister.
2 | Odd one out | Which one does not belong? | Carrot | Apple | Mango | Banana | A carrot is a root and the others are fruits.
3 | Odd one out | Which number does not belong? | 27 | 16 | 36 | 49 | The others are squares: 4 x 4, 6 x 6 and 7 x 7.
"""
WRITTEN = [(int(l), t, q, a, [x, y, z], why) for l, t, q, a, x, y, z, why in
           ([p.strip() for p in line.split(" | ")] for line in _VERBAL.strip().splitlines())]
_THINK = {"Family", "Odd one out"}

SECTIONS = {
    "quant": ("Quantitative", [percent, profit, ratio, average, work, train, boat, interest, chance, series, ages, factors, choose, clock]),
    "reasoning": ("Reasoning", [coded, direction, letters, row, ranking, logic, analogy, weekday]),
    "verbal": ("Verbal", []),
    "data": ("Data reading", [table]),
}


def _pack(section: str, made, rng) -> dict:
    topic, text, right, wrong, why = made
    options = [right, *wrong]
    rng.shuffle(options)
    return {"id": "a:" + hashlib.sha1((text + right).encode()).hexdigest()[:10], "section": section, "topic": topic, "text": text,
            "options": options, "correct": right, "why": why}


def make(section: str, level: int, n: int, rng: random.Random, seen: set[str] = frozenset()) -> list[dict]:
    """n different questions of one section. Topics take turns, and recently seen questions come last."""
    out, used = [], set()
    if section in ("verbal", "reasoning"):
        pool = [w for w in WRITTEN if (w[1] in _THINK) == (section == "reasoning")]
        pool.sort(key=lambda w: (abs(w[0] - level) > 1, rng.random()))
        pool = [_pack(section, w[1:], rng) for w in pool]
        pool.sort(key=lambda q: q["id"] in seen)
        if section == "verbal":
            return pool[:n]
        out = pool[:n // 5]
        used = {q["id"] for q in out}
    makers = list(SECTIONS[section][1])
    rng.shuffle(makers)
    tries = 0
    while len(out) < n and tries < n * 30:
        q = _pack(section, makers[tries % len(makers)](rng, level), rng)
        tries += 1
        if q["id"] not in used and (q["id"] not in seen or tries > n * 10):
            used.add(q["id"])
            out.append(q)
    return out
