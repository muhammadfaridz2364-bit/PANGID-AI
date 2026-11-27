"""Server HTTP PANGID AI: router API + frontend statis."""

from __future__ import annotations

import json
import logging
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from app.api import routes
from app.core import config

log = logging.getLogger("pangid.server")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'self'"
    ),
}

# Upload dikirim sebagai base64, jadi badan JSON lebih besar dari file asli.
BODY_LIMIT_OVERRIDES = {
    "/api/documents/upload": int(config.MAX_UPLOAD_BYTES * 4 / 3) + 4096,
}


def ollama_status() -> dict:
    from app.ai import provider

    return provider.status()


class PangidHandler(BaseHTTPRequestHandler):
    server_version = "PangidAI/1.0"
    sys_version = ""
    protocol_version = "HTTP/1.0"

    def version_string(self) -> str:
        return self.server_version

    # ---------------------------------------------------------------- respons

    def end_headers(self) -> None:
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def _send_bytes(
        self,
        status: int,
        payload: bytes,
        content_type: str,
        cache: str = "no-store",
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", cache)
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _send_response(self, response: routes.Response) -> None:
        if response.stream is not None:
            self._send_stream(response)
            return
        if isinstance(response.payload, (bytes, bytearray)):
            payload = bytes(response.payload)
        else:
            payload = json.dumps(response.payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(
            response.status,
            payload,
            response.content_type,
            "no-store",
            response.headers,
        )

    def _send_stream(self, response: routes.Response) -> None:
        self.send_response(response.status)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Cache-Control", "no-store")
        for name, value in response.headers.items():
            self.send_header(name, value)
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        iterator = response.stream
        try:
            for chunk in iterator:  # type: ignore[union-attr]
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            log.info("Klien memutus koneksi streaming; jawaban parsial disimpan.")
        finally:
            close = getattr(iterator, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    log.debug("Penutupan generator streaming gagal.", exc_info=True)

    # ----------------------------------------------------------------- routing

    def do_GET(self) -> None:
        self._handle("GET")

    def do_HEAD(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def do_PATCH(self) -> None:
        self._handle("PATCH")

    def do_DELETE(self) -> None:
        self._handle("DELETE")

    def _client_ip(self) -> str:
        """IP klien sebenarnya; hormati X-Forwarded-For hanya di belakang proxy."""

        peer = self.client_address[0]
        if not config.TRUST_PROXY:
            return peer
        forwarded = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        return forwarded or peer

    def _handle(self, method: str) -> None:
        try:
            parsed = urlsplit(self.path)
            path = parsed.path or "/"

            if not path.startswith("/api/"):
                if method == "GET":
                    self._serve_static(path)
                else:
                    self._send_bytes(
                        HTTPStatus.METHOD_NOT_ALLOWED,
                        b'{"ok": false, "error": "Metode tidak diizinkan."}',
                        "application/json; charset=utf-8",
                    )
                return

            body = self._read_body(path)
            if body is None:
                return

            query = {
                key: values[0]
                for key, values in parse_qs(parsed.query, keep_blank_values=True).items()
            }
            request = routes.Request(
                method=method,
                path=path.rstrip("/") or "/",
                query=query,
                body=body,
                headers={key.lower(): value for key, value in self.headers.items()},
                client_ip=self._client_ip(),
                cookies=self._cookies(),
                local=(
                    self.client_address[0] in config.LOOPBACK_HOSTS
                    and self._client_ip() in config.LOOPBACK_HOSTS
                ),
            )
            response = routes.dispatch(request)
            self._send_response(response)
        except Exception:
            log.exception("Permintaan gagal diproses: %s %s", method, self.path)
            try:
                self._send_bytes(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    b'{"ok": false, "error": "Kesalahan internal server."}',
                    "application/json; charset=utf-8",
                )
            except OSError:
                pass

    # -------------------------------------------------------------------- body

    def _read_body(self, path: str) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}

        limit = BODY_LIMIT_OVERRIDES.get(path, config.MAX_JSON_BODY_BYTES)
        if length > limit:
            self._send_bytes(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                b'{"ok": false, "error": "Ukuran permintaan terlalu besar."}',
                "application/json; charset=utf-8",
            )
            self.close_connection = True
            return None

        raw = self.rfile.read(length)
        content_type = (self.headers.get("Content-Type") or "").lower()
        if "json" not in content_type:
            self._send_bytes(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                b'{"ok": false, "error": "Gunakan Content-Type application/json."}',
                "application/json; charset=utf-8",
            )
            return None
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send_bytes(
                HTTPStatus.BAD_REQUEST,
                b'{"ok": false, "error": "Body JSON tidak valid."}',
                "application/json; charset=utf-8",
            )
            return None
        if not isinstance(data, dict):
            self._send_bytes(
                HTTPStatus.BAD_REQUEST,
                b'{"ok": false, "error": "Body harus berupa objek JSON."}',
                "application/json; charset=utf-8",
            )
            return None
        return data

    def _cookies(self) -> dict[str, str]:
        jar: dict[str, str] = {}
        for chunk in (self.headers.get("Cookie") or "").split(";"):
            if "=" in chunk:
                name, _, value = chunk.partition("=")
                jar[name.strip()] = value.strip()
        return jar

    # ------------------------------------------------------------------ statis

    def _serve_static(self, raw_path: str) -> None:
        relative = unquote(raw_path).lstrip("/") or "index.html"
        if "\x00" in relative:
            self._send_bytes(
                HTTPStatus.BAD_REQUEST,
                b'{"ok": false, "error": "Path tidak valid."}',
                "application/json; charset=utf-8",
            )
            return

        root = config.FRONTEND_DIR.resolve()
        try:
            target = (root / relative).resolve()
            target.relative_to(root)
        except (OSError, ValueError):
            target = None

        if target is None or not target.is_file():
            self._send_bytes(
                HTTPStatus.NOT_FOUND,
                b'{"ok": false, "error": "Tidak ditemukan."}',
                "application/json; charset=utf-8",
            )
            return

        try:
            payload = target.read_bytes()
        except OSError:
            log.exception("Gagal membaca aset frontend: %s", target)
            self._send_bytes(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                b'{"ok": false, "error": "Aset tidak dapat dibaca."}',
                "application/json; charset=utf-8",
            )
            return

        suffix = target.suffix.lower()
        content_type = CONTENT_TYPES.get(suffix, "application/octet-stream")
        cache = "no-store" if suffix == ".html" else "no-cache"
        self._send_bytes(HTTPStatus.OK, payload, content_type, cache)

    def log_message(self, fmt: str, *args) -> None:
        logging.getLogger("pangid.http").info(
            "%s %s", self.address_string(), fmt % args
        )


class PangidHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(host: str | None = None, port: int | None = None) -> PangidHTTPServer:
    bind_host = host or config.resolve_host(False)
    bind_port = config.PORT if port is None else port
    return PangidHTTPServer((bind_host, bind_port), PangidHandler)


def graceful_stop(server: PangidHTTPServer | None, timeout: float = 5.0) -> None:
    if server is None:
        return

    from app.system import metrics

    metrics.cancel_all()

    finished = threading.Event()

    def _shutdown() -> None:
        try:
            server.shutdown()
        finally:
            finished.set()

    worker = threading.Thread(target=_shutdown, name="pangid-shutdown", daemon=True)
    worker.start()
    if not finished.wait(timeout):
        log.warning("Server tidak berhenti dalam %.1f detik; menutup paksa.", timeout)

    try:
        server.server_close()
    except OSError:
        log.warning("Penutupan socket server gagal.", exc_info=True)
