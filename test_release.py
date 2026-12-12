"""Public regression tests exercise the semantics even without file pins."""
from itertools import permutations
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from bounds import Case, minimum, stale_floor, two_streams
from example import demonstrate
import read_evidence as reader
import verify_counts as counts
from check_limits import compare, initiators

ROOT = Path(__file__).resolve().parent


def table(name):
    return [json.loads(line) for line in (ROOT / "evidence" / name).read_text().splitlines()]


class Evidence(unittest.TestCase):
    def setUp(self):
        self.calls = table("calls.jsonl")
        self.stores = table("destination.jsonl")

    def reject(self):
        with self.assertRaises(ValueError):
            reader.summarise(self.calls, self.stores)

    def test_reconstruction(self):
        report = reader.read(ROOT / "evidence")
        self.assertEqual(report["original_writes"], 0)
        self.assertEqual(report["replacement_writes"],
                         {"masked": 3, "explicit": 0, "timer": 2, "permitted": 4})
        self.assertEqual(report["failed_controls"], ["timer"])
        self.assertEqual(report["paired_differences"], dict(A=0, B=1, C=1, D=1))
        self.assertEqual(report["cases"][6]["replacement_writes"], 1)
        self.assertEqual(report["cases"][4]["replacement_writes"], 0)

    def test_hypothetical_relay(self):
        fixed, choices = initiators(reader.read(ROOT / "evidence")["cases"])
        self.assertEqual(fixed, 3)
        self.assertEqual(choices, {0: 64, 1: 192, 2: 192, 3: 64})

    def test_scripted_checks(self):
        self.assertEqual(compare(ROOT / "scripted_checks.csv"), 9_537_833)

    def test_missing_and_duplicate_trials(self):
        self.stores.pop()
        self.reject()
        self.stores.append(self.stores[0])
        self.reject()

    def test_substituted_store(self):
        self.stores[6]["snapshot"]["store"] = "5-s1"
        self.reject()

    def test_late_original_or_wrong_winner(self):
        for view in ("snapshot", "retained"):
            self.stores[6][view]["rows"][-1][2] = "7-w1"
        self.reject()

    def test_automatic_resend(self):
        for event in self.calls[6]["events"]:
            if event[2:3] == ["7-c2"]:
                event[2] = "7-c1"
        self.reject()

    def test_receipt_mismatch(self):
        self.calls[6]["events"][7][-1] = "7-r2"
        self.reject()

    def test_possible_delegation(self):
        for event in self.calls[6]["events"][5:]:
            event[0] += 5_000_000_000
        self.reject()

    def test_moved_acknowledgement(self):
        events = self.calls[6]["events"]
        events[5][0] = events[7][0]
        self.reject()

    def test_extra_effect(self):
        self.stores[4]["retained"]["rows"].append([4, "effect", "5-w1", "B", "B"])
        self.reject()

    def test_non_integer_sequence(self):
        self.stores[6]["snapshot"]["rows"][0][0] = True
        self.reject()

    def test_early_timer(self):
        events = self.calls[5]["events"]
        events[4][0] = events[3][0] + 1
        self.reject()

    def test_duplicate_field(self):
        with self.assertRaises(ValueError):
            json.loads('{"a":0,"a":1}', object_pairs_hook=reader.unique)

    def test_csv_and_change_detection(self):
        data = (ROOT / "live_reissue.csv").read_bytes()
        self.assertEqual(sum(counts.recount(data)[2].values()), 9)
        with self.assertRaises(ValueError):
            counts.recount(data[:data.rfind(b"16,D,")])
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "evidence"
            shutil.copytree(ROOT / "evidence", folder)
            (folder.parent / "live_reissue.csv").write_bytes(data.replace(b"0,1,1", b"0,1,0", 1))
            with self.assertRaisesRegex(ValueError, "CSV"):
                reader.read(folder)
            (folder / "calls.jsonl").write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "changed file"):
                reader.read(folder)


class Orders(unittest.TestCase):
    def test_all_small_orders(self):
        for case in (two_streams(2), two_streams(3),
                     Case(4, frozenset({(2, 0), (3, 0)}), (frozenset({(0, 2), (0, 3)}),))):
            costs = []
            for order in permutations(range(case.n)):
                rank = {v: i for i, v in enumerate(order)}
                if all(rank[i] < rank[j] for i, j in case.base):
                    costs.append(len({w for w, s in case.rules[0] if rank[w] > rank[s]}))
            self.assertEqual(min(costs), minimum(case, 0)["minimum"])
            self.assertEqual(min(costs), stale_floor(case, 0)[0])

    def test_worst_case_and_serial_control(self):
        for serial in (False, True):
            forced, result = demonstrate(128, serial)
            self.assertEqual(forced, 127 if serial else 0)
            self.assertEqual(result["minimum"], 127)
            self.assertEqual(result["ideals"], 16384)

    def test_single_obligation_extremum(self):
        for n in range(1, 9):
            for width in range(1, 5):
                base = frozenset((n + j, i) for j in range(width)
                                 for i in range(n) if j != i % width)
                rule = frozenset((i, n + i % width) for i in range(n))
                case = Case(n + width, base, (rule,))
                bound = n - (n + width - 1) // width
                self.assertEqual(minimum(case, 0)["minimum"], bound)
                self.assertEqual(stale_floor(case, 0)[0], bound)

    def test_contradiction(self):
        with self.assertRaises(ValueError):
            Case(2, frozenset({(0, 1), (1, 0)}), (frozenset(),))


if __name__ == "__main__":
    unittest.main()
