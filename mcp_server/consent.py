"""Local, per-operation approval. No MCP method can approve or lift a ceiling."""
import asyncio
import datetime
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

DB = Path.home()/".google-flow-mcp"/"limites.sqlite3"


def bar(used, limit):
    if not limit:
        return "░"*12+" bloqueado"
    n = min(12, round(12*used/limit))
    return "█"*n+"░"*(12-n)+f" {used}/{limit}"


def connect():
    DB.parent.mkdir(exist_ok=True,parents=True)
    con = sqlite3.connect(DB,timeout=8)
    con.execute("""CREATE TABLE IF NOT EXISTS caps (
        month TEXT, pool TEXT, used INTEGER, cap INTEGER, PRIMARY KEY(month,pool))""")
    return con


def month():
    return datetime.date.today().strftime("%Y-%m")


def ledger(period, key):
    return "ciclo" if key.startswith("Flow créditos até ") else period


def status():
    with closing(connect()) as c:
        rows = c.execute("SELECT pool,used,cap FROM caps WHERE month=? OR (month='ciclo' AND pool>=?)",(month(),"Flow créditos até "+str(datetime.date.today())))
        return {"mes_local":month(),"reservas":{p:bar(u,l) for p,u,l in rows},
                "regra":"Sem teto definido = bloqueado. Reservas locais desde a instalação, não saldo Google."}


def reserve(period, items):
    with closing(connect()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        if period != month():
            raise ValueError("Mês mudou. Revise os limites.")
        for key,(units,cap) in items.items():
            if type(cap)!=int or type(units)!=int or not 0<units<=cap<=1000000:
                raise ValueError("Teto inválido ou esgotado")
            bucket=ledger(period,key)
            c.execute("INSERT OR IGNORE INTO caps VALUES(?,?,0,?)",(bucket,key,cap))
            r=c.execute("UPDATE caps SET used=used+? WHERE month=? AND pool=? AND cap=? AND used+?<=cap",
                        (units,bucket,key,cap,units))
            if r.rowcount!=1:
                raise ValueError("Teto mudou ou esgotado. Nada enviado.")


def authorize(pool, details, credits=0, renewal=None):
    if type(credits)!=int or credits<0:
        raise ValueError("Créditos desconhecidos")
    period=month()
    limits={"Total de envios":1,pool:1}
    if credits:
        if not renewal or datetime.datetime.fromisoformat(renewal)<=datetime.datetime.now():
            raise ValueError("Renovação não confirmada")
        limits["Flow créditos até "+renewal[:10]]=credits
    with closing(connect()) as c:
        known={p:(u,l) for p,u,l in c.execute("SELECT pool,used,cap FROM caps WHERE month=? OR month='ciclo'",(period,))}
    for k,n in limits.items():
        if k in known and sum([known[k][0],n])>known[k][1]:
            raise ValueError(f"Teto esgotado em {k}. Nenhum envio.")
    payload=dict(period=period,limits=limits,known=known,details=details)
    try:
        r=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve())],
                         input=json.dumps(payload,ensure_ascii=True),capture_output=True,
                         text=True,timeout=115,check=True)
        caps=json.loads(r.stdout)
        if set(caps)!=set(limits):
            raise ValueError()
    except Exception:
        raise ValueError("Sem confirmação local válida. Nada enviado.") from None
    reserve(period,{k:(n,caps[k]) for k,n in limits.items()})


async def ask(*args):
    await asyncio.to_thread(authorize,*args)


def dialog(data):
    import tkinter as tk
    from tkinter.scrolledtext import ScrolledText
    w=tk.Tk()
    w.title("Google Flow MCP • autorização única")
    w.attributes("-topmost",True)
    tk.Label(w,text="Confira o pedido. Só você pode liberar um envio.",font=("Segoe UI",13,"bold")).pack(pady=8)
    tk.Label(w,text="Envios no mês civil "+data["period"]+" • créditos pelo ciclo Flow • falhas mantêm a reserva").pack()
    fields={}
    for key,qty in data["limits"].items():
        row=tk.Frame(w)
        row.pack(fill="x",padx=14,pady=3)
        used,cap=data["known"].get(key,(0,None))
        tk.Label(row,text=f"{key}   +{qty}     "+(bar(used,cap) if cap else "Defina o teto mensal")).pack(side="left")
        if cap:
            fields[key]=cap
        else:
            fields[key]=tk.Entry(row,width=9)
            fields[key].pack(side="right")
    widget=ScrolledText(w,width=88,height=16,wrap="word")
    widget.insert("1.0",json.dumps(data["details"],ensure_ascii=False,indent=2))
    widget.config(state="disabled")
    widget.pack(padx=12,pady=10)
    error=tk.Label(w,fg="red")
    error.pack()
    def accept():
        try:
            values={k:v if isinstance(v,int) else int(v.get()) for k,v in fields.items()}
            if any(not n<=values[k]<=1000000 for k,n in data["limits"].items()):
                raise ValueError()
        except ValueError:
            error.config(text="Confira os tetos. Para bloquear, clique em Cancelar.")
            return
        print(json.dumps(values),flush=True)
        w.destroy()
    tk.Button(w,text="Cancelar",command=w.destroy).pack(side="left",padx=20,pady=14)
    tk.Button(w,text="Autorizar somente este envio",command=accept).pack(side="right",padx=20)
    w.bind("<Escape>",lambda e:w.destroy())
    w.after(105000,w.destroy)
    w.mainloop()


if __name__=="__main__":
    dialog(json.load(sys.stdin))
