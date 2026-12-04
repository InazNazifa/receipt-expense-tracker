"""Draw the made-up sample receipts in data/sample/receipts/ and their labels.csv (AC11).

    python scripts/make_sample_receipts.py

Every receipt, merchant, address and phone number is invented. The output is the same on
every run: there is no randomness, only the fixed list below. Pillow's built-in font is
used so Windows and the Ubuntu CI draw the same letters without any font file.

Cases covered: subtotal vs total, SST and rounding, JUMLAH (Malay), GRAND TOTAL, no total,
two dates, a TAX INVOICE header above the merchant, five date formats, PNG, JPG, PDF with
a text layer, scanned (image-only) PDF, and three blurred low-contrast photos.
"""

import csv
import io
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "sample" / "receipts"

WIDTH = 560
MARGIN = 30
LINE_HEIGHT = 30
FONT = ImageFont.load_default(size=20)
FIXED_DATE = datetime(2026, 12, 1).timetuple()  # Pillow wants a time tuple


def money(sen: int) -> str:
    return f"{sen // 100:,}.{sen % 100:02d}"


def receipt_lines(header, merchant, address, date_line, items, totals, footer="THANK YOU"):
    """The receipt as a list of (left text, right text). Items are (name, sen)."""
    lines = [(h, "") for h in header]
    lines += [(merchant, ""), (address, ""), ("Tel: 03-5555 0000", ""), ("", ""),
              (date_line, ""), ("-" * 40, "")]
    lines += [(name, money(sen)) for name, sen in items]
    lines += [("-" * 40, "")]
    lines += totals
    lines += [("", ""), (footer, "")]
    return lines


def draw(lines) -> Image.Image:
    height = MARGIN * 2 + LINE_HEIGHT * len(lines)
    image = Image.new("L", (WIDTH, height), 255)
    pen = ImageDraw.Draw(image)
    for i, (left, right) in enumerate(lines):
        y = MARGIN + i * LINE_HEIGHT
        pen.text((MARGIN, y), left, fill=0, font=FONT)
        if right:
            x = WIDTH - MARGIN - pen.textlength(right, font=FONT)
            pen.text((x, y), right, fill=0, font=FONT)
    return image


def blur(image: Image.Image, radius: float) -> Image.Image:
    """A poor phone photo: out of focus, grey paper, faded ink."""
    image = image.filter(ImageFilter.GaussianBlur(radius))
    return ImageEnhance.Contrast(image).enhance(0.45)


def text_pdf(lines) -> bytes:
    """A minimal one-page PDF with a real text layer (Helvetica), written by hand because
    Pillow can only save PDFs as pictures. Each line is left text then right text."""
    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    height = 40 + 14 * len(lines)
    ops = ["BT", "/F1 10 Tf"]
    for i, (left, right) in enumerate(lines):
        text = f"{left}    {right}" if right else left
        ops.append(f"1 0 0 1 20 {height - 20 - 14 * i} Tm ({escape(text)}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 {height}] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        out.write(b"%010d 00000 n \n" % offset)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
              % (len(objects) + 1, xref))
    return out.getvalue()


def standard_totals(items, sst=False, rounding=0, cash=None, words=("SUBTOTAL", "TOTAL")):
    """Subtotal, optional 6% SST and rounding, total, cash and change. Returns
    (lines, total in sen)."""
    subtotal = sum(sen for _, sen in items)
    lines = [(words[0], money(subtotal))]
    total = subtotal
    if sst:
        tax = round(subtotal * 0.06)
        lines.append(("SST 6%", money(tax)))
        total += tax
    if rounding:
        lines.append(("ROUNDING", f"{'-' if rounding < 0 else ''}{money(abs(rounding))}"))
        total += rounding
    lines.append((words[1], f"RM {money(total)}"))
    if cash is not None:
        lines += [("CASH", money(cash)), ("CHANGE", money(cash - total))]
    return lines, total


# (file, quality, case, header, merchant, address, date line, true ISO date, items, totals
# options). Totals options: None = no total line at all.
RECEIPTS = [
    ("r01_kedai_runcit.png", "clear", "subtotal vs total, SST", [], "KEDAI RUNCIT SRI MURNI",
     "12 Jalan Mawar, Taman Indah", "Date: 03/11/2026  14:32", "2026-11-03",
     [("Beras 5kg", 2650), ("Minyak masak 2kg", 1290), ("Gula 1kg", 285)],
     {"sst": True, "cash": 5000}),
    ("r02_restoran_selera.png", "clear", "JUMLAH (Malay), DD.MM.YYYY", [],
     "RESTORAN SELERA KAMPUNG", "8 Lorong Cempaka, Ipoh", "Tarikh: 05.11.2026  13:05",
     "2026-11-05", [("Nasi lemak ayam", 1200), ("Teh tarik x2", 560), ("Roti canai", 250)],
     {"cash": 2000, "words": ("JUMLAH KECIL", "JUMLAH"), "malay_cash": True}),
    ("r03_farmasi_sihat.png", "clear", "TAX INVOICE header, DD-Mon-YYYY", ["TAX INVOICE"],
     "FARMASI SIHAT SELALU", "Lot 3, Jalan Kenanga, Shah Alam", "Date: 07-Nov-2026",
     "2026-11-07", [("Panadol 20s", 890), ("Vitamin C 1000mg", 3550)], {"sst": True}),
    ("r04_stesen_minyak.png", "clear", "DD/MM/YY", [], "STESEN MINYAK JAYA MAJU",
     "KM 12 Jalan Kuantan", "09/11/26 08:14  Pump 4", "2026-11-09",
     [("RON95 25.10L", 5000)], {}),
    ("r05_kedai_buku.png", "clear", "two dates (return-by date later)", [],
     "KEDAI BUKU ILMU", "22 Jalan Bunga Raya, Melaka", "Date: 11/11/2026", "2026-11-11",
     [("Notebook A5 x3", 1170), ("Pen set", 890), ("Return by 25/11/2026", 0)],
     {"cash": 2500}),
    ("r06_kopitiam_slip.png", "clear", "no total (order slip)", [], "KOPITIAM HAPPY CORNER",
     "5 Jalan Pasar, Klang", "Date: 12/11/2026  09:40", "2026-11-12",
     [("Kopi O", 220), ("Roti bakar", 350), ("Half-boiled eggs", 300)], None),
    ("r07_kedai_hardware.png", "clear", "GRAND TOTAL with rounding", [],
     "PERKAKASAN TEGUH ENTERPRISE", "41 Jalan Industri 3, Rawang", "Date: 13/11/2026",
     "2026-11-13", [("Paint 5L white", 8900), ("Roller brush", 1550), ("Masking tape", 420)],
     {"sst": True, "rounding": -2, "words": ("SUB TOTAL", "GRAND TOTAL")}),
    ("r08_bakeri_manis.png", "clear", "ISO date", [], "BAKERI MANIS MANJA",
     "17 Jalan Sutera, Johor Bahru", "Date: 2026-11-14 16:20", "2026-11-14",
     [("Kek coklat slice", 950), ("Roti sosej x2", 560)], {"cash": 2000}),
    ("r09_dobi_bersih.png", "clear", "subtotal vs total", [], "DOBI BERSIH WANGI",
     "2 Jalan Teratai, Seremban", "Date: 15/11/2026", "2026-11-15",
     [("Wash 10kg", 900), ("Dry 30 min", 600)], {}),
    ("r10_klinik_desa.png", "clear", "OFFICIAL RECEIPT header", ["OFFICIAL RECEIPT"],
     "KLINIK DESA SEJAHTERA", "9 Jalan Hospital, Kuala Kubu", "Date: 16/11/2026",
     "2026-11-16", [("Consultation", 3500), ("Medicine", 2200)], {}),
    ("r11_pasar_mini.jpg", "clear", "JPG, SST, cash and change", [], "PASAR MINI SEGAR",
     "30 Jalan Melur, Kajang", "Date: 17/11/2026  19:02", "2026-11-17",
     [("Susu segar 1L", 790), ("Telur 30 biji", 1450), ("Sayur campur", 680)],
     {"sst": True, "cash": 5000}),
    ("r12_mee_goreng.jpg", "clear", "JPG, JUMLAH", [], "GERAI MEE GORENG PAK ALI",
     "Medan Selera Blok C, Kota Bharu", "Tarikh: 18/11/2026", "2026-11-18",
     [("Mee goreng mamak", 700), ("Air sirap", 200)],
     {"words": ("JUMLAH KECIL", "JUMLAH")}),
    ("r13_elektronik.jpg", "clear", "JPG, thousands comma", ["TAX INVOICE"],
     "ELEKTRONIK MEGA GADGET", "Lot 1-22 Plaza Digital, Kuala Lumpur", "Date: 19/11/2026",
     "2026-11-19", [("Wireless earbuds", 129900), ("Screen protector", 3900)], {"sst": True}),
    ("r14_kedai_cermin_mata.pdf", "clear", "PDF text layer", [], "KEDAI CERMIN MATA TERANG",
     "6 Jalan Pantai, Kuantan", "Date: 20/11/2026", "2026-11-20",
     [("Lens cleaning kit", 2500), ("Spectacle case", 1500)], {"sst": True}),
    ("r15_parking.pdf", "clear", "PDF text layer, two dates", [], "PARKIR BANDAR CERIA",
     "Jalan Dato Onn, Kuala Lumpur", "Entry 21/11/2026 08:02  Exit 22/11/2026 18:30",
     "2026-11-21", [("Parking 2 days", 2400)], {}),
    ("r16_kedai_kain_scan.pdf", "clear", "scanned PDF (image only, OCR)", [],
     "KEDAI KAIN INDAH SUTERA", "14 Jalan Tuanku, Kuala Terengganu", "Date: 23/11/2026",
     "2026-11-23", [("Kain batik 2m", 4800), ("Benang", 350)], {"cash": 6000}),
    ("r17_restoran_blur.png", "blurred", "blurred, low contrast (radius 1.5)", [],
     "RESTORAN ANJUNG SELERA", "3 Jalan Laut, Lumut", "Date: 24/11/2026", "2026-11-24",
     [("Ikan bakar", 2800), ("Nasi putih x2", 400), ("Air kelapa", 600)], {"sst": True}),
    ("r18_kedai_runcit_blur.png", "blurred", "blurred, low contrast (radius 2.0)", [],
     "KEDAI RUNCIT AMAN DAMAI", "7 Jalan Kampung Baru, Alor Setar", "Date: 25/11/2026",
     "2026-11-25", [("Biskut", 450), ("Kopi 3-in-1", 1290)], {"cash": 2000}),
    ("r19_farmasi_blur.jpg", "blurred", "blurred, low contrast JPG (radius 2.5)", [],
     "FARMASI CAHAYA RIA", "11 Jalan Besar, Taiping", "Date: 26/11/2026", "2026-11-26",
     [("Plaster pack", 650), ("Ubat batuk", 1480)], {}),
]
BLUR_RADIUS = {"r17_restoran_blur.png": 1.5, "r18_kedai_runcit_blur.png": 2.0,
               "r19_farmasi_blur.jpg": 2.5}


def build(spec):
    """(lines, total in sen or None) for one receipt."""
    _, _, _, header, merchant, address, date_line, _, items, options = spec
    shown_items = [(name, sen) for name, sen in items if sen]
    extra = [(name, "") for name, sen in items if not sen]  # free-text lines, no price
    if options is None:
        totals, total = [("Please pay at the counter", "")], None
    else:
        options = dict(options)
        malay = options.pop("malay_cash", False)
        totals, total = standard_totals(shown_items, **options)
        if malay:  # Malay receipts say TUNAI for cash and BAKI for change
            totals = [("TUNAI" if t == "CASH" else "BAKI" if t == "CHANGE" else t, v)
                      for t, v in totals]
    lines = receipt_lines(header, merchant, address, date_line, shown_items, totals + extra)
    return lines, total


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for spec in RECEIPTS:
        file_name, quality, case, _, merchant, _, _, iso_date, _, _ = spec
        lines, total = build(spec)
        path = OUT / file_name
        if file_name in BLUR_RADIUS:
            image = blur(draw(lines), BLUR_RADIUS[file_name])
        else:
            image = draw(lines)
        if path.suffix == ".png":
            image.save(path, optimize=True)
        elif path.suffix == ".jpg":
            image.save(path, quality=80)
        elif "scan" in file_name:
            # Pillow saves a picture-only PDF; a fixed date keeps the file the same each run.
            image.save(path, resolution=150, creationDate=FIXED_DATE, modDate=FIXED_DATE)
        else:
            path.write_bytes(text_pdf(lines))
        rows.append({"file": file_name, "quality": quality, "merchant": merchant,
                     "date": iso_date, "total_sen": "" if total is None else total,
                     "case": case})
    with open(OUT / "labels.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} receipts and labels.csv to {OUT}")


if __name__ == "__main__":
    main()
