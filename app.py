import random
import sqlite3
from pathlib import Path

import streamlit as st

import game

HERE = Path(__file__).parent
DICT = st.cache_resource(game.load_dictionary)(HERE / "palabras.txt")  # una palabra por línea; sin archivo, solo se comprueban las letras
SETS = game.load_sets()
SECS = 60  # el manual no fija el tiempo del reloj de arena; en modo jóvenes, el doble en letras
KIND_NAME = {"letras": "La palabra más larga", "cifras": "La cifra exacta"}

st.set_page_config(page_title="Cifras y Letras", page_icon="🔤", layout="wide")
st.markdown("""<style>h1,h1 *{color:#F2B632 !important;letter-spacing:.05em}
[data-testid=stMetricValue]{color:#F2B632}</style>""", unsafe_allow_html=True)


@st.cache_resource
def db():
    c = sqlite3.connect(HERE / "cifras.db", check_same_thread=False)
    c.executescript("""
        CREATE TABLE IF NOT EXISTS players(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY, started TEXT DEFAULT CURRENT_TIMESTAMP,
                                         finished INTEGER DEFAULT 0, young INTEGER);
        CREATE TABLE IF NOT EXISTS results(game_id INTEGER, round_no INTEGER, kind TEXT, player_id INTEGER,
                                           points INTEGER, claim INTEGER, detail TEXT);
        CREATE TABLE IF NOT EXISTS aceptadas(word TEXT PRIMARY KEY, added TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    return c


def q(sql, *args):
    cur = db().execute(sql, args)
    db().commit()
    return cur


def rules_letras():
    st.info("""**Palabras permitidas:** nombres comunes, adjetivos y adverbios (también en femenino y plural: *casas*, *rápida*), \
preposiciones, conjunciones, pronombres y artículos, y verbos en **infinitivo** (*comer*) o **participio** (*comido*, *amada*).  
**No valen:** nombres propios (*Madrid*), abreviaturas, verbos conjugados (*comió*, *hablo*) ni palabras inventadas.  
**Las palabras se forman con las letras elegidas y no se pueden repetir.** Las tildes no importan; la Ñ sí cuenta.""")


def timer(secs):
    st.iframe(f"""<div id=t style="font:700 56px sans-serif;text-align:center;color:#fff"></div><script>
    let s={secs};const e=document.getElementById('t');
    const f=()=>{{e.textContent=s>0?Math.floor(s/60)+':'+String(s%60).padStart(2,'0'):'¡Tiempo!';
    e.style.color=s>0?'#fff':'#ff6b4a';if(s-->0)setTimeout(f,1000)}};f();</script>""", height=90)


def wheel(kind=None):
    """Ruleta de 6 sectores (LETRAS/CIFRAS alternos). Con `kind` gira y se para en un sector de ese tipo."""
    idx = random.choice([i for i in range(6) if (i % 2 == 0) == (kind != "cifras")])
    turn = 360 * 5 + 360 - (idx * 60 + 30) + random.randint(-20, 20) if kind else 0
    colors = ["#1F78D1", "#E4571E"] * 3
    grad = ",".join(f"{colors[i]} {i * 60}deg {i * 60 + 60}deg" for i in range(6))
    labels = "".join(
        f'<div style="position:absolute;left:50%;top:50%;width:0;height:0;transform:rotate({i * 60 + 30}deg) translateY(-86px)">'
        f'<span style="display:inline-block;white-space:nowrap;transform:translate(-50%,-50%);color:#fff;font:700 14px sans-serif">'
        f'{"LETRAS" if i % 2 == 0 else "CIFRAS"}</span></div>' for i in range(6))
    name = {"letras": "¡LETRAS!", "cifras": "¡CIFRAS!"}.get(kind, "")
    st.iframe(f"""<div style="text-align:center;font-family:sans-serif">
<div style="position:relative;width:260px;height:260px;margin:18px auto 0">
<div style="position:absolute;left:50%;top:-14px;margin-left:-12px;z-index:2;border:12px solid transparent;border-top:26px solid #222;border-bottom:0"></div>
<div id=w style="position:relative;width:260px;height:260px;border-radius:50%;border:4px solid #222;box-sizing:border-box;background:conic-gradient({grad});transition:transform 4.5s cubic-bezier(.12,.7,.15,1)">{labels}</div></div>
<div id=r style="font:700 34px sans-serif;margin-top:14px;height:44px;color:#F2B632"></div></div>
<script>setTimeout(()=>{{document.getElementById('w').style.transform='rotate({turn}deg)'}},150);
setTimeout(()=>{{document.getElementById('r').textContent='{name}'}},4800);</script>""", height=380)


# ---------- partida ----------
def new_round(g, kind):
    g.update(kind=kind, phase="pick" if kind == "letras" else "think", letters=[], claims={}, failed=[])
    if kind == "cifras":
        if g["young"]:
            g["tiles"], g["target"], g["dice"] = game.deal_numbers_young()
            g["solution"] = None
        else:  # del banco, sin repetir dentro de la partida
            left = [i for i in range(len(SETS)) if i not in g["used"]] or list(range(len(SETS)))
            g["used"].append(i := random.choice(left))
            g["tiles"], g["target"], g["solution"] = SETS[i]["tiles"], SETS[i]["target"], SETS[i]["solution"]
            d = g["target"]
            g["dice"] = (d % 10, d // 10 % 10, d // 100)


def order(g):
    n = len(g["players"])
    return [g["players"][(g["anim"] + 1 + i) % n] for i in range(n)]


def resolve(g, claimer, pts, msg):
    gained = {claimer: pts} if claimer else {}
    for p in g["players"]:
        g["scores"][p] += gained.get(p, 0)
        q("INSERT INTO results VALUES(?,?,?,?,?,?,?)", g["game_id"], g["r"] + 1, g["kind"], g["ids"][p],
          gained.get(p, 0), g["claims"].get(p), msg if p == claimer else None)
    g["gained"], g["msg"], g["phase"] = gained, msg, "result"
    g["anim"] = g["players"].index(claimer) if claimer else (g["anim"] + 1) % len(g["players"])


def accept(g, who, ans, value, pts):
    g["claims"][who] = value
    tried = f" (antes fallaron: {', '.join(g['failed'])})" if g["failed"] else ""
    resolve(g, who, pts, f"✅ {who}: {ans} → {pts} puntos{tried}")


def clear_history():
    """Solo se guarda la partida en curso: el resto del histórico se borra. Las palabras aceptadas se conservan."""
    for t in ("results", "games", "players"):
        q(f"DELETE FROM {t}")


def start(names, total, young):
    clear_history()
    for n in names:  # el nombre sirve de clave para acumular el histórico entre partidas
        q("INSERT OR IGNORE INTO players(name) VALUES(?)", n)
    ids = {n: q("SELECT id FROM players WHERE name=?", n).fetchone()[0] for n in names}
    gid = q("INSERT INTO games(young) VALUES(?)", int(young)).lastrowid
    g = st.session_state.g = dict(players=names, ids=ids, game_id=gid, young=young, anim=0, r=0,
                                  total=total, used=[], scores={n: 0 for n in names},
                                  phase="spin", kind=None, spin=None)


def reset_game():
    clear_history()
    st.session_state.pop("g", None)
    st.session_state.pop("roster", None)  # cada partida empieza sin jugadores


def marcador(g):
    with st.container(border=True):
        st.subheader("Marcador")
        for p, s in sorted(g["scores"].items(), key=lambda x: -x[1]):
            st.metric(("🎙 " if p == g["players"][g["anim"]] else "") + p, s)
        st.caption("🎙 animador de la ronda")
    if g["phase"] != "final":
        with st.popover("Nueva partida"):
            st.write("Se abandona la partida en curso y se borran sus resultados.")
            if st.button("Sí, abandonar"):
                reset_game()
                st.rerun()


def scoreboard(g):
    st.dataframe({"Jugador": list(g["scores"]), "Puntos": list(g["scores"].values())}, hide_index=True)


def play(g):
    n_letters = 7 if g["young"] else 9
    ordr, kind = order(g), g["kind"]
    st.caption(f"Ronda {g['r'] + 1} de {g['total']} · {KIND_NAME.get(kind, 'ruleta')} · animador: **{g['players'][g['anim']]}**")

    if g["phase"] == "spin":
        wheel(g["spin"])
        if g["spin"] is None:
            if st.button("🎡 Girar la ruleta"):
                g["spin"] = random.choice(["letras", "cifras"])
                st.rerun()
        elif st.button("Empezar la ronda →"):
            new_round(g, g["spin"])
            st.rerun()
        return

    if kind == "letras" and g["phase"] in ("pick", "think"):
        rules_letras()

    if g["phase"] == "pick":
        st.subheader(" ".join(g["letters"]) or "—")
        who = ordr[len(g["letters"]) % len(ordr)]
        st.write(f"**{who}**, elige:")
        for kind_, label in (("C", "Consonante"), ("V", "Vocal")):
            if st.button(label, key=f"{kind_}{len(g['letters'])}"):
                g["letters"].append(game.draw_letter(kind_))
                if len(g["letters"]) == n_letters:
                    g["phase"] = "think"
                st.rerun()

    elif g["phase"] == "think":
        if kind == "letras":
            st.subheader(" ".join(g["letters"]))
            st.write(f"Forma la palabra más larga ({n_letters} letras como máximo).")
            secs = SECS * (2 if g["young"] else 1)
        else:
            st.subheader("  ·  ".join(map(str, g["tiles"])))
            u, d, h = g["dice"]
            st.metric("Cifra exacta", g["target"], help=f"Dados: rojo (unidades) {u}, verde (decenas) {d}, azul (centenas) {h}")
            st.write("Suma, resta, multiplica y divide. Cada ficha, una vez como mucho.")
            secs = SECS
        timer(secs)
        if st.button("Se acabó el tiempo →"):
            g["phase"] = "claim"
            st.rerun()

    elif g["phase"] == "claim":
        cands = [p for p in ordr if p not in g["failed"]]
        st.subheader(" ".join(g["letters"]) if kind == "letras" else f"{g['target']}  ←  {g['tiles']}")
        if g.get("error"):
            st.warning(g.pop("error"))
        if not cands:
            resolve(g, None, 0, "Nadie ha conseguido una solución válida.")
            st.rerun()
        d = g.get("dispute")
        if d:  # la palabra cabe en las letras pero no está en el diccionario: el grupo decide
            st.warning(f"«{d['word']}» no está en el diccionario. ¿Existe en la RAE?")
            yes, no = st.columns(2)
            if yes.button("Dar por buena"):
                q("INSERT OR IGNORE INTO aceptadas(word) VALUES(?)", d["word"])
                g.pop("dispute")
                accept(g, d["who"], d["word"], len(d["word"]), len(d["word"]))
                st.rerun()
            if no.button("Rechazar"):
                g.pop("dispute")
                g["failed"].append(d["who"])
                g["error"] = f"❌ {d['who']}: «{d['word']}» rechazada. Probad con el siguiente mejor."
                st.rerun()
            return
        with st.form("claim"):
            who = st.selectbox("¿Quién se ha acercado más?", cands)
            ans = st.text_input("Su palabra:" if kind == "letras" else "Sus cálculos (p. ej. 10x25+6):")
            ok_btn = st.form_submit_button("Verificar")
            none_btn = st.form_submit_button("Nadie ha conseguido nada")
        if none_btn:
            resolve(g, None, 0, "Nadie ha conseguido nada.")
            st.rerun()
        if ok_btn:
            if kind == "letras":
                w = game.norm(ans.strip())
                known = {r[0] for r in q("SELECT word FROM aceptadas")}
                ok, info = game.check_word(ans, g["letters"], None if w in known else DICT)
                if not ok and DICT and game.check_word(ans, g["letters"], None)[0]:
                    g["dispute"] = {"who": who, "word": w}
                    st.rerun()
                value = pts = len(w)
            else:
                ok, info = game.check_expr(ans, g["tiles"])
                value = info
                pts = 6 if ok and value == g["target"] else 3
            if ok:
                accept(g, who, ans.strip(), value, pts)
            else:
                g["failed"].append(who)
                g["error"] = f"❌ {who}: {info} Probad con el siguiente mejor."
            st.rerun()

    elif g["phase"] == "result":
        st.info(g["msg"])
        if g["gained"]:
            st.write("Puntos de la ronda: " + ", ".join(f"{p} +{v}" for p, v in g["gained"].items()))
        if g["kind"] == "letras" and DICT:
            st.write("Mejores palabras posibles: " + ", ".join(game.best_words(g["letters"], DICT)))
        if g["kind"] == "cifras" and g["solution"]:
            st.write(f"Solución posible: `{g['solution']} = {g['target']}`")
        last = g["r"] + 1 == g["total"]
        if st.button("Ver resultado final" if last else "Siguiente ronda →"):
            if last:
                g["phase"] = "final"
                q("UPDATE games SET finished=1 WHERE id=?", g["game_id"])
            else:
                g.update(r=g["r"] + 1, phase="spin", kind=None, spin=None)
            st.rerun()

    elif g["phase"] == "final":
        top = max(g["scores"].values())
        st.success("🏆 Ganador/es: " + ", ".join(p for p, s in g["scores"].items() if s == top))
        scoreboard(g)
        if st.button("Nueva partida"):
            reset_game()
            st.rerun()


def setup():
    roster = st.session_state.setdefault("roster", [])
    with st.form("nuevo", clear_on_submit=True):
        name = st.text_input("Añadir jugador (en orden de mesa)").strip()
        if st.form_submit_button("Añadir") and name:
            if name.lower() in (p.lower() for p in roster):
                st.warning("Ese jugador ya está en la partida.")
            elif len(roster) >= 6:
                st.warning("Máximo 6 jugadores.")
            else:
                roster.append(name)
    if roster:
        st.write("**Jugadores:** " + ", ".join(roster))
        if st.button("Quitar al último"):
            roster.pop()
            st.rerun()
    total = st.number_input("Rondas (la ruleta decide si cada una es de letras o de cifras)", 5, 9, 5)
    young = st.checkbox("Modo jóvenes (7 letras, doble tiempo, 4 fichas, sin centenas)")
    if st.button("Empezar partida", disabled=len(roster) < 2):
        start(list(roster), total, young)
        st.rerun()


def table(sql, *args):
    cur = q(sql, *args)
    cols = [d[0] for d in cur.description]
    st.dataframe([dict(zip(cols, r)) for r in cur.fetchall()], hide_index=True)


def stats():
    g = st.session_state.get("g")
    if g:
        st.subheader("Clasificación de la partida")
        scoreboard(g)
        st.subheader("Rondas jugadas")
        table("""SELECT r.round_no AS Ronda, r.kind AS Prueba,
                 COALESCE(MAX(CASE WHEN r.points > 0 THEN p.name END), '—') AS Ganó,
                 MAX(r.points) AS Puntos, MAX(r.detail) AS Detalle
                 FROM results r JOIN players p ON p.id = r.player_id
                 WHERE r.game_id = ? GROUP BY r.round_no ORDER BY r.round_no""", g["game_id"])
    else:
        st.info("No hay partida en curso.")


def diccionario():
    st.subheader("Palabras dadas por buenas")
    st.caption("Aceptadas a mano porque el diccionario no las tenía. Cópialas a palabras_extra.txt y ejecuta crear_diccionario.py.")
    table("SELECT word AS Palabra, added AS Fecha FROM aceptadas ORDER BY added DESC")


st.title("🔤 Cifras y Letras")
tab_play, tab_stats, tab_dict = st.tabs(["Juego", "Clasificación - Ronda a Ronda", "Diccionario"])
with tab_play:
    if "g" in st.session_state:
        main, side = st.columns([3, 1])
        with main:
            play(st.session_state.g)
        with side:
            marcador(st.session_state.g)
    else:
        form, info = st.columns(2)
        with form:
            setup()
        with info:
            st.markdown("""### Cómo se juega
- La **ruleta** decide en cada ronda si toca **letras** o **cifras**.
- **Letras:** por turnos se elige consonante o vocal hasta tener 9 letras. Gana quien forme la palabra más larga.
- **Cifras:** 6 fichas y un número del 101 al 999. Con + − × ÷, cada ficha una vez, hay que llegar a él o acercarse.
- Cada ronda se comprueba la palabra o el cálculo del que más se ha acercado. Si falla, pasa al siguiente.""")
with tab_stats:
    stats()
with tab_dict:
    diccionario()
