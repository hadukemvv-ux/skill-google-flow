"""Local, per-operation approval. No MCP method can approve or lift a ceiling."""

import asyncio
import datetime
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

DB = Path.home() / ".google-flow-mcp" / "limites.sqlite3"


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
    return con


def month():
    return datetime.date.today().strftime("%Y-%m")


def ledger(period, key):
    return "ciclo" if key.startswith("Flow créditos até ") else period


def status():
    with closing(connect()) as c:
        values = snapshot(c)
        return {
            "mes_local": month(),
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
    "API gemini_tts",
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


def update(rows, values, date, *, reserve_now=False, batch=None):
    if len(rows) != len(values) or not rows:
        raise ValueError("Lista incompleta.")
    with closing(connect()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        if date != day():
            raise ValueError("Dia alterado. Reabra a central.")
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
        if batch:
            try:
                c.execute("INSERT INTO batches VALUES(?,?)", (batch, date))
            except sqlite3.IntegrityError:
                raise ValueError("Identificador de lote já reservado.") from None


def authorize(
    pool, details, credits=0, renewal=None, *, quantity=1, batch=None, project=None
):
    import pastas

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
    date = day()
    rows = listing(scopes(pool, project, quantity, credits, renewal))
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
            timeout=610,
            check=True,
        )
        values = json.loads(r.stdout)
        if not isinstance(values, list):
            raise ValueError()
    except Exception:
        raise ValueError("Sem confirmação local válida. Nada enviado.") from None
    if credits and datetime.datetime.fromisoformat(renewal) <= datetime.datetime.now():
        raise ValueError("Ciclo alterado.")
    update(rows, values, date, reserve_now=True, batch=batch)


async def ask(*args):
    from control_batch import consume

    if not consume(args[0], args[1]):
        await asyncio.to_thread(authorize, *args)


if __name__ == "__main__":
    import control_ui

    control_ui.show(json.load(sys.stdin))
