"""
SCHOOL'D: The Rules of the Game
A terminal version of our SOCI 133 education board game.

How to run:
    python schoold.py          -> play against computer opponents and/or friends
                                  at the same computer, then compare scores
    python schoold.py --auto   -> the computer plays all six families and
                                  prints the Meritocracy Audit table
"""

import random
import sys

# ---------------------------------------------------------------------------
# 1. GAME DATA
# Each Starting Background card: starting money, Capital tokens, label,
# and the reading it is based on.
# ---------------------------------------------------------------------------
FAMILIES = {
    "cultivated": {"name": "The Cultivated", "money": 13, "capital": 5, "label": "GIFTED",
                   "ability": "Entitlement: miss a Gate by exactly 1 and you still pass",
                   "source": "Lareau 2002"},
    "lottery":    {"name": "The Lottery Family", "money": 8, "capital": 3, "label": "",
                   "ability": "Playground Network: +1 at Gate A",
                   "source": "Lareau et al. 2016"},
    "handsoff":   {"name": "Hands-Off Professionals", "money": 12, "capital": 1, "label": "",
                   "ability": "Two Ships Passing: cards count you as having 1 less Capital",
                   "source": "Streib 2020"},
    "strivers":   {"name": "The Strivers", "money": 9, "capital": 2, "label": "",
                   "ability": "Enrichment First: +1 at every Gate",
                   "source": "Dhingra 2018"},
    "natural":    {"name": "Natural Growth", "money": 4, "capital": 1, "label": "",
                   "ability": "Kin Network: cancel one money loss",
                   "source": "Lareau 2002"},
    "blocked":    {"name": "Blocked Opportunity", "money": 2, "capital": 0, "label": "",
                   "ability": "Organic Capital: +1 token per Work Shift (never usable at Gates)",
                   "source": "Rios 2012"},
}

# Career Day payout depends ONLY on your highest credential (credentialism).
PAYOUT = {"Graduate Degree": 22, "Bachelor's": 18, "Trade Certificate": 13,
          "Associate": 12, "HS Diploma only": 8}

# Gate targets: you need die + bonuses >= target to pass.
GATE_TARGET = {"A": 5, "B": 5, "C": 6}
GATE_NAME = {"A": "Kindergarten Search", "B": "Placement Test",
             "C": "Graduation and College Admissions"}

HOW_TO_READ = """
HOW SCHOOL'D WORKS
  Money ($)  pays for lessons, tutoring and tuition. It is most of your score.
  Capital    is know-how (knowing how school works). At a Gate, each Capital
             token you spend adds +1 to your roll. Capital you never spend is
             worth nothing at the end, so use it when you need it.
  Gates      are big tests. Roll the die, add your bonuses, and reach the target.
  Final Score = your money at the end (+ Organic Capital for Blocked Opportunity).
  Merit Score = Final Score minus what your family started you with.
"""


# ---------------------------------------------------------------------------
# 2. THE PLAYER
# A class keeps all of one player's tokens together.
# ---------------------------------------------------------------------------
class Player:
    def __init__(self, key, who, auto):
        fam = FAMILIES[key]
        self.key = key
        self.who = who                     # "Alex" or "Computer 2"
        self.auto = auto                   # True = the computer makes the choices
        self.name = fam["name"]
        self.money = fam["money"]
        self.capital = fam["capital"]
        self.label = fam["label"]          # "", "GIFTED" or "TROUBLEMAKER"
        self.label_from = "your family card" if fam["label"] else ""
        self.start_money = fam["money"]    # saved for the Meritocracy Audit
        self.start_capital = fam["capital"]
        self.organic = 0                   # Organic Capital (Blocked Opportunity only)
        self.test_prep = 0
        self.good_school = False
        self.honors = False
        self.tired = False                 # worked extra shifts since the last Gate
        self.loans = 0
        self.kin_left = 1 if key == "natural" else 0
        self.credential = "HS Diploma only"
        self.passed_c = False
        self.bonus = 0                     # one-time bonus from a card, used at the next Gate
        self.bonus_from = ""               # which card gave it
        self.judged = False                # has had a Teacher's Judgment roll yet

    def status(self):
        """One line showing everything this player holds right now."""
        parts = [f"Money ${self.money}", f"Capital {self.capital}"]
        if self.key == "blocked":
            parts.append(f"Organic {self.organic}")
        if self.label:
            parts.append(self.label)
        if self.test_prep:
            parts.append(f"Test Prep {self.test_prep}")
        if self.good_school:
            parts.append("Good School")
        if self.honors:
            parts.append("Honors")
        if self.loans:
            parts.append(f"Loans {self.loans} (owe ${self.loans * 5})")
        if self.tired:
            parts.append("Tired")
        if self.bonus:
            parts.append(f"+{self.bonus} at next Gate")
        return "[ " + " | ".join(parts) + " ]"

    def capital_for_cards(self):
        """Hands-Off Professionals: cards see 1 less Capital than you hold."""
        return max(0, self.capital - (1 if self.key == "handsoff" else 0))

    def set_label(self, label, source):
        self.label = label
        self.label_from = source if label else ""

    def lose_money(self, amount):
        """A money loss. Natural Growth can cancel one with Kin Network."""
        if self.kin_left:
            self.kin_left = 0
            say(f"  Your Kin Network (family) covers it. You lose nothing.")
        else:
            self.money -= amount
            say(f"  You lose ${amount}. Money is now ${self.money}.")

    def pay(self, amount, reason):
        """A required payment. If you can't pay, take Student Loans ($3 now, $5 later)."""
        taken = 0
        while self.money < amount:
            self.loans += 1
            self.money += 3
            taken += 1
        if taken:
            say(f"  You can't afford it, so you take {taken} Student Loan(s): "
                f"+${3 * taken} now, you'll owe ${5 * taken} at Career Day.")
        self.money -= amount
        say(f"  You pay ${amount} for {reason}. Money is now ${self.money}.")


# ---------------------------------------------------------------------------
# 3. INPUT / OUTPUT HELPERS
# The same choose() works for people (it asks) and computers (it picks).
# ---------------------------------------------------------------------------
SHOW = True   # set to False to hide a computer player's turn-by-turn output


def say(text=""):
    if SHOW:
        print(text)


def roll():
    return random.randint(1, 6)


def choose(p, prompt, options, auto_pick):
    """Show numbered options and return the chosen key.
    options = list of (key, text). auto_pick = key the computer would choose."""
    say(prompt)
    for i, (_, text) in enumerate(options, 1):
        say(f"    {i}. {text}")
    if p.auto:
        say(f"  {p.who} chooses: {dict(options)[auto_pick]}")
        return auto_pick
    while True:
        answer = input("  Your choice: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1][0]
        say("  Please type one of the numbers above.")


def scene(p, title):
    """Start a new step: print its title, then what the player holds."""
    say(f"\n-- {title} --")
    say(f"   {p.who} {p.status()}")


# ---------------------------------------------------------------------------
# 4. GATES
# Gate roll = die + bonuses (+1 per Capital token you choose to spend)
# ---------------------------------------------------------------------------
def gate(p, letter):
    target = GATE_TARGET[letter]
    say(f"\n== GATE {letter}: {GATE_NAME[letter]} (need {target} or more) ==")
    say(f"   {p.who} {p.status()}")

    # List every bonus and where it came from.
    mods = []
    if p.label == "GIFTED":
        mods.append((1, f"GIFTED label (from {p.label_from})"))
    if p.label == "TROUBLEMAKER":
        mods.append((-1, f"TROUBLEMAKER label (from {p.label_from})"))
    if p.good_school and letter in "BC":
        mods.append((1, "Good School token (you passed Gate A)"))
    if p.honors and letter == "C":
        mods.append((1, "Honors token (you passed Gate B)"))
    if p.test_prep:
        mods.append((p.test_prep, "Test Prep"))
    if p.tired:
        mods.append((-1, "Tired (you worked extra shifts)"))
    if p.key == "strivers":
        mods.append((1, "Family ability: Enrichment First"))
    if p.key == "lottery" and letter == "A":
        mods.append((1, "Family ability: Playground Network"))
    if p.bonus:
        mods.append((p.bonus, f"{p.bonus_from} card"))

    def show_needed():
        base = sum(v for v, _ in mods)
        if mods:
            say("  Your bonuses:")
            for v, why in mods:
                say(f"    {v:+d}  {why}")
        else:
            say("  You have no bonuses.")
        return target - base   # the lowest die roll that passes

    needed = show_needed()

    # Already passing on any roll? Then nothing needs to be spent.
    if needed <= 1:
        say(f"  Your bonuses already reach {target}. You pass no matter what you roll.")
        return finish_gate(p, letter, True, spend=0)

    if needed > 6:
        say(f"  Even a 6 isn't enough. You'd need {needed - 6} more from Capital or a shortcut.")
    else:
        say(f"  You need to roll {needed} or higher.")

    # Optional money shortcuts: money buys certainty.
    # (The computer only buys one when it would need to roll 4 or more.)
    if letter == "A" and p.money >= 5:
        pick = choose(p, "  Shortcut: buy a house in the good school's district for $5?",
                      [("buy", "Yes: pay $5 and pass without rolling"), ("no", "No: roll")],
                      "buy" if p.money >= 10 and needed > 3 else "no")
        if pick == "buy":
            p.money -= 5
            say(f"  You buy the house. Money is now ${p.money}.")
            return finish_gate(p, letter, True, spend=0)

    if letter == "C" and p.money >= 4:
        pick = choose(p, f"  Shortcut: pay $4 for a private admissions counselor? "
                         f"(+2, so you'd need {needed - 2} or higher)",
                      [("yes", "Yes, pay $4"), ("no", "No")],
                      "yes" if p.money >= 8 and needed > 3 else "no")
        if pick == "yes":
            p.money -= 4
            mods.append((2, "Admissions counselor (you paid $4)"))
            needed -= 2
            if needed <= 1:
                say("  With the counselor you pass no matter what you roll.")
                return finish_gate(p, letter, True, spend=0)
            say(f"  Now you need to roll {needed} or higher.")

    # Decide how much Capital to spend BEFORE rolling.
    if p.capital == 0:
        spend = 0
    elif p.auto:
        spend = max(0, min(p.capital, needed - 3))   # just enough that a 3 passes
        if spend:
            say(f"  {p.who} spends {spend} Capital.")
    else:
        say(f"  Each Capital token you spend adds +1. "
            f"Spending {max(0, needed - 1)} guarantees a pass.")
        spend = -1
        while not 0 <= spend <= p.capital:
            raw = input(f"  How many Capital tokens will you spend? (0-{p.capital}): ").strip()
            spend = int(raw) if raw.isdigit() else -1

    die = roll()
    bonus_total = sum(v for v, _ in mods)
    total = die + bonus_total + spend
    say(f"  You rolled {die}. {die} + {bonus_total} bonus"
        f"{f' + {spend} Capital' if spend else ''} = {total}.")
    passed = total >= target

    if spend:
        without = total - spend
        if without >= target:
            say(f"  You would have passed without the Capital ({without}). It wasn't needed.")
        elif passed:
            say(f"  The Capital made the difference: without it you'd have had {without}.")
        else:
            say("  The Capital helped, but it still wasn't enough.")

    if not passed and p.key == "cultivated" and total == target - 1:
        passed = True
        say("  You missed by 1, but your parent calls the school (Entitlement). You pass.")

    return finish_gate(p, letter, passed, spend)


def finish_gate(p, letter, passed, spend):
    """Use up one-time items and announce the result."""
    p.capital -= spend
    p.test_prep = 0
    p.tired = False
    p.bonus = 0
    p.bonus_from = ""
    say("  PASS" if passed else "  FAIL")
    return passed


def teachers_judgment(p):
    """Roll on the Teacher's Judgment table from the rules.
    +1 if you hold 3+ Capital, -1 if TROUBLEMAKER, and Blocked Opportunity's
    first Teacher's Judgment roll is at -1."""
    die = roll()
    mods = []
    if p.capital >= 3:
        mods.append((1, "3+ Capital"))
    if p.label == "TROUBLEMAKER":
        mods.append((-1, "TROUBLEMAKER"))
    if p.key == "blocked" and not p.judged:
        mods.append((-1, "Blocked Opportunity's first judgment"))
    p.judged = True
    total = die + sum(v for v, _ in mods)
    extra = "".join(f" {v:+d} ({why})" for v, why in mods)
    say(f"  You rolled {die}{extra} = {total}. (2 or less is bad, 6 or more is good.)")
    if total <= 2:
        if p.label == "GIFTED":
            p.set_label("", "")
            say("  The teacher sees you as a problem. You lose your GIFTED label.")
        else:
            p.set_label("TROUBLEMAKER", "the teacher's judgment")
            say("  The teacher sees you as a problem. You are labeled TROUBLEMAKER (-1 at Gates).")
    elif total >= 6:
        if p.label == "TROUBLEMAKER":
            p.set_label("", "")
            say("  The teacher notices you. Your TROUBLEMAKER label is removed.")
        else:
            p.set_label("GIFTED", "the teacher's judgment")
            say("  The teacher notices you. You are labeled GIFTED (+1 at Gates).")
    else:
        say("  Nothing changes.")


# ---------------------------------------------------------------------------
# 5. ONE FULL GAME
# Each step is a card from the packet. Choices change the path.
# ---------------------------------------------------------------------------
def play(key, who, auto):
    p = Player(key, who, auto)
    fam = FAMILIES[key]
    say("=" * 60)
    say(f"{who} was dealt: {p.name}  (${p.money}, {p.capital} Capital"
        f"{', ' + p.label if p.label else ''})")
    say(f"Family ability: {fam['ability']}")

    # E2 Saturday Morning (cultural capital) - Lareau 2002
    scene(p, "Saturday Morning (card E2)")
    opts = [("b", "Free play with cousins (free, no Capital)")]
    if p.money >= 3:
        opts.insert(0, ("a", "Pay $3 for piano and choir (+2 Capital)"))
    if choose(p, "  Your parent wants lessons instead of cartoons.", opts,
              "a" if p.money >= 6 else "b") == "a":
        p.money -= 3
        p.capital += 2
        say(f"  Lessons: -$3, +2 Capital.")

    # E1 The Secret Waitlist (cultural capital) - Lareau et al. 2016
    scene(p, "The Secret Waitlist (card E1)")
    say("  The principal hints that his waitlist goes in the order forms arrive.")
    if p.capital_for_cards() >= 2:
        p.bonus += 2
        p.bonus_from = "Secret Waitlist"
        say("  Your parent catches the hint and drops the form off right away: +2 at Gate A.")
    else:
        say("  Your parent misses the hint. No effect.")

    # GATE A - Kindergarten Search
    p.good_school = gate(p, "A")
    say("  You get into the good school: Good School token (+1 at Gates B and C)."
        if p.good_school else "  You go to the neighborhood school.")

    # E3 Parent-Teacher Conference (labeling) - Lareau 2002
    scene(p, "Parent-Teacher Conference (card E3)")
    say("  Your teacher says you never do homework. You did it at home.")
    if p.capital_for_cards() >= 2:
        say("  Your parent asks questions and clears it up. No effect.")
    else:
        die = roll()
        if die <= 3:
            if p.label == "GIFTED":
                p.set_label("", "")
                say(f"  Your parent stays quiet. You rolled {die} (1-3 is bad): you lose GIFTED.")
            else:
                p.set_label("TROUBLEMAKER", "the Parent-Teacher Conference")
                say(f"  Your parent stays quiet. You rolled {die} (1-3 is bad): "
                    f"you are labeled TROUBLEMAKER (-1 at Gates).")
        else:
            say(f"  Your parent stays quiet. You rolled {die} (4-6 is safe): the teacher lets it go.")

    # E4 The Hidden Curriculum (cultural capital) - OpenStax 16.2
    scene(p, "The Hidden Curriculum (card E4)")
    say("  Your class rewards kids who raise hands, ask \"why?\" and negotiate deadlines.")
    if p.capital_for_cards() >= 3:
        p.capital += 1
        say("  You already talk this way at home: +1 Capital.")
    else:
        say("  You don't talk this way at home, so the teacher judges you. Roll:")
        teachers_judgment(p)

    # GATE B - Placement Test (tracking)
    p.honors = gate(p, "B")
    if p.honors:
        say("  Advanced Track: a shorter path with no work shifts, plus an Honors token (+1 at Gate C).")
        scene(p, "Enrichment Shop (Advanced Track)")
        opts = [("skip", "Skip it")]
        if p.money >= 2:
            opts.insert(0, ("prep", "Buy Test Prep for $2 (+1 at Gate C)"))
        if choose(p, "  You have free time to invest.", opts, opts[0][0]) == "prep":
            p.money -= 2
            p.test_prep += 1
            say(f"  -$2, +1 Test Prep.")
    else:
        say("  Standard Track: a longer path with work shifts.")
        # T2 Rent Is Due (sociological imagination) - OpenStax 16.2
        scene(p, "Rent Is Due (card T2)")
        say("  Your family needs help with rent this month.")
        if p.money < 6:
            p.money += 2
            p.tired = True
            if key == "blocked":
                p.organic += 1
            say("  You have less than $6, so you must work extra shifts: +$2, but -1 at Gate C (tired)."
                + (" +1 Organic Capital." if key == "blocked" else ""))
        elif choose(p, "  You can afford to choose:",
                    [("work", "Work extra shifts (+$2, -1 at Gate C)"),
                     ("study", "Keep studying (+1 Test Prep)")], "study") == "work":
            p.money += 2
            p.tired = True
            say("  +$2, but tired: -1 at Gate C.")
        else:
            p.test_prep += 1
            say("  +1 Test Prep.")

    # T6 The Plant Closes (sociological imagination) - Mills 1959
    scene(p, "The Plant Closes (card T6, hits every player)")
    say("  The town's biggest employer shuts down and many parents lose their jobs.")
    if p.money < 8:
        say("  Families with less than $8 have no cushion.")
        p.lose_money(2)
    else:
        say("  Your family has $8 or more saved, so it gets through without losing money.")

    # T1 Dress for the Interview (misrecognition) - Rios 2012
    scene(p, "Dress for the Interview (card T1)")
    opts = [("b", "Go as you are (roll 4 or higher to get the job: +$3)")]
    if p.capital >= 1:
        opts.insert(0, ("a", "Spend 1 Capital on a mentor's coaching (sure job: +$3)"))
    if choose(p, "  You land a restaurant interview.", opts, opts[0][0]) == "a":
        p.capital -= 1
        p.money += 3
        say("  -1 Capital, +$3. You get the job.")
    else:
        die = roll()
        penalty = 1 if key == "blocked" else 0
        total = die - penalty
        shown = f"You rolled {die}" + (f", -1 for Blocked Opportunity = {total}" if penalty else "")
        if total >= 4:
            p.money += 3
            say(f"  {shown}. You get the job: +$3.")
        else:
            say(f"  {shown}. The manager misreads you. No job.")

    # T3 SAT Prep Course (meritocracy) - OpenStax Ch. 6 and 16.2
    scene(p, "SAT Prep Course (card T3)")
    opts = [("b", "Use free practice tests (roll 5 or 6 for +1 Test Prep)")]
    if p.money >= 3:
        opts.insert(0, ("a", "Pay $3 for the course (+2 Test Prep)"))
    if choose(p, "  A prep company promises a big score jump.", opts,
              "a" if p.money >= 5 else "b") == "a":
        p.money -= 3
        p.test_prep += 2
        say("  -$3, +2 Test Prep.")
    else:
        die = roll()
        if die >= 5:
            p.test_prep += 1
            say(f"  You rolled {die}: the free tests helped. +1 Test Prep.")
        else:
            say(f"  You rolled {die}: no gain.")

    # T4 Vitamin B (connections) - Lareau 2002; Dhingra 2018
    scene(p, "Vitamin B (card T4)")
    say("  A family friend who went to a selective college can write you a letter.")
    if key in ("cultivated", "handsoff"):
        p.bonus += 2
        p.bonus_from = "Vitamin B"
        say("  Your family knows people like this: +2 at Gate C.")
    elif key == "lottery":
        p.bonus += 1
        p.bonus_from = "Vitamin B"
        say("  A friend of a friend helps a little: +1 at Gate C.")
    else:
        say("  Your family doesn't know anyone like this. No effect.")

    # GATE C - Graduation and Admissions
    p.passed_c = gate(p, "C")
    say("  Everyone gets an HS Diploma. "
        + ("You can choose any path, including 4-Year College."
           if p.passed_c else "4-Year College is closed to you."))

    # Choose a path (credentialism)
    scene(p, "After high school")
    opts = [("cc", "Community College ($2): Associate, or transfer for a Bachelor's"),
            ("trade", "Trade School ($2): Trade Certificate"),
            ("work", "Work Now ($0): keep your HS Diploma, earn paychecks now")]
    if p.passed_c:
        opts.insert(0, ("4yr", "4-Year College ($6): Bachelor's, option for Grad School"))
    path = choose(p, "  Choose your path:", opts, "4yr" if p.passed_c else "cc")

    # T5 The Job Now Needs a Degree (credentialism) - OpenStax 16.2
    scene(p, "The Job Now Needs a Degree (card T5)")
    say("  Jobs that used to need a diploma now ask for a bachelor's, for the same work.")
    if path == "4yr":
        p.capital += 1
        say("  You're headed for a bachelor's, so this helps you: +1 Capital.")
    elif path == "cc":
        say("  You may not finish a bachelor's, so you get passed over for some work.")
        p.lose_money(1)
    else:
        say("  You have no bachelor's, so you get passed over for better-paying work.")
        p.lose_money(2)

    if path == "4yr":
        p.pay(6, "4-Year tuition")
        family = 2 if p.start_money >= 8 else 1
        p.money += family * 2
        say(f"  Your family helps along the way: +${family * 2}.")
        p.credential = "Bachelor's"
        if choose(p, "  Grad School costs $4 and raises your Career Day pay from $18 to $22.",
                  [("yes", "Go to Grad School"), ("no", "Start working")],
                  "yes" if p.money >= 4 else "no") == "yes":
            p.pay(4, "Grad School")
            p.credential = "Graduate Degree"
    elif path == "cc":
        p.pay(2, "Community College tuition")
        p.money += 4
        p.organic += 2 if key == "blocked" else 0
        say("  You work two shifts while in school: +$4.")
        die = roll()
        total = die + p.capital - 1
        say(f"  Transfer roll: you rolled {die}, +{p.capital} Capital, -1 for working = {total} "
            f"(need 5).")
        if total >= 5:
            p.credential = "Bachelor's"
            say("  You transfer and earn a Bachelor's.")
        else:
            p.credential = "Associate"
            say("  No transfer. You earn an Associate degree.")
        p.capital = 0
    else:
        if path == "trade":
            p.pay(2, "Trade School tuition")
            p.credential = "Trade Certificate"
        p.money += 6
        p.organic += 3 if key == "blocked" else 0
        say("  You work three shifts: +$6.")

    # CAREER DAY + MERITOCRACY AUDIT
    pay_day = PAYOUT[p.credential]
    p.money += pay_day
    p.money -= p.loans * 5
    # Cultural Capital only pays off when you spend it, so unspent tokens are
    # worth nothing here. Organic Capital still counts: schools never let you
    # spend it, but it is real skill (Rios 2012).
    final = p.money + p.organic
    head_start = p.start_money + p.start_capital
    merit = final - head_start
    say("\n== CAREER DAY ==")
    say(f"  Your {p.credential} pays ${pay_day}."
        + (f" You repay {p.loans} loan(s): -${p.loans * 5}." if p.loans else ""))
    if p.capital:
        say(f"  You still have {p.capital} Capital. Unspent Capital is worth nothing now.")
    say(f"  Final Score = ${p.money} money"
        + (f" + {p.organic} Organic Capital" if p.organic else "") + f" = {final}")
    say(f"  Merit Score = {final} - {head_start} (your family's starting "
        f"${p.start_money} + {p.start_capital} Capital) = {merit}")
    if merit < 0:
        say("  You finished with less than your family started you with.")
    return {"who": who, "family": p.name, "credential": p.credential,
            "head_start": head_start, "final": final, "merit": merit}


# ---------------------------------------------------------------------------
# 6. MERITOCRACY AUDIT TABLE
# ---------------------------------------------------------------------------
def audit(results):
    say("\n" + "=" * 60)
    say("MERITOCRACY AUDIT")
    say(f"{'Rank':<5}{'Player':<12}{'Family':<25}{'Credential':<18}"
        f"{'Start':>6}{'Final':>7}{'Merit':>7}")
    ranked = sorted(results, key=lambda r: -r["final"])
    for i, r in enumerate(ranked, 1):
        say(f"{i:<5}{r['who']:<12}{r['family']:<25}{r['credential']:<18}"
            f"{r['head_start']:>6}{r['final']:>7}{r['merit']:>7}")
    winner = ranked[0]
    loser = ranked[-1]
    champ = max(results, key=lambda r: r["merit"])
    say(f"\nWinner (highest Final Score): {winner['who']} as {winner['family']}")
    say(f"Last place: {loser['who']} as {loser['family']}")
    say(f"Merit Champion (gained the most from where they started): "
        f"{champ['who']} as {champ['family']}")


def ask_number(prompt, low, high, default):
    """Ask for a whole number in a range; Enter gives the default."""
    while True:
        raw = input(f"{prompt} ({low}-{high}, Enter = {default}): ").strip()
        if raw == "":
            return default
        if raw.isdigit() and low <= int(raw) <= high:
            return int(raw)
        print("  Please type a number in that range.")


# ---------------------------------------------------------------------------
# 7. START THE GAME
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if "--auto" in sys.argv:
        # Demo mode: the computer plays all six families, with fixed rolls.
        random.seed(133)
        say(HOW_TO_READ)
        results = [play(k, f"Computer {i}", True) for i, k in enumerate(FAMILIES, 1)]
        audit(results)
    else:
        say("Welcome to SCHOOL'D. Everyone plays by the same rules.")
        say("Not everyone starts on the same square.")
        say(HOW_TO_READ)

        # Who is playing? People at this computer take turns; the rest are computers.
        humans = ask_number("How many people are playing at this computer?", 1, 6, 1)
        names = []
        for i in range(1, humans + 1):
            name = input(f"Name of player {i}: ").strip() or f"Player {i}"
            names.append(name[:11])
        max_cpu = 6 - humans
        cpus = ask_number("How many computer opponents?", 0, max_cpu, min(3, max_cpu))
        watch = cpus and input("Watch the computer turns step by step? (y/N): ").strip().lower() == "y"

        # Deal families at random, without repeats: you don't pick your family.
        deck = list(FAMILIES)
        random.shuffle(deck)
        seats = [(n, False) for n in names] + [(f"Computer {i}", True) for i in range(1, cpus + 1)]

        # Like the board game, the player dealt the most money goes first.
        dealt = sorted(zip(deck, seats), key=lambda d: -FAMILIES[d[0]]["money"])
        say("\nTurn order (richest family goes first):")
        for key, (who, _) in dealt:
            say(f"  {who}: {FAMILIES[key]['name']} (${FAMILIES[key]['money']})")

        results = []
        for key, (who, auto) in dealt:
            if auto and not watch:
                SHOW = False                      # play the computer's game quietly
            elif not auto:
                input(f"\n{who}, press Enter to start your game...")
            r = play(key, who, auto)
            SHOW = True
            if auto and not watch:
                say(f"\n{who} ({r['family']}) finished: {r['credential']}, "
                    f"Final Score {r['final']}")
            results.append(r)

        audit(results)
