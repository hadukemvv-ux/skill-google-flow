"""Local, per-operation approval: a window on the computer, or the chat when the person turned that on (celular.py).
No MCP method can press the window. Turning the chat mode on or changing a ceiling from the chat needs the person's own words
(celular.py), and the program cannot prove who wrote them."""

import asyncio
import hashlib
import datetime
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

DB = Path.home() / ".google-flow-mcp" / "limites.sqlite3"
WINDOW_S = 600  # how long the approval window waits for the person


def bar(used, limit):
    if not limit:
        return "░" * 12 + f" {used}/0 bloqueado"
    n = min(12, round(12 * used / limit))
    return "█" * n + "░" * (12 - n) + f" {used}/{limit}"


def connect():
    DB.parent.mkdir(exist_ok=True, parents=True)
    con = sqlite3.connect(DB, timeout=8)
    con.execute("""CREATE TABLE IF NOT EXISTS caps (
        month TEXT, pool TEXT, used INTEGER, cap INTEGER, PRIMARY KEY(month,pool))""")
    con.execute(
        "CREATE TABLE IF NOT EXISTS rules(kind TEXT,pool TEXT,cap INTEGER,PRIMARY KEY(kind,pool))"
    )
    con.execute("CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY,day TEXT)")
    con.execute(
        "CREATE TABLE IF NOT EXISTS approvals(scope TEXT PRIMARY KEY, day TEXT, remaining INTEGER)"
    )
    return con


def month():
    return datetime.date.today().strftime("%Y-%m")


def ledger(period, key):
    return "ciclo" if key.startswith("Flow créditos até ") else period


def active_count():
    with closing(connect()) as c:
        return c.execute(
            "SELECT COUNT(*) FROM approvals WHERE day=? AND remaining<>0", (day(),)
        ).fetchone()[0]


def status():
    with closing(connect()) as c:
        values = snapshot(c)
        return {
            "mes_local": month(),
            "aprovacoes_continuas_ativas": active_count(),
            "reservas": {
                p: bar(u, l) for (k, p), (u, l) in values.items() if k != "dia"
            },
            "hoje": {p: bar(u, l) for (k, p), (u, l) in values.items() if k == "dia"},
            "regra": "Reservas locais. Defina os tetos na central. Zero bloqueia.",
        }


def reserve(period, items):
    with closing(connect()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        if period != month():
            raise ValueError("Mês mudou. Revise os limites.")
        for key, (units, cap) in items.items():
            if (
                type(cap) != int
                or type(units) != int
                or not 0 < units <= cap <= 1000000
            ):
                raise ValueError("Teto inválido ou esgotado")
            bucket = ledger(period, key)
            c.execute("INSERT OR IGNORE INTO caps VALUES(?,?,0,?)", (bucket, key, cap))
            r = c.execute(
                "UPDATE caps SET used=used+? WHERE month=? AND pool=? AND cap=? AND used+?<=cap",
                (units, bucket, key, cap, units),
            )
            if r.rowcount != 1:
                raise ValueError("Teto mudou ou esgotado. Nada enviado.")


TOTAL = "Total de envios"
SERVICES = [
    "Flow",
    "Gemini",
    "Muse",
    "Studio",
    "Vids",
    "Antigravity",
    "API gemini_tts",
    "API gemini_transcribe",
    "YouTube",
    "API video_watch",
    "Labs stitch",
    "Labs notebooklm",
    "Labs flow_music",
    "Labs pomelli",
]
PROJECT = "Projeto · "
CREDIT = "Créditos Flow · "


def service(pool):
    return next((x for x in SERVICES if pool == x or pool.startswith(x + " ")), pool)


def day():
    return datetime.date.today().isoformat()


def scopes(pool, project, qty, credits=0, renewal=None):
    out = {}
    for key in (TOTAL, service(pool)):
        out["dia", key] = qty
        out["mes", key] = qty
    out["mes", PROJECT + project] = qty
    if credits:
        out["mes", CREDIT + project] = credits
        out["ciclo", "Flow créditos até " + renewal[:10]] = credits
    return out


def bucket(kind):
    return {"dia": day(), "mes": month(), "ciclo": "ciclo"}[kind]


def snapshot(c):
    # Keep historical rows intact. Active month totals include pre-upgrade operations.
    result = {}
    for period, key, used, cap in c.execute(
        "SELECT * FROM caps WHERE month IN (?,?, 'ciclo')", (day(), month())
    ):
        kind = "dia" if period == day() else "mes" if period == month() else "ciclo"
        if kind == "ciclo" and key[-10:] < day():
            continue
        k = kind, service(key) if kind != "ciclo" else key
        prior = result.get(k, (0, cap))
        result[k] = (prior[0] + used, min(prior[1], cap))
    for kind, key, cap in c.execute("SELECT kind,pool,cap FROM rules"):
        result[kind, key] = (result.get((kind, key), (0, None))[0], cap)
    return result


def listing(keys):
    with closing(connect()) as c:
        c.execute("BEGIN")
        values = snapshot(c)
        return [
            dict(
                kind=k,
                key=p,
                used=values.get((k, p), (0, None))[0],
                cap=values.get((k, p), (0, None))[1],
                qty=q,
            )
            for (k, p), q in keys.items()
        ]


def approval_key(pool, details, credits, renewal):
    # Store only a fingerprint, never prompts or URLs.
    traits = {}

    def visit(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in (
                    "model",
                    "modelo",
                    "acao",
                    "action",
                    "destino",
                    "documento",
                    "resolution",
                    "duration",
                    "resolucao",
                    "duracao",
                    "mode",
                    "modo",
                    "quantidade",
                ):
                    traits[path + k] = v
                elif isinstance(v, dict):
                    visit(v, path + k + ".")

    visit(details)
    raw = json.dumps([pool, traits, credits, renewal], sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def revoke():
    with closing(connect()) as c, c:
        c.execute("DELETE FROM approvals")


def update(
    rows, values, date, *, reserve_now=False, batch=None, scope=None, mode="one"
):
    if mode != "one" and (
        mode not in ("auto", "ten", "all")
        or not scope
        or batch is not None
        or not reserve_now
    ):
        raise ValueError("Aprovação inválida.")

    if len(rows) != len(values) or not rows:
        raise ValueError("Lista incompleta.")
    with closing(connect()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        if date != day():
            raise ValueError("Dia alterado. Reabra a central.")
        if mode == "auto":
            grant = c.execute(
                "SELECT remaining FROM approvals WHERE scope=? AND day=?", (scope, date)
            ).fetchone()
            if not grant or grant[0] not in (-1, *range(1, 11)):
                return False
            if any(
                v is None or v != r["cap"] or r["used"] + r["qty"] > v
                for r, v in zip(rows, values)
            ):
                return False
            if grant[0] > 0:
                c.execute(
                    "UPDATE approvals SET remaining=remaining-1 WHERE scope=?", (scope,)
                )
        current = snapshot(c)
        for row, cap in zip(rows, values):
            kind, key = row["kind"], row["key"]
            qty = row["qty"] if reserve_now else 0
            used, old = current.get((kind, key), (0, None))
            if (used, old) != (row["used"], row["cap"]):
                raise ValueError("Uso ou limite alterado. Reabra a central.")
            if cap is None and old is None and not qty:
                continue
            if (
                type(cap) != int
                or not 0 <= cap <= 1000000
                or type(qty) != int
                or qty < 0
            ):
                raise ValueError("Use números de 0 a 1000000.")
            if qty and used + qty > cap:
                raise ValueError("Teto insuficiente em " + key)
            if kind != "ciclo":
                c.execute(
                    "INSERT OR REPLACE INTO rules VALUES(?,?,?)", (kind, key, cap)
                )
            c.execute(
                """INSERT INTO caps VALUES(?,?,?,?) ON CONFLICT(month,pool)
                      DO UPDATE SET used=used+excluded.used,cap=excluded.cap""",
                (bucket(kind), key, qty, cap),
            )
        if mode in ("ten", "all"):
            c.execute("DELETE FROM approvals WHERE day<>?", (date,))
            c.execute(
                "INSERT OR REPLACE INTO approvals VALUES(?,?,?)",
                (scope, date, 10 if mode == "ten" else -1),
            )
        elif scope and mode == "one":
            c.execute("DELETE FROM approvals WHERE scope=?", (scope,))
        if batch:
            try:
                c.execute("INSERT INTO batches VALUES(?,?)", (batch, date))
            except sqlite3.IntegrityError:
                raise ValueError("Identificador de lote já reservado.") from None

    return True


def authorize(
    pool, details, credits=0, renewal=None, *, quantity=1, batch=None, project=None
):
    import pastas

    # Watching a finished file creates nothing, so it does not need a project folder.
    if not project and pool != "API video_watch":
        project = pastas.require_project()
    project = project or pastas.project()
    if (
        type(credits) != int
        or credits < 0
        or type(quantity) != int
        or not 1 <= quantity <= 10
    ):
        raise ValueError("Custo ou quantidade inválida.")
    if credits and (
        not renewal
        or datetime.datetime.fromisoformat(renewal) <= datetime.datetime.now()
    ):
        raise ValueError("Renovação não confirmada")
    import celular

    if celular.parado():
        raise ValueError("Envios parados pela pessoa. Nada enviado.")
    if celular.ligado():
        celular.autorizar(pool, details, credits, renewal, quantity, batch, project)
        return
    date = day()
    rows = listing(scopes(pool, project, quantity, credits, renewal))
    scope = (
        approval_key(pool, details, credits, renewal)
        if batch is None and quantity == 1 and not pool.startswith("YouTube")  # every publication has its own ok
        else None
    )
    if scope and update(
        rows, [r["cap"] for r in rows], date, reserve_now=True, scope=scope, mode="auto"
    ):
        celular.registrar(pool, project, quantity, credits, "janela, contínua")
        return
    mode = "one"
    payload = dict(
        date=date,
        rows=rows,
        details=details,
        project=project,
        pool=pool,
        quantity=quantity,
        batch=batch,
    )
    try:
        r = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve())],
            input=json.dumps(payload, ensure_ascii=True),
            capture_output=True,
            text=True,
            timeout=WINDOW_S + 30,
            check=True,
        )
        if not r.stdout.strip():
            raise ValueError("Janela de confirmação fechada sem aprovar. Nada enviado.")
        values = json.loads(r.stdout)
        if isinstance(values, dict) and values.get("status") == "expirou":
            raise subprocess.TimeoutExpired("consent", WINDOW_S)
        if isinstance(values, dict) and scope:
            mode = values["mode"]
            if mode not in ("ten", "all", "chat"):
                raise ValueError()
            values = values["caps"]
        if not isinstance(values, list):
            raise ValueError("Sem confirmação local válida. Nada enviado.")
    except subprocess.TimeoutExpired:
        raise ValueError(
            f"O prazo de {WINDOW_S // 60} minutos para aprovar acabou. Nada enviado, nada gasto. "
            "Avise a pessoa e só peça de novo quando ela estiver no computador."
        ) from None
    except subprocess.CalledProcessError:
        raise ValueError(
            "A janela de confirmação falhou ao abrir. Nada enviado."
        ) from None
    except ValueError as e:
        text = str(e)
        if not text.endswith("Nada enviado."):
            text = "Sem confirmação local válida. Nada enviado."
        raise ValueError(text) from None
    except Exception:
        raise ValueError("Sem confirmação local válida. Nada enviado.") from None
    if credits and datetime.datetime.fromisoformat(renewal) <= datetime.datetime.now():
        raise ValueError("Ciclo alterado.")
    chat = mode == "chat"
    update(rows, values, date, reserve_now=True, batch=batch, scope=scope, mode="one" if chat else mode)
    if chat:  # the person picked it in the window, on their own computer
        celular.ligar()
    celular.registrar(pool, project, quantity, credits, "janela")


class Recusa(ValueError):
    """Approval missing or refused. Nothing left this computer."""


async def ask(*args):
    import celular
    from control_batch import consume

    if celular.parado():  # also stops the rest of a list already approved
        raise Recusa("Envios parados pela pessoa. Nada enviado.")
    if not consume(args[0], args[1]):
        try:
            await asyncio.to_thread(authorize, *args)
        except ValueError as e:
            raise Recusa(str(e)) from None


if __name__ == "__main__":
    import control_ui

    control_ui.show(json.load(sys.stdin))
