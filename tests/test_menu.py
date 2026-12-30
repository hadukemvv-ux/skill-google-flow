"""Menu "onde você quer criar?", aprovação pelo chat, Vids e Antigravity. Sem navegador, sem rede e sem cota."""
import asyncio, io, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import antigravity_driver as agy, celular, consent, cotas_imagem, flow_driver as d, gemini_driver as g, menu, pastas, quota_readers, server, vids_video as vv
from PIL import Image

GEM = {"current_5h": {"used_pct": 5, "resets": "21:58"}, "weekly": {"used_pct": 14}, "paid_overage": "desativado"}
FLOW = {"credits": 454, "resets_at": "2099-01-14 20:39"}
AGY = {"cotas": [{"grupo": "Gemini Models", "janela": "5h", "restante_pct": 99.59, "renova_utc": None},
                 {"grupo": "Gemini Models", "janela": "weekly", "restante_pct": 67.74, "renova_utc": "2027-01-02T21:57:00Z"},
                 {"grupo": "Claude", "janela": "weekly", "restante_pct": 3.0}]}
LIDO = {"gemini": GEM, "flow": FLOW, "antigravity": AGY}
T = 1_798_400_000  # 27/12/2026


def nomes(m): return [x["servico"] for x in m["opcoes"]]
def item(m, nome): return next(x for x in m["opcoes"] if x["servico"] == nome)
def png(cor="red"):
    b = io.BytesIO(); Image.new("RGB", (64, 64), cor).save(b, "PNG"); return b.getvalue()


class Menu(unittest.TestCase):
    def test_video_lists_every_service_and_suggests_what_the_plan_includes(self):
        m = menu.montar("video", LIDO, {}, agora=T)
        self.assertEqual(set(nomes(m)), {"Gemini", "Google Vids", "Flow Omni", "Flow Veo Lite"})
        self.assertEqual((m["sugestao"], m["opcoes"][0]["servico"], m["autorizado"]), ("Gemini", "Gemini", False))
        self.assertEqual([item(m, n)["certeza"] for n in ("Flow Omni", "Gemini")], ["exato", "estimado"])

    def test_vids_wins_only_after_its_screen_was_read(self):
        s = {}
        self.assertEqual(menu.montar("video", LIDO, s, agora=T)["sugestao"], "Gemini")  # no reading, no claim of more room
        menu.ler_vids(s, 482, T)
        self.assertEqual(menu.montar("video", LIDO, s, agora=T)["sugestao"], "Google Vids")
        ruim = menu.montar("video", LIDO, {"gemini_video_falhou": T - 1200}, agora=T)  # Gemini stumbled 20 min ago: Vids first, Gemini still there
        self.assertEqual(ruim["sugestao"], "Google Vids"); self.assertIn("Falhou no Google há 20 min", menu.texto(ruim))
        self.assertEqual(menu.montar("video", LIDO, {"gemini_video_falhou": T - 7200}, agora=T)["sugestao"], "Gemini")
        self.assertEqual(menu.montar("video", LIDO, s, segundos=20, agora=T)["sugestao"], "Gemini")

    def test_the_scenes_decide_the_length(self):
        """Asked by the person: one scene of 30 s is one shot that goes on, three places are three clips. The menu says how many sends before any."""
        import cenas
        for s in range(3, 61):
            for unico in (10, 15):
                p = cenas.partes(s, unico); self.assertEqual(sum(p), s); self.assertTrue(all(3 <= x <= unico for x in p)); self.assertTrue(all(x <= 10 for x in p[1:]))
        uma, tres = (menu.montar("video", LIDO, {}, cenas=c, agora=T) for c in ([30], [10, 10, 10]))
        for m, partes in ((uma, [[10, 10, 10]]), (tres, [[10], [10], [10]])):
            for n in ("Gemini", "Flow Omni"):
                self.assertEqual((item(m, n)["partes_s"], item(m, n)["envios_previstos"]), (partes, 3))
            self.assertEqual(item(m, "Flow Omni")["creditos"], 90); self.assertIn("48%", item(m, "Gemini")["gasta"])
        self.assertFalse(item(uma, "Google Vids")["cabe"]); self.assertEqual(item(tres, "Google Vids")["gasta"], "30 s")
        self.assertIn("na mesma cena", menu.texto(uma)); self.assertIn("um clipe por cena", menu.texto(tres)); self.assertIn("não serve aqui", menu.texto(uma))
        self.assertEqual([cenas.creditos_flow(r, s) for r, s in (("720p", 8), ("720p", 15), ("360p", 3), ("360p", 15))], [24, 60, 3, 20])

    def test_credits_are_the_last_resort(self):
        cheio = {**LIDO, "gemini": {**GEM, "current_5h": {"used_pct": 80}}}
        m = menu.montar("video", cheio, {}, agora=T)
        self.assertEqual(m["sugestao"], "Google Vids")  # still in the plan
        cheio = {**cheio}; vazio = {}; menu.ler_vids(vazio, 2, T); m = menu.montar("video", cheio, vazio, agora=T)
        self.assertEqual(m["sugestao"], "Flow Omni"); self.assertIn("gasta crédito", m["motivo"])
        self.assertEqual(menu.montar("video", {**cheio, "flow": {"credits": 12}}, vazio, agora=T)["sugestao"], "Flow Veo Lite")
        self.assertIsNone(menu.montar("video", {**cheio, "flow": {"credits": 3}}, vazio, agora=T)["sugestao"])

    def test_exact_last_frame_only_flow(self):
        m = menu.montar("video", LIDO, {}, quadro_final=True, referencias=2, agora=T)
        self.assertEqual(m["sugestao"], "Flow Omni"); self.assertFalse(item(m, "Gemini")["cabe"])

    def test_paid_overage_blocks_gemini(self):
        for v in ("ativado", ""):
            m = menu.montar("video", {**LIDO, "gemini": {**GEM, "paid_overage": v}}, {}, agora=T)
            self.assertFalse(item(m, "Gemini")["cabe"]); self.assertNotEqual(m["sugestao"], "Gemini")

    def test_nothing_read_never_breaks_and_never_suggests(self):
        for tipo in ("video", "imagem"):
            m = menu.montar(tipo, {}, {}, agora=T)
            self.assertIn("não sei o saldo", menu.texto(m))
        vazio = {}; menu.ler_vids(vazio, 0, T); self.assertIsNone(menu.montar("video", {}, vazio, agora=T)["sugestao"])

    def test_images(self):
        m = menu.montar("imagem", LIDO, {}, agora=T)
        self.assertEqual((m["sugestao"], len(m["opcoes"])), ("Flow", 3)); self.assertEqual(item(m, "Antigravity")["livre"], 67)
        self.assertEqual(menu.montar("imagem", LIDO, {}, transparente=True, agora=T)["sugestao"], "Gemini")
        cheio = {}; cotas_imagem.anotar(cheio, "nb3", "2K", 75, agora=T)
        self.assertEqual(menu.montar("imagem", LIDO, cheio, agora=T)["sugestao"], "Gemini")

    def test_antigravity_is_never_mistaken_for_the_gemini_app(self):
        igual = {**LIDO, "gemini": {**GEM, "current_5h": {"used_pct": 33}}}  # the same number in both, as in the real test
        linhas = {x: next(l for l in menu.texto(menu.montar("imagem", igual, {}, agora=T)).splitlines() if x in l) for x in ("**Gemini", "**Antigravity")}
        self.assertIn("67% da janela de 5 h e 86% da semana", linhas["**Gemini"])
        self.assertIn("99% da janela de 5 h e 67% da semana", linhas["**Antigravity"])
        self.assertIn("Cota separada do app Gemini", linhas["**Antigravity"]); self.assertRegex(linhas["**Antigravity"], r"Renova 0[23]/01 .*\(semana\)")
        solto = {**LIDO, "antigravity": {"cotas": [{"grupo": "gemini", "restante_pct": 50.0}]}}
        self.assertIn("prazo que a leitura não diz", item(menu.montar("imagem", solto, {}, agora=T), "Antigravity")["resta"])

    def test_vids_month_turns_on_pacific_time(self):
        s = {}; menu.anotar_vids(s, 8, T); menu.anotar_vids(s, 10, T)
        self.assertEqual((menu.vids(s, T)["restam"], menu.vids(s, T)["renova"]), (482, "01/01"))
        self.assertEqual(menu.vids(s, T + 6 * 86400)["restam"], 500)
        self.assertEqual(menu.vids(s, 1798790400 - 60)["restam"], 482)  # 31/12 23:59 Pacífico = 1/1 07:59 UTC, still December

    def test_vids_balance_from_the_screen_wins(self):
        s = {}; menu.anotar_vids(s, 100, T); menu.ler_vids(s, 482, T); self.assertEqual(menu.vids(s, T)["restam"], 482)
        menu.anotar_vids(s, 3, T); self.assertEqual(menu.vids(s, T)["restam"], 479)
        t = menu.texto(menu.montar("video", LIDO, s, agora=T)); self.assertIn("resta 479 de 500 s", t); self.assertIn("é da tela dele", t)
        self.assertEqual((menu.vids(s, T + 6 * 86400)["restam"], menu.vids(s, T + 6 * 86400)["lido"]), (500, None))

    def test_vids_without_reading_says_unknown(self):
        t = menu.texto(menu.montar("video", LIDO, {}, agora=T))
        self.assertIn("gasta 8 s (estimado), não sei o saldo", t); self.assertIn("Não sei quanto resta", t); self.assertNotIn("resta 500", t)

    def test_antigravity_answer_without_image_is_not_uncertain(self):
        import erros
        r = erros.explicar("O Antigravity respondeu sem criar imagem. Resposta: no tool")
        self.assertEqual((r["tipo"], r["enviado"]), ("Antigravity sem imagem", "sim")); self.assertIn("Não repita", r["o_que_fazer"])

    def test_antigravity_comes_after_what_the_plan_includes(self):
        m = menu.montar("imagem", LIDO, {}, agora=T); self.assertNotEqual(m["sugestao"], "Antigravity")
        self.assertIn("pede seu ok", item(m, "Antigravity")["aviso"])

    def test_pace_reads_ranges_only(self):
        for ok in ("Pacing: 0-1 s still, 1-3 s smoke", "style of the 1980-1990s", "shutter 1/250 s", "no times"): vv.conferir_ritmo(ok, 3)
        for ruim in ("0-2 s still, 2-6 s smoke", "de 0 a 4 segundos", "from 1 to 3.5 seconds"):
            with self.assertRaises(d.FlowError): vv.conferir_ritmo(ruim, 3)

    def test_text_fits_a_phone(self):
        for tipo in ("video", "imagem"):
            t = menu.texto(menu.montar(tipo, LIDO, {}, agora=T), "20:00")
            self.assertLess(len(t), 1100); self.assertNotIn("|", t); self.assertNotIn("—", t); self.assertIn("Responda com o número", t)
            self.assertNotRegex(t.lower(), "janela de aprovação|central")


class Casa(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.enterContext(patch.multiple(d, HOME=self.home, STATE=self.home / "state.json"))
        self.enterContext(patch.object(consent, "DB", self.home / "limites.sqlite3"))
        self.enterContext(patch.object(pastas, "SPLIT", False))
        self.enterContext(patch.object(pastas, "BASE", self.home / "out"))
        self.enterContext(patch.object(server.creations, "DB", self.home / "criacoes.sqlite3"))
        self.enterContext(patch.dict(pastas._current, name="exemplo"))
        self.janela = self.enterContext(patch("consent.subprocess.run", side_effect=AssertionError("abriu janela")))
        self.tools = {}
        class M:
            def tool(_): return lambda f: self.tools.setdefault(f.__name__, f)
        celular.register(M()); agy.register(M(), server._refine, server._with_previews)
        import vids_driver; vids_driver.register(M(), None, server._with_previews)

    async def test_tool_reads_once_and_again_after_a_send(self):
        async def run(cls, metodo, *a, **k): return FLOW if cls is server.Flow else {"gemini": GEM}
        with patch.object(server, "_run", side_effect=run) as r, patch.object(quota_readers, "antigravity", return_value=AGY) as a:
            um = await server.google_onde_criar("video"); await server.google_onde_criar("imagem"); await server.google_onde_criar("imagem")
            self.assertEqual((r.call_count, a.call_count), (2, 1)); self.assertIn("1. **Gemini (sugestão):**", um["texto"])
            menu.esquecer_leitura(); await server.google_onde_criar("video"); self.assertEqual(r.call_count, 4)
        self.assertIn("error", await server.google_onde_criar("texto")); self.assertIn("error", await server.google_onde_criar("video", 0))

    async def test_a_failed_reading_is_shown_and_not_kept(self):
        async def run(cls, *a, **k): return {"error": "Não está logado"} if cls is server.Flow else {"gemini": GEM}
        with patch.object(server, "_run", side_effect=run):
            r = await server.google_onde_criar("video")
        self.assertIn("Flow", r["falhas"]); self.assertEqual(r["sugestao"], "Gemini"); self.assertIsNone(menu.ler_leitura())

    def test_chat_mode_needs_words_about_it(self):
        ap = self.tools["google_aprovacao"]
        for ruim in ("", "sim", "pode mandar", "não desliga a janela", "deixa a janela", "quero a janela no computador"):
            self.assertIn("error", ap("chat", ruim), ruim); self.assertFalse(celular.ligado())
        for boa in ("não quero mais a janela, resolve pelo chat", "desliga essa janela", "aprovar pelo celular"):
            self.assertEqual(ap("chat", boa)["aprovacao"], "chat", boa); self.assertEqual(ap()["ligado_por"]["palavras"], boa)
            self.assertEqual(ap("janela")["aprovacao"], "janela no computador")
        ap("chat", "desliga a janela")
        consent.authorize("Gemini generate_video", {}); self.assertEqual(self.janela.call_count, 0)
        with self.assertRaisesRegex(ValueError, "Falta o ok"): consent.authorize("Flow vídeo", {}, 24, FLOW["resets_at"])

    def test_limits_from_the_chat_need_the_number(self):
        lim = self.tools["google_limite"]
        self.assertIn("error", lim("Gemini", 5, "coloca 5 por dia"))  # chat mode is off
        celular.ligar()
        for a in (("Gemini", 5, "pode aumentar"), ("Gemini", 5, "coloca 50"), ("Gemini", 5, "não coloca 5"), ("Nada", 5, "5"), ("Gemini", -1, "-1")):
            self.assertIn("error", lim(*a), a)
        self.assertEqual(lim("Gemini", 1, "só 1 por dia no Gemini")["valor"], 1)
        consent.authorize("Gemini generate_image", {})
        with self.assertRaisesRegex(ValueError, "1 de 1"): consent.authorize("Gemini generate_image", {})
        self.assertEqual(lim("creditos_chat", 200, "libera 200 créditos por dia")["valor"], 200)

    async def test_vids_plan_and_refusals_open_nothing(self):
        gera = self.tools["vids_gerar_video"]
        with patch.object(vv, "Flow", side_effect=AssertionError("abriu")):
            r = json.loads((await gera(spec=ESPEC, segundos=8))[0]); self.assertEqual((r["envios"], r["segundos"]), (0, 8)); self.assertIn("500", r["gasto_previsto"])
            for k in (dict(segundos=2), dict(segundos=16), dict(aspect="1:1"), dict(resolucao="4K"), dict(references=["nada.png"]), dict(documento="https://x.com/a")):
                r = json.loads((await gera(spec=ESPEC, **k))[0]); self.assertIn("error", r, k); self.assertEqual(r["enviado"], "não", k)
            for t in (3, 5):  # timed for 8 s: the camera would rush
                r = json.loads((await gera(spec=ESPEC, segundos=t, dry_run=False))[0]); self.assertIn(f"tem {t} s", r["error"]); self.assertEqual((r["tipo"], r["enviado"]), ("Entrada fora do permitido", "não"))
            celular.ligar(); consent.authorize("Vids generate_video", {}); self.assertEqual(self.janela.call_count, 0)  # in the plan: no window, no code
            with d._update() as s: menu.anotar_vids(s, 495)
            self.assertIn("Sem margem", json.loads((await gera(spec=ESPEC, dry_run=False))[0])["error"])

    async def test_vids_failure_after_the_click_says_sent(self):
        e = d.FlowError("O vídeo do Vids não ficou pronto em 900 s. O pedido JÁ FOI ENVIADO."); e.enviado, e.documento = True, "LINK"
        with patch.object(consent, "ask", AsyncMock()), patch.object(vv, "gerar_video", AsyncMock(side_effect=e)):
            r = json.loads((await self.tools["vids_gerar_video"](spec=ESPEC, dry_run=False))[0])
        self.assertEqual((r["enviado"], r["documento"]), ("sim", "LINK")); self.assertIn("Não gere de novo", r["o_que_fazer"])

    async def test_antigravity_plan_ok_and_file(self):
        gera, brain = self.tools["antigravity_generate_image"], self.home / "gem"
        conversa = "055a398f-db14-4c5f-abbb-1bf03f8120a7"
        def roda(cmd, **k):
            self.assertNotIn("--dangerously-skip-permissions", cmd); self.assertNotIn("subagent", cmd[2]); self.assertNotIn("GEMINI_API_KEY", k["env"])
            f = brain / "antigravity-cli/brain" / conversa; f.mkdir(parents=True); (f / "a.png").write_bytes(png())
            (Path(k["cwd"]) / "nota.txt").write_text("x")
            return Mock(stdout=json.dumps({"status": "SUCCESS", "conversation_id": conversa, "response": "ok"}), stderr="", returncode=0)
        with patch.object(agy, "CONFIG", brain), patch.object(quota_readers, "agy_path", return_value=Path("agy.exe")), \
             patch.object(quota_readers, "antigravity", return_value=AGY), patch.dict("os.environ", GEMINI_API_KEY="x"):
            self.assertIn("risco", json.loads((await gera(prompt=FOTO))[0]))
            celular.ligar()
            r = json.loads((await gera(prompt=FOTO, executar=True))[0]); self.assertEqual(r["tipo"], "Falta o ok no chat")
            celular.liberar(r["error"].split("Código ")[1][:4], "pode")
            with patch.object(agy.subprocess, "run", side_effect=roda):
                r = json.loads((await gera(prompt=FOTO, executar=True))[0])
        self.assertTrue(Path(r["files"][0]).is_file()); self.assertIn("antigravity", r["files"][0])

    async def test_antigravity_exception_only_with_the_ok_of_that_image(self):
        gera, casa, mandou = self.tools["antigravity_generate_image"], self.home / "gem2", []
        casa.mkdir(); regra = casa / "GEMINI.md"; regra.write_text("Subagentes: use só o modelo X", encoding="utf-8")
        def roda(cmd, **k):
            mandou.append(cmd[2]); (Path(k["cwd"]) / "a.png").write_bytes(png())
            return Mock(stdout="{}", stderr="", returncode=0)
        with patch.object(agy, "CONFIG", casa), patch.object(quota_readers, "agy_path", return_value=Path("agy.exe")), \
             patch.object(quota_readers, "antigravity", return_value=AGY), patch.object(agy.subprocess, "run", side_effect=roda):
            self.assertIn("exceção", json.loads((await gera(prompt=FOTO))[0])["excecao"])
            with patch("control_batch.consume", return_value=True):  # an approved list never carries the exception
                r = json.loads((await gera(prompt=FOTO, executar=True))[0]); self.assertIn("no chat", r["error"]); self.assertEqual(r["enviado"], "não")
                celular.ligar()
                r = json.loads((await gera(prompt=FOTO, executar=True))[0])
            self.assertEqual(r["tipo"], "Falta o ok no chat"); self.assertIn("exceção à regra de subagentes", r["error"]); self.assertEqual(mandou, [])
            celular.liberar(r["error"].split("Código ")[1][:4], "pode abrir a exceção")
            r = json.loads((await gera(prompt=FOTO, executar=True))[0]); self.assertIn("files", r); self.assertIn("this single request only", mandou[0])
            r = json.loads((await gera(prompt=FOTO, executar=True))[0]); self.assertEqual((r["tipo"], len(mandou)), ("Falta o ok no chat", 1))
        self.assertEqual(regra.read_text(encoding="utf-8"), "Subagentes: use só o modelo X")

    def test_antigravity_success_without_file_is_a_failure(self):
        for resposta, espera in (("done", "não gerou a imagem"), ("429 QUOTA_EXHAUSTED", "cota de imagens")):
            volta = Mock(stdout=json.dumps({"status": "SUCCESS", "conversation_id": "../../x", "response": resposta}), stderr="", returncode=0)
            with patch.object(quota_readers, "agy_path", return_value=Path("agy.exe")), patch.object(agy.subprocess, "run", return_value=volta), \
                 self.assertRaisesRegex(d.FlowError, espera):
                agy.gerar(FOTO, "1:1", None)

    def test_antigravity_reference_is_not_taken_for_the_result(self):
        foto = self.home / "f.png"; foto.write_bytes(png())
        with patch.object(quota_readers, "agy_path", return_value=Path("agy.exe")), \
             patch.object(agy.subprocess, "run", return_value=Mock(stdout="", stderr="", returncode=1)), self.assertRaises(d.FlowError):
            agy.gerar(FOTO, "1:1", [str(foto)])

    def test_antigravity_stops_when_it_could_charge(self):
        f = self.home / "antigravity-cli/settings.json"; f.parent.mkdir()
        with patch.object(agy, "CONFIG", self.home):
            self.assertIsNone(agy.cobranca())
            for txt, ok in (('{"useG1Credits": false}', True), ('{"useG1Credits": true}', False), ('{"a":{"modelProvider":"gemini"}}', False), ("{", False)):
                f.write_text(txt, encoding="utf-8"); self.assertEqual(agy.cobranca() is None, ok, txt)

    async def test_gemini_defer_returns_the_chat(self):
        o = g.Gemini(); o.defer, o._tracked = True, "https://gemini.google.com/app/abc123def456"
        o.quota = AsyncMock(return_value={"gemini": GEM}); o._video_mode = o._formato_ligado = AsyncMock(return_value=True); o._track = Mock()
        campo = AsyncMock(); campo.evaluate.side_effect = lambda _: campo.fill.await_args.args[0]
        o.page = Mock(wait_for_timeout=AsyncMock()); o.page.locator.return_value.first = campo; o.page.locator.return_value.count = AsyncMock(return_value=0)
        r = await o.generate_video("um comando")
        self.assertEqual((r["status"], r["chat_url"], r["files"]), ("pending", o._tracked, [])); campo.press.assert_awaited_once_with("Enter")


FOTO = ("Commercial product photo of a grilled picanha skewer, setting: rustic wooden table, centred composition, 50 mm lens, soft warm side lighting "
        "at 3200 K, realistic style, no text. Purpose: menu picture that makes the viewer hungry.")
ESPEC = dict(setting="rustic wooden table", lighting="warm side light at 3200 K", start="a skewer rests on a board", motion="thin smoke rises slowly",
             physics="smoke curls upward and fades", camera_move="static camera", pace="0-2 s still, 2-8 s smoke rises", end="the skewer fills the frame",
             purpose="make the viewer hungry", sound="grill sizzle, no music, no voice")

if __name__ == "__main__":
    unittest.main()
