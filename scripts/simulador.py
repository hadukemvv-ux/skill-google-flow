"""Treino sem site e sem cota: as mesmas ferramentas da skill, com respostas inventadas.

python scripts/simulador.py PASTA ferramenta '{"argumento": "valor"}'

PASTA guarda o estado do treino e o registro das chamadas (chamadas.jsonl). Nada sai do computador, nenhuma janela abre
e as imagens são quadrados lisos. Serve para treinar um agente ou testar a documentação. PASTA/cenario.json pode trazer
{"falhas": {"gemini_generate_image": ["mensagem de erro", ...]}, "uso_gemini": [5, 14]}: cada falha vale para um envio.
"""
import asyncio
import inspect
import json
import os
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")


def main(pasta: str, nome: str, argumentos: str) -> None:
    casa = Path(pasta).resolve()
    casa.mkdir(parents=True, exist_ok=True)
    os.environ.update(GOOGLE_FLOW_MCP_HOME=str(casa / "estado"), GOOGLE_FLOW_MCP_OUT=str(casa / "saida"), GOOGLE_FLOW_MCP_PREVIA_VIDEO="0")
    memoria = casa / "treino.json"
    dados = json.loads(memoria.read_text(encoding="utf-8")) if memoria.exists() else {"creditos": 454, "envios": 0}
    if dados.get("projeto"):
        os.environ["GOOGLE_FLOW_MCP_PROJECT"] = dados["projeto"]
    Path.home = classmethod(lambda cls: casa)  # the real profile, limits and library stay out of reach
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
    import consent
    import cotas_imagem
    import erros
    import flow_driver
    import pastas
    import server
    from PIL import Image
    cenario = json.loads((casa / "cenario.json").read_text(encoding="utf-8")) if (casa / "cenario.json").exists() else {}

    def midia(ext: str, n: int, transparente: bool = False) -> list[str]:
        out = []
        for i in range(n):
            f = pastas.livre(pastas.out_dir(pastas.kind_for_ext(ext)) / f"treino_{dados['envios']}_{i + 1}.{ext}")
            if ext == "mp4":
                f.write_bytes(b"\0\0\0\x18ftypmp42")
            else:
                im = Image.new("RGBA" if transparente else "RGB", (64, 64), (200, 80, 40, 0) if transparente else (200, 80, 40))
                if transparente:
                    im.paste((200, 80, 40, 255), (16, 16, 48, 48))
                im.save(f)
            out.append(str(f))
        return out

    async def run(cls, metodo, *args, budget=None, defer=False, destination=None, **kw):
        flow = cls is server.Flow
        if metodo == "quota":
            if flow:
                return {"credits": dados["creditos"], "resets_at": "2099-01-14 20:39"}
            a, b = cenario.get("uso_gemini", [5, 14])
            return {"gemini": {"current_5h": {"used_pct": a, "resets": "21:58"}, "weekly": {"used_pct": b, "resets": "segunda"}, "paid_overage": "desativado"}}
        if metodo in ("inspect_ui", "check_video"):
            return {"tela": "treino", "envios": 0, "pronta": True, "faltando": []}
        if metodo in ("recover_media", "download_video", "download_pending", "collect_video"):
            n, claro = dados.get("pedido", [1, False])
            r = {"files": midia("mp4" if dados.get("ultimo") == "video" else "png", n, claro), "recuperado": True, "envios": 0}
            return {**r, "transparencia_real": True} if claro else r
        if kw.get("dry_run"):
            return {"dry_run": True, "envios": 0, "credits_cost": 24 if flow else 0, "servico": cls.__name__,
                    "gasto_previsto": gastos.previsao(f"{cls.__name__} {metodo}", 24 if flow else None),
                    **{k: v for k, v in kw.items() if k in ("aspect", "model", "resolution", "max_credits")}, "budget": budget}
        try:
            pastas.require_project()
        except ValueError as e:
            return erros.explicar(str(e))
        falta = server._faltam([*(kw.get("references") or []), *(args[1:3] if metodo == "frames_video" else [])])
        video = "video" in metodo or metodo in ("animate", "fix_segment")
        if falta or (flow and video and not budget):
            return erros.explicar(falta or "Informe budget com id e limit para o lote. Nada enviado.")
        if celular.ligado() or celular.parado():
            pool = "Flow vídeo" if flow and video else f"{cls.__name__} {metodo}"
            try:
                consent.authorize(pool, {"args": args, "kw": kw}, 24 if flow and video else 0,
                                  time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 9 * 86400)))
            except ValueError as e:
                return erros.explicar(str(e))
        dados["envios"] += 1
        dados["ultimo"] = "video" if video else "imagem"
        dados["pedido"] = [kw.get("quantidade", 1), kw.get("transparente", False)]
        if flow and video:
            dados["creditos"] -= 24
        falhas = cenario.get("falhas", {}).get(nome, [])
        usadas = dados.setdefault("falhas", {}).get(nome, 0)
        if usadas < len(falhas):
            dados["falhas"][nome] = usadas + 1
            r = erros.explicar(falhas[usadas])
            if flow and video and r["enviado"] == "não":
                dados["creditos"] += 24
            return r
        n = kw.get("quantidade", 1)
        r = {"files": midia("mp4" if video else "png", n, kw.get("transparente", False)), "credits_cost": 24 if flow and video else 0,
             "item_id": f"00000000-0000-0000-0000-{dados['envios']:012d}"}
        if kw.get("transparente"):
            r["transparencia_real"] = True
        if flow and not video:
            with flow_driver._update() as estado:
                cotas_imagem.anotar(estado, kw.get("modelo", "nb3"), kw.get("resolution", "2K"), 1)
        return r

    async def nunca(*a, **k):
        raise ValueError("Treino: esta ferramenta abriria um serviço. Nada enviado.")
    import celular
    import gastos
    if cenario.get("aprovacao") == "chat" and not dados.get("celular"):
        celular.ligar(cenario.get("creditos_dia"))
        dados["celular"] = True
    server._run, consent.ask = run, nunca
    server.quota_readers.antigravity = lambda: cenario.get("antigravity", {"cotas": [
        {"grupo": "Gemini Models", "janela": "5h", "restante_pct": 100.0, "renova_utc": None},
        {"grupo": "Gemini Models", "janela": "weekly", "restante_pct": 92.0, "renova_utc": None}]})
    args = json.loads(argumentos or "{}")
    ferramentas = {}

    class Registro:
        def tool(self):
            return lambda f: ferramentas.setdefault(f.__name__, f)
    for modulo in (server.estilos, server.google_catalog):
        modulo.register(Registro())
    celular.register(Registro())
    ferramentas.update(google_planejar=server.google_planejar, google_criacoes=server.creations.google_criacoes)
    fn = ferramentas.get(nome) or (getattr(server, nome, None) if nome.startswith(("flow_", "gemini_", "google_", "pasta_", "refine_", "guardar_",
                                                                                 "video_compose", "show_media")) else None)
    if not fn:
        r = {"error": f"Ferramenta fora do treino: {nome}. Siga sem ela."}
    else:
        try:
            inspect.signature(fn).bind(**args)
            r = fn(**args)
            r = asyncio.run(r) if inspect.isawaitable(r) else r
        except TypeError as e:
            r = {"error": f"Argumentos inválidos: {e}"}
        except Exception as e:
            r = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
    if nome == "pasta_projeto" and args.get("nome"):
        dados["projeto"] = pastas.project()
    memoria.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    partes = r if isinstance(r, list) else [r]
    texto = "\n".join(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1) if isinstance(x, dict) else f"[{type(x).__name__}]" for x in partes)
    with open(casa / "chamadas.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"em": time.strftime("%H:%M:%S"), "ferramenta": nome, "argumentos": args, "envios": dados["envios"], "resposta": texto[:1500]}, ensure_ascii=False) + "\n")
    print(texto)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "{}")
