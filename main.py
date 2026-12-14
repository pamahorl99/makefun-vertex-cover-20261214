from os import environ, listdir
import sys

BITS = [1 << i for i in range(40)]


class _ScannerContext:
    pass


def _parse(data):
    # The input is a flat list of decimal integers separated by spaces
    # and newlines.  For large batches the C JSON scanner parses that
    # list (after turning the separators into commas) about twice as
    # fast as map(int, data.split()); for small batches its import
    # would cost more than it saves, so it is only used then.  Any
    # failure falls back to the plain parse.
    if len(data) > 45000:
        try:
            from _json import make_scanner

            ctx = _ScannerContext()
            ctx.object_hook = None
            ctx.parse_int = int
            ctx.parse_float = float
            ctx.parse_constant = lambda x: x
            ctx.strict = True
            ctx.object_pairs_hook = None
            ctx.memo = {}
            text = data.decode().replace(" ", ",").replace("\n", ",")
            return make_scanner(ctx)("[" + text.rstrip(",") + "]", 0)[0]
        except Exception:
            pass
    return list(map(int, data.split()))


def solve(data):
    nums = _parse(data)
    if not nums:
        return b""
    t = nums[0]
    pos = 1
    out = []
    for _ in range(t):
        n = nums[pos]
        m = nums[pos + 1]
        pos += 2
        if not m:
            out.append("0")
            continue
        eu = nums[pos:pos + 2 * m:2]
        ev = nums[pos + 1:pos + 2 * m:2]
        pos += 2 * m
        # Relabel vertices by increasing degree.  In the complement
        # graph (where the search below runs) these are the
        # highest-degree vertices first, which makes the greedy
        # colouring bound much tighter on sparse and medium-density
        # graphs.  Isolated vertices get the lowest labels.
        deg = [0] * n
        for u, v in zip(eu, ev):
            deg[u] += 1
            deg[v] += 1
        order = sorted(range(n), key=deg.__getitem__)
        rank = [0] * n
        for i, v in enumerate(order):
            rank[v] = i
        adj = [0] * n
        for a, b in zip(map(rank.__getitem__, eu),
                        map(rank.__getitem__, ev)):
            adj[a] |= BITS[b]
            adj[b] |= BITS[a]
        isolated = deg.count(0)
        mask_all = ((1 << n) - 1) ^ ((1 << isolated) - 1)
        if not mask_all:
            out.append("0")
            continue

        # Minimum vertex cover = (vertices with an edge) - (maximum
        # independent set).  A maximum independent set is a maximum
        # clique in the complement graph, found by bitmask branch and
        # bound with a greedy colouring bound (Tomita-style): colour
        # the candidate set of the complement, then branch on the
        # highest colour classes first, pruning when the colour
        # number can no longer beat the best clique found.  Connected
        # components are solved separately and their optima added.
        alpha_total = 0
        rest = mask_all
        while rest:
            seed = rest & -rest
            comp = seed
            frontier = seed
            while frontier:
                nxt = 0
                mm = frontier
                while mm:
                    bit = mm & -mm
                    mm ^= bit
                    nxt |= adj[bit.bit_length() - 1]
                frontier = nxt & rest & ~comp
                comp |= frontier
            rest &= ~comp

            # Kernelise: an isolated vertex or a leaf can always be
            # taken into some maximum independent set, removing it
            # and its neighbour.  Repeat until the core has minimum
            # degree at least two (this alone solves forests).
            mask = comp
            taken = 0
            while True:
                changed = False
                mm = mask
                while mm:
                    bit = mm & -mm
                    mm ^= bit
                    if not mask & bit:
                        continue
                    nb = adj[bit.bit_length() - 1] & mask
                    if not nb or not nb & (nb - 1):
                        taken += 1
                        mask &= ~(bit | nb)
                        changed = True
                if not changed:
                    break
            if not mask:
                alpha_total += taken
                continue

            cadj = [0] * n
            mm = mask
            while mm:
                bit = mm & -mm
                mm ^= bit
                v = bit.bit_length() - 1
                cadj[v] = mask & ~adj[v] & ~bit

            # Greedy independent sets, lowest degree first and then
            # highest degree first (the relabelling makes these the
            # two bit orders), as the initial lower bound.
            best = 0
            mm = mask
            while mm:
                bit = mm & -mm
                best += 1
                mm &= ~(adj[bit.bit_length() - 1] | bit)
            cand_best = 0
            mm = mask
            while mm:
                v = mm.bit_length() - 1
                cand_best += 1
                mm &= ~(adj[v] | BITS[v])
            if cand_best > best:
                best = cand_best

            # Transposition table: a candidate set already explored
            # from at least as deep in the search cannot now yield a
            # clique beating the (only ever increasing) best.
            seen = {}

            def expand(r, cand):
                nonlocal best
                prev = seen.get(cand)
                if prev is not None and prev >= r:
                    return
                seen[cand] = r
                # Greedy colouring of the complement candidates;
                # each class is a clique of the original graph, so
                # the number of classes bounds the clique size.
                classes = []
                p = cand
                while p:
                    avail = p
                    cls = 0
                    while avail:
                        bit = avail & -avail
                        cls |= bit
                        p &= ~bit
                        avail &= ~(cadj[bit.bit_length() - 1] | bit)
                    classes.append(cls)
                for k in range(len(classes), 0, -1):
                    if r + k <= best:
                        return
                    cls = classes[k - 1]
                    while cls:
                        bit = cls & -cls
                        cls ^= bit
                        v = bit.bit_length() - 1
                        nxt = cand & cadj[v]
                        if nxt:
                            expand(r + 1, nxt)
                        elif r + 1 > best:
                            best = r + 1
                        cand &= ~bit
                        if r + k <= best:
                            return

            expand(0, mask)
            alpha_total += taken + best
        out.append(str(mask_all.bit_count() - alpha_total))
    return ("\n".join(out) + "\n").encode()


def main():
    in_dir = environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = listdir(in_dir)
    except OSError:
        names = []
    if names:
        name = names[0]
        with open(in_dir + "/" + name, "rb") as f:
            data = f.read()
        stem = name.rsplit(".", 1)[0]
        with open(out_dir + "/" + stem + ".out", "wb") as f:
            f.write(solve(data))
    else:
        sys.stdout.buffer.write(solve(sys.stdin.buffer.read()))


main()
