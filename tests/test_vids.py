import unittest
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"mcp_server"))
import vids_driver as vids


class Registry:
    def tool(self):
        def decorator(func):
            setattr(self,func.__name__,func)
            return func
        return decorator


class Vids(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tools = Registry()
        vids.register(self.tools, None)
        self.doc = "a"*35

    def test_scope(self):
        link = vids.target(self.doc)
        self.assertEqual(vids.target(link+"?x=1#scene=id.demo"),link+"?scene=id.demo#scene=id.demo")
        for bad in ["", "https://example.org/videos/d/"+self.doc+"/edit",link+"#scene=bad"]:
            with self.assertRaises(ValueError):
                vids.target(bad)

    def test_bounds(self):
        box = dict(x=20,y=100,width=400,height=200)
        self.assertEqual(vids.point(box,[.5,.5]),(220,200))
        with self.assertRaises(ValueError):
            vids.point(box,[.5,1.1])

    async def test_no_browser(self):
        with patch.object(vids,"Flow") as browser:
            self.assertTrue((await self.tools.vids_criar("Teste"))["simulacao"])
            self.assertTrue((await self.tools.vids_editar(self.doc,[{"acao":"nova"}]))["simulacao"])
            self.assertTrue((await self.tools.vids_exportar(self.doc))["simulacao"])
            for plan in [[{"acao":"gerar"}],[{"acao":"gerar"},{"acao":"nova"}]]:
                with self.assertRaises(ValueError):
                    await self.tools.vids_editar(self.doc,plan,True)
            browser.assert_not_called()


if __name__ == "__main__":
    unittest.main()
