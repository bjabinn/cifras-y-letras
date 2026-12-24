"""Genera sets_cifras.json: 1000 rondas (6 fichas, objetivo 101-999) con una solución exacta comprobada.
Uso: python generar_sets.py"""
import json
import random
from pathlib import Path

import game

N, SEED = 1000, 2026


def reachable(tiles):
    """Devuelve {valor: expresión más corta} de todo lo que se puede formar con las fichas (cada una, una vez)."""
    best, seen = {}, set()

    def rec(items):
        key = tuple(sorted(v for v, _ in items))
        if key in seen:
            return
        seen.add(key)
        for v, e in items:
            if v not in best or len(e) < len(best[v]):
                best[v] = e
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (a, ea), (b, eb) = sorted((items[i], items[j]), reverse=True)  # a >= b
                rest = [x for k, x in enumerate(items) if k not in (i, j)]
                opts = [(a + b, f"({ea}+{eb})"), (a * b, f"({ea}x{eb})")]
                if a > b:
                    opts.append((a - b, f"({ea}-{eb})"))
                if a % b == 0 and a != b:
                    opts.append((a // b, f"({ea}/{eb})"))
                for v, e in opts:
                    rec(rest + [(v, e)])

    rec([(t, str(t)) for t in tiles])
    return best


def main():
    rng, sets, seen = random.Random(SEED), [], set()
    while len(sets) < N:
        tiles = sorted(rng.sample(game.TILES, 6))
        target = rng.randint(101, 999)
        if (tuple(tiles), target) in seen:
            continue
        expr = reachable(tiles).get(target)
        if expr is None:
            continue
        expr = expr[1:-1] if expr.startswith("(") and expr.endswith(")") else expr
        assert game.check_expr(expr, tiles) == (True, target), (tiles, target, expr)
        seen.add((tuple(tiles), target))
        sets.append({"tiles": tiles, "target": target, "solution": expr})
    Path(__file__).with_name("sets_cifras.json").write_text(json.dumps(sets, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(sets), "rondas guardadas")


if __name__ == "__main__":
    main()
