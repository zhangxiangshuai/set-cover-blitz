#!/usr/bin/env python3
"""Exact minimum set cover, fast variant.

Same I/O as the plain branch-and-bound version: input is T, then per
case U M followed by M lines "k i1 ... ik" (0-based elements); output
is the minimum number of subsets covering {0..U-1} or -1, one per
line. Reads /input/*.in -> /output/<name>.out when present, else
stdin -> stdout.

Speedups over plain branch-and-bound:
  * Essential-set reduction: an element covered by exactly one subset
    forces that subset into every cover, so take it immediately and
    shrink the universe before searching.
  * Fractional packing bound: assign weights to uncovered elements so
    every subset's total weight is at most 1 (a feasible dual of the
    LP relaxation); the weight sum lower-bounds any cover.
  * Decision search: instead of optimising, ask "coverable within K
    subsets?" for K ascending from the lower bound, which prunes far
    harder because the budget is fixed from the start.
"""
import glob
import math
import os
import sys

sys.setrecursionlimit(1000000)


def popcount(x):
    return x.bit_count()


def greedy_cover(uncovered, masks):
    count = 0
    while uncovered:
        best_mask, best_gain = 0, 0
        for mask in masks:
            gain = popcount(mask & uncovered)
            if gain > best_gain:
                best_mask, best_gain = mask, gain
        if best_gain == 0:
            return None
        uncovered &= ~best_mask
        count += 1
    return count


def solve_case(universe_size, raw_masks):
    if universe_size == 0:
        return 0
    full = (1 << universe_size) - 1

    masks = sorted({m & full for m in raw_masks if m & full},
                   key=popcount, reverse=True)
    kept = []
    for mask in masks:
        if not any(mask | other == other for other in kept):
            kept.append(mask)
    masks = kept

    union = 0
    for mask in masks:
        union |= mask
    if union != full:
        return -1

    covering = [[] for _ in range(universe_size)]
    neighbourhood = [0] * universe_size
    for idx, mask in enumerate(masks):
        m = mask
        while m:
            bit = m & -m
            elem = bit.bit_length() - 1
            covering[elem].append(idx)
            neighbourhood[elem] |= mask
            m ^= bit

    # Essential-set reduction: elements with a single covering subset
    # force that subset. Take all of them up front.
    forced = {covering[e][0] for e in range(universe_size)
              if len(covering[e]) == 1}
    uncovered0 = full
    for idx in forced:
        uncovered0 &= ~masks[idx]
    base = len(forced)
    if not uncovered0:
        return base

    upper = greedy_cover(uncovered0, masks)
    if upper is None:
        return -1

    by_rarity = sorted(range(universe_size), key=lambda e: len(covering[e]))

    # Several element orders for the fractional packing: the greedy
    # dual weight depends on the order, so keep the best (largest)
    # bound any order produces.
    packing_orders = [
        by_rarity,
        list(reversed(by_rarity)),
        list(range(universe_size)),
        sorted(range(universe_size),
               key=lambda e: popcount(neighbourhood[e])),
    ]

    def fractional_packing_bound(uncovered):
        # Greedy dual-feasible weights: each element takes as much
        # weight as the tightest subset covering it still allows.
        best_total = 0.0
        for order in packing_orders:
            residual = [1.0] * len(masks)
            total = 0.0
            for elem in order:
                if not (uncovered >> elem & 1):
                    continue
                weight = min(residual[i] for i in covering[elem])
                if weight > 0:
                    total += weight
                    for i in covering[elem]:
                        residual[i] -= weight
            if total > best_total:
                best_total = total
        return math.ceil(best_total - 1e-9)

    def lower_bound(uncovered):
        max_gain = max(popcount(mask & uncovered) for mask in masks)
        bound = -(-popcount(uncovered) // max_gain)
        # Integral packing bound.
        remaining, packed = uncovered, 0
        for elem in by_rarity:
            if remaining >> elem & 1:
                packed += 1
                remaining &= ~neighbourhood[elem]
                if not remaining:
                    break
        bound = max(bound, packed)
        return max(bound, fractional_packing_bound(uncovered))

    failed = {}  # uncovered mask -> largest budget proven insufficient

    def coverable(uncovered, budget):
        """Decision search: can `uncovered` be covered within budget?"""
        if not uncovered:
            return True
        if budget <= 0:
            return False
        if lower_bound(uncovered) > budget:
            return False
        if failed.get(uncovered, -1) >= budget:
            return False

        # Branch on the uncovered element with fewest covering subsets.
        branch_sets = None
        rest = uncovered
        while rest:
            bit = rest & -rest
            elem = bit.bit_length() - 1
            if branch_sets is None or len(covering[elem]) < len(branch_sets):
                branch_sets = covering[elem]
                if len(branch_sets) <= 1:
                    break
            rest ^= bit

        # Try candidates by descending gain, skipping any whose gain
        # is dominated by another candidate's gain.
        gains = sorted(
            ((masks[i] & uncovered) for i in branch_sets),
            key=popcount, reverse=True,
        )
        tried = []
        for gain in gains:
            if any(gain | other == other for other in tried):
                continue
            tried.append(gain)
            if coverable(uncovered & ~gain, budget - 1):
                return True
        failed[uncovered] = max(failed.get(uncovered, -1), budget)
        return False

    for budget in range(lower_bound(uncovered0), upper):
        if coverable(uncovered0, budget):
            return base + budget
    return base + upper


def solve_text(text):
    nums = iter(text.split())
    try:
        cases = int(next(nums))
    except StopIteration:
        return ""
    answers = []
    for _ in range(cases):
        try:
            universe_size = int(next(nums))
            subset_count = int(next(nums))
        except StopIteration:
            break
        masks = []
        for _ in range(subset_count):
            try:
                k = int(next(nums))
            except StopIteration:
                k = 0
            mask = 0
            for _ in range(k):
                try:
                    elem = int(next(nums))
                except StopIteration:
                    break
                if 0 <= elem < universe_size:
                    mask |= 1 << elem
            masks.append(mask)
        answers.append(str(solve_case(universe_size, masks)))
    return "\n".join(answers) + ("\n" if answers else "")


def main():
    inputs = sorted(glob.glob("/input/*.in"))
    if inputs:
        os.makedirs("/output", exist_ok=True)
        for path in inputs:
            with open(path, "r", encoding="utf-8") as fh:
                result = solve_text(fh.read())
            name = os.path.splitext(os.path.basename(path))[0]
            with open(os.path.join("/output", name + ".out"), "w",
                      encoding="utf-8") as fh:
                fh.write(result)
    else:
        sys.stdout.write(solve_text(sys.stdin.read()))


if __name__ == "__main__":
    main()
