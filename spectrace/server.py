"""Local web UI. Python stdlib HTTP server, no framework, no external calls.

Routes
  GET  /                                  single-page UI
  GET  /api/demo                          demo packets available
  POST /api/check?demo=A                  check a bundled demo packet
  POST /api/check   (multipart: spec, submittal)  check uploaded PDFs
  GET  /api/runs/<id>                     report JSON
  GET  /api/runs/<id>/report.csv          CSV export
  GET  /api/runs/<id>/report.html         standalone HTML report
  GET  /api/runs/<id>/evidence?doc=spec|submittal&page=N&bbox=x0,top,x1,bottom   highlighted crop
  GET  /api/runs/<id>/pdf/spec|submittal  original PDF (open at #page=N)
"""
from __future__ import annotations

import email.parser
import email.policy
import json
import os
import re
import sys
import tempfile
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__
from .report import check, evidence_png, to_csv, to_html

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
MAX_UPLOAD = 25 * 1024 * 1024
RUN_RE = re.compile(r"^[0-9a-f]{16}$")
DEMO_PACKETS = {
    "A": "Dev packet: label/value list (unit traps: MBH, °C)",
    "B": "Held-out: gridded tables, SI units, unweighted dB",
    "C": "Held-out: brochure prose, imperial units",
    "D": "Held-out: page 2 is a scanned image",
    "E": "Held-out: two text columns",
    "F": "Held-out: multi-model selection table",
}


class Config:
    fixtures = os.environ.get("SPECTRACE_FIXTURES", os.path.join(os.path.dirname(HERE), "fixtures"))
    runs = os.environ.get("SPECTRACE_RUNS", os.path.join(os.path.dirname(HERE), "runs"))


def _multipart(body: bytes, content_type: str) -> dict[str, tuple[bytes, str]]:
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body)
    out = {}
    if not msg.is_multipart():
        return out
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name:
            fname = os.path.basename(part.get_filename() or name + ".pdf")[:120]
            out[name] = (part.get_payload(decode=True) or b"", fname)
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = f"SpecTrace/{__version__}"

    def log_message(self, fmt, *args):  # quieter, one line per request
        sys.stderr.write("%s %s\n" % (self.command, self.path.split("?")[0]))

    # ---------------------------------------------------------- helpers
    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _err(self, code: int, msg: str):
        self._json({"error": msg}, code)

    def _run_dir(self, rid: str) -> str | None:
        if not RUN_RE.match(rid):
            return None
        d = os.path.join(Config.runs, rid)
        return d if os.path.isfile(os.path.join(d, "report.json")) else None

    # ------------------------------------------------------------- GET
    def do_GET(self):
        try:
            self._get()
        except Exception as exc:  # never leak a stack trace to the browser
            traceback.print_exc()
            self._err(500, f"internal error: {type(exc).__name__}")

    do_HEAD = do_GET

    def _get(self):
        u = urlparse(self.path)
        parts = [p for p in u.path.split("/") if p]
        q = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(STATIC, "index.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if u.path == "/healthz":
            return self._json({"ok": True, "version": __version__})
        if u.path == "/api/demo":
            avail = {k: v for k, v in DEMO_PACKETS.items()
                     if os.path.isfile(os.path.join(Config.fixtures, f"submittal_{k}.pdf"))}
            return self._json({"packets": avail, "spec": "spec_rtu.pdf"})
        if len(parts) >= 3 and parts[:2] == ["api", "runs"]:
            d = self._run_dir(parts[2])
            if not d:
                return self._err(404, "run not found")
            rpt = os.path.join(d, "report.json")
            if len(parts) == 3:
                with open(rpt, "rb") as f:
                    return self._send(200, f.read(), "application/json; charset=utf-8")
            result = json.load(open(rpt))
            what = parts[3]
            if what == "report.csv":
                return self._send(200, to_csv(result).encode(), "text/csv; charset=utf-8",
                                  {"Content-Disposition": f'attachment; filename="spectrace-{parts[2]}.csv"'})
            if what == "report.html":
                body = to_html(result, os.path.join(d, "spec.pdf"), os.path.join(d, "submittal.pdf"))
                return self._send(200, body.encode(), "text/html; charset=utf-8",
                                  {"Content-Disposition": f'attachment; filename="spectrace-{parts[2]}.html"'})
            if what == "pdf" and len(parts) == 5 and parts[4] in ("spec", "submittal"):
                with open(os.path.join(d, parts[4] + ".pdf"), "rb") as f:
                    return self._send(200, f.read(), "application/pdf")
            if what == "evidence":
                doc = (q.get("doc") or [""])[0]
                if doc not in ("spec", "submittal"):
                    return self._err(400, "doc must be spec or submittal")
                try:
                    page = int((q.get("page") or ["0"])[0])
                    bbox_s = (q.get("bbox") or [""])[0]
                    bbox = tuple(float(x) for x in bbox_s.split(",")) if bbox_s else None
                    if bbox is not None and len(bbox) != 4:
                        raise ValueError
                except ValueError:
                    return self._err(400, "bad page or bbox")
                cache = os.path.join(d, f"ev_{doc}_{page}_{bbox_s.replace(',', '_')}.png")
                if not os.path.isfile(cache):
                    try:
                        png = evidence_png(os.path.join(d, doc + ".pdf"), page, bbox)
                    except ValueError as exc:
                        return self._err(400, str(exc))
                    with open(cache, "wb") as f:
                        f.write(png)
                with open(cache, "rb") as f:
                    return self._send(200, f.read(), "image/png")
        return self._err(404, "not found")

    # ------------------------------------------------------------ POST
    def do_POST(self):
        try:
            self._post()
        except Exception as exc:
            traceback.print_exc()
            self._err(500, f"internal error: {type(exc).__name__}")

    def _post(self):
        u = urlparse(self.path)
        if u.path != "/api/check":
            return self._err(404, "not found")
        q = parse_qs(u.query)
        demo = (q.get("demo") or [""])[0]
        os.makedirs(Config.runs, exist_ok=True)
        if demo:
            if demo not in DEMO_PACKETS:
                return self._err(400, "unknown demo packet")
            spec = os.path.join(Config.fixtures, "spec_rtu.pdf")
            sub = os.path.join(Config.fixtures, f"submittal_{demo}.pdf")
            if not (os.path.isfile(spec) and os.path.isfile(sub)):
                return self._err(404, "demo fixtures not found; run: python -m spectrace fixtures")
            result = check(spec, sub, Config.runs)
            result["demo"] = demo
            return self._json(result)

        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_UPLOAD:
            return self._err(413, f"upload must be between 1 byte and {MAX_UPLOAD // (1 << 20)} MB")
        ctype = self.headers.get("Content-Type", "")
        if not ctype.startswith("multipart/form-data"):
            return self._err(400, "expected multipart/form-data with fields spec and submittal")
        fields = _multipart(self.rfile.read(length), ctype)
        (spec_b, spec_n), (sub_b, sub_n) = fields.get("spec", (b"", "")), fields.get("submittal", (b"", ""))
        for name, data in (("spec", spec_b), ("submittal", sub_b)):
            if not data.startswith(b"%PDF-"):
                return self._err(400, f"{name} is missing or not a PDF")
        with tempfile.TemporaryDirectory() as tmp:
            sp, bp = os.path.join(tmp, "spec.pdf"), os.path.join(tmp, "submittal.pdf")
            open(sp, "wb").write(spec_b)
            open(bp, "wb").write(sub_b)
            try:
                result = check(sp, bp, Config.runs, names=(spec_n, sub_n))
            except Exception as exc:
                traceback.print_exc()
                return self._err(422, f"could not read PDF ({type(exc).__name__}); it may be encrypted or damaged")
        return self._json(result)


def serve(host: str = "127.0.0.1", port: int = 8000):
    httpd = ThreadingHTTPServer((host, port), Handler)
    shown = "localhost" if host in ("0.0.0.0", "127.0.0.1") else host
    print(f"SpecTrace {__version__} on http://{shown}:{port}  (Ctrl+C to stop)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
