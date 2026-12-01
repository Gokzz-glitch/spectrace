#!/usr/bin/env python3
"""Generate the synthetic demo/evaluation document pack.

Everything here is invented: company "Northwind Climate", models, values.
No real project, vendor or specification text is used.

  spec_rtu.pdf       specification section, packaged rooftop unit
  submittal_A.pdf    dev packet     layout 1: label/value list
  submittal_B.pdf    held-out       layout 2: gridded tables, metric units
  submittal_C.pdf    held-out       layout 3: brochure prose, imperial units
  submittal_D.pdf    held-out       layout 4: page 2 is a scan (image only)
  submittal_E.pdf    final unseen   layout 5: two text columns, "Label: value"
  submittal_F.pdf    final unseen   layout 6: multi-model selection table
"""
from __future__ import annotations

import io
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "fixtures")
W, H = letter
BANNER = "SYNTHETIC DEMO DOCUMENT - invented data, not a real project or product"


def new(path):
    c = canvas.Canvas(path, pagesize=letter, invariant=1)
    c.setTitle(os.path.basename(path))
    c.setAuthor("SpecTrace fixture generator")
    return c


def banner(c, page_label):
    c.setFont("Helvetica-Oblique", 7)
    c.setFillColor(colors.grey)
    c.drawString(0.75 * inch, 0.5 * inch, BANNER)
    c.drawRightString(W - 0.75 * inch, 0.5 * inch, page_label)
    c.setFillColor(colors.black)


def lines(c, x, y, rows, font="Helvetica", size=10, lead=15):
    for r in rows:
        if isinstance(r, tuple):
            f, s, t = r
            c.setFont(f, s)
            c.drawString(x, y, t)
            y -= s + 6
        elif r == "":
            y -= lead * 0.7
        else:
            c.setFont(font, size)
            c.drawString(x, y, r)
            y -= lead
    return y


# --------------------------------------------------------------------- spec
def spec(path):
    c = new(path)
    x, y = 0.9 * inch, H - 0.9 * inch
    y = lines(c, x, y, [
        ("Helvetica-Bold", 13, "SECTION 23 74 13"),
        ("Helvetica-Bold", 12, "PACKAGED ROOFTOP AIR-CONDITIONING UNITS"),
        "",
        ("Helvetica-Bold", 10, "PART 1 GENERAL"),
        "1.1 SUMMARY",
        "A. This Section includes one packaged rooftop unit (RTU-1) serving the demo clinic.",
        "B. Submit product data showing rated capacities, electrical data and dimensions.",
        "C. Submittals shall state values in consistent units. Rating conditions per AHRI 340/360.",
        "",
        ("Helvetica-Bold", 10, "PART 2 PRODUCTS"),
        "2.1 MANUFACTURERS",
        "A. Basis of design: Northwind Climate model NWC-RT10-460, or approved equal.",
        "",
        "2.2 PERFORMANCE",
        "A. Total cooling capacity: not less than 35 kW at 95 °F outdoor ambient.",
        "B. Heating capacity: not less than 30 kW.",
        "C. Efficiency: IEER not less than 14.0.",
        "D. Supply airflow: not less than 4,000 cfm.",
        "E. External static pressure: not less than 0.8 in. w.c. at design airflow.",
    ])
    banner(c, "23 74 13 - 1")
    c.showPage()
    x, y = 0.9 * inch, H - 0.9 * inch
    lines(c, x, y, [
        "2.3 ACOUSTICS",
        "A. Sound pressure level: not to exceed 65 dBA at 10 ft from the unit.",
        "",
        "2.4 ELECTRICAL",
        "A. Electrical characteristics: 460 V, 3 phase, 60 Hz.",
        "B. Minimum circuit ampacity: not to exceed 40 A.",
        "",
        "2.5 PHYSICAL AND REFRIGERANT",
        "A. Operating weight: not to exceed 1,300 lb.",
        "B. Overall height: not to exceed 1,500 mm including curb adapter.",
        "C. Refrigerant: R-454B.",
        "D. Maximum ambient operating temperature: not less than 115 °F.",
        "",
        "2.6 CONTROLS",
        "A. Unit controls shall be BACnet MS/TP compatible with factory-mounted economizer.",
        "",
        ("Helvetica-Bold", 10, "END OF SECTION"),
    ])
    banner(c, "23 74 13 - 2")
    c.save()


# --------------------------------------------------- submittal A (list)
def submittal_a(path):
    c = new(path)
    x, y = 0.9 * inch, H - 0.9 * inch
    lines(c, x, y, [
        ("Helvetica-Bold", 16, "Northwind Climate"),
        ("Helvetica", 11, "Product Data Submittal - Packaged Rooftop Unit"),
        "",
        "Project: Demo Clinic (synthetic)      Tag: RTU-1",
        "Model number: NWC-RT10-460",
        "Submitted by: Example Mechanical Supply",
        "",
        "Contents: performance data (p.2), electrical and physical data (p.3).",
    ])
    banner(c, "Submittal A - p.1")
    c.showPage()

    def kv(c, y, rows):
        for k, v in rows:
            c.setFont("Helvetica", 10)
            c.drawString(0.9 * inch, y, k)
            c.drawString(4.2 * inch, y, v)
            y -= 18
        return y

    y = H - 0.9 * inch
    c.setFont("Helvetica-Bold", 12); c.drawString(0.9 * inch, y, "Performance data"); y -= 26
    kv(c, y, [
        ("Total cooling capacity (95 °F ambient)", "10.0 tons"),
        ("Heating capacity", "100 MBH"),
        ("IEER", "IEER 14.2"),
        ("Supply airflow", "4,000 cfm"),
        ("External static pressure", "0.6 in. w.c."),
        ("Sound level at 10 ft", "64 dBA"),
    ])
    banner(c, "Submittal A - p.2")
    c.showPage()

    y = H - 0.9 * inch
    c.setFont("Helvetica-Bold", 12); c.drawString(0.9 * inch, y, "Electrical and physical data"); y -= 26
    kv(c, y, [
        ("Electrical", "460 V / 3 ph / 60 Hz"),
        ("MCA", "32 A"),
        ("MOCP", "40 A"),
        ("Shipping weight", "1,150 lb"),
        ("Operating weight", "1,280 lb"),
        ("Refrigerant", "R-410A"),
        ("Max ambient (cooling)", "46 °C"),
    ])
    banner(c, "Submittal A - p.3")
    c.save()


# ------------------------------------------------- submittal B (tables)
def table(c, data, x, y, widths):
    t = Table(data, colWidths=widths)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    w, h = t.wrapOn(c, W, H)
    t.drawOn(c, x, y - h)
    return y - h


def submittal_b(path):
    c = new(path)
    y = H - 0.8 * inch
    c.setFont("Helvetica-Bold", 14); c.drawString(0.8 * inch, y, "NORTHWIND CLIMATE  |  TECHNICAL SPECIFICATION SHEET")
    y -= 18
    c.setFont("Helvetica", 9); c.drawString(0.8 * inch, y, "Unit: NWC-RT10-208   Region: export   Units: SI")
    y -= 20
    y = table(c, [
        ["Parameter", "Value"],
        ["Model", "NWC-RT10-208"],
        ["Net cooling capacity", "34.2 kW"],
        ["Total cooling capacity", "36.0 kW"],
        ["Heating capacity", "32 kW"],
        ["EER", "11.0"],
        ["Supply airflow", "1,900 L/s"],
        ["External static pressure", "250 Pa"],
        ["Refrigerant", "R-454B"],
    ], 0.8 * inch, y, [3.2 * inch, 2.4 * inch])
    y -= 24
    y = table(c, [
        ["Electrical", "Value"],
        ["Power supply", "460V-3Ph-60Hz"],
        ["MCA", "28 A"],
        ["MOCP", "35 A"],
    ], 0.8 * inch, y, [3.2 * inch, 2.4 * inch])
    banner(c, "Submittal B - p.1")
    c.showPage()
    y = H - 0.8 * inch
    c.setFont("Helvetica-Bold", 12); c.drawString(0.8 * inch, y, "Acoustic and physical data"); y -= 20
    y = table(c, [
        ["Acoustics", "Value"],
        ["Sound power level", "82 dB(A)"],
        ["Sound pressure level (3 m)", "66 dB"],
    ], 0.8 * inch, y, [3.2 * inch, 2.4 * inch])
    y -= 24
    table(c, [
        ["Physical", "Value"],
        ["Unit weight", "590 kg"],
        ["Height", "1,480 mm"],
        ["Maximum ambient", "52 °C"],
    ], 0.8 * inch, y, [3.2 * inch, 2.4 * inch])
    banner(c, "Submittal B - p.2")
    c.save()


# ------------------------------------------------ submittal C (brochure)
def submittal_c(path):
    c = new(path)
    x, y = 0.9 * inch, H - 0.9 * inch
    lines(c, x, y, [
        ("Helvetica-Bold", 18, "The Northwind RT10 Series"),
        ("Helvetica-Oblique", 11, "Quiet, efficient rooftop comfort for small commercial buildings."),
        "",
        "Featured configuration: Model NWC-RT10-460 with factory economizer.",
        "The RT10 delivers a cooling capacity of 9.5 tons at standard conditions and a heating output",
        "of 120,000 Btu/h from its two-stage gas section. Seasonal performance reaches an",
        "IEER of 13.4, and the direct-drive fan moves a nominal airflow of 4,200 CFM.",
        "",
        "Measured sound pressure level is 63 dB(A) at 10 ft, among the quietest in its class.",
        "",
        "Charged with low-GWP R-454B refrigerant and rated for a maximum ambient of 125 °F.",
    ])
    banner(c, "Submittal C - p.1")
    c.showPage()
    x, y = 0.9 * inch, H - 0.9 * inch
    lines(c, x, y, [
        ("Helvetica-Bold", 12, "Electrical and dimensional summary"),
        "Voltage 460 V, 3-phase, 60 Hz. MCA 44 A. MOCP 50 A.",
        "Operating weight 1,350 lbs. Overall height 58 in with curb.",
        "Design life 20 years with recommended maintenance.",
    ])
    banner(c, "Submittal C - p.2")
    c.save()


# ------------------------------------------- submittal D (scanned page)
def _font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def scanned_page_image():
    rng = random.Random(7)
    img = Image.new("L", (1275, 1650), 245)
    d = ImageDraw.Draw(img)
    f, fb = _font(30), _font(38)
    d.text((110, 120), "PERFORMANCE DATA (faxed copy)", font=fb, fill=20)
    rows = [
        ("Total cooling capacity", "10.2 tons"),
        ("Heating capacity", "110 MBH"),
        ("IEER", "14.5"),
        ("Supply airflow", "4,100 cfm"),
        ("External static pressure", "0.9 in. w.c."),
        ("Sound pressure level", "62 dBA"),
        ("MCA", "30 A"),
        ("Operating weight", "1,240 lb"),
        ("Overall height", "1,410 mm"),
        ("Maximum ambient", "120 °F"),
    ]
    y = 230
    for k, v in rows:
        d.text((110, y), k, font=f, fill=25)
        d.text((760, y), v, font=f, fill=25)
        y += 70
    for _ in range(9000):  # scanner speckle
        d.point((rng.randrange(1275), rng.randrange(1650)), fill=rng.randrange(80, 200))
    img = img.rotate(0.8, fillcolor=245, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.6))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)


def submittal_d(path):
    c = new(path)
    x, y = 0.9 * inch, H - 0.9 * inch
    lines(c, x, y, [
        ("Helvetica-Bold", 14, "Northwind Climate - Submittal Cover"),
        "",
        "Model: NWC-RT10-460",
        "Refrigerant: R-454B",
        "Electrical: 460 V / 3 ph / 60 Hz",
        "",
        "Performance data attached as a scanned page (p.2).",
    ])
    banner(c, "Submittal D - p.1")
    c.showPage()
    c.drawImage(scanned_page_image(), 0, 0, width=W, height=H)
    c.save()


# ------------------------------------------- submittal E (two columns)
def submittal_e(path):
    c = new(path)
    y0 = H - 0.9 * inch
    c.setFont("Helvetica-Bold", 14)
    c.drawString(0.9 * inch, y0, "NORTHWIND CLIMATE - UNIT DATA SHEET")
    c.setFont("Helvetica", 10)
    c.drawString(0.9 * inch, y0 - 18, "Model: NWC-RT10-460")
    left = [
        "PERFORMANCE",
        "Cooling Capacity: 128 MBH",
        "Heating Capacity: 28 kW",
        "IEER: 14.0",
        "Airflow: 1.9 m3/s",
        "ESP: 200 Pa",
        "Sound Pressure Level: 67 dBA @ 10 ft",
    ]
    right = [
        "ELECTRICAL / PHYSICAL",
        "Power Supply: 208-230 V / 3 / 60",
        "MCA: 38.5 A",
        "Shipping Weight: 560 kg",
        "Operating Weight: 610 kg",
        "Height: 1,520 mm",
        "Refrigerant: R454B",
        "Max. Ambient: 50 °C",
    ]
    y = y0 - 50
    for i in range(max(len(left), len(right))):
        for x, col in ((0.9 * inch, left), (4.4 * inch, right)):
            if i < len(col):
                c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 10)
                c.drawString(x, y, col[i])
        y -= 18
    banner(c, "Submittal E - p.1")
    c.save()


# ------------------------------------ submittal F (multi-model selection)
def submittal_f(path):
    c = new(path)
    y = H - 0.8 * inch
    c.setFont("Helvetica-Bold", 14)
    c.drawString(0.8 * inch, y, "NORTHWIND RT SERIES - SELECTION DATA")
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(0.8 * inch, y, "Submitted unit for tag RTU-1: second column (NWC-RT10-460).")
    y -= 22
    table(c, [
        ["Item", "Option 1", "Option 2"],
        ["Model", "NWC-RT08-460", "NWC-RT10-460"],
        ["Total cooling capacity", "8.0 tons", "10.0 tons"],
        ["Heating capacity", "25 kW", "32 kW"],
        ["IEER", "14.6", "14.3"],
        ["Supply airflow", "3,200 cfm", "4,000 cfm"],
        ["External static pressure", "0.7 in. w.c.", "0.8 in. w.c."],
        ["Sound pressure level", "62 dBA", "67 dBA"],
        ["Electrical", "460 V / 3 ph / 60 Hz", "460 V / 3 ph / 60 Hz"],
        ["MCA", "33 A", "41 A"],
        ["Operating weight", "1,050 lb", "1,290 lb"],
        ["Overall height", "1,450 mm", "1,450 mm"],
        ["Refrigerant", "R-454B", "R-454B"],
        ["Maximum ambient", "115 °F", "115 °F"],
    ], 0.8 * inch, y, [2.6 * inch, 1.8 * inch, 1.8 * inch])
    banner(c, "Submittal F - p.1")
    c.save()


def main():
    os.makedirs(OUT, exist_ok=True)
    spec(os.path.join(OUT, "spec_rtu.pdf"))
    submittal_a(os.path.join(OUT, "submittal_A.pdf"))
    submittal_b(os.path.join(OUT, "submittal_B.pdf"))
    submittal_c(os.path.join(OUT, "submittal_C.pdf"))
    submittal_d(os.path.join(OUT, "submittal_D.pdf"))
    submittal_e(os.path.join(OUT, "submittal_E.pdf"))
    submittal_f(os.path.join(OUT, "submittal_F.pdf"))
    print("fixtures written to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
