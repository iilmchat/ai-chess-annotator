"""Детерминированный OpenAI-совместимый stub для real-backend E2E (T-140).

Запуск: ``python tests/fixtures/stub_llm.py --port 8034``.
Отвечает фиксированным текстом без SAN-ходов, цифр и CJK, поэтому проходит
SAN/semantic-валидаторы и не уходит в retry.
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

#: Без SAN-подобных токенов/оценок: валидатор не найдёт «ходов».
TEXT = "Тестовый комментарий к партии без разбора конкретных ходов."
CHUNKS = ["Тестовый комментарий к партии ", "без разбора конкретных ходов."]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args: object) -> None:
        """Тихий лог: не засорять вывод CI."""

    def _json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.rstrip("/").endswith("/v1/models"):
            self._json(
                {
                    "object": "list",
                    "data": [{"id": "stub-chess", "object": "model"}],
                }
            )
            return
        self._json({"detail": "not found"}, 404)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            payload = {}
        if not self.path.rstrip("/").endswith("/v1/chat/completions"):
            self._json({"detail": "not found"}, 404)
            return

        if payload.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            for chunk in CHUNKS:
                data = {
                    "id": "stub-1",
                    "object": "chat.completion.chunk",
                    "model": "stub-chess",
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": chunk},
                            "finish_reason": None,
                        }
                    ],
                }
                self.wfile.write(
                    f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode()
                )
                self.wfile.flush()
            done = {
                "id": "stub-1",
                "object": "chat.completion.chunk",
                "model": "stub-chess",
                "choices": [
                    {"index": 0, "delta": {}, "finish_reason": "stop"}
                ],
            }
            self.wfile.write(f"data: {json.dumps(done)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return

        self._json(
            {
                "id": "stub-1",
                "object": "chat.completion",
                "model": "stub-chess",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": TEXT},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 32,
                    "completion_tokens": 8,
                    "total_tokens": 40,
                },
            }
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8034)
    args = parser.parse_args()
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
