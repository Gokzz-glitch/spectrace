import json
import os
import threading
import urllib.error
import urllib.request

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from spectrace import evaluate, pdftext
from spectrace.compare import compare
from spectrace.extract import extract
from spectrace.units import find_quantities, to_si, from_si, fmt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "fixtures")


def make_pdf(path, pages):
    """pages: list of list of (x, text) rows; each row on its own line."""
    c = canvas.Canvas(str(path), pagesize=letter, invariant=1)
    for rows in pages:
        y = 720
        for row in rows:
            for x, t in (row if isinstance(row, list) else [(72, row)]):
                c.setFont("Helvetica", 10)
                c.drawString(x, y, t)
            y -= 16
        c.showPage()
    c.save()
    return str(path)


SPEC_ROWS = [
    "2.2 PERFORMANCE",
    "A. Total cooling capacity: not less than 35 kW at 95 °F outdoor ambient.",
    "B. Sound pressure level: not to exceed 65 dBA at 10 ft.",
    "C. Electrical characteristics: 460 V, 3 phase, 60 Hz.",
    "D. Minimum circuit ampacity: not to exceed 40 A.",
    "E. Operating weight: not to exceed 1,300 lb.",
    "F. Refrigerant: R-454B.",
    "G. Basis of design: Northwind Climate model NWC-RT10-460, or approved equal.",
    "H. Maximum ambient operating temperature: not less than 115 °F.",
]


@pytest.fixture(scope="module")
def spec(tmp_path_factory):
    p = make_pdf(tmp_path_factory.mktemp("s") / "spec.pdf", [SPEC_ROWS])
    return extract(pdftext.load(p))


def verdicts(spec, tmp_path, rows, name="sub.pdf"):
    """rows: one page of rows; a row is a string or a list of (x, text) cells."""
    doc = pdftext.load(make_pdf(tmp_path / name, [rows]))
    return {f.req.key: f for f in compare(spec, doc)}


# ------------------------------------------------------------------ units
def test_unit_conversions_are_exact_enough():
    assert abs(from_si(to_si(10, "ton"), "kW") - 35.1685) < 1e-3
    assert abs(from_si(to_si(46, "°C"), "°F") - 114.8) < 1e-9
    assert abs(from_si(to_si(250, "Pa"), "in. w.c.") - 1.0037) < 1e-3
    assert abs(from_si(to_si(1900, "L/s"), "cfm") - 4025.9) < 0.1


def test_quantity_parsing_handles_traps():
    qs = {q.unit: q.value for q in find_quantities("120,000 Btu/h, 0.6 in. w.c., 63 dB(A), 66 dB, IEER 14.2, 3-phase")}
    assert qs == {"Btu/h": 120000, "in. w.c.": 0.6, "dBA": 63, "dB": 66, "IEER": 14.2, "ph": 3}


def test_fmt_never_rounds_onto_the_limit():
    assert fmt(114.8) == "114.8" and fmt(35.0) == "35" and fmt(4025.9) == "4,025.9"


# ------------------------------------------------------------- extraction
def test_extraction_ops_and_electrical_split(spec):
    got = {r.key: (r.op, r.value, r.unit) for r in spec}
    assert got["cooling_capacity"] == (">=", 35, "kW")
    assert got["sound"] == ("<=", 65, "dBA")
    # 'Minimum circuit ampacity' must not be read as a 'minimum' comparator
    assert got["mca"] == ("<=", 40, "A")
    assert got["voltage"] == ("==", 460, "V") and got["phase"] == ("==", 3, "ph") and got["frequency"] == ("==", 60, "Hz")
    assert got["ambient_max"] == (">=", 115, "°F")
    model = next(r for r in spec if r.key == "model")
    assert model.text_value == "NWC-RT10-460" and model.allows_equal


def test_spec_citation_points_at_source_line(spec):
    r = next(r for r in spec if r.key == "sound")
    assert r.page == 1 and "65 dBA" in r.verbatim and len(r.bbox) == 4


# ---------------------------------------------------------- fail-closed
def test_unit_conversion_deviation(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Cooling capacity: 9.5 tons", "Max ambient: 46 °C"])
    assert v["cooling_capacity"].verdict == "deviates"
    assert v["ambient_max"].verdict == "deviates"      # 114.8 °F < 115 °F


def test_unweighted_db_is_never_a_pass(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Sound pressure level: 60 dB"])
    assert v["sound"].verdict == "needs_review"


def test_generic_weight_and_shipping_weight(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Shipping weight: 900 lb", "Unit weight: 1,000 lb"])
    assert v["weight"].verdict == "needs_review"
    v = verdicts(spec, tmp_path, ["Shipping weight: 900 lb"], "b.pdf")
    assert v["weight"].verdict == "missing"


def test_conflicting_values_go_to_review(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Total cooling capacity: 36 kW", "Total cooling capacity: 33 kW"])
    assert v["cooling_capacity"].verdict == "needs_review"


def test_value_before_label_in_prose_is_not_evidence(spec, tmp_path):
    # the 1,250 lb belongs to nothing; 'operating weight' has no value after it
    v = verdicts(spec, tmp_path, ["The unit ships at 1,250 lb and its operating weight is listed on page 4."])
    assert v["weight"].verdict != "meets"


def test_approved_equal_model_needs_engineer(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Model number: NWC-RT10-208"])
    assert v["model"].verdict == "needs_review"
    v = verdicts(spec, tmp_path, ["Model number: NWC-RT10-460"], "b.pdf")
    assert v["model"].verdict == "meets"


def test_refrigerant_mismatch_deviates(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Refrigerant: R-410A"])
    assert v["refrigerant"].verdict == "deviates"


def test_multi_model_row_without_match_is_review(spec, tmp_path):
    rows = [[(72, "Model"), (300, "NWC-RT08-460"), (450, "NWC-RT12-460")],
            [(72, "Sound pressure level"), (300, "62 dBA"), (450, "67 dBA")]]
    v = verdicts(spec, tmp_path, rows)
    assert v["sound"].verdict == "needs_review"


def test_multi_model_row_uses_basis_of_design_column(spec, tmp_path):
    rows = [[(72, "Model"), (300, "NWC-RT08-460"), (450, "NWC-RT10-460")],
            [(72, "Sound pressure level"), (300, "62 dBA"), (450, "67 dBA")]]
    v = verdicts(spec, tmp_path, rows)
    assert v["sound"].verdict == "deviates"


def test_scanned_page_never_passes(spec, tmp_path):
    from PIL import Image
    img = tmp_path / "scan.png"
    Image.new("L", (400, 300), 240).save(img)
    p = tmp_path / "scan.pdf"
    c = canvas.Canvas(str(p), pagesize=letter)
    c.setFont("Helvetica", 10)
    c.drawString(72, 720, "Cover page. Performance data on the next page (scanned copy).")
    c.showPage()
    c.drawImage(str(img), 0, 0, width=612, height=792)
    c.save()
    doc = pdftext.load(str(p))
    assert doc.unreadable_pages == [2]
    for f in compare(spec, doc):
        assert f.verdict == "needs_review", (f.req.key, f.verdict)


def test_empty_submittal_reports_missing(spec, tmp_path):
    v = verdicts(spec, tmp_path, ["Nothing relevant on this page at all, just a cover letter text."])
    assert all(f.verdict == "missing" for f in v.values())


# ------------------------------------------------------------- evaluation
def test_no_false_passes_on_labelled_fixtures():
    res = evaluate.run(FIX)
    for split, d in res["by_split"].items():
        assert d["spectrace"]["false_pass"] == 0, (split, d["spectrace"]["false_pass_rows"])
    held = res["all_heldout"]
    assert held["spectrace"]["citation_correct"] == 1.0
    assert held["keyword_baseline"]["false_pass"] > held["spectrace"]["false_pass"]


def test_results_are_deterministic():
    from spectrace.report import check
    a = check(os.path.join(FIX, "spec_rtu.pdf"), os.path.join(FIX, "submittal_A.pdf"))
    b = check(os.path.join(FIX, "spec_rtu.pdf"), os.path.join(FIX, "submittal_A.pdf"))
    strip = lambda r: [(f["id"], f["verdict"], f["reason"]) for f in r["findings"]]
    assert a["run_id"] == b["run_id"] and strip(a) == strip(b)


# ----------------------------------------------------------------- server
@pytest.fixture(scope="module")
def server(tmp_path_factory):
    from http.server import ThreadingHTTPServer
    from spectrace.server import Handler, Config
    Config.runs = str(tmp_path_factory.mktemp("runs"))
    Config.fixtures = FIX
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _req(url, data=None, headers=None, method=None):
    r = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.headers.get("Content-Type"), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), e.read()


def _multipart(fields):
    b = "----spectraceboundary"
    body = b""
    for name, (fname, data) in fields.items():
        body += (f"--{b}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{fname}\"\r\n"
                 f"Content-Type: application/pdf\r\n\r\n").encode() + data + b"\r\n"
    body += f"--{b}--\r\n".encode()
    return body, {"Content-Type": f"multipart/form-data; boundary={b}"}


def test_server_demo_flow(server):
    code, ctype, body = _req(server + "/")
    assert code == 200 and b"SpecTrace" in body
    code, _, body = _req(server + "/api/check?demo=A", data=b"", method="POST")
    d = json.loads(body)
    assert code == 200 and d["counts"]["deviates"] == 4 and d["cost_usd"] == 0.0
    rid = d["run_id"]
    f = d["findings"][2]
    s = f["submittal"][0]
    q = f"doc=submittal&page={s['page']}&bbox={','.join(map(str, s['bbox']))}"
    code, ctype, png = _req(f"{server}/api/runs/{rid}/evidence?{q}")
    assert code == 200 and ctype == "image/png" and png[:4] == b"\x89PNG"
    code, ctype, csvb = _req(f"{server}/api/runs/{rid}/report.csv")
    assert code == 200 and b"Heating capacity" in csvb


def test_server_upload_and_rejections(server):
    spec = open(os.path.join(FIX, "spec_rtu.pdf"), "rb").read()
    sub = open(os.path.join(FIX, "submittal_C.pdf"), "rb").read()
    body, h = _multipart({"spec": ("my spec.pdf", spec), "submittal": ("vendor.pdf", sub)})
    code, _, out = _req(server + "/api/check", data=body, headers=h, method="POST")
    d = json.loads(out)
    assert code == 200 and d["submittal"]["name"] == "vendor.pdf" and d["counts"]["deviates"] == 4
    body, h = _multipart({"spec": ("x.pdf", b"not a pdf"), "submittal": ("vendor.pdf", sub)})
    code, _, _ = _req(server + "/api/check", data=body, headers=h, method="POST")
    assert code == 400
    code, _, _ = _req(server + "/api/runs/..%2f..%2fetc/report.csv")
    assert code == 404
    code, _, _ = _req(server + "/api/check?demo=Z", data=b"", method="POST")
    assert code == 400
