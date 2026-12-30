"""How a car's price stands next to the cars like it on the site (owner asked for this on 2026-12-30).

A car is compared with the other available cars of the same brand, model, fuel, model year and trim line (the
caller builds the group key). Inside that group a
straight line is fitted to the prices from three things the site knows about every car: the mileage, how many
equipment items it has, and whether it used to be a rental car. The line says what a car "like this one" costs;
a car priced clearly under that gets a badge. Each car is judged by a line fitted WITHOUT that car, so one unusual
price cannot pull the line towards itself and hide (or invent) a bargain.

Only good news is ever shown: a car that costs more than the line gets nothing. A car whose history has remarks is
left out (its lower price has a reason), and so is any group too small to say anything (fewer than MIN_GROUP cars).

rate(cars) -> {id: {'pct': 6.2, 'n': 14, 'tier': 2}}      tier 2 = great price, 1 = good price
Plain Python on purpose: the scheduled job has no numpy."""
MIN_GROUP = 8
GOOD, GREAT = 3.5, 6.0        # per cent under the expected price
MAX_PCT = 15.0                # a gap bigger than this is a typing mistake or a different car, not a bargain
MAX_SPREAD = 4.0              # a group whose prices the line cannot explain (typical miss above this many per cent)
                              # is not judged at all: something the site does not know decides those prices


def _solve(a, b):
    """solve a·x = b for a small symmetric matrix (Gauss with pivoting); None when it cannot be solved"""
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        if abs(m[p][i]) < 1e-12:
            return None
        m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                if f:
                    for k in range(i, n + 1):
                        m[r][k] -= f * m[i][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def _inverse(a):
    n = len(a)
    cols = []
    for j in range(n):
        x = _solve(a, [1.0 if i == j else 0.0 for i in range(n)])
        if x is None:
            return None
        cols.append(x)
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def _fit(rows, ys):
    """least squares of ys on rows; returns for every car the price the line gives when that car is left out"""
    k = len(rows[0])
    xtx = [[sum(r[i] * r[j] for r in rows) for j in range(k)] for i in range(k)]
    for i in range(1, k):
        xtx[i][i] += 1e-6 * (xtx[i][i] or 1.0)   # a touch of ridge keeps a nearly flat column from blowing up
    inv = _inverse(xtx)
    if inv is None:
        return None
    xty = [sum(r[i] * y for r, y in zip(rows, ys)) for i in range(k)]
    beta = [sum(inv[i][j] * xty[j] for j in range(k)) for i in range(k)]
    out = []
    for r, y in zip(rows, ys):
        fit = sum(b * x for b, x in zip(beta, r))
        h = sum(r[i] * inv[i][j] * r[j] for i in range(k) for j in range(k))
        if h >= 0.95:           # the car decides its own point of the line: nothing to compare it with
            out.append(None)
            continue
        out.append(y - (y - fit) / (1.0 - h))
    return out


def rate(cars, min_group=MIN_GROUP):
    """cars: dicts with id, group (anything hashable), price, km, opts, rental, ok (False = never badge it).
    Every car of a group must be priced in the same currency: the caller puts the currency in the group key."""
    groups = {}
    for c in cars:
        if isinstance(c.get('price'), (int, float)) and c['price'] > 0 and isinstance(c.get('km'), (int, float)):
            groups.setdefault(c['group'], []).append(c)
    out = {}
    for g in groups.values():
        if len(g) < min_group:
            continue
        cols = [[1.0] * len(g), [c['km'] / 10000.0 for c in g]]
        for key in ('opts', 'rental'):
            v = [float(c.get(key) or 0) for c in g]
            if max(v) - min(v) > 0 and (key != 'rental' or 2 <= sum(v) <= len(v) - 2):
                cols.append(v)
        if len(g) < len(cols) + 4:
            cols = cols[:2]
        rows = [list(x) for x in zip(*cols)]
        exp = _fit(rows, [float(c['price']) for c in g])
        if exp is None:
            continue
        gaps = [(e - c['price']) / e * 100.0 for c, e in zip(g, exp) if e and e > 0]
        if len(gaps) < min_group:
            continue
        spread = sorted(abs(x) for x in gaps)[len(gaps) // 2]
        if spread > MAX_SPREAD:
            continue
        for c, e in zip(g, exp):
            if e is None or e <= 0 or c.get('ok') is False:
                continue
            pct = (e - c['price']) / e * 100.0
            # a gap counts when it is clearly outside what is normal for this group
            if max(GOOD, 1.2 * spread) <= pct <= MAX_PCT:
                out[c['id']] = {'pct': round(pct, 1), 'n': len(g) - 1, 'tier': 2 if pct >= max(GREAT, 2 * spread) else 1}
    return out


def options_count(note):
    """how many equipment items a car's description lists (the lines under its "الكماليات" heading)"""
    n, on = 0, False
    for line in str(note or '').split('\n'):
        s = line.strip()
        if s.startswith('الكماليات'):
            on = True
        elif on and s.startswith('- '):
            n += 1
        elif on and s and not s.startswith('-'):
            break
    return n
