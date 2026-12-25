"""Section 5.2, Proposition 2: solve all 64 safety games for Siam(5,1).

Bit j of a position's value represents family j. Family j contains W and the
single vertical shifts indicated by the six bits of j, in the order NAMES.
The attacker tries to leave the family, the defender tries to stay in it.
The first player is the defender in Proposition 2.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import siam_rules as R

NAMES = ('b2', 'b4', 'd2', 'd4', 'c2', 'c4')
FAMILIES = range(1 << len(NAMES))
ALL = (1 << len(FAMILIES)) - 1
START = R.initial_board(5)
GEO = R.Geometry(5)
EXIT, INITIAL = 0, 1


def rocks(board):
    return frozenset(i for i, v in enumerate(board) if v == R.ROCK)


def graph():
    """Generate the graph reachable in the union of the seven layouts.

    Every state stores the mover as player zero. Index 0 is an absorbing exit.
    For each board, outside[i] marks the families already left at round zero.
    """
    wall = rocks(START)
    forbidden = {wall: 0}
    for bit, name in enumerate(NAMES):
        x, y = 'abcde'.index(name[0]), int(name[1]) - 1
        shifted = (wall - {10 + x}) | {5 * y + x}
        forbidden[shifted] = sum(1 << j for j in FAMILIES if not (j & (1 << bit)))
    boards = [None, START]
    index = {START: INITIAL}
    successors = [[]]
    outside = [ALL]
    i = INITIAL
    while i < len(boards):
        b = boards[i]
        outside.append(forbidden[rocks(b)])
        row = []
        for _, (kind, after) in R.moves(b, 0, 1, GEO):
            if kind != 'board' or rocks(after) not in forbidden:
                row.append(EXIT)
            else:
                nxt = R.swap_colours(after)
                if nxt not in index:
                    index[nxt] = len(boards)
                    boards.append(nxt)
                row.append(index[nxt])
        if not row:
            raise RuntimeError('No legal move on ' + R.to_str(b))
        successors.append(row)
        i += 1
    return successors, outside


def solve():
    successors, outside = graph()
    # Read only the previous round. Each update therefore adds exactly one ply.
    attack, defend = outside[:], outside[:]
    depth = {}
    ply = 0
    while True:
        ply += 1
        next_attack, next_defend = attack[:], defend[:]
        for i in range(INITIAL, len(successors)):
            some, every = 0, ALL
            for z in successors[i]:
                some |= defend[z]
                every &= attack[z]
            next_attack[i] |= some
            next_defend[i] |= every
        newly = next_defend[INITIAL] & ~defend[INITIAL]
        for j in FAMILIES:
            if newly & (1 << j):
                depth[j] = ply
        if next_attack == attack and next_defend == defend:
            break
        attack, defend = next_attack, next_defend
    if attack[INITIAL]:
        raise RuntimeError('The second player should be able to freeze W')
    return len(successors) - 1, depth


def names(mask):
    return tuple(s for bit, s in enumerate(NAMES) if mask & (1 << bit))


def classify(depth):
    held = set(FAMILIES) - set(depth)
    minimal = {j for j in held if not any(k != j and (k & j) == k for k in held)}
    # The criterion is used only after solving. Check the iff for every subset.
    expected = {frozenset(pair.split()) for pair in (
        'b2 d2', 'b4 d4', 'b2 b4 c2', 'b2 b4 c4', 'd2 d4 c2', 'd2 d4 c4')}
    if {frozenset(names(j)) for j in minimal} != expected:
        raise RuntimeError('Unexpected minimal sets')
    for j in FAMILIES:
        predicted = any(t <= set(names(j)) for t in expected)
        if (j in held) != predicted or (not predicted and depth[j] != 8):
            raise RuntimeError(f'Unexpected result for {names(j)}')
    if len(held) != 34 or len(depth) != 30:
        raise RuntimeError('Unexpected number of families')
    return held, minimal


def table(depth, minimal):
    rows = ['mask\tS\tlayouts\tfirst_player_defends\texit_plies\tminimal']
    for j in FAMILIES:
        moves = names(j)
        label = '{' + ','.join(moves) + '}'
        result = 'exit' if j in depth else 'held'
        rows.append('\t'.join([str(j), label, str(1 + len(moves)), result,
                               str(depth.get(j, '-')), 'yes' if j in minimal else 'no']))
    return '\n'.join(rows) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--tsv', action='store_true', help='write all 64 outcomes to stdout')
    mode.add_argument('--check', type=Path, help='compare all 64 outcomes with a TSV file')
    options = parser.parse_args()
    count, depth = solve()
    held, minimal = classify(depth)
    report = table(depth, minimal)
    if options.tsv:
        sys.stdout.write(report)
        return
    if options.check and options.check.read_text(encoding='utf-8') != report:
        sys.exit(f'Family results differ from {options.check}')
    print(f'Proposition 2: {count} reachable boards in the union of layouts')
    print(f'First player defends: {len(held)} held, {len(depth)} broken in exactly 8 plies')
    print('Second player defends: all 64 held')
    print('Inclusion-minimal sets for the first player:')
    for j in sorted(minimal, key=lambda x: (len(names(x)), names(x))):
        print('  {' + ','.join(names(j)) + '}')
    if options.check:
        print('All 64 outcomes match the archived TSV.')


if __name__ == '__main__':
    main()
