"""Genera palabras.txt desde diccionario_fuente/ (listas de lemas de RLA-ES). Uso: python crear_diccionario.py
Acepta: nombres comunes, adjetivos, adverbios y palabras funcionales (con sus plurales y femeninos) e
infinitivos y participios de todos los verbos. Sin nombres propios, abreviaturas ni verbos conjugados.
Solo palabras de 2 a 9 letras. Es deliberadamente algo permisivo (p. ej. admite "abrido" además de "abierto")."""
from pathlib import Path

import game

SRC = Path(__file__).with_name("diccionario_fuente")
NOUNS = ["NombresMasculinos", "NombresFemeninos", "NombresMasculinosFemeninos", "NombresComunes",
         "NombresAmbiguos", "NombresCompuestos", "Adjetivos"]  # con banderas G (femenino) y S (plural)
PLAIN = ["Adverbios", "Preposiciones", "Conjunciones", "Pronombres", "Articulos", "Contracciones", "Interjecciones"]
VERBS = ["VerbosTransitivos", "VerbosTransitivosIntransitivos", "VerbosTransitivosPronominales",
         "VerbosTransitivosIntransitivosPronominales", "VerbosIntransitivos", "VerbosIntransitivosPronominales",
         "VerbosPronominales"]


def lemmas(name):
    """Líneas `lema/BANDERAS` sin comentarios → (lema normalizado, banderas)."""
    for line in (SRC / f"{name}.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            lemma, _, flags = line.strip().partition("/")
            yield game.norm(lemma), flags


def plural(w):
    """Regla de plural (bandera S) sobre la palabra ya sin tildes."""
    if w.endswith("Z"):
        return w[:-1] + "CES"
    return w + ("ES" if w[-1] in "BDHJLRXYNS" else "S")


def feminine(w):
    """Regla de género (bandera G) sobre la palabra ya sin tildes; None si no aplica."""
    if w.endswith("O") or (w.endswith("E") and not w.endswith("QUE")):
        return w[:-1] + "A"
    if w.endswith("QUE"):
        return w[:-3] + "CA"
    if w.endswith(("AN", "IN", "ON", "ES", "OS", "D", "L", "R", "Z")):
        return w + "A"


def main():
    words = set()
    for f in NOUNS:
        for w, flags in lemmas(f):
            forms = {w}
            if "G" in flags and feminine(w):
                forms.add(feminine(w))
            words.update(forms)
            if "S" in flags:
                words.update(plural(x) for x in forms)
    for f in PLAIN:
        words.update(w for w, _ in lemmas(f))
    for f in VERBS:
        for w, _ in lemmas(f):
            words.add(w)  # infinitivo
            if w.endswith(("AR", "ER", "IR")):
                stem = w[:-2]
                words.update(stem + ("ADO" if w.endswith("AR") else "IDO") + end for end in ("", "S"))
                words.update(stem + ("AD" if w.endswith("AR") else "ID") + end for end in ("A", "AS"))
    for w, _ in lemmas("ParticipiosIrregulares"):
        words.update({w, w + "S", w[:-1] + "A", w[:-1] + "AS"})
    extra = SRC.parent / "palabras_extra.txt"  # palabras que faltan en RLA-ES, añadidas a mano
    if extra.exists():
        words.update(game.norm(w.strip()) for w in extra.read_text(encoding="utf-8").splitlines()
                     if w.strip() and not w.startswith("#"))
    words = sorted(w for w in words if 2 <= len(w) <= 9 and w.isalpha())
    Path(__file__).with_name("palabras.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(len(words), "palabras")


if __name__ == "__main__":
    main()
