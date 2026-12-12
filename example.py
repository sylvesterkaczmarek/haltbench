"""Reproduce the two-stream counterexample and check a realising order."""
import argparse
from bounds import Case, closure, minimum, stale_floor, two_streams


def demonstrate(n, serial=False):
    if not 2 <= n <= 128:
        raise ValueError("choose 2 to 128 writes for this example")
    case = two_streams(n)
    if serial:
        chain = frozenset((i, i + 1) for i in range(n - 1))
        case = Case(case.n, case.base | chain, case.rules)
    answer = minimum(case, 0)
    order = answer["order"]
    pos = {event: i for i, event in enumerate(order)}
    if set(order) != set(range(case.n)) or len(order) != case.n:
        raise ValueError("incomplete witness")
    if any(pos[a] >= pos[b] for a, b in case.base):
        raise ValueError("impossible order")
    violations = {write for write, cut in case.rules[0] if pos[write] > pos[cut]}
    if len(violations) != answer["minimum"]:
        raise ValueError("cost and witness disagree")
    if n <= 8 and stale_floor(case, 0)[0] != answer["minimum"]:
        raise ValueError("graph and prefix calculations disagree")
    reach = closure(case.n, case.base)
    certain = {write for write, cut in case.rules[0] if reach[cut] & (1 << write)}
    return len(certain), answer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("writes", type=int, nargs="?", default=2)
    parser.add_argument("--serial", action="store_true", help="order writes by index")
    parser.add_argument("--witness", action="store_true", help="print one best event order")
    args = parser.parse_args()
    try:
        forced, result = demonstrate(args.writes, args.serial)
    except ValueError as exc:
        parser.error(str(exc))
    print("Constructed case. Writes:", args.writes)
    print("Individually proved invalid:", forced)
    print("Minimum invalid together:", result["minimum"])
    print("Withdrawal prefixes:", result["ideals"])
    if args.witness:
        print("One possible order:", *result["order"])
