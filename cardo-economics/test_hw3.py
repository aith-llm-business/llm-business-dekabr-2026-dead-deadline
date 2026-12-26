import os,tempfile,unittest
from unittest.mock import patch
import run as r
import report as a


class Pipeline(unittest.TestCase):
    def test_routing(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY":"router", "DEEPSEEK_API_KEY":"direct"},clear=True):
            for name in ("qwen","gemma","deepseek"):
                url,key = r.credentials(name)
                payload = r.json.loads(r.payload(name,r.SET["models"][name]["model"],{}))
                self.assertEqual(payload["max_tokens"],1000)
                if name=="deepseek":
                    self.assertEqual((url,key),("https://api.deepseek.com/chat/completions","direct"))
                    self.assertNotIn("provider",payload)
                else:
                    self.assertEqual((url,key),("https://openrouter.ai/api/v1/chat/completions","router"))
                    self.assertEqual(payload["provider"],{"order":["deepinfra"],"allow_fallbacks":False})

    def test_qwen(self):
        cfg=r.SET["models"]["qwen"]
        req=r.json.loads(r.payload("qwen",cfg["model"],{}))
        self.assertEqual(req["model"],"qwen/qwen3.6-27b")
        self.assertEqual(req["reasoning"],{"effort":"none"})
        self.assertEqual(req["temperature"],0)
        self.assertAlmostEqual(a.price(dict(input=1000,output=200),cfg)[0],0.00096)
        self.assertEqual(a.price(dict(input=1000,output=200,billed=0.001),cfg)[0],0.001)
        result=a.server([dict(solved=True,input=1500,output=32,total=1532,calls=1)],r.SET)
        self.assertAlmostEqual(result[3],2.15)

    def test_inputs(self):
        for split,n in [("dev",50),("test",150)]:
            data=r.examples(split)
            self.assertEqual(len(set(x["id"] for x in data)),n)
            for e in data:
                ctx,f=r.context(e["input"])
                self.assertNotIn("expected",ctx)
                self.assertTrue(r.render(e["input"],f,r.target(e,f)))

    def test_prices(self):
        self.assertAlmostEqual(a.price(dict(input=100,cached=40,output=10),dict(rates=[2,1,3]))[0],.00019)
        self.assertIsNone(a.price({},dict(rates=[1,1,1]))[0])
        self.assertEqual(a.quantile([0,10],.95),9.5)
        self.assertIsNone(a.server([dict(solved=False)],r.SET))

    @patch("run.time.sleep")
    def test_retry(self,_):
        def fake(auth,body):
            return {"choices":[{"message":{"content":"invalid"}}],"usage":{"cost":.1}}
        result=r.perform(r.examples("dev")[0],"qwen","fake",None,fake)
        self.assertFalse(result["solved"])
        self.assertEqual(a.aggregate(result,r.SET["models"]["qwen"],0)["usd"],.2)

    @patch("run.time.sleep",return_value=None)
    def test_replay(self,_):
        with tempfile.TemporaryDirectory() as tmp:
            out=r.Path(tmp)/"fixtures"
            def fake(auth,body):
                ctx=r.json.loads(body)["messages"][1]["content"]
                self.assertNotIn("expected",ctx)
                return {"choices":[{"message":{"content":'{"action":"all","field":null}'}}],
                        "usage":{"prompt_tokens":250,"completion_tokens":12,"cost":.00001}}
            with patch.object(r,"credentials",return_value=("https://example.org","test")),patch.object(r.request,"build_opener") as op,patch.object(r.sys,"argv",["run.py",str(out)]):
                op.return_value.open.return_value.__enter__.return_value.read.return_value=r.dumps(fake(None,r.dumps({"messages":[{},{"content":""}]}))).encode()
                r.main()
            config=r.json.loads((out/"config.json").read_text())
            self.assertEqual(config["models"],["qwen","gemma","deepseek"])
            self.assertEqual(len((out/"journal.jsonl").read_text().splitlines()),30)
            a.report(out)
            data=(out/"report.md").read_bytes()
            a.report(out)
            self.assertEqual(data,(out/"report.md").read_bytes())
            self.assertTrue((out/"cost.png").is_file())


class Diagnostics(unittest.TestCase):
    def test_format(self):
        plan = {"action":"values","field":None}
        self.assertEqual(r.parse_plan('```json\n'+r.dumps(plan)+'\n```'),plan)
        for msg in ("bad", "text "+r.dumps(plan), "", "{}", "[]"):
            with self.assertRaises(ValueError):
                r.parse_plan(msg)

    @patch("run.time.sleep")
    def test_throttle(self,sleep):
        import io
        from urllib.error import HTTPError
        from unittest.mock import Mock
        denied=HTTPError("",429,"",{"Retry-After":"16"},io.BytesIO(b'{}'))
        response={"choices":[{"message":{"content":'{"action":"values","field":null}'}}]}
        fake=Mock(side_effect=[denied,response])
        e=next(row for row in r.examples("dev") if row["tags"][0]=="attribute_values")
        result=r.perform(e,"qwen","mock",None,fake)
        sleep.assert_called_once_with(16)
        self.assertTrue(result["solved"])
        self.assertEqual(len(result["calls"]),2)


if __name__=="__main__":
    unittest.main()

