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

# Gate targets: you need die + modifiers >= target to pass.
GATE_TARGET = {"A": 5, "B": 5, "C": 6}


# ---------------------------------------------------------------------------
# 2. THE PLAYER
# A class keeps all of one player's tokens and history together.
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
        self.start_money = fam["money"]    # saved for the Meritocracy Audit
        self.start_capital = fam["capital"]
        self.organic = 0                   # Organic Capital (Blocked Opportunity only)
        self.test_prep = 0
        self.good_school = False
        self.honors = False
        self.tired = False                 # worked a shift since the last Gate
        self.loans = 0
        self.kin_left = 1 if key == "natural" else 0
        self.credential = "HS Diploma only"
        self.passed_c = False
        self.bonus = 0                     # one-time bonus from a card, used at the next Gate
        self.judged = False                # has had a Teacher's Judgment roll yet

    def status(self):
        """One line showing everything this player holds right now."""
        parts = [f"Money ${self.money}", f"Capital {self.capital}"]
        if self.key == "blocked":
            parts.append(f"Organic {self.organic}")
        parts.append(f"Label {self.label or 'none'}")
        if self.test_prep:
            parts.append(f"Test Prep {self.test_prep}")
        if self.good_school:
            parts.append("Good School")
        if self.honors:
            parts.append("Honors")
        if self.loans:
            parts.append(f"Loans {self.loans} (owe ${self.loans * 5})")
        if self.tired:
            parts.append("Tired (-1 at next Gate)")
        if self.bonus:
            parts.append(f"Card bonus +{self.bonus} at next Gate")
        return "[ " + " | ".join(parts) + " ]"

    def capital_for_cards(self):
        """Hands-Off Professionals: cards see 1 less Capital than you hold."""
        return max(0, self.capital - (1 if self.key == "handsoff" else 0))

    def lose_money(self, amount, reason):
        """A money loss. Natural Growth can cancel one with Kin Network."""
        if self.kin_left:
            self.kin_left = 0
            say(f"  Kin Network cancels the ${amount} loss ({reason}).")
        else:
            self.money -= amount
            say(f"  -${amount}: {reason}")

    def pay(self, amount, reason):
        """A required payment. If you can't pay, take Student Loans ($3 now, $5 later)."""
        while self.money < amount:
            self.loans += 1
            self.money += 3
            say("  Took a Student Loan: +$3 now, owe $5 at Career Day.")
        self.money -= amount
        say(f"  Paid ${amount}: {reason}")


# ---------------------------------------------------------------------------
# 3. INPUT / OUTPUT HELPERS
# In auto mode the computer makes choices, so the same code runs both ways.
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
        say(f"  {i}. {text}")
    if p.auto:
        say(f"  -> chooses: {dict(options)[auto_pick]}")
        return auto_pick
    while True:
        answer = input("  Your choice: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1][0]
        say("  Please type one of the numbers above.")


def scene(p, title):
    """Start a new step: print its title, then the player's current holdings."""
    say(f"\n-- {title} --")
    say(f"   {p.who} {p.status()}")


def zoom_out(text):
    say(f"  ZOOM OUT: {text}")


# ---------------------------------------------------------------------------
# 4. GATES
# Gate roll = die + spent Capital + Test Prep + tokens +/- label + ability
# ---------------------------------------------------------------------------
def gate(p, letter):
    target = GATE_TARGET[letter]
    say(f"\n== GATE {letter} (need {target}+) ==")
    say(f"   {p.who} {p.status()}")

    # Add up every modifier you didn't choose.
    mods = []
    if p.test_prep:
        mods.append(("Test Prep", p.test_prep))
    if p.label == "GIFTED":
        mods.append(("GIFTED label", 1))
    if p.label == "TROUBLEMAKER":
        mods.append(("TROUBLEMAKER label", -1))
    if p.good_school and letter in "BC":
        mods.append(("Good School token", 1))
    if p.honors and letter == "C":
        mods.append(("Honors token", 1))
    if p.tired:
        mods.append(("Worked a shift (tired)", -1))
    if p.key == "strivers":
        mods.append(("Enrichment First", 1))
    if p.key == "lottery" and letter == "A":
        mods.append(("Playground Network", 1))
    if p.bonus:
        mods.append(("Card bonus", p.bonus))
    needed = target - sum(v for _, v in mods)   # roll needed with no extra help

    # Optional money shortcuts: money buys certainty.
    # (The computer only buys one when it would need to roll 4 or more.)
    if letter == "A" and p.money >= 5:
        pick = choose(p, f"You need to roll {needed}+. Buy a house in the good school district for $5?",
                      [("buy", "Yes, pay $5 and pass automatically"), ("no", "No, roll")],
                      "buy" if p.money >= 10 and needed > 3 else "no")
        if pick == "buy":
            p.money -= 5
            p.bonus = 0
            say("  Paid $5. Automatic pass.")
            return True

    if letter == "C" and p.money >= 4:
        pick = choose(p, f"You need to roll {needed}+. Hire a private admissions counselor for $4 (+2)?",
                      [("yes", "Yes"), ("no", "No")],
                      "yes" if p.money >= 8 and needed > 3 else "no")
        if pick == "yes":
            p.money -= 4
            mods.append(("Admissions counselor", 2))

    # Decide how much Capital to spend BEFORE rolling.
    base = sum(v for _, v in mods)
    say(f"  Without spending Capital you need to roll {target - base}+.")
    if p.auto:
        # Computer strategy: spend just enough that a roll of 3+ passes.
        spend = max(0, min(p.capital, target - base - 3))
        say(f"  -> spends {spend} Capital")
    else:
        spend = -1
        while not 0 <= spend <= p.capital:
            raw = input(f"  Spend how many Capital tokens? (0-{p.capital}): ").strip()
            spend = int(raw) if raw.isdigit() else -1
    if spend:
        mods.append(("Capital spent", spend))

    die = roll()
    total = die + sum(v for _, v in mods)
    for name, v in mods:
        say(f"  {name:<24}{v:+d}")
    say(f"  Rolled {die}. Total {total}.")

    passed = total >= target
    if not passed and p.key == "cultivated" and total == target - 1:
        passed = True
        say("  Missed by 1, but your parent called the school. ENTITLEMENT: pass.")

    # Spent tokens and one-time effects are used up.
    p.capital -= spend
    p.test_prep = 0
    p.bonus = 0
    p.tired = False
    say("  PASS" if passed else "  FAIL")
    return passed


def teachers_judgment(p):
    """Roll on the Teacher's Judgment table from the rules.
    +1 if you hold 3+ Capital, -1 if TROUBLEMAKER, and Blocked Opportunity's
    first Teacher's Judgment roll is at -1."""
    die = roll()
    mods = []
    if p.capital >= 3:
        mods.append(("3+ Capital", 1))
    if p.label == "TROUBLEMAKER":
        mods.append(("TROUBLEMAKER", -1))
    if p.key == "blocked" and not p.judged:
        mods.append(("Blocked Opportunity, first roll", -1))
    p.judged = True
    total = die + sum(v for _, v in mods)
    detail = "".join(f", {v:+d} ({n})" for n, v in mods)
    say(f"  Rolled {die}{detail} = {total}.")
    if total <= 2:
        if p.label == "GIFTED":
            p.label = ""
            say("  You lose your GIFTED label.")
        else:
            p.label = "TROUBLEMAKER"
            say("  You are labeled TROUBLEMAKER.")
    elif total >= 6:
        if p.label == "TROUBLEMAKER":
            p.label = ""
            say("  Your TROUBLEMAKER label is removed.")
        else:
            p.label = "GIFTED"
            say("  You are labeled GIFTED.")
    else:
        say("  No change.")


# ---------------------------------------------------------------------------
# 5. ONE FULL GAME
# Each step is a scene from our cards. Choices change the path.
# ---------------------------------------------------------------------------
def play(key, who, auto):
    p = Player(key, who, auto)
    fam = FAMILIES[key]
    say("=" * 60)
    say(f"{who} was dealt: {p.name}  (${p.money}, {p.capital} Capital"
        f"{', ' + p.label if p.label else ''})")
    say(f"Ability: {fam['ability']}  [{fam['source']}]")

    # ZONE 1 - E2 Saturday Morning (cultural capital)
    scene(p, "Zone 1: Saturday Morning")
    opts = [("b", "Free play with cousins (no cost)")]
    if p.money >= 3:
        opts.insert(0, ("a", "Pay $3 for piano and choir (+2 Capital)"))
    pick = choose(p, "Your parent wants lessons instead of cartoons.", opts,
                  "a" if p.money >= 6 else "b")
    if pick == "a":
        p.money -= 3
        p.capital += 2
    zoom_out("Lareau (2002): middle-class kids averaged 4.9 organized activities, poor kids 1.5.")

    # ZONE 1 - E1 The Secret Waitlist (cultural capital)
    scene(p, "Zone 1: The Secret Waitlist")
    say("  At an open house, the principal mentions his waitlist goes in the order")
    say("  forms reach his office. The district website never says this.")
    if p.capital_for_cards() >= 2:
        p.bonus += 2
        say("  You have 2+ Capital: you leave the tour and drop off your form now. +2 at Gate A.")
    else:
        say("  You have less than 2 Capital: you miss the hint. No effect.")
    zoom_out("Lareau et al. (2016): one mother dropped off her form mid-tour and was 7th in the pile;"
             " a mother who applied a week later did not get in.")

    # GATE A - Kindergarten Search
    p.good_school = gate(p, "A")
    say("  Good School token!" if p.good_school else "  Neighborhood school.")

    # ZONE 2 - E4 Parent-Teacher Conference (labeling)
    scene(p, "Zone 2: Parent-Teacher Conference")
    say("  Your teacher says you never do homework. You did it at home.")
    if p.capital_for_cards() >= 2:
        say("  Your parent asks questions and clears it up.")
    else:
        die = roll()
        total = die
        shown = f"Rolled {die}"
        if total <= 3:
            p.label = "" if p.label == "GIFTED" else "TROUBLEMAKER"
            say(f"  Your parent stays quiet. {shown}: label is now {p.label or 'none'}.")
        else:
            say(f"  Your parent stays quiet. {shown}: the teacher lets it go.")
    zoom_out("Harold's mother kept her coat zipped and the teacher's version stood (Lareau 2002).")

    # ZONE 2 - E7 The Hidden Curriculum (cultural capital)
    scene(p, "Zone 2: The Hidden Curriculum")
    say("  Your class rewards kids who raise hands, ask \"why?\" and negotiate deadlines.")
    if p.capital_for_cards() >= 3:
        p.capital += 1
        say("  You have 3+ Capital: you already talk this way at home. +1 Capital.")
    else:
        say("  You have less than 3 Capital: roll on the Teacher's Judgment table.")
        teachers_judgment(p)
    zoom_out("OpenStax p. 479: the hidden curriculum is never graded but always noticed,"
             " and it favors students with more cultural capital.")

    # GATE B - Placement Test (tracking)
    p.honors = gate(p, "B")
    if p.honors:
        say("  Passed the Placement Test: Advanced Track + Honors token (+1 at Gate C).")
        # ZONE 3a - Advanced Track: time and money to invest
        scene(p, "Zone 3a: Advanced Track (shorter, no Work Shifts)")
        opts = [("skip", "Skip the Enrichment Shop")]
        if p.money >= 2:
            opts.insert(0, ("prep", "Buy Test Prep for $2 (+1 at Gate C)"))
        if choose(p, "Enrichment Shop:", opts, opts[0][0]) == "prep":
            p.money -= 2
            p.test_prep += 1
    else:
        # ZONE 3b - Standard Track: T3 Rent Is Due
        scene(p, "Zone 3b: Standard Track -- Rent Is Due")
        if p.money < 6:
            say("  You have less than $6, so you must work extra shifts. +$2, tired at Gate C.")
            p.money += 2
            p.tired = True
            if key == "blocked":
                p.organic += 1
        else:
            if choose(p, "Your family needs help with rent.",
                      [("work", "Pick up shifts (+$2, -1 at Gate C)"),
                       ("study", "Keep studying (+1 Test Prep)")], "study") == "work":
                p.money += 2
                p.tired = True
            else:
                p.test_prep += 1
        zoom_out("OpenStax p. 479: a student working until 10 p.m. never starts his paper.")

    # T8 The Plant Closes (sociological imagination) - hits everyone under $8
    scene(p, "The Plant Closes")
    if p.money < 8:
        say("  This hits every player with less than $8. It is not a choice.")
        p.lose_money(2, "the town's biggest employer shut down")
    else:
        say("  You have $8+, so you are safe this time.")
    zoom_out("Mills (1959): one job lost is a personal trouble; millions lost is a public issue.")

    # T1 Dress for the Interview (misrecognition)
    scene(p, "Dress for the Interview")
    opts = [("b", "Go as you are (roll 4+ to get $3)")]
    if p.capital >= 1:
        opts.insert(0, ("a", "Spend 1 Capital on a mentor's coaching (+$3)"))
    if choose(p, "You land a restaurant interview.", opts, opts[0][0]) == "a":
        p.capital -= 1
        p.money += 3
    else:
        die = roll()
        penalty = 1 if key == "blocked" else 0
        total = die - penalty
        shown = f"Rolled {die}" + (f", -1 (Blocked Opportunity) = {total}" if penalty else "")
        if total >= 4:
            p.money += 3
            say(f"  {shown}: you get the job. +$3")
        else:
            say(f"  {shown}: the manager misreads you. No job.")
    zoom_out("Rios (2012): Ronny's real effort was misread, and he didn't get the job.")

    # T4 SAT Prep Course (meritocracy)
    scene(p, "SAT Prep Course")
    opts = [("b", "Use free practice tests (roll 5-6 for +1 Test Prep)")]
    if p.money >= 3:
        opts.insert(0, ("a", "Pay $3 for the course (+2 Test Prep)"))
    if choose(p, "A prep company promises a big score jump.", opts,
              "a" if p.money >= 5 else "b") == "a":
        p.money -= 3
        p.test_prep += 2
        say("  Paid $3. +2 Test Prep.")
    else:
        die = roll()
        if die >= 5:
            p.test_prep += 1
            say(f"  Rolled {die}: the free tests helped. +1 Test Prep.")
        else:
            say(f"  Rolled {die}: no gain.")
    zoom_out("OpenStax Ch. 6 and p. 479: wealthy families hire tutors and test prep, and many"
             " argue the SAT sorts by cultural knowledge more than intelligence.")

    # T5 Vitamin B (cultural capital / connections) - a Network card
    scene(p, "Vitamin B (Network card)")
    say("  A family friend who went to a selective college offers to write you a letter.")
    if key in ("cultivated", "handsoff"):
        p.bonus += 2
        say("  Your family knows people like this. +2 at Gate C.")
    elif key == "lottery":
        p.bonus += 1
        say("  A friend of a friend helps a little. +1 at Gate C.")
    else:
        say("  Your family has no such friend. No effect.")
    zoom_out("Lareau (2002): 93% of middle-class parents knew a teacher, vs. 36% of poor families."
             " Dhingra (2018): immigrant parents knew they lacked the 'secret handshake.'")

    # GATE C - Graduation and Admissions
    p.passed_c = gate(p, "C")
    say("  Everyone takes an HS Diploma.")

    # ZONE 4 - choose a path (credentialism)
    scene(p, "Zone 4: After high school")
    opts = [("cc", "Community College ($2)"), ("trade", "Trade School ($2)"),
            ("work", "Work Now ($0)")]
    if p.passed_c:
        opts.insert(0, ("4yr", "4-Year College ($6)"))
    path = choose(p, "Choose your path:", opts, "4yr" if p.passed_c else "cc")

    # T6 The Job Now Needs a Degree (credentialism)
    scene(p, "The Job Now Needs a Degree")
    say("  The job you wanted used to need a diploma. Now it needs a bachelor's,")
    say("  but the work hasn't changed.")
    if path == "4yr":
        p.capital += 1
        say("  You're on the 4-Year path: +1 Capital.")
    elif path == "cc":
        p.lose_money(1, "credential inflation")
    else:
        p.lose_money(2, "credential inflation")
    zoom_out("OpenStax p. 481: credentialism treats a degree as the label of skill. When the same"
             " job needs more paper, families who can pay for more paper pull ahead.")

    if path == "4yr":
        p.pay(6, "4-Year tuition")
        family = 2 if p.start_money >= 8 else 1
        p.money += family * 2
        say(f"  Two Family squares: +${family * 2}")
        p.credential = "Bachelor's"
        if choose(p, "Grad School for $4?", [("yes", "Yes"), ("no", "No")],
                  "yes" if p.money >= 4 else "no") == "yes":
            p.pay(4, "Grad School")
            p.credential = "Graduate Degree"
    elif path == "cc":
        p.pay(2, "Community College tuition")
        p.money += 4
        p.organic += 2 if key == "blocked" else 0
        say("  Two Work Shifts: +$4")
        die = roll()
        total = die + p.capital - 1
        shown = f"Rolled {die}, +{p.capital} Capital, -1 (tired from shifts) = {total}"
        if total >= 5:
            p.credential = "Bachelor's"
            say(f"  Transfer: {shown}. You transfer and earn a Bachelor's.")
        else:
            p.credential = "Associate"
            say(f"  Transfer: {shown}. No transfer. You earn an Associate degree.")
        p.capital = 0
    else:
        if path == "trade":
            p.pay(2, "Trade School tuition")
            p.credential = "Trade Certificate"
        p.money += 6
        p.organic += 3 if key == "blocked" else 0
        say("  Three Work Shifts: +$6")

    # CAREER DAY + MERITOCRACY AUDIT
    pay_day = PAYOUT[p.credential]
    p.money += pay_day
    p.money -= p.loans * 5
    # Cultural Capital only pays off when you spend it to open a door, so unspent
    # tokens are worth nothing here. Organic Capital still counts: schools never
    # let you spend it, but it is real skill (Rios 2012).
    final = p.money + p.organic
    merit = final - p.start_money - p.start_capital
    say("\n== CAREER DAY ==")
    say(f"   {p.who} {p.status()}")
    say(f"  {p.credential} pays ${pay_day}. Loans repaid: -${p.loans * 5}.")
    if p.capital:
        say(f"  {p.capital} unspent Capital tokens: worth $0 now. Capital only pays when you use it.")
    say(f"  Final Score {final}  |  Head start {p.start_money + p.start_capital}"
        f"  |  Merit Score {merit}")
    return {"who": who, "family": p.name, "credential": p.credential,
            "head_start": p.start_money + p.start_capital, "final": final, "merit": merit}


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
    say(f"Merit Champion (most gained from own rolls and choices): "
        f"{champ['who']} as {champ['family']}")
    say("Debrief: did the winner earn it? Personal trouble or public issue?")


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
        results = [play(k, f"Computer {i}", True) for i, k in enumerate(FAMILIES, 1)]
        audit(results)
    else:
        say("Welcome to SCHOOL'D. Everyone plays by the same rules.")
        say("Not everyone starts on the same square.\n")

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
