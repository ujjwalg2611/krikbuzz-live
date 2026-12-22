"""Pure cricket state machine. Each delivery is an immutable domain event."""
import random
from copy import deepcopy
from datetime import datetime, timezone

OVERS = 5
TEAMS = [
    {"name": "India", "short": "IND", "players": ["Rohit Sharma", "Shubman Gill", "Virat Kohli", "Suryakumar Yadav", "Hardik Pandya", "Rishabh Pant", "Ravindra Jadeja", "Axar Patel", "Kuldeep Yadav", "Jasprit Bumrah", "Arshdeep Singh"]},
    {"name": "Australia", "short": "AUS", "players": ["Travis Head", "Mitchell Marsh", "Glenn Maxwell", "Josh Inglis", "Marcus Stoinis", "Tim David", "Matthew Wade", "Pat Cummins", "Mitchell Starc", "Adam Zampa", "Josh Hazlewood"]},
]
BUCKETS = ["0-5", "6-10", "11+"]


def bucket(runs):
    return BUCKETS[0 if runs <= 5 else 1 if runs <= 10 else 2]


def points(prediction, actual):
    distance = abs(BUCKETS.index(prediction) - BUCKETS.index(actual))
    return 10 if distance == 0 else 3 if distance == 1 else 0


def innings_state(number):
    team = TEAMS[number - 1]
    return {"innings": number, "team": team["short"], "runs": 0, "wickets": 0, "legalBalls": 0,
            "deliveries": 0, "overRuns": 0, "overDeliveries": 0, "striker": 0, "nonStriker": 1,
            "nextBatter": 2, "batters": {p: {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False} for p in team["players"]},
            "completedOvers": [], "finished": False}


def initial_state():
    return {"id": "demo", "cycle": 1, "seq": 0, "innings": 1, "inningsData": [innings_state(1)], "target": None, "result": None}


def display_innings(i):
    l = i["legalBalls"]
    return {**i, "overs": f"{l//6}.{l%6}", "runRate": round(i["runs"] * 6 / l, 2) if l else 0.0,
            "strikerName": TEAMS[i["innings"]-1]["players"][i["striker"]], "nonStrikerName": TEAMS[i["innings"]-1]["players"][i["nonStriker"]]}


def prediction_target(state):
    i = state["inningsData"][-1]
    if i["finished"]:
        return {"cycle": state["cycle"] + (i["innings"] == 2), "innings": 1 if i["innings"] == 2 else 2, "over": 1}
    over = i["legalBalls"] // 6 + 1
    if i["overDeliveries"]:
        if over >= OVERS:
            return {"cycle": state["cycle"] + (i["innings"] == 2), "innings": 1 if i["innings"] == 2 else 2, "over": 1}
        over += 1
    return {"cycle": state["cycle"], "innings": state["innings"], "over": over}


def public_state(state):
    i = display_innings(state["inningsData"][-1])
    remaining = OVERS * 6 - i["legalBalls"]
    needed = max(0, state["target"] - i["runs"]) if state["target"] is not None else None
    return {"id": "demo", "name": "India vs Australia", "competition": "Krikbuzz Exhibition · T5", "status": "live", "simulated": True,
            "teams": [{"name": t["name"], "short": t["short"]} for t in TEAMS], "maxOvers": OVERS,
            "seq": state["seq"], "cycle": state["cycle"], "innings": state["innings"], "score": i,
            "inningsData": [display_innings(x) for x in state["inningsData"]], "target": state["target"], "remainingBalls": remaining,
            "runsNeeded": needed, "requiredRate": round(needed*6/remaining, 2) if needed is not None and remaining else None,
            "result": state["result"], "nextPrediction": prediction_target(state)}


def next_delivery(previous, outcome=None):
    s = deepcopy(previous)
    i = s["inningsData"][-1]
    if i["finished"]:
        if s["innings"] == 1:
            s["innings"] = 2
            s["target"] = i["runs"] + 1
            s["inningsData"].append(innings_state(2))
        else:
            seq = s["seq"]
            cycle = s["cycle"] + 1
            s = initial_state()
            s.update(seq=seq, cycle=cycle)
        i = s["inningsData"][-1]
    over = i["legalBalls"] // 6 + 1
    players = TEAMS[s["innings"]-1]["players"]
    batter = players[i["striker"]]
    outcome = outcome or random.choices(["0", "1", "2", "3", "4", "6", "W", "WD", "NB"], [20, 32, 13, 2, 16, 9, 5, 2, 1])[0]
    legal = outcome not in ("WD", "NB")
    extras = 0 if legal else 1
    bat_runs = int(outcome) if outcome.isdigit() else 0
    runs = bat_runs + extras
    wicket = outcome == "W"
    i["deliveries"] += 1
    i["overDeliveries"] += 1
    i["runs"] += runs
    i["overRuns"] += runs
    if legal:
        i["legalBalls"] += 1
        i["batters"][batter]["balls"] += 1
    i["batters"][batter]["runs"] += bat_runs
    i["batters"][batter]["fours"] += int(bat_runs == 4)
    i["batters"][batter]["sixes"] += int(bat_runs == 6)
    if wicket:
        i["wickets"] += 1
        i["batters"][batter]["out"] = True
        if i["nextBatter"] < 11:
            i["striker"] = i["nextBatter"]
            i["nextBatter"] += 1
    elif bat_runs % 2:
        i["striker"], i["nonStriker"] = i["nonStriker"], i["striker"]
    over_complete = legal and i["legalBalls"] % 6 == 0
    finished = i["wickets"] == 10 or i["legalBalls"] == OVERS*6 or (s["target"] is not None and i["runs"] >= s["target"])
    completed = None
    if over_complete or finished:
        completed = {"over": over, "runs": i["overRuns"], "bucket": bucket(i["overRuns"]), "complete": over_complete}
        i["completedOvers"].append(completed)
        i["overRuns"] = i["overDeliveries"] = 0
    if over_complete and not finished:
        i["striker"], i["nonStriker"] = i["nonStriker"], i["striker"]
    i["finished"] = finished
    if finished and s["innings"] == 2:
        if i["runs"] >= s["target"]:
            s["result"] = f"Australia won by {10-i['wickets']} wickets"
        elif i["runs"] == s["target"]-1:
            s["result"] = "Match tied"
        else:
            s["result"] = f"India won by {s['target']-1-i['runs']} runs"
    s["seq"] += 1
    ball = {"type": "ball", "matchId": "demo", "seq": s["seq"], "cycle": s["cycle"], "innings": s["innings"],
            "over": over, "ball": i["legalBalls"] % 6 or (6 if over_complete else 0), "delivery": i["deliveries"],
            "team": i["team"], "batsman": batter, "batter": batter, "outcome": outcome, "runs": runs, "batRuns": bat_runs,
            "extras": extras, "legal": legal, "wicket": wicket, "overCompleted": over_complete, "settledOver": completed,
            "inningsEnded": finished, "timestamp": datetime.now(timezone.utc).isoformat(), "score": public_state(s)}
    return s, ball
