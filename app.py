import html
import random
import sqlite3
from pathlib import Path

import streamlit as st

import game

HERE = Path(__file__).parent
DICT = st.cache_resource(game.load_dictionary)(HERE / "palabras.txt")  # una palabra por línea; sin archivo, solo se comprueban las letras
SETS = game.load_sets()
MAX_NAME = 16  # que quepa en el marcador
DEFAULT_SECS = 60  # el manual no fija el tiempo del reloj de arena; en modo jóvenes, el doble en letras
KIND_NAME = {"letras": "La palabra más larga", "cifras": "La cifra exacta"}

st.set_page_config(page_title="Cifras y Letras", page_icon="🔤", layout="wide")
st.markdown("""<style>
.block-container{max-width:none;padding:.5rem 2.5rem 1rem}
[data-testid=stHeader]{display:none}
[data-testid=stVerticalBlock]{gap:.5rem}
[data-testid=stMarkdownContainer] p{margin:0 0 .35rem}
iframe,[data-testid=stElementContainer]:has(iframe){max-height:calc(100vh - 11.5rem)}
h1,h1 *{color:#F2B632 !important;letter-spacing:.05em;font-size:2rem;line-height:1.15}
h1{padding:0 0 .1rem !important}
[data-testid=stMetricValue]{color:#F2B632;font-size:2.4rem;line-height:1.1}
[data-testid=stMetricLabel] p{font-size:1.1rem}
.score{display:flex;justify-content:space-between;align-items:baseline;gap:1rem;padding:.15rem 0;border-bottom:1px solid rgba(255,255,255,.12)}
.score span{font-size:1.1rem;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.score small{opacity:.7;font-size:.8rem}
.score b{color:#F2B632;font-size:2rem;line-height:1.1}
.rules{background:rgba(20,64,122,.55);border:1px solid rgba(242,182,50,.45);border-radius:.5rem;padding:.6rem .9rem;font-size:.9rem;line-height:1.4}
.tiles{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:.6rem;margin:.1rem 0 .3rem;container-type:inline-size}
.tile{padding:.25em 0;text-align:center;font-size:min(3.6rem,calc(62cqw / var(--n)));font-weight:800;line-height:1.2;
  background:#14407A;border:3px solid #F2B632;border-radius:.6rem;color:#fff}
.tile.empty{opacity:.3;border-style:dashed}
.target{font-size:4rem;font-weight:800;line-height:1;color:#F2B632;margin:.1rem 0 .2rem}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def db():
    c = sqlite3.connect(HERE / "cifras.db", check_same_thread=False)
    c.executescript("""
        CREATE TABLE IF NOT EXISTS players(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY, started TEXT DEFAULT CURRENT_TIMESTAMP,
                                         finished INTEGER DEFAULT 0, young INTEGER);
        CREATE TABLE IF NOT EXISTS results(game_id INTEGER, round_no INTEGER, kind TEXT, player_id INTEGER,
                                           points INTEGER, claim INTEGER, detail TEXT);
        CREATE TABLE IF NOT EXISTS fallos(game_id INTEGER, round_no INTEGER, kind TEXT, player_id INTEGER,
                                          intento TEXT, motivo TEXT);
        CREATE TABLE IF NOT EXISTS aceptadas(word TEXT PRIMARY KEY, added TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    return c


def q(sql, *args):
    cur = db().execute(sql, args)
    db().commit()
    return cur


def rules_letras():
    st.markdown("""<div class="rules"><b>Valen:</b> nombres, adjetivos, adverbios, preposiciones, conjunciones, pronombres y artículos \
(con plural y femenino), y verbos en infinitivo (<i>comer</i>) o participio (<i>comido</i>).<br>
<b>No valen:</b> nombres propios, abreviaturas, verbos conjugados (<i>comió</i>) ni palabras inventadas.<br>
<b>Las palabras se forman con las letras elegidas y no se pueden repetir.</b> Las tildes no importan; la Ñ sí cuenta.</div>""",
                unsafe_allow_html=True)


def board(g, slots=0):
    """Letras o fichas en casillas grandes; en cifras, además el objetivo. Todo sale de nuestros sorteos, no del usuario."""
    if g["kind"] == "letras":
        cells = g["letters"] + [""] * (slots - len(g["letters"]))
        st.markdown(f'<div class="tiles" style="--n:{len(cells)}">' + "".join(
            f'<div class="tile{"" if c else " empty"}">{c or "&nbsp;"}</div>' for c in cells) + "</div>",
            unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="tiles" style="--n:{len(g["tiles"])}">' + "".join(f'<div class="tile">{t}</div>' for t in g["tiles"]) + "</div>"
                    f'<div class="target" aria-label="Objetivo">{g["target"]}</div>', unsafe_allow_html=True)


def timer(secs):
    st.iframe(f"""<style>body{{margin:0;overflow:hidden}}</style><div id=t style="font:800 80px/1.15 sans-serif;text-align:center;color:#fff"></div><script>
    let s={secs};const e=document.getElementById('t');
    const f=()=>{{e.textContent=s>0?Math.floor(s/60)+':'+String(s%60).padStart(2,'0'):'¡Tiempo!';
    e.style.color=s>0?'#fff':'#ff6b4a';if(s-->0)setTimeout(f,1000)}};f();</script>""", height=100)


def wheel(kind=None):
    """Ruleta de 6 sectores (LETRAS/CIFRAS alternos). Con `kind` gira y se para en un sector de ese tipo.
    Todo se mide con --s (500 px como mucho; menos si la ventana es baja) para que quepa sin desplazarse."""
    idx = random.choice([i for i in range(6) if (i % 2 == 0) == (kind != "cifras")])
    turn = 360 * 5 + 360 - (idx * 60 + 30) + random.randint(-20, 20) if kind else 0
    colors = ["#1F78D1", "#E4571E"] * 3
    grad = ",".join(f"{colors[i]} {i * 60}deg {i * 60 + 60}deg" for i in range(6))
    labels = "".join(
        f'<div style="position:absolute;left:50%;top:50%;width:0;height:0;transform:rotate({i * 60 + 30}deg) translateY(calc(var(--s) * -.33))">'
        f'<span style="display:inline-block;white-space:nowrap;transform:translate(-50%,-50%);color:#fff;font:700 calc(var(--s) * .054) sans-serif">'
        f'{"LETRAS" if i % 2 == 0 else "CIFRAS"}</span></div>' for i in range(6))
    st.iframe(f"""<style>:root{{--s:min(500px,calc(100vh / 1.15))}}body{{margin:0;overflow:hidden}}</style>
<div style="text-align:center;font-family:sans-serif">
<div style="position:relative;width:var(--s);height:var(--s);margin:calc(var(--s) * .1) auto 0">
<div style="position:absolute;left:50%;top:calc(var(--s) * -.05);margin-left:calc(var(--s) * -.046);z-index:2;border:calc(var(--s) * .046) solid transparent;border-top:calc(var(--s) * .1) solid #fff;border-bottom:0"></div>
<div id=w style="position:relative;width:var(--s);height:var(--s);border-radius:50%;border:calc(var(--s) * .016) solid #F2B632;box-sizing:border-box;background:conic-gradient({grad});transition:transform 4.5s cubic-bezier(.12,.7,.15,1)">{labels}</div></div>
</div>
<script>setTimeout(()=>{{document.getElementById('w').style.transform='rotate({turn}deg)'}},150);</script>""", height=575)


def spin_result(kind):
    """El resultado de la ruleta, que aparece cuando termina el giro (la ruleta tarda 4,5 s)."""
    name = {"letras": "¡LETRAS!", "cifras": "¡CIFRAS!"}[kind]
    st.iframe(f"""<style>body{{margin:0;overflow:hidden}}</style>
<div id=r style="font:800 min(44px,16vw)/1.2 sans-serif;color:#F2B632;text-align:center"></div>
<script>setTimeout(()=>{{document.getElementById('r').textContent='{name}'}},4800);</script>""", height=60)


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


def fail(g, who, attempt, reason):
    """Un jugador falla (palabra o cálculo inválido): queda en el historial de la partida y se pasa al siguiente mejor."""
    g["failed"].append(who)
    q("INSERT INTO fallos VALUES(?,?,?,?,?,?)", g["game_id"], g["r"] + 1, g["kind"], g["ids"][who], attempt, reason)
    g["error"] = f"❌ {who}: {reason} Probad con el siguiente mejor."


def accept(g, who, ans, value, pts):
    g["claims"][who] = value
    tried = f" (antes fallaron: {', '.join(g['failed'])})" if g["failed"] else ""
    resolve(g, who, pts, f"✅ {who}: {ans} → {pts} puntos{tried}")


def clear_history():
    """Solo se guarda la partida en curso: el resto del histórico se borra. Las palabras aceptadas se conservan."""
    for t in ("results", "games", "players", "fallos"):
        q(f"DELETE FROM {t}")


def start(names, total, young, secs):
    clear_history()
    for n in names:  # el nombre sirve de clave para acumular el histórico entre partidas
        q("INSERT OR IGNORE INTO players(name) VALUES(?)", n)
    ids = {n: q("SELECT id FROM players WHERE name=?", n).fetchone()[0] for n in names}
    gid = q("INSERT INTO games(young) VALUES(?)", int(young)).lastrowid
    g = st.session_state.g = dict(players=names, ids=ids, game_id=gid, young=young, anim=0, r=0,
                                  total=total, secs=secs, used=[], scores={n: 0 for n in names},
                                  phase="spin", kind=None, spin=None)


def reset_game():
    clear_history()
    st.session_state.pop("g", None)
    st.session_state.pop("roster", None)  # cada partida empieza sin jugadores


def marcador(g):
    with st.container(border=True):
        st.subheader("Marcador")
        st.markdown("".join(  # el nombre lo escribe el usuario: se escapa antes de meterlo en HTML
            f'<div class="score"><span>{html.escape(p)}{"<small> · animador</small>" if p == g["players"][g["anim"]] else ""}</span>'
            f"<b>{s}</b></div>" for p, s in sorted(g["scores"].items(), key=lambda x: -x[1])), unsafe_allow_html=True)
    if g["phase"] != "final":
        with st.popover("Nueva partida"):
            st.write("Se abandona la partida en curso y se borran sus resultados.")
            if st.button("Sí, abandonar"):
                reset_game()
                st.rerun()


def scoreboard(g):
    fails = dict(q("""SELECT p.name, COUNT(*) FROM fallos f JOIN players p ON p.id = f.player_id
                      WHERE f.game_id = ? GROUP BY p.id""", g["game_id"]).fetchall())
    st.dataframe({"Jugador": list(g["scores"]), "Puntos": list(g["scores"].values()),
                  "Fallos": [fails.get(p, 0) for p in g["scores"]]}, hide_index=True)


def play(g):
    n_letters = 7 if g["young"] else 9
    ordr, kind = order(g), g["kind"]
    st.caption(f"Ronda {g['r'] + 1} de {g['total']} · {KIND_NAME.get(kind, 'ruleta')} · animador: **{g['players'][g['anim']]}**")

    if g["phase"] == "spin":
        left, right = st.columns([1, 3], vertical_alignment="center")
        with right:
            wheel(g["spin"])
        with left:
            if g["spin"] is None:
                if st.button("Girar la ruleta", icon=":material/casino:", type="primary", width="stretch"):
                    g["spin"] = random.choice(["letras", "cifras"])
                    st.rerun()
            else:
                if st.button("Empezar la ronda →", type="primary", width="stretch"):
                    new_round(g, g["spin"])
                    st.rerun()
                spin_result(g["spin"])
        return

    if g["phase"] in ("pick", "think", "claim"):
        board(g, n_letters if g["phase"] == "pick" else 0)  # a todo el ancho de la columna principal
    if kind == "letras" and g["phase"] in ("pick", "think"):
        body, rules = st.columns([1, 1])  # reglas al lado de los controles: líneas cortas y sin empujar nada
        with rules:
            rules_letras()
    else:
        body = st.container()

    with body:
        if g["phase"] == "pick":
            who = ordr[len(g["letters"]) % len(ordr)]
            st.write(f"**{who}**, elige:")
            for col, (kind_, label) in zip(st.columns(2), (("C", "Consonante"), ("V", "Vocal"))):
                if col.button(label, key=f"{kind_}{len(g['letters'])}", type="primary", width="stretch"):
                    g["letters"].append(game.draw_letter(kind_))
                    if len(g["letters"]) == n_letters:
                        g["phase"] = "think"
                    st.rerun()

        elif g["phase"] == "think":
            if kind == "letras":
                st.write(f"Forma la palabra más larga ({n_letters} letras como máximo).")
                secs = g["secs"] * (2 if g["young"] else 1)
            else:
                u, d, h = g["dice"]
                st.caption(f"Dados: rojo (unidades) {u}, verde (decenas) {d}, azul (centenas) {h}")
                st.write("Suma, resta, multiplica y divide. Cada ficha, una vez como mucho.")
                secs = g["secs"]
            timer(secs)
            if st.button("Se acabó el tiempo →", type="primary"):
                g["phase"] = "claim"
                st.rerun()

        elif g["phase"] == "claim":
            cands = [p for p in ordr if p not in g["failed"]]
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
                    fail(g, d["who"], d["word"], f"«{d['word']}» no está en el diccionario y se ha rechazado.")
                    st.rerun()
                return
            with st.form("claim"):
                c_who, c_ans = st.columns([1, 2])
                who = c_who.selectbox("¿Quién se ha acercado más?", cands)
                ans = c_ans.text_input("Su palabra:" if kind == "letras" else "Sus cálculos (p. ej. 10x25+6):")
                c_ok, c_none = st.columns(2)
                ok_btn = c_ok.form_submit_button("Verificar", type="primary", width="stretch")
                none_btn = c_none.form_submit_button("Nadie ha conseguido nada", width="stretch")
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
                    fail(g, who, ans.strip(), info)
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
            if st.button("Ver resultado final" if last else "Siguiente ronda →", type="primary"):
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
        name = st.text_input("Añadir jugador (en orden de mesa)", max_chars=MAX_NAME).strip()[:MAX_NAME]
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
    c_total, c_secs = st.columns(2)
    total = c_total.number_input("Rondas (las reparte la ruleta)", 5, 9, 5)
    secs = c_secs.number_input("Tiempo por ronda (segundos)", 15, 300, DEFAULT_SECS, step=15)
    young = st.checkbox("Modo jóvenes (7 letras, doble tiempo, 4 fichas, sin centenas)")
    if st.button("Empezar partida", disabled=len(roster) < 2):
        start(list(roster), total, young, int(secs))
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
        st.subheader("Fallos")
        table("""SELECT f.round_no AS Ronda, f.kind AS Prueba, p.name AS Jugador, f.intento AS Intento, f.motivo AS Motivo
                 FROM fallos f JOIN players p ON p.id = f.player_id WHERE f.game_id = ? ORDER BY f.rowid""", g["game_id"])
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
