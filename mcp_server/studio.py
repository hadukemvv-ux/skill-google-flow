"""AI Studio web only. Never select a key, provision a project or call the API."""
import re
import time
import consent
from flow_driver import Flow

URL="https://aistudio.google.com/prompts/new_chat"
EXTRA={"musica":"https://aistudio.google.com/new_music","voz":"https://aistudio.google.com/generate-speech"}
PANELS={"musica":"Music","voz":"Speech","transcricao":"Transcribe","playground":"Playground","imagem":"Images","video":"Video","audio":"Audio","decisoes":"Decisions"}
SWITCHES={"busca":"Grounding with Google Search","codigo":"Code execution",
          "urls":"Browse the url context","imagens":"Image search"}
MODEL=re.compile(r"\b(?:gemini|imagen|veo|lyria|gemma|genie|chirp|learnlm)-[a-z0-9.\-]+")
FREE="Usage on AI Studio is free when no API key is selected"


def strip_private(text):
    return re.sub(r"https?://\S+|\S+@\S+|AIza[\w-]+","[…]",text)


def usage(text):
    m=re.search(r"Token Usage:\s*([\d.,]+)\s*/\s*([\d.,]+)",text)
    if not m:
        return {}
    n,total=[int(re.sub(r"\D","",x)) for x in m.groups()]
    price=re.search(r"Total cost:\s*(\$[\d.,]+)",text)
    return dict(tokens=n,contexto=total,barra_contexto=consent.bar(n,total),
                estimativa_api=price[1] if price else None,gratuidade_web=FREE in text)


async def open_studio(p,panel):
    p.set_default_timeout(8000)
    await p.goto(EXTRA.get(panel,URL),wait_until="domcontentloaded")
    await p.get_by_text("Playground",exact=True).first.wait_for(timeout=20000)
    if panel not in (*EXTRA,"playground","transcricao"):
        await p.get_by_text(PANELS[panel],exact=True).first.click()
    await p.get_by_role("heading",name="Run settings",exact=True).wait_for(timeout=15000)
    await p.wait_for_timeout(1400)
    if panel in ("musica","voz"):
        await p.locator("button.model-selector-card:visible").wait_for()
    if panel=="transcricao":
        await select(p,"gemini-transcribe-1")


async def current(p):
    text=(await p.locator("body").inner_text()).split("Run settings")[-1]
    match=MODEL.search(text)
    return match[0] if match else None


async def no_key(p):
    return (p.url.split("?")[0] in (URL,*EXTRA.values(),"https://aistudio.google.com/live") and
            await p.get_by_role("button",name="No API key selected",exact=True).is_visible())


async def snapshot(p):
    body=(await p.locator("body").inner_text()).split("Run settings")[-1]
    switches={k:await p.get_by_role("switch",name=v,exact=True).is_checked()
              for k,v in SWITCHES.items() if await p.get_by_role("switch",name=v,exact=True).is_visible()}
    return dict(modelo=await current(p),sem_chave_confirmado=await no_key(p),
                opcoes=strip_private(body[:2200]),ferramentas=switches,
                cota_diaria="Playground sem contador verificável. google_barras mostra a API separadamente.",envios=0)


async def catalog(p,category="All"):
    choices={"All","Featured","Gemini","Live","Images","Video","Audio","Music","Agents","Gemma"}
    if category not in choices:
        raise ValueError("Categoria desconhecida")
    await p.locator("button.model-selector-card:visible").click()
    carousel=p.get_by_role("region",name="Model carousel")
    await carousel.get_by_role("button",name=category,exact=True).click()
    await p.wait_for_timeout(1100)
    names=await carousel.get_by_role("button",name=MODEL).all_inner_texts()
    return [{"modelo":MODEL.search(x)[0],"pago":"Paid" in x.splitlines(),"rotulo":strip_private(x[:115])}
            for x in names if MODEL.search(x)]


async def select(p,model):
    if not MODEL.fullmatch(model) or not model.startswith(("gemini-","lyria-")):
        raise ValueError("Use o ID exato de um modelo Gemini listado.")
    rows=await catalog(p)
    if not any(row["modelo"]==model and not row["pago"] for row in rows):
        raise ValueError("Modelo ausente ou pago. Não troque automaticamente.")
    carousel=p.get_by_role("region",name="Model carousel")
    await carousel.get_by_role("button",name=re.compile(r"\b"+re.escape(model)+r"(?:\s|$)")).click()
    await p.wait_for_timeout(1500)
    await p.get_by_role("button",name="No API key selected",exact=True).wait_for()
    if await current(p)!=model or not await no_key(p):
        raise ValueError("Modelo divergente ou ausência de chave não confirmada.")


async def prepare(p,model,prompt,enabled):
    if model.startswith("lyria-"):
        await p.get_by_role("button",name="No API key selected",exact=True).wait_for()
        await p.locator("textarea:visible").wait_for()
        await p.locator("button.model-selector-card:visible").filter(has_text=model).wait_for()
        if p.url.split("?")[0]!=EXTRA["musica"] or await current(p)!=model or not await no_key(p):
            raise ValueError("Confira o painel de música e o modelo Lyria ativo sem chave.")
    else:
        await select(p,model)
        if p.url.split("?")[0]!=URL or not await p.locator("textarea:visible").count():
            raise ValueError("Modelo não compatível com prompt de texto.")
    if not prompt.strip() or not set(enabled)<=SWITCHES.keys():
        raise ValueError("Comando ou ferramentas inválidas")
    for k,v in SWITCHES.items():
        switch=p.get_by_role("switch",name=v,exact=True)
        if await switch.is_visible():
            if await switch.is_checked() != (k in enabled):
                await switch.click()
                await p.wait_for_timeout(300)
        elif k in enabled:
            raise ValueError("Ferramenta indisponível neste modelo")
    field=p.locator("textarea:visible")
    await field.fill(prompt)
    await p.wait_for_timeout(1700)
    if await field.input_value()!=prompt:
        raise ValueError("Comando alterado")
    report=await snapshot(p)
    if report["modelo"]!=model or not report["sem_chave_confirmado"]:
        raise ValueError("Modelo ou chave mudou durante a preparação")
    if set(k for k,v in report["ferramentas"].items() if v)!=set(enabled):
        raise ValueError("Configuração de ferramentas divergente")
    if model.startswith("lyria-"):
        report.update(caracteres=len(prompt),unidade="caracteres, sem medidor de tokens",
                      gratuidade_web=True,fonte="Uso sem chave. https://ai.google.dev/gemini-api/docs/billing#is-AI-Studio-free")
        return report
    counter=p.get_by_text(re.compile(r"^[\d.,]+ tokens?$")).first
    if await counter.is_visible():
        await counter.hover()
        tip=p.get_by_role("dialog",name="Token count tooltip")
        try:
            await tip.wait_for(timeout=3500)
            await p.wait_for_timeout(850)
            report.update(usage(await tip.inner_text(timeout=3500)))
            if (report["sem_chave_confirmado"] and report.get("tokens") and not report.get("gratuidade_web")
                and "Input: $" in await tip.inner_text() and "Output: $" in await tip.inner_text()
                and not re.search(r"paid|billing|subscribe|upgrade",report["opcoes"],re.I)):
                report.update(gratuidade_web=True,fonte="Sem chave selecionada. https://ai.google.dev/gemini-api/docs/billing#is-AI-Studio-free")
        finally:
            await p.mouse.move(3,3)
            await p.wait_for_timeout(550)
    return report


async def execute(p,model,prompt,report,limit):
    if not (report.get("gratuidade_web") and report.get("sem_chave_confirmado")
            and (0<report.get("tokens",0)<=limit<=report.get("contexto",0) or
                 (model.startswith("lyria-") and 0<len(prompt)<=limit))):
        raise ValueError("Falta comprovação de uso sem chave ou teto de entrada válido.")
    await consent.ask("Studio "+model,dict(report,comando=prompt,teto_entrada=limit,
                                          aviso="Uma execução. Tokens de saída não limitados por este teto."))
    fresh=await snapshot(p)
    if (not await no_key(p) or fresh["modelo"]!=model or
        fresh["opcoes"]!=report["opcoes"] or fresh["ferramentas"]!=report["ferramentas"]
        or await p.locator("textarea:visible").input_value()!=prompt):
        raise ValueError("Estado mudou. Reserva preservada. Não repetir.")
    before=(await p.locator("body").inner_text()).split("Run settings")[0]
    if not model.startswith("lyria-"):
        counter=p.get_by_text(re.compile(r"^[\d.,]+ tokens?$")).first
        actual=int(re.sub(r"\D","",await counter.inner_text()))
        if actual!=report.get("tokens") or actual>limit:
            raise ValueError("Contagem mudou. Reserva mantida.")
    try:
        music=model.startswith("lyria-")
        if p.url.split("?")[0]!=(EXTRA["musica"] if music else URL):
            raise ValueError("Página inesperada")
        await p.get_by_role("button",name="Generate Ctrl" if music else "Run Ctrl",exact=True).click(timeout=4000)
        deadline=time.monotonic()+48
        while time.monotonic()<deadline:
            await p.wait_for_timeout(1700)
            if await p.get_by_role("button",name=re.compile("^Stop")).count():
                continue
            if "/prompts/" in p.url and p.url.split("?")[0]!=URL:
                break
        body=(await p.locator("body").inner_text()).split("Run settings")[0]
        diff=[x for x in body.splitlines() if x.strip() and x not in before.splitlines()]
        return dict(status="Clique efetuado. Confira o resultado. Não reenviar.",
                    link=p.url.split("?")[0] if p.url.startswith("https://aistudio.google.com/prompts/") else None,
                    alteracoes_visiveis=strip_private("\n".join(diff)[-6500:]))
    except Exception:
        return dict(status="Envio incerto. Consulte o histórico. Não repetir.")


def register(mcp):
    @mcp.tool()
    async def studio_inspecionar(painel:str="playground",catalogo:bool=False,categoria:str='All')->dict:
        """Edge sem executar. Painéis playground, imagem, video, audio (Live), decisoes, musica, voz, transcricao.
        Playground retoma o último modelo. Categorias All, Featured, Gemini, Live, Images, Video, Audio, Music, Agents e Gemma."""
        if painel not in PANELS:
            raise ValueError("Painel desconhecido")
        async with Flow(True) as f:
            await open_studio(f.page,painel)
            data=await snapshot(f.page)
            if painel in ("voz","transcricao","musica"):
                data["controles"]=strip_private((await f.page.locator("body").aria_snapshot()).split('heading "Playground"')[-1][-4500:])
            if catalogo:
                data["catalogo"]=await catalog(f.page,categoria)
            return data

    @mcp.tool()
    async def studio_prompt(modelo:str,comando:str,painel:str="playground",
                             ferramentas:list[str]|None=None,executar:bool=False,
                             teto_entrada:int=0)->dict:
        """Preenche o Playground web sem Run por padrão. Texto, imagem, vídeo ou musica (Lyria ativo, teto em caracteres).
        Requer permissão para levar o conteúdo ao site. Ferramentas opcionais busca, codigo,
        urls, imagens. Para Run, exige modelo explícito, uso sem chave confirmado pela tela,
        teto de tokens de entrada e aprovação humana local. Sem reenvio."""
        if (painel=="musica")!=modelo.startswith("lyria-"):
            raise ValueError("Para Lyria selecione o painel musica")
        if painel not in ("playground","imagem","video","musica"):
            raise ValueError("Live e Decisions apenas para inspeção.")
        async with Flow(True) as f:
            p=f.page
            await open_studio(p,painel)
            result=await prepare(p,modelo,comando,ferramentas or [])
            if not executar:
                return result
            return await execute(p,modelo,comando,result,teto_entrada)
