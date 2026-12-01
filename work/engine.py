"""Tiny checkers engine: alpha-beta negamax, fixed node budget, deterministic.

Plays through the env at MAKEFUN_ENV_URL. The board is a 32-char string,
one letter per dark square (a1 c1 e1 g1 b2 ... h8): '.' empty, 'b'/'B' a
black man/king, 'w'/'W' a white man/king. A move is (path, caps): the
squares its piece stands on in turn, and the squares of the pieces it
takes. Rules are OpenSpiel English draughts: captures compulsory, a jump
that can go on must go on with the same piece, crowning ends the move,
40 plies without a capture draws, no legal move loses.
"""

import json
import os
import sys
import urllib.error
import urllib.request

ENV = os.environ.get("MAKEFUN_ENV_URL") or sys.exit("MAKEFUN_ENV_URL is not set")

FILES = "abcdefgh"
RK = [i // 4 for i in range(32)]
FL = [2 * (i % 4) + (i // 4) % 2 for i in range(32)]


def _idx(f, r):
    return r * 4 + (f - (r & 1)) // 2 if 0 <= f < 8 and 0 <= r < 8 else -1


DIRS = ((-1, -1), (1, -1), (-1, 1), (1, 1))
STEP = [[_idx(FL[i] + df, RK[i] + dr) for df, dr in DIRS] for i in range(32)]
JUMP = [[_idx(FL[i] + 2 * df, RK[i] + 2 * dr) for df, dr in DIRS] for i in range(32)]


def sq_name(i):
    return FILES[FL[i]] + str(RK[i] + 1)


def sq_idx(name):
    f = ord(name[0]) - 97
    r = int(name[1]) - 1
    return r * 4 + (f - (r & 1)) // 2


def mv_str(mv):
    return "".join(sq_name(i) for i in mv[0])


def _jump(bd, i, p, dirs, path, caps, out, foe):
    """Append every maximal jump sequence for the piece on square i."""
    moved = False
    for d in dirs:
        m = STEP[i][d]
        j = JUMP[i][d]
        if m < 0 or j < 0 or bd[j] != "." or bd[m] not in foe:
            continue
        b = list(bd)
        b[i] = "."
        b[m] = "."
        b[j] = p
        nb = "".join(b)
        if (p == "b" and RK[j] == 7) or (p == "w" and RK[j] == 0):
            out.append((path + (j,), caps + (m,)))
        else:
            _jump(nb, j, p, dirs, path + (j,), caps + (m,), out, foe)
        moved = True
    if not moved and caps:
        out.append((path, caps))


MINE = ("bB", "wW")
FOE = ("wW", "bB")


def gen(bd, side):
    """All legal moves for side (0 black, 1 white); captures if any exist."""
    mine = MINE[side]
    foe = FOE[side]
    caps = []
    steps = []
    for i, p in enumerate(bd):
        if p not in mine:
            continue
        dirs = (0, 1, 2, 3) if p in "BW" else ((2, 3) if side == 0 else (0, 1))
        before = len(caps)
        _jump(bd, i, p, dirs, (i,), (), caps, foe)
        if len(caps) == before:
            for d in dirs:
                j = STEP[i][d]
                if j >= 0 and bd[j] == ".":
                    steps.append(((i, j), ()))
    return caps if caps else steps


def apply_mv(bd, mv):
    """The board after a move; a man reaching the far rank is crowned."""
    path, caps = mv
    b = list(bd)
    p = b[path[0]]
    b[path[0]] = "."
    for c in caps:
        b[c] = "."
    last = path[-1]
    if p == "b" and RK[last] == 7:
        p = "B"
    elif p == "w" and RK[last] == 0:
        p = "W"
    b[last] = p
    return "".join(b)


def evl(bd):
    """Position score from Black's point of view."""
    s = 0
    nb = nw = pb = pw = 0
    for i, p in enumerate(bd):
        if p == ".":
            continue
        f, r = FL[i], RK[i]
        cen = 4 if 2 <= f <= 5 and 2 <= r <= 5 else 0
        if p == "b":
            s += 100 + 5 * r + (6 if r == 0 else 0) + cen
            nb += 1
            pb += 100
        elif p == "B":
            s += 175 + cen
            nb += 1
            pb += 175
        elif p == "w":
            s -= 100 + 5 * (7 - r) + (6 if r == 7 else 0) + cen
            nw += 1
            pw += 100
        else:
            s -= 175 + cen
            nw += 1
            pw += 175
    n = nb + nw
    if n <= 10:
        s += (pb - pw) * (10 - n) // 30
    return s


MATE = 100000
LIMIT = 16000
MAXD = 10
NODES = 0
TT = {}
KILL = [[None, None] for _ in range(128)]
HIST = [[[0] * 32 for _ in range(32)] for _ in range(2)]


class Abort(Exception):
    pass


def order(moves, side, tt_mv, ply):
    """Best-first move order: TT move, captures, killers, history."""

    def key(mv):
        if mv == tt_mv:
            return 1 << 30
        s = 0
        if mv[1]:
            s = (1 << 20) + 100 * len(mv[1])
        if mv in KILL[ply]:
            s += 1 << 10
        s += HIST[side][mv[0][0]][mv[0][-1]]
        return s

    moves.sort(key=key, reverse=True)


def search(bd, side, depth, alpha, beta, ply, ncp):
    """Negamax alpha-beta; returns the score for the side to move."""
    global NODES
    NODES += 1
    if NODES > LIMIT:
        raise Abort
    if ncp >= 40:
        return 0
    key = bd + "bw"[side] + chr(ncp)
    ent = TT.get(key)
    tt_mv = None
    if ent:
        _, fl, val, tt_mv = ent
    if ent and ent[0] >= depth:
        if fl == 0:
            return val
        if fl == 1 and val > alpha:
            alpha = val
        elif fl == 2 and val < beta:
            beta = val
        if alpha >= beta:
            return val
    moves = gen(bd, side)
    if not moves:
        return -MATE + ply
    if depth <= 0 and not any(m[1] for m in moves):
        return evl(bd) if side == 0 else -evl(bd)
    order(moves, side, tt_mv, ply)
    a0 = alpha
    best = -MATE
    best_mv = None
    for mv in moves:
        if depth <= 0 and not mv[1]:
            continue
        nb = apply_mv(bd, mv)
        v = -search(nb, 1 - side, depth - 1, -beta, -alpha,
                    ply + 1, 0 if mv[1] else ncp + 1)
        if v > best:
            best, best_mv = v, mv
        if best > alpha:
            alpha = best
        if alpha >= beta:
            if not mv[1]:
                k = KILL[ply]
                if k[0] != mv:
                    k[1] = k[0]
                    k[0] = mv
                HIST[side][mv[0][0]][mv[0][-1]] += depth * depth
            break
    if best_mv is not None:
        fl = 0 if a0 < best < beta else (1 if best >= beta else 2)
        if len(TT) > 300000:
            TT.clear()
        TT[key] = (depth, fl, best, best_mv)
    return best


def root(bd, side, ncp, legal):
    """Iterative deepening at the root; returns moves, best first."""
    mine = gen(bd, side)
    if len(mine) == 1:
        return mine
    mine_s = {mv_str(m) for m in mine}
    if mine_s != set(legal):
        print("WARN gen mismatch mine", sorted(mine_s), "env", sorted(legal),
              file=sys.stderr)
    ordered = list(mine)
    tt_mv = None
    for d in range(1, MAXD + 1):
        global NODES
        NODES = 0
        order(ordered, side, tt_mv, 0)
        try:
            scored = []
            alpha = -MATE
            for mv in ordered:
                nb = apply_mv(bd, mv)
                v = -search(nb, 1 - side, d - 1, -MATE, -alpha, 1,
                            0 if mv[1] else ncp + 1)
                scored.append((v, mv))
                if v > alpha:
                    alpha = v
            scored.sort(key=lambda t: t[0], reverse=True)
            ordered = [m for _, m in scored]
            tt_mv = ordered[0]
        except Abort:
            break
    return ordered


def post(path, body):
    req = urllib.request.Request(
        ENV + path, data=json.dumps(body).encode(),
        headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        return {"status": "error", "code": e.code}


def play():
    while True:
        g = post("/game", {})
        if g.get("status") == "error":
            print("env unreachable, giving up", file=sys.stderr)
            return
        if g.get("status") == "done":
            break
        while g.get("status") == "your_move":
            parts = g["position"].split()
            side = 0 if parts[1] == "b" else 1
            ncp = int(parts[2])
            if len(TT) > 300000:
                TT.clear()
            moves = root(parts[0], side, ncp, g["legal_moves"])
            done = False
            for mv in moves:
                g = post("/move", {"game": g["game"], "move": mv_str(mv)})
                if g.get("status") != "error":
                    done = True
                    break
            if not done:
                # No move of ours was accepted: fall back to the env's first.
                g = post("/move", {"game": g["game"],
                                   "move": g["legal_moves"][0]})
            if g.get("status") == "over":
                print(f"game {g.get('game')}: {g.get('outcome')} by "
                      f"{g.get('reason')} "
                      f"clock_left={g.get('clock_left_ms')}",
                      file=sys.stderr)
    print(f"done: {g.get('wins')} won, {g.get('draws')} drawn, "
          f"{g.get('losses')} lost", file=sys.stderr)


if __name__ == "__main__":
    play()
