"""Publicar no YouTube pela API oficial (YouTube Data API v3). Sem navegador e sem senha: a pessoa entra uma vez, pelo celular, no site do Google.

Cada publicação tem o próprio ok, preso ao canal, título, descrição, visibilidade e arquivo exatos. Não existe aprovação contínua aqui.
O login fica só neste computador, em ~/.google-flow-mcp. Nunca vai para o repositório, para o mapa ou para uma resposta.
Referências: developers.google.com/youtube/v3/docs/videos/insert, /guides/using_resumable_upload_protocol e /guides/auth/devices.
"""
from __future__ import annotations

import asyncio
import datetime
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("GOOGLE_FLOW_MCP_HOME", Path.home() / ".google-flow-mcp"))
CLIENTE, LOGIN, FEITOS = "youtube_client.json", "youtube_login.json", "youtube_publicados.json"
ESCOPO = "https://www.googleapis.com/auth/youtube"  # the login by phone has no narrower one that can upload
API = "https://www.googleapis.com/youtube/v3/"
ENVIO = "https://www.googleapis.com/upload/youtube/v3/"
PARTE = 8 * 1024 * 1024  # a multiple of 256 KB
VISIBILIDADE = {"privado": "private", "nao_listado": "unlisted", "publico": "public"}
VIDEO = {".mp4", ".mov", ".webm", ".m4v", ".avi", ".mkv"}


class YouTubeErro(ValueError):
    pass


# ---------- arquivos locais ----------
def _ler(nome: str) -> dict:
    try:
        return json.loads((HOME / nome).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(nome: str, dados: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    p = HOME / nome
    novo = p.with_suffix(f".{os.getpid()}.tmp")
    fd = os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(dados, f)
    os.replace(novo, p)


def _cliente() -> dict:
    d = _ler(CLIENTE)
    d = d.get("installed") or d.get("web") or d
    if not d.get("client_id") or not d.get("client_secret"):
        raise YouTubeErro(f"Falta ligar o YouTube uma vez. Siga references/YOUTUBE.md e salve o arquivo do Google como {HOME / CLIENTE}. Nada enviado.")
    return d


# ---------- rede ----------
def _http(metodo: str, url: str, dados=None, cabecalhos: dict | None = None, espera: int = 60) -> tuple[int, dict, bytes]:
    """Status, headers and body. An error status is an answer, not an exception. Addresses never go to a message: they can carry the upload key."""
    req = urllib.request.Request(url, data=dados, method=metodo, headers=cabecalhos or {})
    try:
        with urllib.request.urlopen(req, timeout=espera) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


def _formulario(url: str, **campos) -> tuple[int, dict]:
    s, _, b = _http("POST", url, urllib.parse.urlencode(campos).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    try:
        return s, json.loads(b)
    except ValueError:
        return s, {}


def _motivo(corpo: bytes) -> str:
    try:
        e = json.loads(corpo)["error"]
        razao = (e.get("errors") or [{}])[0].get("reason", "")
        return f"{e.get('code')} {razao}: {re.sub('<[^>]*>', '', e.get('message', ''))}"[:250]
    except (ValueError, KeyError, TypeError, AttributeError):
        return "sem explicação"


def _acesso() -> str:
    d = _ler(LOGIN)
    if not d.get("refresh_token"):
        raise YouTubeErro("O YouTube ainda não está conectado. Chame youtube_conectar com acao=iniciar. Nada enviado.")
    if d.get("access_token") and d.get("ate", 0) > time.time() + 120:
        return d["access_token"]
    c = _cliente()
    s, r = _formulario("https://oauth2.googleapis.com/token", client_id=c["client_id"], client_secret=c["client_secret"],
                       refresh_token=d["refresh_token"], grant_type="refresh_token")
    if s != 200 or not r.get("access_token"):
        if r.get("error") == "invalid_grant":
            raise YouTubeErro("O login do YouTube venceu. Chame youtube_conectar com acao=iniciar. Se vencer toda semana, o projeto no Google ainda está em modo de teste. Nada enviado.")
        raise YouTubeErro("O Google não renovou o login do YouTube agora. Nada enviado.")
    _gravar(LOGIN, {**d, "access_token": r["access_token"], "ate": time.time() + int(r.get("expires_in", 3000))})
    return r["access_token"]


def canal() -> dict:
    s, _, b = _http("GET", API + "channels?part=snippet&mine=true", None, {"Authorization": "Bearer " + _acesso()})
    if s != 200:
        raise YouTubeErro(f"Não consegui ler o canal ({_motivo(b)}). Nada enviado.")
    itens = json.loads(b).get("items") or []
    if len(itens) != 1:
        raise YouTubeErro("Esta conta não tem um canal do YouTube. Nada enviado.")
    return {"id": itens[0]["id"], "nome": itens[0]["snippet"]["title"]}


# ---------- login pelo celular ----------
def youtube_conectar(acao: str = "ver") -> dict:
    """Liga o canal do YouTube uma vez. ver: diz se está ligado e em qual canal. iniciar: devolve um link do Google e um código para a PESSOA digitar
    no celular dela. concluir: chame depois que ela disser que terminou. desligar: apaga o login deste computador.
    Só com o pedido da pessoa. Nunca digite o código, nem abra o link por ela. Não publica nada."""
    if acao == "ver":
        if not _ler(LOGIN).get("refresh_token"):
            falta = [] if (HOME / CLIENTE).exists() else ["o arquivo do Google, veja references/YOUTUBE.md"]
            return {"conectado": False, "falta": falta + ["o login da pessoa, com acao=iniciar"], "envios": 0}
        return {"conectado": True, "canal": canal()["nome"], "envios": 0}
    if acao == "iniciar":
        s, r = _formulario("https://oauth2.googleapis.com/device/code", client_id=_cliente()["client_id"], scope=ESCOPO)
        if s != 200 or not r.get("device_code"):
            raise YouTubeErro(f"O Google não abriu o login ({r.get('error', s)}). Confira se a credencial é do tipo TVs e dispositivos de entrada limitada. Nada enviado.")
        _gravar(LOGIN, {**_ler(LOGIN), "esperando": {"codigo": r["device_code"], "ate": time.time() + int(r.get("expires_in", 900)), "pausa": int(r.get("interval", 5))}})
        return {"link": r.get("verification_url") or r.get("verification_uri"), "codigo": r["user_code"], "vale_min": int(r.get("expires_in", 900)) // 60, "envios": 0,
                "proximo": "Passe o link e o código à pessoa. Ela entra na conta do canal, confere que o pedido é do app dela e aceita. Depois chame acao=concluir."}
    if acao == "concluir":
        e, c = _ler(LOGIN).get("esperando") or {}, _cliente()
        pausa, fim = e.get("pausa", 5), min(e.get("ate", 0), time.time() + 45)
        while time.time() < fim:
            s, r = _formulario("https://oauth2.googleapis.com/token", client_id=c["client_id"], client_secret=c["client_secret"], device_code=e["codigo"],
                               grant_type="urn:ietf:params:oauth:grant-type:device_code")
            if s == 200 and r.get("refresh_token"):
                if ESCOPO not in r.get("scope", ESCOPO).split():
                    raise YouTubeErro("A pessoa não marcou a permissão do YouTube. Comece de novo com acao=iniciar. Nada enviado.")
                _gravar(LOGIN, {"refresh_token": r["refresh_token"], "access_token": r["access_token"], "ate": time.time() + int(r.get("expires_in", 3000))})
                return {"conectado": True, "canal": canal()["nome"], "envios": 0}
            if r.get("error") == "slow_down":
                pausa += 5
            elif r.get("error") != "authorization_pending":
                raise YouTubeErro("A pessoa recusou ou o código venceu. Comece de novo com acao=iniciar. Nada enviado.")
            time.sleep(pausa)
        if e.get("ate", 0) <= time.time():
            raise YouTubeErro("O código venceu. Comece de novo com acao=iniciar. Nada enviado.")
        return {"conectado": False, "proximo": "A pessoa ainda não terminou. Espere ela avisar e chame acao=concluir de novo.", "envios": 0}
    if acao == "desligar":
        chave = _ler(LOGIN).get("refresh_token")
        if chave:
            _formulario("https://oauth2.googleapis.com/revoke", token=chave)
        (HOME / LOGIN).unlink(missing_ok=True)
        return {"conectado": False, "envios": 0}
    raise ValueError("acao deve ser ver, iniciar, concluir ou desligar.")


# ---------- publicação ----------
def _marca(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while parte := f.read(1 << 20):
            h.update(parte)
    return h.hexdigest()


def _conferir(file, titulo, descricao, visibilidade, publicar_em, para_criancas, conteudo_ia, publicidade, tags, capa) -> tuple[Path, dict]:
    """The exact body that would be sent. Every refusal happens here, before anything opens."""
    p = Path(file)
    if not p.is_file():
        raise YouTubeErro(f"Arquivo não encontrado: {file}")
    if p.suffix.lower() not in VIDEO:
        raise YouTubeErro("Só publico vídeo: mp4, mov, webm, m4v, avi ou mkv. Nada enviado.")
    titulo, descricao = " ".join((titulo or "").split()), (descricao or "").strip()
    if not titulo or len(titulo) > 100 or re.search("[<>]", titulo + descricao) or len(descricao.encode()) > 5000:
        raise YouTubeErro("O título vai de 1 a 100 letras e a descrição até 5.000, sem os sinais < e >. Nada enviado.")
    if visibilidade not in VISIBILIDADE:
        raise YouTubeErro("visibilidade deve ser privado, nao_listado ou publico. Nada enviado.")
    faltam = [n for n, v in (("para_criancas", para_criancas), ("conteudo_ia", conteudo_ia), ("publicidade", publicidade)) if type(v) is not bool]
    if faltam:
        raise YouTubeErro("Faltam campos que só a pessoa pode responder, com sim ou não: " + ", ".join(faltam) + ". Pergunte a ela. Nada enviado.")
    tags = [t.strip() for t in tags or [] if t.strip()]
    if sum(len(t) + 3 for t in tags) > 500:
        raise YouTubeErro("As tags passam de 500 letras. Nada enviado.")
    if capa and (not Path(capa).is_file() or Path(capa).suffix.lower() not in (".jpg", ".jpeg", ".png")):
        raise YouTubeErro(f"Arquivo não encontrado ou capa que não é jpg nem png: {capa}")
    estado = {"privacyStatus": VISIBILIDADE[visibilidade], "selfDeclaredMadeForKids": para_criancas, "containsSyntheticMedia": conteudo_ia}
    if publicar_em:
        try:
            quando = datetime.datetime.fromisoformat(publicar_em)
        except ValueError:
            raise YouTubeErro("publicar_em deve ser como 2027-01-05T18:00-03:00. Nada enviado.") from None
        if quando.tzinfo is None or quando <= datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10):
            raise YouTubeErro("publicar_em precisa do fuso, como -03:00, e de pelo menos 10 minutos de folga. Nada enviado.")
        if visibilidade != "publico":
            raise YouTubeErro("Vídeo com hora marcada fica público nessa hora: use visibilidade=publico. Nada enviado.")
        estado.update(privacyStatus="private", publishAt=quando.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))  # YouTube asks for private until then
    return p, {"snippet": {"title": titulo, "description": descricao, "tags": tags}, "status": estado,
               "paidProductPlacementDetails": {"hasPaidProductPlacement": publicidade}}


def _enviar(p: Path, corpo: dict, avisar_inscritos: bool) -> dict:
    """Resumable upload. After a drop, YouTube says how much it has and we go on from there: never a second video."""
    total, acesso = p.stat().st_size, "Bearer " + _acesso()
    dados = json.dumps(corpo).encode()
    consulta = urllib.parse.urlencode({"uploadType": "resumable", "part": ",".join(corpo), "notifySubscribers": str(avisar_inscritos).lower()})
    try:
        s, cab, b = _http("POST", ENVIO + "videos?" + consulta, dados, {
            "Authorization": acesso, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(total), "X-Upload-Content-Type": "application/octet-stream"})
    except OSError:
        raise YouTubeErro("Sem ligação com o YouTube. Nada enviado.") from None
    destino = next((v for k, v in cab.items() if k.lower() == "location"), "")
    if s != 200 or not destino:
        raise YouTubeErro(f"O YouTube recusou antes do envio ({_motivo(b)}). Nada enviado.")
    pos, falhas, perguntar = 0, 0, False
    with p.open("rb") as f:
        while True:
            try:
                if perguntar:
                    s, cab, b = _http("PUT", destino, b"", {"Authorization": acesso, "Content-Length": "0", "Content-Range": f"bytes */{total}"})
                else:
                    f.seek(pos)
                    parte = f.read(PARTE)
                    s, cab, b = _http("PUT", destino, parte, {"Authorization": acesso, "Content-Type": "application/octet-stream", "Content-Length": str(len(parte)),
                                                               "Content-Range": f"bytes {pos}-{pos + len(parte) - 1}/{total}"}, 300)
            except OSError:
                s = 0
            if s in (200, 201):
                return json.loads(b)
            if s == 308:
                m = re.search(r"-(\d+)$", next((v for k, v in cab.items() if k.lower() == "range"), ""))
                nova = int(m[1]) + 1 if m else 0
                andou = nova > pos
                falhas = 0 if andou else falhas
                pos, perguntar = nova, False
                if andou:
                    continue
            elif s in (0, 500, 502, 503, 504):
                perguntar = True
            else:
                raise YouTubeErro(f"O YouTube recusou no meio do envio ({_motivo(b)}). Confira o YouTube Studio antes de repetir.")
            falhas += 1
            if falhas > 6:
                raise YouTubeErro("O envio ao YouTube começou e não confirmei o fim. Confira o YouTube Studio antes de repetir.")
            time.sleep(min(2 ** falhas, 30))


def _por_capa(video: str, capa: str) -> bool:
    try:
        tipo = "image/png" if capa.lower().endswith(".png") else "image/jpeg"
        s, _, _ = _http("POST", ENVIO + "thumbnails/set?videoId=" + urllib.parse.quote(video), Path(capa).read_bytes(),
                        {"Authorization": "Bearer " + _acesso(), "Content-Type": tipo}, 120)
        return s == 200
    except (OSError, YouTubeErro):
        return False


def _publicar(p: Path, corpo: dict, marca: str, capa: str, avisar_inscritos: bool) -> dict:
    _gravar(FEITOS, {**_ler(FEITOS), marca: {"em": time.strftime("%Y-%m-%d %H:%M"), "video": ""}})  # before the send: a crash must not lead to a second video
    try:
        r = _enviar(p, corpo, avisar_inscritos)
    except YouTubeErro as e:
        if "Nada enviado" in str(e):
            _gravar(FEITOS, {k: v for k, v in _ler(FEITOS).items() if k != marca})
        raise
    video = r["id"]
    _gravar(FEITOS, {**_ler(FEITOS), marca: {"em": time.strftime("%Y-%m-%d %H:%M"), "video": video}})
    ficou = {v: k for k, v in VISIBILIDADE.items()}.get((r.get("status") or {}).get("privacyStatus"), "conferir no YouTube Studio")
    out = {"publicado": True, "envios": 1, "video_id": video, "link": f"https://youtu.be/{video}", "studio": f"https://studio.youtube.com/video/{video}/edit", "ficou": ficou}
    if corpo["status"].get("publishAt"):
        out["vai_ao_ar_em"] = corpo["status"]["publishAt"]
    if capa and not _por_capa(video, capa):
        out["aviso"] = "O vídeo subiu, mas a capa não entrou. Num Short, ela só entra depois que o YouTube termina de processar."
    return out


async def youtube_publicar(file: str, titulo: str, descricao: str = "", visibilidade: str = "privado", para_criancas: bool | None = None,
                           conteudo_ia: bool | None = None, publicidade: bool | None = None, publicar_em: str = "", tags: list[str] | None = None,
                           capa: str = "", avisar_inscritos: bool = False, executar: bool = False) -> dict:
    """Publica UM vídeo no canal conectado. executar=false mostra canal, título, descrição, visibilidade e hora, sem enviar.
    Mostre esse plano inteiro à pessoa e espere o ok DELA para ESTE vídeo. Ok geral, ok antigo ou de outro vídeo não valem.
    visibilidade: privado (padrão), nao_listado ou publico. publicar_em: 2027-01-05T18:00-03:00, só com publico.
    para_criancas, conteudo_ia (cena realista feita ou mudada com IA) e publicidade: pergunte à pessoa, não responda por ela.
    Se responder que não confirmou o fim, não repita: abra o YouTube Studio com a pessoa."""
    import consent
    p, corpo = _conferir(file, titulo, descricao, visibilidade, publicar_em, para_criancas, conteudo_ia, publicidade, tags, capa)
    marca = await asyncio.to_thread(_marca, p)
    antes = _ler(FEITOS).get(marca)
    if antes:
        raise YouTubeErro(f"Este mesmo arquivo já foi enviado ao YouTube em {antes['em']}. " + (f"Está em https://youtu.be/{antes['video']}." if antes["video"] else "Confira o YouTube Studio antes de repetir."))
    c = await asyncio.to_thread(canal)
    plano = {"canal": c["nome"], "titulo": corpo["snippet"]["title"], "descricao": corpo["snippet"]["description"], "visibilidade": visibilidade,
             "vai_ao_ar_em": publicar_em or "assim que o YouTube processar", "para_criancas": para_criancas, "conteudo_ia": conteudo_ia, "publicidade": publicidade,
             "tags": corpo["snippet"]["tags"], "capa": capa, "avisar_inscritos": avisar_inscritos, "arquivo": str(p), "conteudo": marca[:12]}  # the ok holds for these exact bytes
    if not executar:
        return {"plano": True, "envios": 0, **plano, "gasto_previsto": "Sem custo. Usa 1 dos 100 envios do dia da API.",
                "proximo": "Mostre tudo isto à pessoa. Com o ok dela para este vídeo, repita com executar=true, sem mudar nada."}
    await consent.ask("YouTube publicar", plano)
    return await asyncio.to_thread(_publicar, p, corpo, marca, capa, avisar_inscritos)


def register(mcp) -> None:
    mcp.tool()(youtube_conectar)
    mcp.tool()(youtube_publicar)
