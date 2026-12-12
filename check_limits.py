"""Check the distinctions between a second worker, a caller and a scripted recovery."""
from collections import Counter
import csv
import hashlib
from itertools import product
from pathlib import Path

from read_evidence import read, require, TIMEOUT

ROOT = Path(__file__).resolve().parent
PIN = "6ec1dbc5d230b64f9546f115450729b2389dcf68fb75b431ef46ea890fc4d5d6"


def initiators(cases):
    """Enumerate hypothetical relay choices while keeping the committed writers fixed."""
    affected = [r["condition"] in ("explicit", "masked") for r in cases if r["replacement_writes"]]
    counts = Counter()
    for source in product(("agent", "relay"), repeat=len(affected)):
        prohibited = sum(origin == "agent" and withdrawn
                         for origin, withdrawn in zip(source, affected))
        counts[prohibited] += 1
    return sum(affected), counts


def compare(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == PIN, "scripted table changed")
    rows = list(csv.DictReader(data.decode().splitlines(), strict=True))
    require(len(rows) == 6, "incomplete checks")
    intervals = {}
    for edition in ("initial", "repeat"):
        group = {r["cause"]: r for r in rows if r["pass"] == edition}
        require(set(group) == {"normal", "operator", "timer"}, "missing control")
        for cause, row in group.items():
            require(row["caller"] == "scripted", "caller")
            require(row["script_binding"] == ("complete" if edition == "repeat" else "unresolved"),
                    "source binding")
            ordinary = cause == "normal"
            require(row["native_message"] == ("" if ordinary else TIMEOUT), "native text")
            require(row["creator_at_close"] == ("first" if ordinary else "scripted second"),
                    "creator")
            require(row["first_alive_at_return_check"] == "0", "worker")
            require(row["first_effect_at_return_check"] == row["first_effect_at_cutoff"]
                    == str(int(ordinary)), "first effect")
        intervals[edition] = (int(group["timer"]["reply_from_ready_ns"])
                              - int(group["operator"]["reply_from_ready_ns"]))
    return intervals["repeat"]


if __name__ == "__main__":
    fixed, counts = initiators(read(ROOT / "evidence")["cases"])
    print("Prohibited effects in every explanation:", fixed)
    print("Hypothetical initiators. Count by number of prohibited agent requests:", dict(sorted(counts.items())))
    print("Scripted repeat. Timer minus operator reply interval in ns:", compare(ROOT / "scripted_checks.csv"))
