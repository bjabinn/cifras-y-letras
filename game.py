"""Reglas de Cifras y Letras (Ravensburger): sorteos, validación y puntuación. Sin dependencias de UI."""
import ast
import json
import random
import unicodedata
from collections import Counter
from pathlib import Path

VOWELS = "A" * 20 + "E" * 20 + "I" * 8 + "O" * 9 + "U" * 3  # 60 cartas azules
CONSONANTS = "".join(c * n for c, n in dict(
    B=2, C=5, D=6, F=1, G=2, H=2, J=1, L=5, M=3, N=6, Ñ=1, P=3, Q=1, R=6, S=7, T=5, V=1, X=1, Y=1, Z=1).items())  # 60 rojas
TILES = [*range(1, 11)] * 2 + [25, 50, 75, 100]  # 24 tarjetas con cifras


def norm(s):
    """Mayúsculas y sin tildes, conservando la Ñ."""
    s = unicodedata.normalize("NFD", s.upper().replace("Ñ", "\0"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("\0", "Ñ")


def load_dictionary(path):
    p = Path(path)
    return {norm(w.strip()) for w in p.read_text(encoding="utf-8").splitlines() if w.strip()} if p.exists() else None


def draw_letter(kind, rng=random):
    return rng.choice(VOWELS if kind == "V" else CONSONANTS)


def deal_numbers_young(rng=random):
    """Modo jóvenes: 4 fichas y objetivo de 1 a 99 (dados rojo y verde, sin centenas). Sin solución guardada."""
    d = rng.randint(1, 99)
    return rng.sample(TILES, 4), d, (d % 10, d // 10, 0)


def load_sets():
    """Banco de rondas de cifras con solución (ver generar_sets.py)."""
    return json.loads(Path(__file__).with_name("sets_cifras.json").read_text(encoding="utf-8"))


def best_words(letters, dictionary, n=5):
    """Las n palabras más largas del diccionario que se pueden formar con las letras."""
    have = Counter(letters)
    ok = [w for w in dictionary if len(w) <= len(letters) and not Counter(w) - have]
    return sorted(ok, key=lambda w: (-len(w), w))[:n]


def check_word(word, letters, dictionary=None):
    w = norm(word.strip())
    if not w:
        return False, "No has escrito ninguna palabra."
    if Counter(w) - Counter(letters):
        return False, f"«{w}» no se puede formar con las letras elegidas (no se pueden repetir)."
    if dictionary is not None and w not in dictionary:
        return False, f"«{w}» no está en el diccionario."
    return True, f"«{w}» es correcta."


def check_expr(expr, tiles):
    """Valida un cálculo con + - x / y las fichas (cada una, como mucho, una vez). Devuelve (ok, valor|mensaje)."""
    used = []

    def ev(n):
        if isinstance(n, ast.Constant) and type(n.value) is int:
            used.append(n.value)
            return n.value
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Sub):
                if a <= b:
                    raise ValueError("Las restas deben dar un resultado positivo.")
                return a - b
            if b == 0 or a % b:
                raise ValueError("Las divisiones deben ser exactas.")
            return a // b
        raise ValueError("Solo se permiten números y + - x / ( ).")

    try:
        value = ev(ast.parse(expr.replace("x", "*").replace("×", "*").replace("÷", "/").strip(), mode="eval").body)
    except SyntaxError:
        return False, "No entiendo la operación."
    except ValueError as e:
        return False, str(e)
    if Counter(used) - Counter(tiles):
        return False, "Usas números que no tienes (o repites una ficha)."
    return True, value


def pick_claimer(order, claims, key):
    """Entre quienes han declarado algo (>0) gana la mejor clave; el empate lo resuelve el orden (derecha del animador)."""
    cands = [p for p in order if claims.get(p, 0) > 0]
    return min(cands, key=lambda p: (key(claims[p]), order.index(p))) if cands else None


def award(players, claimer, pts, valid):
    """Solución correcta: puntos al jugador. Incorrecta: puntos para cada uno de los demás."""
    return {p: pts for p in players if (p == claimer) == valid and claimer is not None}


if __name__ == "__main__":  # autocomprobación: python game.py
    assert norm("canción") == "CANCION" and norm("año") == "AÑO"
    assert check_word("mermelada", "MERMELADA")[0] and not check_word("mermeladas", "MERMELADA")[0]
    assert check_word("ADIÓS", "ADIOSXXXX", {"ADIOS"})[0] and not check_word("adios", "ADIOSXXXX", {"OTRA"})[0]
    assert check_expr("10 x 25 + 6", [10, 5, 6, 1, 25, 3]) == (True, 256)
    assert check_expr("(10x25)x3+6", [10, 5, 6, 1, 25, 3]) == (True, 756)  # ejemplo del manual
    assert not check_expr("10 x 10", [10, 5, 6, 1, 25, 3])[0]
    assert not check_expr("5 - 10", [10, 5])[0] and not check_expr("5 / 2", [5, 2])[0]
    assert not check_expr("__import__('os')", [1])[0]
    order = ["B", "C", "A"]  # A es el animador; B está a su derecha
    assert pick_claimer(order, {"A": 7, "B": 7, "C": 5}, lambda n: -n) == "B"
    assert pick_claimer(order, {}, lambda n: -n) is None
    assert award(["A", "B", "C"], "B", 6, True) == {"B": 6}
    assert award(["A", "B", "C"], "B", 6, False) == {"A": 6, "C": 6}
    assert best_words("MERMELADA", {"MERMELADA", "MAR", "ZZZ", "LADRAR"}, 2) == ["MERMELADA", "MAR"]
    sets = load_sets()
    assert len(sets) == 1000 and all(check_expr(x["solution"], x["tiles"]) == (True, x["target"]) and 101 <= x["target"] <= 999 for x in sets)
    print("ok")
