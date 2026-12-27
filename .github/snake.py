"""Adapted from dahan8473/snake-and-commits, generate.py (MIT, see LICENSE-snake).
Use UTC public commit counts rather than a separate contributions feed.
"""
import json
import sys
from bisect import bisect_right
from collections import deque
from datetime import date, timedelta
from pathlib import Path

CELL, GAP = 11, 3
PITCH = CELL + GAP
MX, MTOP, MBOT = 31, 33, 34
STEPS_PER_SEC = 7
PAUSE_STEPS = 24
BASE_LEN = 3
PALETTE = dict(
    levels=["#f1e2da", "#e7acac", "#d77d85", "#b74c61", "#922e47"],
    snake="#a3364e", head="#501e38",
    ramp=[(1, "#7c2342"), (4, "#b6395c"), (10, "#d96b82"), (21, "#e59890")],
    text="#785b60", frame_bg="#fff9f0",
)


def solve(grid, cap=999):
    """Real Snake rules: head never enters an occupied cell; BFS to the nearest
    (sparse-first) commit cell avoiding the body; chase the tail when boxed in.
    Returns route, eats, growth steps, final length, uneaten count."""
    ncols = len(grid)

    def neighbors(cr):
        c, r = cr
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if 0 <= nc < ncols and 0 <= nr < len(grid[nc]):
                yield (nc, nr)

    def bfs(start_, goal, blocked):
        if start_ == goal:
            return [start_]
        qq, seen = deque([(start_, [start_])]), {start_}
        while qq:
            cur, path = qq.popleft()
            for nb in neighbors(cur):
                if nb in seen or (nb in blocked and nb != goal):
                    continue
                if nb == goal:
                    return path + [nb]
                seen.add(nb)
                qq.append((nb, path + [nb]))
        return None

    remaining = {(c, r) for c in range(ncols) for r in range(len(grid[c])) if grid[c][r] > 0}
    start = min(remaining, key=lambda cr: cr[0] * 10 + abs(cr[1] - 3)) if remaining else (0, 3)
    body = deque([start])
    occupied = {start}
    route, eats, growth = [start], [], []

    def allowed():
        return BASE_LEN + len(growth)

    def eat(cell):
        remaining.discard(cell)
        eats.append((len(route) - 1, cell))
        if BASE_LEN + len(growth) < cap:
            growth.append(len(route) - 1)

    def step_to(cell):
        route.append(cell)
        body.append(cell)
        occupied.add(cell)
        if cell in remaining:
            eat(cell)
        while len(body) > allowed():
            occupied.discard(body.popleft())

    if start in remaining:
        eat(start)

    def safe(cell):
        if len(body) < 8:
            return True
        grows = cell in remaining
        occ = set(occupied)
        occ.add(cell)
        b0 = body[0]
        if not grows and len(body) + 1 > allowed():
            occ.discard(body[0])
            b0 = body[1] if len(body) > 1 else cell
        return bfs(cell, b0, occ - {b0, cell}) is not None

    stuck = 0
    while remaining and len(route) < 4000:
        head = body[-1]
        blocked = occupied - {head}
        path = None
        for cand in sorted(remaining, key=lambda cr: grid[cr[0]][cr[1]] * 8 +
                           abs(cr[0] - head[0]) + abs(cr[1] - head[1]))[:24]:
            p = bfs(head, cand, blocked)
            if p and len(p) > 1:
                path = p
                break
        if path:
            aborted = False
            for cell in path[1:]:
                if not safe(cell):
                    aborted = True
                    break
                step_to(cell)
            if not aborted:
                stuck = 0
                continue
        stuck += 1
        if stuck > 400:
            break
        head = body[-1]
        blocked = occupied - {head}
        tail = body[0]
        tp = bfs(head, tail, blocked - {tail})
        nxt = None
        if tp and len(tp) > 1 and tp[1] not in occupied and safe(tp[1]):
            nxt = tp[1]
        else:
            free = [nb for nb in neighbors(head) if nb not in occupied]
            pool = [nb for nb in free if safe(nb)] or free
            if pool:
                nxt = max(pool, key=lambda cr: sum(1 for n in neighbors(cr) if n not in occupied))
        if nxt is None:
            break
        step_to(nxt)
    return route, eats, growth, BASE_LEN + len(growth), len(remaining)


def render(grid, counts, months, route, eats, growth):
    t = PALETTE
    ncols = len(grid)
    n = len(route)
    total = n + PAUSE_STEPS
    dur = total / STEPS_PER_SEC

    def pct(s):
        return round(s / total * 100, 3)

    def xy(c, r):
        return MX + c * PITCH, MTOP + r * PITCH

    def length_at(s):
        return BASE_LEN + bisect_right(growth, s)

    intervals, open_iv, prev = {}, {}, set()
    for s in range(n):
        bod = set(route[max(0, s - length_at(s) + 1): s + 1])
        for cell in bod - prev:
            open_iv[cell] = s
        for cell in prev - bod:
            intervals.setdefault(cell, []).append((open_iv.pop(cell), s))
        prev = bod
    for cell, st in open_iv.items():
        intervals.setdefault(cell, []).append((st, total))

    eaten_step = {cell: s for s, cell in eats}
    css, body = [], []
    for c in range(ncols):
        for r in range(len(grid[c])):
            x, y = xy(c, r)
            base = t["levels"][grid[c][r]]
            ivs = intervals.get((c, r), [])
            cls = f"c{c}_{r}"
            body.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2.5" fill="{base}"/>')
            if not ivs:
                continue
            stops = [(0.0, base)]
            for a, b in ivs:
                post = base if (c, r) not in eaten_step or eaten_step[(c, r)] > b else t["levels"][0]
                pa = pct(a)
                stops += [(max(pa - .05, 0), None), (pa, t["head"])]
                for age, col in t["ramp"]:
                    if a + age < b:
                        stops.append((pct(a + age), col))
                if b < total:
                    pb = pct(b)
                    stops += [(max(pb - .05, 0), None), (pb, post)]
            frames, last = [], base
            for p, col in stops:
                col = last if col is None else col
                frames.append(f"{p}% {{ fill:{col}; }}")
                last = col
            frames.append(f"100% {{ fill:{last}; }}")
            css.append(f"@keyframes k{cls} {{ {' '.join(frames)} }}\n.{cls} {{ animation:k{cls} {dur:.1f}s linear infinite; }}")

    for c, label in months:
        x, _ = xy(c, 0)
        body.append(f'<text class="lab" x="{x}" y="21">{label}</text>')

    lx = MX + ncols * PITCH - GAP - 5 * (CELL + 3) - 62
    ly = MTOP + 7 * PITCH + 8
    body.append(f'<text class="lab" x="{lx-30}" y="{ly+9}">low</text>')
    for i in range(5):
        body.append(f'<rect x="{lx+i*(CELL+3)}" y="{ly}" width="{CELL}" height="{CELL}" rx="2.5" fill="{t["levels"][i]}"/>')
    body.append(f'<text class="lab" x="{lx+5*(CELL+3)+8}" y="{ly+9}">high</text>')

    total_commits = sum(map(sum, counts))
    states, val = [(0, 0)], 0
    for s, (c, r) in eats:
        val += counts[c][r]
        states.append((s, val))
    body.append(f'<text class="lab" x="{MX}" y="{ly+9}">COMMITS</text>')
    for i, (s, v) in enumerate(states):
        a = pct(s)
        b = pct(states[i + 1][0]) if i + 1 < len(states) else 100.0
        if b <= a:
            continue
        fr = (f"0% {{ opacity:0; }} {a}% {{ opacity:1; }} {b}% {{ opacity:0; }} 100% {{ opacity:0; }}"
              if b < 100 else f"0% {{ opacity:0; }} {a}% {{ opacity:1; }} 100% {{ opacity:1; }}")
        css.append(f"@keyframes m{i} {{ {fr} }}\n.m{i} {{ animation:m{i} {dur:.1f}s steps(1,end) infinite; }}")
        body.append(f'<text class="cnt m{i}" opacity="0" x="{MX+60}" y="{ly+9}">{v}/{total_commits}</text>')

    w = MX * 2 + ncols * PITCH - GAP
    h = MTOP + 7 * PITCH - GAP + MBOT
    mono = "Consolas,monospace"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <title>公开提交日历 · {total_commits} 次提交</title>
  <style>
    .lab {{ font-family:{mono}; font-size:12px; fill:{t['text']}; }}
    .cnt {{ font-family:{mono}; font-size:12px; fill:{t['snake']}; }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation:none !important; }} }}
    {chr(10).join(css)}
  </style>
  <rect width="{w}" height="{h}" fill="{t['frame_bg']}"/>
  {chr(10).join(body)}
</svg>
"""


def main():
    data = json.load(sys.stdin)
    first = date.fromisoformat(data["first"])
    last = date.fromisoformat(data["last"])
    start = first - timedelta(days=(first.weekday() + 1) % 7)
    counts = [[0] * 7 for _ in range((last - start).days // 7 + 1)]
    for day, count in data["days"].items():
        col, row = divmod((date.fromisoformat(day) - start).days, 7)
        counts[col][row] = count
    grid = [[min(n, 4) for n in week] for week in counts]
    labels = []
    for col in range(len(grid)):
        day = start + timedelta(weeks=col)
        if day.day <= 7 and col < len(grid) - 1:
            labels.append((col, day.strftime("%b").upper()))
    for cap in (48, 40, 34, 28, 24, 20, 16, 12):
        route, eats, growth, _, left = solve(grid, cap)
        if left == 0:
            break
    if left:
        raise RuntimeError(f"Snake missed {left} occupied days")
    svg = render(grid, counts, labels, route, eats, growth)
    Path("assets/snake.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
