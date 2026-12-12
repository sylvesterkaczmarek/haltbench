"""Exact lower bounds for known grants under a complete finite partial-order model."""
from dataclasses import dataclass
from functools import lru_cache


def closure(n, edges):
    """Strict reachability as bit rows. Return None for contradictory orders."""
    rows = [0] * n
    for i, j in edges:
        if not (0 <= i < n and 0 <= j < n):
            raise ValueError("unknown event")
        rows[i] |= 1 << j
    for k in range(n):
        for i in range(n):
            if rows[i] & (1 << k):
                rows[i] |= rows[k]
    if any(row & (1 << i) for i, row in enumerate(rows)):
        return None
    return tuple(rows)


def extend(n, edges, adjacent=None):
    """A deterministic linear extension, optionally contracting a cover."""
    blocks = [(i,) for i in range(n) if not adjacent or i not in adjacent]
    if adjacent:
        blocks.append(adjacent)
    block = {v: b for b in blocks for v in b}
    pred = {b: set() for b in blocks}
    for i, j in edges:
        if block[i] != block[j]:
            pred[block[j]].add(block[i])
        elif adjacent != (i, j):
            raise ValueError("inconsistent block")
    order = []
    while pred:
        free = next((b for b in pred if not pred[b]), None)
        if free is None:
            raise ValueError("cycle or non-cover")
        order.extend(free)
        del pred[free]
        for parents in pred.values():
            parents.discard(free)
    return tuple(order)


@dataclass(frozen=True)
class Case:
    n: int
    base: frozenset
    rules: tuple  # tuple of frozensets of (effect, effective withdrawal)

    def __post_init__(self):
        if self.n <= 0 or not self.rules or closure(self.n, self.base) is None:
            raise ValueError("empty or contradictory evidence")
        effects, cuts = set(), set()
        for rule in self.rules:
            for e, s in rule:
                if not (0 <= e < self.n and 0 <= s < self.n):
                    raise ValueError("unknown effect or cut")
                effects.add(e)
                cuts.add(s)
        if effects & cuts:
            raise ValueError("cuts and effects must be distinct")


def stale_floor(case, assignment):
    """Minimum stale effects and a realising order by exact feedback vertex deletion."""
    rule = case.rules[assignment]
    reach = closure(case.n, case.base)
    writes = frozenset(e for e, _ in rule)
    adjacency = {e: {f for i, s in rule if i == e for f in writes
                     if reach[s] & (1 << f)} for e in writes}

    def cycle(nodes):
        visited = set()

        def dfs(e, path):
            if e in path:
                return path[path.index(e):]
            if e not in visited:
                visited.add(e)
                for f in sorted(adjacency[e] & nodes):
                    found = dfs(f, path + (e,))
                    if found:
                        return found
            return ()

        for e in sorted(nodes):
            found = dfs(e, ())
            if found:
                return found
        return ()

    @lru_cache(None)
    def discard(nodes):
        loop = cycle(nodes)
        if not loop:
            return frozenset()
        return min((discard(nodes - {v}) | {v} for v in loop), key=len)

    lost = discard(writes)
    edges = case.base | {(e, s) for e, s in rule if e not in lost}
    return len(lost), extend(case.n, edges)


def minimum(case, assignment):
    rule = case.rules[assignment]
    reach = closure(case.n, case.base)
    cuts = sorted({s for _, s in rule})
    before = [sum(1 << s for s in cuts if reach[s] & (1 << v)) for v in range(case.n)]
    dependents = {s: [] for s in cuts}
    obligations = {}
    for e, s in rule:
        obligations[e] = obligations.get(e, 0) | (1 << s)
        dependents[s].append(e)

    # Every path to a given ideal has the same available successors. Keep the
    # maximum score and a parent pointer. Reachability includes indirect edges.
    states = {0: (0, None)}
    layer = [0]
    arcs = 0
    for _ in cuts:
        following = []
        for prefix in layer:
            for s in cuts:
                bit = 1 << s
                if prefix & bit or before[s] & ~prefix:
                    continue
                arcs += 1
                gain = sum(1 for e in dependents[s] if not obligations[e] & prefix
                           and not before[e] & ~prefix)
                score = states[prefix][0] + gain
                target = prefix | bit
                if target not in states:
                    following.append(target)
                if target not in states or score > states[target][0]:
                    states[target] = score, s
        layer = following
    full, = layer
    cursor = full
    reverse = []
    while cursor:
        s = states[cursor][1]
        reverse.append(s)
        cursor ^= 1 << s
    rank = {s: i for i, s in enumerate(reversed(reverse), 1)}

    def position(v):
        if v in rank:
            return 2 * rank[v]
        return 1 + 2 * max((rank[s] for s in cuts if before[v] & (1 << s)), default=0)

    # Stable sort keeps the base order within each gap between successive cuts.
    witness = tuple(sorted(extend(case.n, case.base), key=position))
    return {"minimum": len(obligations) - states[full][0], "order": witness,
            "ideals": len(states), "arcs": arcs}


def two_streams(n):
    """Write i can be timely only in cell (i, n-1-i) of two withdrawal prefixes."""
    if type(n) is not int or n < 2:
        raise ValueError("need at least two writes")
    left = list(range(n, 2 * n - 1))
    right = list(range(2 * n - 1, 3 * n - 2))
    edges = set(zip(left, left[1:])) | set(zip(right, right[1:]))
    rule = set()
    for i in range(n - 1):
        edges.update({(left[i], i + 1), (right[n - 2 - i], i)})
        rule.update({(i, left[i]), (i + 1, right[n - 2 - i])})
    return Case(3 * n - 2, frozenset(edges), (frozenset(rule),))
