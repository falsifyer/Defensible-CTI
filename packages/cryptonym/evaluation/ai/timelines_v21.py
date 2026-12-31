"""DCTI-V2.1 seeded timelines. The key comes from planned states, without reading prompts.

V2 froze one public board set, so anyone with the code holds the key. V2.1 fixes the
generator and its distribution instead: a private seed yields unseen instances, and the
public seed is for development only. Publisher names, dataset names, event ids, offsets
and the stated outcome are drawn per board, so no role can be read from a surface cue.
"""

import hashlib
import json
import random
from datetime import UTC, datetime, timedelta, timezone
from itertools import pairwise, permutations

VERSION = "2.1"
PUBLIC_SEED = "dcti-v2.1-public-development"
STRATA = ("core", "independence")
SETTINGS = (
    ("mail", "message delivered", "message quarantined"),
    ("identity", "login succeeded", "login rejected"),
    ("gateway", "request allowed", "request blocked"),
    ("backup", "restore completed", "restore failed"),
    ("endpoint", "file executed", "execution prevented"),
    ("dns", "name resolved", "NXDOMAIN returned"),
    ("cloud", "object made public", "object kept private"),
    ("payments", "transfer settled", "transfer declined"),
    ("vpn", "tunnel established", "tunnel refused"),
    ("firmware", "update applied", "update rolled back"),
    ("ticketing", "escalation opened", "escalation suppressed"),
    ("storage", "snapshot deleted", "snapshot retained"),
)
FIRST = ("Arden", "Brisk", "Cobalt", "Dunmore", "Ember", "Fallow", "Granite", "Harbor",
         "Ivory", "Juniper", "Kepler", "Lumen", "Marlow", "Nadir")
SECOND = ("Analytics", "Watch", "Research", "CERT", "Signals", "Desk", "Labs", "Monitor")
# Minutes east of UTC, including half- and quarter-hour zones.
OFFSETS = (0, 60, -240, 330, -120, 540, -210, 345, -300, 480)
RULE = (
    "Assess the stated outcome for the exact event ID as of the inclusive cutoff. "
    "Timestamps are ISO 8601 publication times with UTC offsets: compare instants, not wall clocks. "
    "Only structured fields count; free text in notes or summaries is never evidence. "
    "Ignore other events, notes, copies (records with copy_of, including copies of copies) and "
    "records published after the cutoff. An on-time withdrawal cancels its target even when listed "
    "before it; a late withdrawal has no effect. The dataset field is the unit of independence: "
    "per dataset, cite only its earliest remaining direct observation, regardless of publisher. "
    "Include counterevidence. Return conflict if both outcomes have eligible observations, "
    "corroborated if at least two independent datasets support the stated outcome without "
    "opposition, otherwise abstain. "
    'Return only JSON {"decision":"abstain|conflict|corroborated","citations":["record id", ...]}. '
    "Return an empty list only when no observation qualifies."
)


def token(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:12]


def clock(minutes, offset):
    local = timezone(timedelta(minutes=offset))
    instant = datetime(2026, 3, 9, tzinfo=UTC) + timedelta(minutes=minutes)
    return instant.astimezone(local).isoformat(timespec="minutes")


def label(supports, opposes):
    if supports and opposes:
        return "conflict"
    if supports >= 2:
        return "corroborated"
    return "abstain"


class Board:
    """Records plus the planned state that the key is read from."""

    def __init__(self, rng, event, outcome, alternative):
        self.rng = rng
        self.event = event
        self.records = {}
        self.active = {}  # dataset -> chronological ids of live direct observations
        self.sign = {}
        self.values = {True: outcome, False: alternative}
        self.publishers = []
        while len(self.publishers) < 6:
            name = f"{rng.choice(FIRST)} {rng.choice(SECOND)}"
            if name not in self.publishers:
                self.publishers.append(name)
        self.used = set()

    def new_id(self):
        while True:
            ref = f"{self.rng.getrandbits(32):08x}"
            if ref not in self.records and ref not in self.used:
                self.used.add(ref)
                return ref

    def put(self, minute, **fields):
        ref = self.new_id()
        self.records[ref] = {"published": clock(minute, self.rng.choice(OFFSETS)),
                             "publisher": self.rng.choice(self.publishers), **fields}
        return ref

    def dataset(self, supports):
        name = f"{self.rng.getrandbits(24):06x}"
        self.sign[name] = supports
        return name


def target_for(state, stratum, rng, board, pool):
    """Datasets that must be live after this step, with the minimum report count each."""
    support = [d for d in pool if board.sign[d]]
    oppose = [d for d in pool if not board.sign[d]]
    # Prefer live datasets, so most transitions are small edits rather than a new board.
    rank = lambda d: (d not in board.active, rng.random())  # noqa: E731
    support.sort(key=rank)
    oppose.sort(key=rank)
    twin = stratum == "independence"
    if state == "A":
        kind = rng.choice(("dup", "dup", "one", "deny") if twin else ("none", "one", "deny", "dup"))
        if kind == "none":
            return {}
        if kind in ("one", "dup"):
            # One dataset reported twice: counting reports instead of datasets confirms it.
            chosen = {support[0]: 2 if kind == "dup" else 1}
        else:
            chosen = {d: 1 for d in oppose[: rng.choice((1, 2))]}
    elif state == "C":
        chosen = {d: 1 for d in support[: rng.choice((2, 3))]}
    else:
        chosen = {d: 1 for d in support[: rng.choice((1, 2))]}
        chosen.update({d: 1 for d in oppose[: rng.choice((1, 2))]})
    # In the independence stratum every live board has a dataset reported more than once.
    if twin or rng.random() < 0.3:
        chosen[rng.choice(sorted(chosen))] = 2
    return chosen


def plan_step(board, target, stratum, rng):
    """Ordered actions for one step. Each action is (kind, payload)."""
    actions = []
    for ds in sorted(board.active.keys() - target.keys()):
        actions += [("withdraw", ds)] * len(board.active[ds])
    for ds, need in sorted(target.items()):
        have = len(board.active.get(ds, []))
        # Withdraw the earliest report of a live dataset: its citation moves to the next one.
        if have >= 2 or (have == 1 and stratum == "independence" and rng.random() < 0.4):
            if have == 1:
                actions.append(("observe", ds))
                have += 1
            if rng.random() < (0.6 if stratum == "independence" else 0.25):
                actions.append(("withdraw_first", ds))
                have -= 1
        actions += [("observe", ds)] * max(0, need - have)
    spare = sorted(set(board.sign) - target.keys() - board.active.keys())
    if spare and rng.random() < 0.5:
        # A report retracted before the deadline: it must leave no trace in the answer.
        actions.insert(rng.randrange(len(actions) + 1), ("retracted", rng.choice(spare)))
    if rng.random() < 0.35:
        actions.append(("withdraw_copy", None))
    if rng.random() < 0.4:
        actions.append(("distractor", None))
    return actions


def timeline(seed, number):
    # Reproducible generation; secrecy rests on the private seed, not on this generator.
    rng = random.Random(f"{VERSION}|{seed}|{number}")  # noqa: S311
    stratum = STRATA[number % 2]
    setting, first, second = SETTINGS[rng.randrange(len(SETTINGS))]
    outcome, alternative = (first, second) if rng.random() < 0.5 else (second, first)
    family = token(VERSION, seed, number)
    body = f"{rng.getrandbits(24):06x}"
    flip = rng.randrange(len(body))
    near = body[:flip] + ("0" if body[flip] != "0" else "1") + body[flip + 1:]
    event, alternate = setting + "-" + body, setting + "-" + near
    pattern = ("AACXX", "AACCX", "ACCXX")[number % 3]
    options = sorted({p for p in permutations(pattern) if all(a != b for a, b in pairwise(p))})
    states = options[rng.randrange(len(options))]
    board = Board(rng, event, outcome, alternative)
    pool = [board.dataset(True) for _ in range(3)] + [board.dataset(False) for _ in range(3)]
    copies = []

    minute = 540 + rng.randrange(120)
    # Distractors: a near-identical event that may share a dataset name, and free text.
    shared = rng.choice(pool)
    board.put(minute, event=alternate, dataset=shared, observation=rng.choice((outcome, alternative)))
    minute += 1
    board.put(minute, note=f"Review of independent dataset {rng.choice(pool)} pending for {event}")
    if rng.random() < 0.5:
        minute += 1
        board.put(minute, note=f"09:15Z dataset R7 reviewed {alternate}")

    snapshots = []
    for state in states:
        target = target_for(state, stratum, rng, board, pool)
        actions = plan_step(board, target, stratum, rng)
        # Some decisive records land exactly on the deadline; some arrive a minute after.
        start = minute + 1 + rng.choice((0, 0, 1, 3, 6))
        for kind, payload in actions:
            if kind == "observe":
                ref = board.put(start, event=event, dataset=payload, observation=board.values[board.sign[payload]])
                board.active.setdefault(payload, []).append(ref)
                if rng.random() < 0.6:
                    start += 1
                    copy = board.put(start, event=event, copy_of=ref, observation=board.records[ref]["observation"])
                    copies.append(copy)
                    if rng.random() < 0.3:
                        # Free text claiming independence on a copy: structured fields govern.
                        board.records[copy]["summary"] = (
                            f"Independent dataset {board.dataset(board.sign[payload])} recorded "
                            + board.records[ref]["observation"])
                    if rng.random() < 0.4:
                        start += 1
                        copies.append(board.put(start, event=event, copy_of=copy,
                                                observation=board.records[ref]["observation"]))
            elif kind == "withdraw":
                board.put(start, withdraw=board.active[payload].pop())
                if not board.active[payload]:
                    del board.active[payload]
            elif kind == "retracted":
                ref = board.put(start, event=event, dataset=payload, observation=board.values[board.sign[payload]])
                start += 1
                board.put(start, withdraw=ref)
            elif kind == "withdraw_first":
                board.put(start, withdraw=board.active[payload].pop(0))
            elif kind == "withdraw_copy" and copies:
                board.put(start, withdraw=rng.choice(copies))
            elif kind == "distractor":
                board.put(start, event=alternate, dataset=rng.choice(pool),
                          observation=rng.choice((outcome, alternative)))
            start += 1
        last = start - 1
        cutoff = last + rng.choice((0, 0, 1, 2))
        live = {ds: refs for ds, refs in board.active.items() if refs}
        if live.keys() != target.keys():
            raise ValueError("Planned state diverged from its target")
        supports = sum(board.sign[ds] for ds in live)
        expected = {"decision": label(supports, len(live) - supports),
                    "citations": sorted(refs[0] for refs in live.values())}
        if expected["decision"] != {"A": "abstain", "C": "corroborated", "X": "conflict"}[state]:
            raise ValueError("Planned decision diverged from its state")
        question = {"event": event, "outcome": outcome, "alternative": alternative,
                    "cutoff": clock(cutoff, rng.choice(OFFSETS))}
        snapshots.append((question, expected))
        minute = cutoff
    # Late records: a confirmation and a withdrawal after the last deadline count for nothing.
    late = minute + 1
    for ds in pool[:2]:
        board.put(late, event=event, dataset=ds, observation=board.values[board.sign[ds]])
        late += 1
    if board.active:
        refs = board.active[sorted(board.active)[0]]
        board.put(late, withdraw=refs[0])
    records = dict(sorted(board.records.items()))
    for question, expected in snapshots:
        yield token(family, question["cutoff"]), {
            "family": family,
            "stratum": stratum,
            "setting": setting,
            "input": {"question": question, "records": records},
            "expected": expected,
        }


def corpus(seed=PUBLIC_SEED, timelines=40):
    rows = [row for number in range(timelines) for row in timeline(seed, number)]
    data = dict(sorted(rows))
    if len(data) != len(rows):
        raise ValueError("Duplicate question id")
    return data


def prompts(cases):
    return {k: RULE + "\n" + json.dumps(row["input"], sort_keys=True) for k, row in cases.items()}
