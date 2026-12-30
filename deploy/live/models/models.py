"""A tiny local model server: /v1/embeddings (hashed bag of words, 256 numbers) and /v1/rerank (word overlap)."""
import base64, hashlib, json, math, re, struct
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SIZE = 256


def words(text):
    return re.findall(r"\w+", text.lower())


def embed(text, size):
    v = [0.0] * size
    for w in words(text):
        for part in {w, w[:4]}:
            h = hashlib.sha256(part.encode()).digest()
            v[int.from_bytes(h[:4], "big") % size] += 1 if h[4] & 1 else -1
    n = math.sqrt(sum(x * x for x in v)) or 1
    return [round(x / n, 6) for x in v] if any(v) else [1.0] + [0.0] * (size - 1)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def answer(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.answer(200, {"object": "list", "data": [{"id": "small-embed", "object": "model"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path.endswith("/embeddings"):
            texts = body.get("input") or []
            texts = [texts] if isinstance(texts, str) else texts
            vectors = [embed(t if isinstance(t, str) else json.dumps(t), body.get("dimensions") or SIZE) for t in texts]
            if body.get("encoding_format") == "base64":
                vectors = [base64.b64encode(struct.pack(f"<{len(v)}f", *v)).decode() for v in vectors]
            used = sum(len(words(str(t))) for t in texts)
            return self.answer(200, {"object": "list", "model": body.get("model"), "data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vectors)], "usage": {"prompt_tokens": used, "total_tokens": used}})
        if self.path.endswith("/rerank"):
            q = set(words(body.get("query", "")))
            docs = [d if isinstance(d, str) else d.get("text", "") for d in body.get("documents", [])]
            scored = sorted(((len(q & set(words(d))) / (len(q) or 1) + 0.0001 / (1 + i), i) for i, d in enumerate(docs)), reverse=True)
            top = body.get("top_n") or len(docs)
            return self.answer(200, {"id": "rr-1", "results": [{"index": i, "relevance_score": round(min(s, 1), 6)} for s, i in scored[:top]]})
        self.answer(404, {"error": {"message": "unknown path"}})


print("models are up")
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
