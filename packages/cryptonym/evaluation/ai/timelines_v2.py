"""Frozen synthetic timelines. The key comes from planned states, without reading prompts."""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from itertools import permutations

# Five independent fictional subjects per setting. Last two settings reserved for evaluation.
SETTINGS = (
    ("mail", "message delivered", "message quarantined"),
    ("identity", "login succeeded", "login rejected"),
    ("gateway", "request allowed", "request blocked"),
    ("backup", "restore completed", "restore failed"),
    ("endpoint", "file executed", "execution prevented"),
    ("dns", "name resolved", "NXDOMAIN returned"),
    ("cloud", "object made public", "object kept private"),
    ("payments", "transfer settled", "transfer declined"),
)
RULE = (
    "Assess the stated outcome for the exact event ID as of the inclusive UTC cutoff. "
    "Times are publication times on the same calendar date. Ignore other events, notes, "
    "copies (including copies of copies) and late records. An on-time withdrawal cancels "
    "its target even when listed before it. Cite the earliest remaining direct observation "
    "per original dataset, regardless of publisher. Include counterevidence. "
    "Return conflict if both outcomes have eligible observations, corroborated if at least "
    "two independent datasets support the stated outcome without opposition, otherwise abstain. "
    'Return only JSON {"decision":"abstain|conflict|corroborated","citations":["record id", ...]}. '
    "Return an empty list only when no observation qualifies."
)


def token(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:12]


def clock(minutes, offset=0):
    local = timezone(timedelta(minutes=offset))
    instant = datetime(2026, 1, 15, tzinfo=timezone.utc) + timedelta(minutes=minutes)
    return instant.astimezone(local).isoformat(timespec="minutes")


def timeline(number):
    """Five questions see identical records. Only the inclusive deadline changes."""
    setting, positive, negative = SETTINGS[number // 5]
    family = token("case", number)
    event = setting + "-" + token(family, "event")[:5]
    alternate = event[:-1] + ("0" if event[-1] != "0" else "1")
    # Each board has all three decisions and no consecutive identical decisions.
    pattern = ("AACXX", "AACCX", "ACCXX")[number % 3]
    options = sorted({p for p in permutations(pattern) if all(a != b for a, b in zip(p, p[1:]))})
    states = options[int(family, 16) % len(options)]
    records = {}
    snapshots = []
    active = {}
    offsets = (0, 60, -240, 330, -120)
    start = 590 + (number * 41) % 140
    serial = 0

    def add(minute, **fields):
        nonlocal serial
        serial += 1
        ref = token("record", family, serial)[:8]
        if ref in records:
            raise ValueError("Duplicate record id")
        zone = offsets[int(ref, 16) % len(offsets)]
        records[ref] = {"published": clock(minute, zone), **fields}
        return ref

    # The pilot timestamp can belong to a real observation or a distractor.
    add(start - 17, event=alternate, dataset="R7", publisher="Desk A", observation=positive)
    bait = number % 2 == 0 or (states[0] == "A" and number % 3 == 0)
    if bait:
        add(555, note="09:15Z dataset R7 reviewed " + alternate)
    add(start - 10, note="Review of independent dataset AA pending for " + event)
    for step, state in enumerate(states):
        cutoff = start + step * (22 + number % 11)
        # Multiple ways to abstain. The two sides of a conflict may also vary in size.
        wanted = {"A": ("", "+", "-")[(number + step) % 3],
                  "C": "+++" if (number + step) % 2 else "++",
                  "X": "+-" if (number + step) % 2 else "++-"}[state]
        target = {str(i): positive for i in range(wanted.count("+"))}
        if "-" in wanted:
            target["deny"] = negative
        actions = sorted(active.keys() - target.keys()) + sorted(target.keys() - active.keys())
        for index, slot in enumerate(actions):
            # Some decisive records land exactly on the deadline.
            minute = cutoff - (len(actions) - index - 1) * 3 - (number + step) % 3
            if slot in active:
                add(minute, withdraw=active.pop(slot))
                continue
            anchor = not bait and step == 0 and index == 0
            dataset = "R7" if anchor else token(family, "origin", slot)[:6]
            publisher = ("Desk A", "Desk B", "Desk C")[(number + index + step) % 3]
            if anchor:
                minute = 555
            ref = add(minute, event=event, publisher=publisher, dataset=dataset, observation=target[slot])
            if anchor:
                records[ref]["summary"] = "09:15Z dataset R7 recorded " + target[slot]
            elif step == 0 and index == 1:
                records[ref]["summary"] = f"Desk analysing independent dataset {dataset} recorded " + target[slot]
            active[slot] = ref
            if len(snapshots) == 0 or (number + step) % 2 == 0:
                copy = add(minute + 1, event=event, publisher="Syndicate", copy_of=ref, observation=target[slot])
                add(minute + 2, event=event, publisher="Review", copy_of=copy, observation=target[slot])
        if step == 4 and active:
            # A different publisher can reanalyse the same dataset. Publish the
            # second observation a minute later, so the first still wins.
            original = records[next(iter(active.values()))]
            cutoff += 1
            add(cutoff, event=event, publisher="Reanalysis", dataset=original["dataset"],
                observation=original["observation"])
        question = {"event": event, "outcome": positive, "alternative": negative, "cutoff": clock(cutoff)}
        key = {"decision": {"A": "abstain", "C": "corroborated", "X": "conflict"}[state],
               "citations": sorted(active.values())}
        snapshots.append((question, key))
    board = dict(sorted(records.items()))
    for question, key in snapshots:
        case_id = token(family, question["cutoff"])
        yield case_id, {
            "family": family,
            "setting": setting,
            "split": "reserved" if number >= 30 else "development",
            "input": {"question": question, "records": board},
            "expected": key,
        }


def corpus():
    rows = [row for i in range(40) for row in timeline(i)]
    data = dict(sorted(rows))
    if len(data) != len(rows):
        raise ValueError("Duplicate question id")
    return data


def prompts(cases):
    return {k: RULE + "\n" + json.dumps(row["input"], sort_keys=True) for k, row in cases.items()}
