import json, os, sys, threading, unittest, io
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import llm_offload

SEEN = {}
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        SEEN["path"] = self.path
        SEEN["auth"] = self.headers.get("Authorization")
        SEEN["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out = json.dumps({"choices": [{"message": {"content": " OK "}}], "usage": {"prompt_tokens": 3, "completion_tokens": 1}}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass

class T(unittest.TestCase):
    def test_roundtrip_and_routing(self):
        srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        os.environ["LLM_BASE_URL"] = f"http://127.0.0.1:{srv.server_port}/v1"; os.environ["LLM_API_KEY"] = "test-key"
        log = os.path.join(os.environ.get("TMPDIR", "/tmp"), "offload_usage_test.jsonl")
        if os.path.exists(log): os.remove(log)
        os.environ["LLM_USAGE_LOG"] = log
        sys.stdin = io.StringIO("hello"); out = io.StringIO(); sys.stdout = out
        rc = llm_offload.main(["--task", "bucket", "--json"])
        sys.stdout = sys.__stdout__
        self.assertEqual(rc, 0); self.assertEqual(out.getvalue().strip(), "OK")
        self.assertEqual(SEEN["path"], "/v1/chat/completions"); self.assertEqual(SEEN["auth"], "Bearer test-key")
        self.assertEqual(SEEN["body"]["model"], "fast")
        self.assertEqual(json.loads(open(log).read())["prompt_tokens"], 3)
        srv.shutdown()

    def test_backend_down_exits_2(self):
        os.environ["LLM_BASE_URL"] = "http://127.0.0.1:9/v1"
        sys.stdin = io.StringIO("x"); sys.stderr = io.StringIO()
        rc = llm_offload.main(["--task", "extract"]); sys.stderr = sys.__stderr__
        self.assertEqual(rc, 2)

if __name__ == "__main__": unittest.main()
