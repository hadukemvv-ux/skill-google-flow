"""Read-only quota sources. No arbitrary shell/URL, inference, API keys or prompts."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from flow_driver import Flow
import labs_quota

RATE_URL="https://aistudio.google.com/rate-limit"
PERIOD=re.compile(r"^(Intervalo de tempo|Time range)$",re.I)
ONE=re.compile(r"^1 (dia|day)$",re.I)
NOTICE="API Gemini por projeto, pico na janela selecionada. Não é saldo atual nem cota do Playground. Pode atrasar 15 min."
PLAY="Sem contador diário verificável. Contexto do prompt, cotas da API e Antigravity são independentes desta leitura."


def gauge(value):
    if not 0<=value<=1:
        raise ValueError("Fração inválida")
    size=round(value*12)
    return "█"*size+"░"*(12-size)+f" {100*value:.2f}%"


def number(raw):
    m=re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*([KM]?)",raw.strip().upper())
    if not m:
        return None
    if not m[2] and not m[1].isdigit():
        return None
    return round(float(m[1].replace(",","."))*{"":1,"K":1000,"M":1000000}[m[2]])


def rate(raw):
    parts=raw.split("/")
    if len(parts)!=2:
        return "sem leitura"
    used,cap=map(number,parts)
    if re.fullmatch(r"ilimitado|unlimited",parts[1].strip(),re.I):
        return raw+" (sem barra)"
    if cap==0:
        return raw+" (sem capacidade indicada na API)"
    if used is None or cap is None:
        return raw+" (não interpretado)"
    if used>cap:
        return raw+" (pico acima do limite exibido)"
    return gauge(used/cap)+" · "+raw


def decode_table(headers,rows,model=""):
    indexes=[headers.index(x) for x in ("RPM","TPM","RPD")]
    mi=next(i for i,name in enumerate(headers) if name in ("Modelo","Model"))
    selected=[]
    normalize=lambda text:re.sub(r"[^a-z0-9]","",text.lower())
    query=normalize(model)
    for row in rows:
        if len(row)!=len(headers) or not row[mi]:
            continue
        if query and query not in normalize(row[mi]):
            continue
        rpm,tpm,rpd=[row[i] for i in indexes]
        selected.append(dict(modelo=row[mi],pico_rpd=rate(rpd),rpm=rpm,tpm=tpm))
    return selected


async def api_rates(model=""):
    async with Flow(True) as f:
        p=f.page
        p.set_default_timeout(10000)
        await p.goto(RATE_URL,wait_until="domcontentloaded")
        window=p.get_by_role("combobox",name=PERIOD)
        await window.wait_for(timeout=20000)
        table=p.locator("table.mat-mdc-table:visible").filter(has_text="RPD")
        await table.locator("tbody tr").first.wait_for(timeout=15000)
        await p.wait_for_timeout(900)
        old=(await window.inner_text()).strip()
        async def change(label):
            await window.click()
            await p.get_by_role("option",name=label,exact=True).click()
            await p.wait_for_timeout(2200)
        changed=not ONE.fullmatch(old)
        if changed and not old:
            raise ValueError("Intervalo desconhecido")
        try:
            if changed:
                await change(ONE)
            await p.get_by_text(re.compile(r"Máximo de uso por modelo.*último dia|peak usage.*last (?:1 )?day",re.I)).first.wait_for()
            await table.locator("tbody tr").filter(has_text="/").first.wait_for(timeout=15000)
            await p.wait_for_timeout(750)
            more=p.get_by_role("button",name=re.compile(r"^(Ver mais|Show more|View more)",re.I)).first
            if await more.is_visible():
                await more.click()
                await table.locator("tbody tr").filter(has_text="/").nth(4).wait_for()
                await p.wait_for_timeout(800)
            if not ONE.fullmatch((await window.inner_text()).strip()):
                raise ValueError("Intervalo divergente")
            project=(await p.get_by_role("combobox",name=re.compile("^(Projeto|Project)$")).first.inner_text()).strip()
            data=await table.evaluate("e=>Array.from(e.rows,r=>Array.from(r.cells,c=>c.innerText.trim()))")
            if not decode_table(data[0],data[1:]):
                raise ValueError("Tabela vazia")
            parsed=decode_table(data[0],data[1:],model)
            return dict(projeto=project,fonte=RATE_URL,intervalo="1 dia",aviso=NOTICE,
                        modelos=parsed,encontrados=len(parsed))
        finally:
            if changed:
                await change(old)


def agy_path():
    # Use the vendor installation, never a shadowing executable from the working directory.
    if os.name!="nt" or not os.environ.get("LOCALAPPDATA"):
        return None
    path=Path(os.environ["LOCALAPPDATA"])/"agy/bin/agy.exe"
    return path if path.is_file() else None


def parse_usage(data):
    cmd=data.get("command",{})
    if (data.get("status")!="SUCCESS" or data.get("num_turns")!=0
        or data.get("usage",{}).get("total_tokens")!=0 or cmd.get("name")!="usage"):
        raise ValueError("Resposta de consulta não verificada")
    result=[]
    for group in cmd["data"]["groups"]:
        for bucket in group.get("buckets",[]):
            value=bucket.get("remaining_fraction")
            remaining="desconhecido"
            pct=None
            if type(value) in (float,int) and 0<=value<=1:
                remaining=gauge(value)
                pct=round(100*value,2)
            elif type(bucket.get("remaining_amount")) is int:
                remaining=str(bucket["remaining_amount"])+" unidades"
            reset=bucket.get("reset_time") or ""
            if not reset.startswith("20"):
                reset=None
            result.append(dict(grupo=group["name"],janela=bucket.get("window","?"),
                               restante=remaining,restante_pct=pct,renova_utc=reset))
    return dict(cotas=result,turnos=0,tokens=0)


def antigravity():
    exe=agy_path()
    if not exe:
        return {"aviso":"Antigravity CLI não encontrado na pasta oficial local."}
    with tempfile.TemporaryDirectory() as tmp:
        def run(*args):
            return subprocess.run([str(exe),*args],stdin=subprocess.DEVNULL,capture_output=True,
                encoding="utf-8",errors="replace",timeout=25,cwd=tmp,check=True,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).stdout.strip()
        version=run("--version")
        if not re.fullmatch(r"\d+\.\d+\.\d+",version):
            raise ValueError("Versão desconhecida")
        v=tuple(map(int,version.split(".")))
        if v>=(1,5,22):
            raw=run("usage","--json")
        elif v==(1,5,21):
            raw=run("-p","/usage","--output-format","json")
        else:
            raise ValueError("CLI sem consulta verificada")
        return dict(versao=version,**parse_usage(json.loads(raw)))


def register(mcp):
    mcp.tool()(google_barras)


async def google_barras(fonte:str="todas",modelo:str="")->dict:
    """Leitura sem geração. fonte todas, api, antigravity, playground, labs, stitch, notebooklm, pomelli ou flow_music. modelo filtra a API.
    API mostra picos por projeto. Antigravity mostra saldo por grupo. Não somar os serviços.
    Para app Gemini e Flow, consulte também google_quota."""
    if fonte not in ("todas","api","antigravity","playground","labs",*labs_quota.URLS):
        raise ValueError("Fonte desconhecida")
    out=dict(envios=0,consultado_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if fonte in ("todas","labs",*labs_quota.URLS):
        out.update(await labs_quota.read(fonte))
    if fonte in ("todas","playground"):
        out["playground"]=PLAY
    if fonte in ("todas","antigravity"):
        try:
            out["antigravity"]=await asyncio.to_thread(antigravity)
        except Exception:
            out["antigravity"]={"aviso":"Consulta indisponível. Nenhuma estimativa."}
    if fonte in ("todas","api"):
        try:
            out["api"]=await api_rates(modelo)
        except Exception:
            out["api"]={"aviso":"Não foi possível verificar a tabela de 1 dia. Sem estimativa."}
    return out
