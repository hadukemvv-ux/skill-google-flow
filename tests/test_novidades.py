"""Novidades de dezembro/2026. Sem navegador, sem rede e sem cota."""
import json, os, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp_server"))
import consent, cotas_imagem as cotas, erros, estilos, flow_driver as d, gemini_driver as g, google_catalog, pastas, router, server, telas
from PIL import Image


class Cotas(unittest.TestCase):
    def test_old_windows_do_not_move_the_current_one(self):
        s = {}
        for h in (0, 20, 30, 44, 50):
            cotas.anotar(s, "nb3", "1K", agora=h * 3600)
        self.assertEqual(cotas.resumo(s, 50 * 3600)["nano_banana_3"]["geradas_pelo_mcp"], 3)

    def test_window_starts_at_first_image(self):
        s, t = {}, 1_800_000_000
        cotas.anotar(s, "nb3", "1K", agora=t)
        cotas.anotar(s, "nb3", "2K", agora=t + 80000)
        r = cotas.resumo(s, t + 80001)["nano_banana_3"]
        self.assertEqual((r["restam_1k"], r["restam_2k"]), (147, 73))
        self.assertEqual(cotas.resumo(s, t + 86400)["nano_banana_3"]["restam_1k"], 150)

    def test_separate_pool_and_plan(self):
        s = {}
        cotas.anotar(s, "nb2.1", "1K", 3); cotas.anotar(s, "nb2lite", "1K")
        self.assertEqual(cotas.resumo(s)["nano_banana_3"]["restam_1k"], 150)
        with patch.dict(os.environ, GOOGLE_FLOW_MCP_PLANO="gratis"):
            self.assertEqual(cotas.resumo(s)["nano_banana_3"]["restam_2k"], 0)

    def test_suggestion_never_authorizes(self):
        use = lambda a, b: {"current_5h": {"used_pct": a}, "weekly": {"used_pct": b}}
        cheio = {}
        cotas.anotar(cheio, "nb3", "2K", 75)
        for state, gem, want in (({}, use(1, 1), "Flow"), (cheio, use(1, 1), "Gemini"), (cheio, use(90, 1), "Nenhum"),
                                 (cheio, {}, "Nenhum"), ({}, {}, "Flow")):
            r = cotas.sugerir(cotas.resumo(state), gem)
            self.assertEqual(r["sugestao"], want); self.assertFalse(r["autorizado"])


class Home(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, GOOGLE_FLOW_MCP_HOME=str(self.home / "h")))
        self.enterContext(patch.multiple(d, HOME=self.home, STATE=self.home / "state.json"))
        self.enterContext(patch.object(pastas, "SPLIT", False))
        self.enterContext(patch.object(pastas, "BASE", self.home / "out"))
        self.enterContext(patch.dict(pastas._current, name="exemplo"))
        self.ref = self.home / "ref.png"; Image.new("RGB", (20, 20), "red").save(self.ref)

    def test_style_round_trip(self):
        estilos.salvar("@Marca Um", ["verde #00D395"], ["Inter"], "fundo escuro", [str(self.ref)])
        self.ref.unlink()  # the style keeps its own copy
        texto, refs = estilos.aplicar("A poster.", "marca-um", ["foto.jpg"])
        self.assertIn("#00D395", texto); self.assertIn("last 1 attached", texto)
        self.assertEqual(refs[0], "foto.jpg"); self.assertTrue(Path(refs[1]).is_file())
        for bad in (dict(cores=["verde"]), dict(referencias=["nada.png"]), {}):
            with self.assertRaises(ValueError): estilos.salvar("x", **bad)
        with self.assertRaises(ValueError): estilos.aplicar("A", "outro")
        self.assertIn("Inter", texto); self.assertNotIn("Inter", estilos.aplicar("A poster. No text.", "marca-um")[0])

    def test_broken_style_file_is_not_overwritten(self):
        f = estilos._file(); f.parent.mkdir(parents=True); f.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError): estilos.salvar("x", ["#000000"])
        self.assertEqual(f.read_text(encoding="utf-8"), "{")

    def test_real_transparency(self):
        clear, solid = self.home / "a.png", self.home / "b.png"
        im = Image.new("RGBA", (20, 20), (255, 0, 0, 255)); im.save(solid)
        im.putpixel((0, 0), (0, 0, 0, 0)); im.save(clear)
        self.assertTrue(g.Gemini._check_alpha({"files": [str(clear)]})["transparencia_real"])
        r = g.Gemini._check_alpha({"files": [str(clear), str(solid)]})
        self.assertFalse(r["transparencia_real"]); self.assertIn("b.png", r["conferir"]); self.assertNotIn("a.png", r["conferir"])
        cortada = self.home / "d.png"; cortada.write_bytes(clear.read_bytes()[:40])
        r = g.Gemini._check_alpha({"files": [str(clear), str(cortada)]})
        self.assertEqual(len(r["files"]), 2); self.assertIn("d.png", r["conferir"])
        vazia = self.home / "c.png"; Image.new("RGBA", (20, 20), (0, 0, 0, 0)).save(vazia)
        self.assertFalse(g.Gemini._check_alpha({"files": [str(vazia)]})["transparencia_real"])

    def test_keep_without_reference(self):
        import prompt_refiner as r
        from test_refiner import IMAGE
        sem = r.build({**IMAGE, "keep": "the same green palette"}, "image")
        self.assertIn("Always keep: the same green palette", sem); self.assertNotIn("reference", sem)
        self.assertIn("Keep exactly as in the reference", r.build({**IMAGE, "keep": "the logo"}, "image", anchored=True))

    async def test_partial_batch_is_returned_not_resent(self):
        o = g.Gemini(); o.page = MagicMock(); o.page.wait_for_timeout = AsyncMock()
        o.page.evaluate = AsyncMock(return_value=["a", "b"]); o._track = MagicMock()
        answers = MagicMock(); answers.count = AsyncMock(return_value=1)
        self.assertEqual(await o._wait_images(answers, 0, 4, time.monotonic() + 60, "x"), ["a", "b"])
        self.assertEqual(o.page.wait_for_timeout.await_count, 21)
        self.assertEqual(await o._wait_images(answers, 0, 2, time.monotonic() + 60, "x"), ["a", "b"])

    async def test_lost_image_keeps_chat_pending(self):
        import io
        b = io.BytesIO(); Image.new("RGB", (9, 9)).save(b, "PNG")
        o = g.Gemini(); o.page = MagicMock(url="https://gemini.google.com/app/abc123def456"); o._tracked = o.page.url
        g._set_pending(o.page.url, {"chat_url": o.page.url, "at": time.time()})
        o._menu_download = AsyncMock(return_value=None)
        o._fetch = AsyncMock(side_effect=[b.getvalue(), None])
        r = await o._save_images(["1", "2"], "pizza")
        self.assertEqual(len(r["files"]), 1); self.assertIn("gemini_recuperar", r["aviso"]); self.assertTrue(g.pending())
        o._fetch = AsyncMock(return_value=b.getvalue())
        self.assertEqual(len(set((await o._save_images(["1", "2"], "pizza"))["files"])), 2); self.assertFalse(g.pending())

    async def test_recovery_knows_what_was_asked(self):
        import io
        b = io.BytesIO(); Image.new("RGB", (9, 9)).save(b, "PNG")
        url = "https://gemini.google.com/app/abc123def456"
        o = g.Gemini(); o.page = MagicMock(url=url); o.page.goto = AsyncMock(); o.page.wait_for_timeout = AsyncMock()
        o._wanted = (3, True); o._track("capivara", "imagem"); o._tracked = None
        o.page.evaluate = AsyncMock(side_effect=lambda js: {"kind": "imagem", "src": "a"} if js == g.JS_MEDIA else ["a", "b"])
        o._fetch = AsyncMock(return_value=b.getvalue())
        r = await o.recover_media(url)
        self.assertEqual((len(r["files"]), r["faltam"], r["transparencia_real"]), (2, 1, False))
        self.assertIn("Pedidas 3", r["conferir"]); self.assertTrue(g.pending())

    async def test_bad_input_never_opens_anything(self):
        prompt = ("Commercial photo of a pizza on a wooden table in a dark kitchen, centred composition, 50 mm lens, "
                  "warm side lighting at 3200 K, realistic style, no text.")
        with patch.object(server, "_run", side_effect=AssertionError):
            for call in (server.gemini_generate_image(prompt, executar=True, quantidade=11),
                         server.gemini_generate_image(prompt, executar=True, estilo="nao-existe"),
                         server.flow_generate_image(prompt, executar=True, modelo="pro"),
                         server.flow_generate_image(prompt, executar=True, estilo="nao-existe")):
                self.assertIn("error", (await call)[0])
            self.assertIn("error", await server.google_conferir_tela("https://exemplo.com"))

    async def test_screen_check_needs_no_approval(self):
        cm = MagicMock(); cm.return_value.__aenter__ = AsyncMock(return_value=MagicMock(inspect_ui=AsyncMock(return_value={"envios": 0})))
        cm.return_value.__aexit__ = AsyncMock(return_value=None); cm.__name__ = "Gemini"
        with patch.object(server, "Gemini", cm), patch.object(consent, "ask", side_effect=AssertionError):
            self.assertEqual((await server.google_conferir_tela())["envios"], 0)


class Names(Home):
    def test_same_instant_never_overwrites(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as t:
            paths = list(t.map(lambda i: pastas.guardar(self.home, "foto", "png", bytes([i])), range(40)))
        self.assertEqual(len(set(paths)), 40)
        self.assertEqual({p.read_bytes() for p in paths}, {bytes([i]) for i in range(40)})
        self.assertEqual(pastas.livre(self.home / "foto.png").name, "foto-41.png")

    async def test_flow_downloads_in_the_same_second(self):
        o = d.Flow(); r = MagicMock(ok=True); r.body = AsyncMock(side_effect=[b"a", b"b"])
        o.ctx = MagicMock(); o.ctx.request.get = AsyncMock(return_value=r)
        with patch.object(d.time, "strftime", return_value="20261224-120000"):
            a, b = [(await o._download(["https://x/y"], "pizza", "jpg"))[0] for _ in range(2)]
        self.assertNotEqual(a, b); self.assertEqual((Path(a).read_bytes(), Path(b).read_bytes()), (b"a", b"b"))


class Plans(Home):
    PROMPT = ("Commercial photo of a pizza on a wooden table in a dark kitchen, centred composition, 50 mm lens, "
              "warm side lighting at 3200 K, realistic style, no text. Purpose: menu picture that makes the viewer hungry.")

    async def test_simulation_shows_the_final_command_and_opens_nothing(self):
        estilos.salvar("marca", ["verde #00D395"], referencias=[str(self.ref)])
        with patch.object(server, "_run", side_effect=AssertionError):
            for call in (server.flow_generate_image(self.PROMPT, estilo="marca", references=[str(self.ref)]),
                         server.gemini_generate_image(self.PROMPT, estilo="marca", quantidade=4),
                         server.flow_zoom_out(str(self.ref)),
                         server.flow_edit_image(file=str(self.ref), instruction="Change the napkin to #1A73E8. Keep the food identical.")):
                r = json.loads((await call)[0])
                self.assertTrue(r["plano"]); self.assertEqual(r["envios"], 0); self.assertTrue(r["comando_final"])
            r = json.loads((await server.flow_generate_image(self.PROMPT, estilo="marca"))[0])
            self.assertIn("#00D395", r["comando_final"]); self.assertEqual(len(r["referencias"]), 1)

    async def test_bad_plan_is_refused_early(self):
        with patch.object(server, "_run", side_effect=AssertionError):
            for call, tipo in ((server.flow_generate_image(self.PROMPT, references=["nada.jpg"]), "Arquivo não encontrado"),
                               (server.flow_generate_image("uma pizza"), "Comando vago"),
                               (server.flow_generate_image(self.PROMPT, aspect="7:3"), "Entrada fora do permitido"),
                               (server.flow_generate_image(self.PROMPT, count=3), "Entrada fora do permitido"),
                               (server.flow_edit_image(marks=[{"x": 40, "y": 0.2, "comment": "make this napkin dark blue"}]), "Entrada fora do permitido"),
                               (server.flow_edit_image(), "Entrada fora do permitido")):
                r = json.loads((await call)[0])
                self.assertEqual((r["tipo"], r["enviado"]), (tipo, "não"), r["error"])

    async def test_missing_photo_never_reaches_the_approval_window(self):
        with patch.object(consent, "ask", side_effect=AssertionError), patch.object(d.Flow, "__aenter__", side_effect=AssertionError):
            r = await server._run(server.Flow, "frames_video", "x", "nada.jpg", None, budget={"id": "a", "limit": 30})
            self.assertEqual(r["tipo"], "Arquivo não encontrado")

    async def test_refused_window_is_not_an_unexpected_failure(self):
        with patch.object(consent, "ask", side_effect=ValueError("O prazo de 10 minutos para aprovar acabou. Nada enviado, nada gasto.")):
            r = await server._run(server.Gemini, "generate_image", "x")
        self.assertEqual((r["tipo"], r["enviado"]), ("Aprovação vencida ou fechada", "não"))


    async def test_failure_after_the_click_is_never_reported_as_not_sent(self):
        async def boom(self, *a, **k):
            self.enviado = k.get("aspect") == "sent"
            raise RuntimeError("Timeout 30000ms exceeded")
        async def enter(self): return self
        async def leave(self, *a): return None
        with patch.object(consent, "ask", AsyncMock()), patch.object(g.Gemini, "__aenter__", enter), patch.object(g.Gemini, "__aexit__", leave), \
                patch.object(g.Gemini, "generate_image", boom):
            self.assertEqual((await server._run(server.Gemini, "generate_image", "x", aspect="1:1"))["enviado"], "não")
            self.assertEqual((await server._run(server.Gemini, "generate_image", "x", aspect="sent"))["enviado"], "incerto")


class Errors(unittest.TestCase):
    def test_messages_from_the_code(self):
        for msg, tipo, enviado in (
                ("A mídia apareceu no Gemini, mas não consegui baixar. O pedido JÁ FOI ENVIADO. Não gere de novo", "Enviado e não baixado", "sim"),
                ("O vídeo foi pedido (créditos: 24) mas não ficou pronto em 420s.", "Ainda em produção", "sim"),
                ("Teto insuficiente em Gemini", "Teto local atingido", "não"),
                ("Este vídeo custaria 42 créditos, acima do teto de 30. Abortei.", "Teto local atingido", "não"),
                ("Não está logado no Google neste perfil: rode a ferramenta de login.", "Sem login", "não"),
                ("O Flow não mostrou o seletor de modelo de imagem. Nada enviado.", "Botão mudou no site", "não"),
                ("Não reconheci imagem na resposta do Gemini. O pedido pode ter sido enviado.", "Recusa do serviço", "incerto"),
                ("Saldo ou ciclo mudou. Reserva mantida.", "Franquia ou cota no fim", "incerto"),
                ("algo novo", "Falha sem classificação", "incerto"), ("algo novo. Nada enviado.", "Falha sem classificação", "não")):
            r = erros.explicar(msg)
            self.assertEqual((r["tipo"], r["enviado"]), (tipo, enviado), msg); self.assertTrue(r["o_que_fazer"])

    def test_every_message_in_the_drivers_is_classified(self):
        """A new message must get an instruction, so an agent never has to guess whether to resend."""
        import re
        root, loose = Path(server.__file__).parent, []
        for name in ("flow_driver.py", "gemini_driver.py", "muse_driver.py"):
            for m in re.finditer(r'raise FlowError\(\s*f?"((?:[^"\\]|\\.)*)"', (root / name).read_text(encoding="utf-8")):
                text = re.sub(r"\{[^}]*\}", "8", m.group(1))
                if erros.explicar(text)["tipo"] == erros.PADRAO[0]:
                    loose.append(text)
        self.assertEqual("\n".join(loose), "")

    def test_the_click_beats_the_wording(self):
        login = "Não está logado no Flow neste perfil: rode a ferramenta de login."
        self.assertEqual(erros.explicar(login, False)["enviado"], "não")
        after = erros.explicar(login, True)
        self.assertEqual(after["enviado"], "sim"); self.assertIn("flow_queue", after["o_que_fazer"])
        self.assertEqual(erros.explicar("Timeout", False)["enviado"], "não"); self.assertEqual(erros.explicar("Timeout", True)["enviado"], "incerto")

    def test_downloading_never_says_not_sent(self):
        for msg in ("Não achei o player do vídeo na página do item.", "Timeout",
                    "Não está logado no Flow neste perfil: rode a ferramenta de login."):
            r = erros.explicar(msg, False, erros.SIM)
            self.assertEqual(r["enviado"], "sim", msg); self.assertIn("Não gere de novo", r["o_que_fazer"])
        self.assertEqual(erros.explicar("Timeout", False, erros.INCERTO)["enviado"], "incerto")

    def test_server_marks_downloads(self):
        import asyncio
        class Quebra:
            def __init__(self): self.enviado = False
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def collect_video(self, item): raise RuntimeError("x")
            async def download_pending(self): raise server.FlowError("Este chat ainda não mostra imagem nem vídeo")
        self.assertEqual(asyncio.run(server._run(Quebra, "collect_video", "id"))["enviado"], "sim")
        self.assertEqual(asyncio.run(server._run(Quebra, "download_pending"))["enviado"], "incerto")

    def test_a_failure_after_the_send_carries_the_item(self):
        import asyncio
        class Quebra:
            enviado, item_enviado = True, "abc"
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def collect_video(self, item): raise server.FlowError("Não achei o player do vídeo na página do item.")
        r = asyncio.run(server._run(Quebra, "collect_video", "abc"))
        self.assertEqual((r["item_id"], r["enviado"]), ("abc", "sim"))

    def test_guide_is_current(self):
        doc = Path(__file__).resolve().parents[1] / "skills/google-flow/references/ERROS.md"
        self.assertEqual(doc.read_text(encoding="utf-8"), erros.guia())


class Screens(unittest.TestCase):
    FLOW = ["button: Página inicial", "button: Mais opções para o projeto", "button: Conta Google: Fulana de Tal (fulana@exemplo.com), Subscrição",
            "button: Gato segurando lâmpada", "button: ref_150622_1_foto_secreta.jpg", "textbox: O que quer criar?", "button: Acionador de definições",
            "radio: image Imagem", "radio: videocam Vídeo", "button: Formato: 16:9", "button: Selecionar a família do modelo", "radio: 1K", "radio: 2K",
            "radio: x1", "radio: x4", "button: Iniciar geração", "button: Transferir"]

    def test_nothing_private_gets_through(self):
        r = telas.limpar("flow", self.FLOW); text = json.dumps(r, ensure_ascii=False)
        for word in ("Fulana", "@", "Gato", "secreta", ".jpg", "projeto"):
            self.assertNotIn(word, text)
        self.assertEqual((r["pronta"], r["faltando"], r["nomes_ocultados"]), (True, [], 4))
        r = telas.limpar("gemini_estilos", ["button: Editar nome do estilo: Lançamento sigiloso", "button: Editar cores"])
        self.assertNotIn("sigiloso", json.dumps(r, ensure_ascii=False)); self.assertIn("fontes", r["faltando"])
        r = telas.limpar("gemini_imagens", ["button: Mais opções para Dúvida de saúde", "button: Design"])
        self.assertNotIn("saúde", json.dumps(r, ensure_ascii=False)); self.assertFalse(r["pronta"])

    def test_resolution_depends_on_the_model(self):
        sem = [c for c in self.FLOW if c not in ("radio: 1K", "radio: 2K")]
        r = telas.limpar("flow", sem, "Nano Banana 2.1\narrow_drop_down")
        self.assertEqual((r["modelo_na_tela"], r["faltando"]), ("Nano Banana 2.1", [])); self.assertIn("Nano Banana 3", r["aviso"])
        self.assertEqual(telas.limpar("flow", sem, "Nano Banana 3")["faltando"], ["1K", "2K"])
        self.assertIn("radio: Alta 4K", telas.limpar("flow", self.FLOW + ["radio: Alta 4K"])["outros_botoes"])

    def test_missing_model_picker_is_reported(self):
        self.assertEqual(telas.limpar("flow", [c for c in self.FLOW if "modelo" not in c])["faltando"], ["modelo"])


class Resolution(unittest.IsolatedAsyncioTestCase):
    async def pick(self, resolution, shown=True, checked="true"):
        opt = MagicMock(); opt.count = AsyncMock(return_value=int(shown)); opt.click = AsyncMock()
        opt.wait_for = AsyncMock(side_effect=None if shown else TimeoutError()); opt.get_attribute = AsyncMock(return_value=checked)
        groups = MagicMock(); groups.get_by_role.return_value.first = opt
        f = d.Flow(); f.page = MagicMock(); f.page.wait_for_timeout = AsyncMock(); f.page.keyboard.press = AsyncMock()
        await f._pick_image_resolution(groups, resolution)
        return f.sem_resolucao, opt.click.await_count

    async def test_missing_2k_stops_before_sending(self):
        self.assertEqual(await self.pick("2K"), (False, 1))
        for kw in ({"shown": False}, {"checked": "false"}):
            with self.assertRaises(d.FlowError) as e:
                await self.pick("2K", **kw)
            r = erros.explicar(str(e.exception)); self.assertEqual((r["tipo"], r["enviado"]), ("Botão mudou no site", "não"))
        self.assertEqual(await self.pick("1K", shown=False), (True, 0))

    async def test_only_nano_banana_3(self):
        async def run(texts, options=1):
            picker = MagicMock(); picker.wait_for = AsyncMock(side_effect=None if texts else TimeoutError())
            picker.inner_text = AsyncMock(side_effect=texts); picker.click = AsyncMock()
            f = d.Flow(); f.page = MagicMock(); f.page.wait_for_timeout = AsyncMock(); f.page.keyboard.press = AsyncMock()
            f.page.locator.return_value.filter.return_value.filter.return_value.first = picker
            item = f.page.get_by_role.return_value.or_.return_value; item.count = AsyncMock(return_value=options); item.first.click = AsyncMock()
            await f._pick_image_model("nb3")
            return item.first.click.await_count
        self.assertEqual(await run(["Nano Banana 3"]), 0)
        self.assertEqual(await run(["Nano Banana 2.1", "Nano Banana 3"]), 1)
        for texts, options in (([], 1), (["Nano Banana 2.1"], 0), (["Nano Banana 2.1", "Nano Banana 2.1"], 1)):
            with self.assertRaises(d.FlowError) as e:
                await run(texts, options)
            self.assertIn("Nada enviado", str(e.exception))


class Text(unittest.TestCase):
    def test_model_names(self):
        for text, keys in (("Nano Banana 3arrow_drop_down", ["nb3"]), ("Nano Banana 2.1", []), ("🍌 Nano Banana 2 Lite", [])):
            self.assertEqual([k for k, rx in d.IMAGE_MODELS.items() if rx.search(text)], keys)
        self.assertFalse(d.IMAGE_MODELS["nb3"].search("Nano Banana 3.1"))
        self.assertEqual(set(d.IMAGE_MODELS), set(cotas.MODELOS))

    def test_request_line(self):
        self.assertEqual(g.image_request("x", "1:1"), "Generate an image (1:1 aspect ratio): x")
        self.assertIn("4 separate images", g.image_request("x", "1:1", 4)); self.assertIn("alpha", g.image_request("x", "1:1", 1, True))

    def test_continuous_approval_does_not_grow(self):
        one, ten = ({"parametros": {"quantidade": n}} for n in (1, 10))
        self.assertNotEqual(consent.approval_key("Gemini", one, 0, None), consent.approval_key("Gemini", ten, 0, None))

    def test_router_and_catalog(self):
        self.assertEqual(router.route("logo com fundo transparente")["tool"], "gemini")
        self.assertEqual(router.route("foto de prato no Nano Banana")["tool"], "flow")
        tools = {}
        reg = MagicMock(); reg.tool.return_value = lambda f: tools.setdefault(f.__name__, f)
        google_catalog.register(reg)
        only = tools["google_recursos"]("novidades")
        self.assertIn("Nano Banana 3", only["novidades"]); self.assertNotIn("cli", only); self.assertNotIn("labs", only)


if __name__ == "__main__":
    unittest.main()
