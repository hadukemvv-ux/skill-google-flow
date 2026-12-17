import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"mcp_server"))
import quota_readers as q


class QuotaTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(q.number("14.4K"),14400)
        self.assertEqual(q.number("1,5K"),1500)
        self.assertIn("sem capacidade",q.rate("0 / 0"))
        self.assertIn("sem barra",q.rate("0 / Ilimitado"))
        self.assertIn("acima",q.rate("23 / 10"))
        self.assertIn("50.00%",q.rate("5 / 10"))
        self.assertIsNone(q.number("1.000"))
        self.assertEqual(q.rate("n/a / 5"),"sem leitura")

    def test_table(self):
        headers=["Status","Modelo","Categoria","RPM","TPM","RPD","Gráficos"]
        rows=[["c","Gemini 4 Hydrogen","texto","1 / 2","12 / 10K","2 / 20","chart"],["separator"]]
        selected=q.decode_table(headers,rows,"gemini-4-hydrogen")
        self.assertEqual(len(selected),1)
        self.assertIn("10.00%",selected[0]["pico_rpd"])
        self.assertFalse(q.decode_table(headers,rows,"omni"))

    def test_usage(self):
        row={"window":"weekly","reset_time":"1970-01-01T00:00:00Z"}
        data={"status":"SUCCESS","num_turns":0,"usage":{"total_tokens":0},
              "command":{"name":"usage","data":{"groups":[{"name":"Gemini","buckets":[row]}]}}}
        self.assertEqual(q.parse_usage(data)["cotas"][0]["restante"],"desconhecido")
        row["remaining_fraction"]=0.7250
        self.assertIn("72.50%",q.parse_usage(data)["cotas"][0]["restante"])
        self.assertIsNone(q.parse_usage(data)["cotas"][0]["renova_utc"])
        data["num_turns"]=1
        with self.assertRaises(ValueError):
            q.parse_usage(data)

    def test_no_fallback(self):
        with patch.object(q,"agy_path",return_value=Path("agy.exe")),patch.object(q.subprocess,"run") as run:
            run.return_value.stdout="1.0.0"
            with self.assertRaises(ValueError):
                q.antigravity()
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1],"--version")
