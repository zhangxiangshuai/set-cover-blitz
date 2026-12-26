import sys, os, glob
import random
sys.setrecursionlimit(10000)


def _prune(masks):
    """Dedup, drop empty and dominated (subset-of-another) masks."""
    masks = list({m for m in masks if m})
    masks.sort(key=int.bit_count, reverse=True)
    kept = []
    for m in masks:
        for k in kept:
            if m & ~k == 0:
                break
        else:
            kept.append(m)
    return kept


def solve_one(U, masks):
    full = (1 << U) - 1
    masks = _prune(masks)
    union = 0
    for m in masks:
        union |= m
    if union != full:
        return -1

    def greedy(rest, ms, rng=None):
        cnt = 0
        while rest:
            best_m = 0
            best_score = -1.0
            for m in ms:
                g = (m & rest).bit_count()
                if not g:
                    continue
                score = g + (rng.random() * 1.5 if rng else 0.0)
                if score > best_score:
                    best_score = score
                    best_m = m
            rest &= ~best_m
            cnt += 1
        return cnt

    # Dense/easy instances settle here, before any search structures.
    if min(greedy(full, masks), greedy(full, masks[::-1])) <= 3:
        if any(m == full for m in masks):
            return 1
        counts = {}
        for m in masks:
            mm = m
            while mm:
                lsb = mm & -mm
                e = lsb.bit_length() - 1
                counts[e] = counts.get(e, 0) + 1
                mm ^= lsb
        chosen = min(counts, key=counts.get)
        for m in masks:
            if m >> chosen & 1:
                need = full & ~m
                if any(m2 & need == need for m2 in masks):
                    return 2
        return 3

    # Essential-set reduction: an element covered by exactly one mask
    # forces that mask into every cover. Repeat until none remain.
    uncovered = full
    answer = 0
    while uncovered:
        count = {}
        sole = {}
        for m in masks:
            mm = m & uncovered
            while mm:
                lsb = mm & -mm
                e = lsb.bit_length() - 1
                count[e] = count.get(e, 0) + 1
                sole[e] = m
                mm ^= lsb
        forced = None
        for e, c in count.items():
            if c == 1:
                forced = sole[e]
                break
        if forced is None:
            break
        answer += 1
        uncovered &= ~forced
    if not uncovered:
        return answer

    # Restrict to the still-uncovered elements and prune again.
    masks = _prune([m & uncovered for m in masks])
    elems = []
    mm = uncovered
    while mm:
        lsb = mm & -mm
        elems.append(lsb.bit_length() - 1)
        mm ^= lsb
    max_size = max(m.bit_count() for m in masks)

    upper = min(greedy(uncovered, masks),
                greedy(uncovered, masks[::-1]))

    if upper <= 3:
        # Settle directly without building search structures.
        if any(m & uncovered == uncovered for m in masks):
            return answer + 1
        if upper == 2:
            return answer + 2
        counts = {}
        for m in masks:
            mm = m & uncovered
            while mm:
                lsb = mm & -mm
                e = lsb.bit_length() - 1
                counts[e] = counts.get(e, 0) + 1
                mm ^= lsb
        chosen = min(counts, key=counts.get)
        for m in masks:
            if m >> chosen & 1:
                need = uncovered & ~m
                if any(m2 & need == need for m2 in masks):
                    return answer + 2
        return answer + 3

    elem_masks = {e: [m for m in masks if m >> e & 1] for e in elems}
    conflict = {}
    for e in elems:
        c = 0
        for m in elem_masks[e]:
            c |= m
        conflict[e] = c
    # Packing order: elements whose conflict set is smallest first
    # tends to produce larger packings.
    pack_order = sorted(elems, key=lambda e: conflict[e].bit_count())

    def packing_lb(rest, limit):
        """Greedy maximal packing: elements no single mask covers two of.
        Early-exits as soon as the bound exceeds limit."""
        pack = 0
        r = rest
        while r:
            lsb = r & -r
            pack += 1
            if pack > limit:
                return pack
            r &= ~conflict[lsb.bit_length() - 1]
        if pack >= limit - 1 or limit > 1000:  # 2nd order / root LB
            r = rest
            pack2 = 0
            for e in pack_order:
                if r >> e & 1:
                    pack2 += 1
                    if pack2 > limit:
                        return pack2
                    r &= ~conflict[e]
            if pack2 > pack:
                pack = pack2
        return pack

    def lower_bound(rest):
        lb = (rest.bit_count() + max_size - 1) // max_size
        p = packing_lb(rest, 10 ** 9)
        return lb if lb > p else p

    root_lb = lower_bound(uncovered)

    # Fractional packing lower bound at the root: assign weights to
    # elements so every mask's total weight stays <= 1; the total
    # weight lower-bounds any cover. Several element orders, keep max.
    if upper > root_lb and upper > 3:
        elem_idx = {e: [i for i, m in enumerate(masks) if m >> e & 1]
                    for e in elems}
        rng = random.Random(20251226)
        orders = [sorted(elems, key=lambda e: len(elem_idx[e])),
                  sorted(elems, key=lambda e: -len(elem_idx[e]))]
        for _ in range(24):
            o = elems[:]
            rng.shuffle(o)
            orders.append(o)
        for order in orders:
            cap = [1.0] * len(masks)
            total = 0.0
            for e in order:
                idx = elem_idx[e]
                w = min(cap[i] for i in idx)
                if w > 1e-12:
                    total += w
                    for i in idx:
                        cap[i] -= w
            # ceil(total), tolerant of float error
            lb = int(round(total)) if abs(total - round(total)) <= 1e-9 \
                else int(total) + 1
            if lb > root_lb:
                root_lb = lb
                if root_lb >= upper:
                    break
    if upper <= root_lb:
        return answer + upper

    rng = random.Random(987654321)
    for _ in range(32 if upper > 3 else 0):
        cand = greedy(uncovered, masks, rng)
        if cand < upper:
            upper = cand
            if upper <= root_lb:
                return answer + upper

    # Decision search: can `rest` be covered with k masks?
    # Branch on the uncovered element with fewest covering masks.
    memo = {}
    elem_count = {e: len(elem_masks[e]) for e in elems}

    def can(rest, k):
        if not rest:
            return True
        if k <= 0:
            return False
        if (rest.bit_count() + max_size - 1) // max_size > k:
            return False
        if memo.get(rest, -1) >= k:
            return False
        if k == 1:
            return any(m & rest == rest for m in masks)
        if packing_lb(rest, k) > k:
            return False
        # choose branching element
        chosen = -1
        chosen_count = 10 ** 9
        r = rest
        while r:
            lsb = r & -r
            e = lsb.bit_length() - 1
            c = elem_count[e]
            if c < chosen_count:
                chosen_count = c
                chosen = e
                if c <= 2:
                    break
            r ^= lsb
        parts = sorted((m & rest for m in elem_masks[chosen]),
                       key=int.bit_count, reverse=True)
        kept = []
        for p in parts:
            for q in kept:
                if p & ~q == 0:
                    break
            else:
                kept.append(p)
        for p in kept:
            if can(rest & ~p, k - 1):
                return True
        memo[rest] = k
        return False

    for k in range(root_lb, upper):
        if can(uncovered, k):
            return answer + k
    return answer + upper


def main():
    inp = sorted(glob.glob('/input/*.in'))
    raw = open(inp[0],'rb').read() if inp else sys.stdin.buffer.read()
    data = list(map(int, raw.split()))
    if not data:
        return
    pos = 1
    t = data[0]
    out = []
    n = len(data)
    for _ in range(t):
        if pos + 1 >= n + 1 or pos >= n:
            break
        U = data[pos]
        M = data[pos + 1]
        pos += 2
        masks = []
        for _ in range(M):
            k = data[pos]
            pos += 1
            mask = 0
            for _ in range(k):
                mask |= 1 << data[pos]
                pos += 1
            masks.append(mask)
        out.append(str(solve_one(U, masks)))
    text = "\n".join(out) + ("\n" if out else "")
    if inp:
        os.makedirs('/output', exist_ok=True)
        open('/output/' + os.path.basename(inp[0])[:-3] + '.out', 'w').write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
