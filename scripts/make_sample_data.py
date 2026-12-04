"""Generate the made-up sample data in data/sample/. Deterministic: same seed, same files.

Run from the repo root:  python scripts/make_sample_data.py

All merchants, people and amounts are invented. Any resemblance to a real business is
accidental. See data/sample/README.md for what each file is for.
"""

import calendar
import csv
import random
import sys
from datetime import date
from pathlib import Path

SEED = 42
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "sample"
HISTORY_MONTHS = [(2026, m) for m in range(6, 12)]  # June to November 2026

# Made-up merchants for each category, with the range of a typical spend in RM.
MERCHANTS = {
    "Food": ((5, 35), [
        "Restoran Nasi Kandar Bistari", "Kopitiam Lima Bintang", "Restoran Selera Kampung",
        "Warung Mak Teh", "Kedai Makan Ah Seng", "Bistro Daun Pisang", "Cafe Kopi Susu Pagi",
        "Mamak Corner 24 Jam", "Roti Canai Pak Abu", "Dapur Laksa Utara",
        "Medan Selera Seksyen 2", "Bakeri Roti Manis",
    ]),
    "Groceries": ((15, 200), [
        "Pasaraya Segar Jaya", "Kedai Runcit Pak Ali", "Pasar Mini Harmoni",
        "Hypermart Cahaya", "Pasar Tani Seksyen 7", "Kedai Sayur Ah Mei",
        "Mart Keluarga Ceria", "Pasaraya Rakyat Murah", "Grocer Hijau Organik",
    ]),
    "Transport": ((3, 90), [
        "Stesen Minyak Laju", "Petrol Kencang Station", "RideKita E-Hailing",
        "Parking Bandar Indah", "Tol Lebuhraya Contoh", "Kad Transit Bandar Reload",
        "Bengkel Kereta Ah Kow", "Teksi Bandar Sdn Bhd", "Bas Ekspres Selatan",
    ]),
    "Utilities": ((60, 220), [
        "Bil Elektrik Tenaga Murni", "Air Bersih Negeri Bhd", "Pembetungan Bandar Sdn Bhd",
        "Fibernet Broadband", "Telco Mudah Postpaid", "Gas Memasak Ah Lee",
    ]),
    "Housing": ((80, 600), [
        "Sewa Rumah Taman Melati", "Pengurusan Kondo Seri", "Cukai Pintu Majlis Bandaran",
        "Insurans Rumah Lindung", "Kedai Perkakas Rumah Jaya",
    ]),
    "Health": ((15, 250), [
        "Klinik Kesihatan Keluarga", "Farmasi Sihat Selalu", "Klinik Gigi Senyum",
        "Hospital Pakar Damai", "Optik Mata Jelas", "Gym Badan Cergas",
    ]),
    "Shopping": ((15, 300), [
        "Kedai Kasut Langkah", "Butik Baju Ayu", "Kedai Elektronik Pintar",
        "ShopLaju Online", "Mutiara Hijau Sdn Bhd", "Kedai Serba Dua Ringgit",
        "Pusat Beli-Belah Utama",
    ]),
    "Entertainment": ((10, 150), [
        "Pawagam Bintang Cinema", "StrimFlix Langganan", "Karaoke Suara Emas",
        "Taman Tema Air Ria", "Boling Pin Pantas", "Tiket Konsert Mudah",
        "Kedai Game Digital",
    ]),
    "Education": ((40, 400), [
        "Pusat Tuisyen Cemerlang", "Kedai Buku Ilmu", "Kolej Komuniti Contoh",
        "Kursus Online Pandai", "Tadika Ceria Kids",
    ]),
    "Other": ((20, 300), [
        "DuitNow Transfer Siti", "ATM Cash Withdrawal", "Caj Perkhidmatan Bank",
        "Derma Masjid Kariah", "Kiriman Pos Kilat",
    ]),
}

# How many purchases of each kind in a typical month (fixed bills are added separately).
MONTHLY_COUNTS = {
    "Food": 95, "Groceries": 12, "Transport": 28, "Health": 3, "Shopping": 9,
    "Entertainment": 7, "Education": 2, "Other": 4,
}

# Bills that come once a month: (merchant, category, amount in sen or None = varies, day).
MONTHLY_BILLS = [
    ("Sewa Rumah Taman Melati", "Housing", 150000, 1),
    ("Pengurusan Kondo Seri", "Housing", 18000, 5),
    ("Bil Elektrik Tenaga Murni", "Utilities", None, 12),
    ("Air Bersih Negeri Bhd", "Utilities", None, 14),
    ("Fibernet Broadband", "Utilities", 12900, 18),
    ("Telco Mudah Postpaid", "Utilities", 6800, 20),
    ("StrimFlix Langganan", "Entertainment", 4500, 15),
]
SALARY = ("Gaji Syarikat Contoh Sdn Bhd", "Other", 850000, 25)

PREFIXES = ["POS PURCHASE", "DEBIT CARD", "DUITNOW QR", "FPX PAYMENT", "IBG", "CARD TXN"]
TOWNS = ["KUALA LUMPUR", "PETALING JAYA", "SHAH ALAM", "JOHOR BAHRU", "PENANG", "IPOH",
         "KOTA BHARU", "KUANTAN"]
ABBREVIATIONS = {"RESTORAN": "REST", "KEDAI": "KDI", "PASARAYA": "PSRAYA", "SDN BHD": "",
                 "SEKSYEN": "SEK", "KLINIK": "KLN", "BANDAR": "BDR", "STATION": "STN"}


def spelling_variant(rng: random.Random, merchant: str) -> str:
    """A bank-statement style spelling of a merchant: prefixes, towns, abbreviations,
    truncation, a dropped letter, or a reference number."""
    text = merchant.upper()
    if rng.random() < 0.35:
        for long, short in ABBREVIATIONS.items():
            text = text.replace(long, short)
    if rng.random() < 0.15:
        text = _drop_a_vowel(rng, text)
    if rng.random() < 0.2:
        text = text[: rng.randint(14, 20)]  # banks often cut long names
    if rng.random() < 0.5:
        text = f"{rng.choice(PREFIXES)} {text}"
    if rng.random() < 0.4:
        text = f"{text} {rng.choice(TOWNS)}"
    if rng.random() < 0.2:
        text = f"{text} REF{rng.randint(100000, 999999)}"
    if rng.random() < 0.1:
        text = text.title()
    return " ".join(text.split())


def _drop_a_vowel(rng: random.Random, text: str) -> str:
    positions = [i for i, ch in enumerate(text) if ch in "AEIOU" and i > 0]
    if not positions:
        return text
    i = rng.choice(positions)
    return text[:i] + text[i + 1:]


def random_sen(rng: random.Random, low_rm: int, high_rm: int) -> int:
    return rng.randint(low_rm * 100, high_rm * 100)


def month_of_transactions(rng: random.Random, year: int, month: int) -> list[dict]:
    """One month of made-up transactions. Spending is negative sen, income positive."""
    days = calendar.monthrange(year, month)[1]
    rows = []

    def add(day: int, merchant: str, category: str, amount_sen: int, description: str) -> None:
        rows.append({"txn_date": date(year, month, day), "merchant": merchant,
                     "description": description, "amount_sen": amount_sen,
                     "category": category})

    for merchant, category, fixed_sen, day in MONTHLY_BILLS:
        (low, high), _ = MERCHANTS[category]
        amount = fixed_sen if fixed_sen is not None else random_sen(rng, low, high)
        add(day, merchant, category, -amount, spelling_variant(rng, merchant))

    merchant, category, amount, day = SALARY
    add(day, merchant, category, amount, f"SALARY CREDIT {merchant.upper()}")

    for category, typical in MONTHLY_COUNTS.items():
        (low, high), merchants = MERCHANTS[category]
        count = max(1, round(typical * rng.uniform(0.85, 1.15)))
        for _ in range(count):
            merchant = rng.choice(merchants)
            add(rng.randint(1, days), merchant, category, -random_sen(rng, low, high),
                spelling_variant(rng, merchant))

    # One refund a month: money back from an online shop.
    add(rng.randint(1, days), "ShopLaju Online", "Shopping", random_sen(rng, 15, 120),
        "REFUND SHOPLAJU ONLINE")

    rows.sort(key=lambda r: r["txn_date"])  # stable sort keeps same-day order
    return rows


def rm_text(sen: int, thousands: bool = False) -> str:
    """Integer sen to '1234.50' (or '1,234.50'), without the sign. No floats involved."""
    ringgit, cents = divmod(abs(sen), 100)
    whole = f"{ringgit:,}" if thousands else str(ringgit)
    return f"{whole}.{cents:02d}"


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_history(out: Path, history: list[dict]) -> None:
    """Six months in one tidy file: for the demo, the dashboard trend, forecast tests and
    Power BI. Category is the generator's true label."""
    write_csv(out / "transactions.csv",
              ["txn_date", "merchant", "description", "amount_rm", "amount_sen", "category"],
              [[r["txn_date"].isoformat(), r["merchant"], r["description"],
                ("-" if r["amount_sen"] < 0 else "") + rm_text(r["amount_sen"]),
                r["amount_sen"], r["category"]] for r in history])


def write_statement_a(out: Path, rows: list[dict]) -> None:
    """Bank A: Date (DD/MM/YYYY), Description, Amount (signed)."""
    lines = [[r["txn_date"].strftime("%d/%m/%Y"), r.get("raw_description", r["description"]),
              ("-" if r["amount_sen"] < 0 else "") + rm_text(r["amount_sen"])] for r in rows]
    write_csv(out / "statement_bank_a_2026_11.csv", ["Date", "Description", "Amount"], lines)


def write_statement_b(out: Path, rows: list[dict]) -> None:
    """Bank B: Transaction Date (YYYY-MM-DD), Details, Debit, Credit, with thousands commas."""
    lines = []
    for r in rows:
        money = rm_text(r["amount_sen"], thousands=True)
        debit, credit = (money, "") if r["amount_sen"] < 0 else ("", money)
        lines.append([r["txn_date"].isoformat(), r["description"], debit, credit])
    write_csv(out / "statement_bank_b_2026_10.csv",
              ["Transaction Date", "Details", "Debit", "Credit"], lines)


def write_statement_c(out: Path, rows: list[dict]) -> None:
    """Bank C: Posting Date (DD-Mon-YYYY), Narrative, Amount (RM) with (brackets) for debits."""
    lines = []
    for r in rows:
        money = rm_text(r["amount_sen"], thousands=True)
        amount = f"({money})" if r["amount_sen"] < 0 else f"RM {money}"
        lines.append([r["txn_date"].strftime("%d-%b-%Y"), r["description"], amount])
    write_csv(out / "statement_bank_c_2026_09.csv",
              ["Posting Date", "Narrative", "Amount (RM)"], lines)


# Hand-written rows for testing rejection. Expected: 6 good rows, 7 rejected.
BAD_ROWS = [
    ["03/11/2026", "KOPITIAM LIMA BINTANG", "-12.50"],
    ["31/02/2026", "WARUNG MAK TEH", "-8.00"],                 # bad date (no 31 Feb)
    ["2026/11/04", "PASAR MINI HARMONI", "-45.20"],            # bad date (format)
    ["05/11/2026", "", "-30.00"],                              # empty description
    ["06/11/2026", "STESEN MINYAK LAJU", "abc"],               # non-numeric amount
    ["07/11/2026", "KEDAI ELEKTRONIK PINTAR", "-100,000,000.00"],  # out of range
    ["08/11/2026", "FARMASI SIHAT SELALU"],                    # wrong number of columns
    ["09/11/2026", "BUTIK BAJU AYU", ""],                      # missing amount
    ["2026-11-10", "MEDAN SELERA SEKSYEN 2", "RM 9.90"],
    ["11-Nov-2026", "PASARAYA SEGAR JAYA", "(123.45)"],
    ["12/11/2026", "KEDAI ELEKTRONIK PINTAR", "-99,999,999.99"],
    ["13/11/2026", "GAJI SYARIKAT CONTOH", "5,800.00"],
    ["14/11/2026", "CARD 4111111111111111 PAYMENT", "-250.00"],
]


def write_bad_rows(out: Path) -> None:
    write_csv(out / "bad_rows.csv", ["Date", "Description", "Amount"], BAD_ROWS)


def write_categorisation_set(rng: random.Random, out: Path) -> None:
    """About 1,000 labelled rows for measuring categorisation (AC14, AC15).

    Merchants are split, not rows: about 30% of each category's merchants are 'holdout',
    so every spelling of a holdout merchant is in the test part only. Keyword rules
    (issue #2) must use general words such as 'restoran' or 'klinik', never these
    merchant names, so the test measures merchants the rules have never seen."""
    rows = []
    all_merchants = [(m, cat) for cat, (_, names) in MERCHANTS.items() for m in names]
    per_merchant = -(-1000 // len(all_merchants))  # round up so the total is at least 1,000
    for category, (_, names) in MERCHANTS.items():
        shuffled = names[:]
        rng.shuffle(shuffled)
        holdout = set(shuffled[: max(1, round(len(names) * 0.3))])
        for merchant in names:
            split = "holdout" if merchant in holdout else "train"
            for _ in range(per_merchant):
                rows.append([spelling_variant(rng, merchant), merchant, category, split])
    write_csv(out / "categorisation_labelled.csv",
              ["description", "merchant", "category", "split"], rows)


def main(out_dir: Path = OUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    months = {ym: month_of_transactions(rng, *ym) for ym in HISTORY_MONTHS}
    # A card payment in November, to show card numbers are masked before saving (AC31).
    # 4111111111111111 is the standard made-up test card number. The statement shows it
    # in full; transactions.csv holds it masked, as the app would save it.
    months[(2026, 11)].insert(80, {
        "txn_date": months[(2026, 11)][80]["txn_date"], "merchant": "Card Payment",
        "raw_description": "CARD 4111111111111111 PAYMENT",
        "description": "CARD ************1111 PAYMENT", "amount_sen": -25000,
        "category": "Other"})
    write_history(out_dir, [row for ym in HISTORY_MONTHS for row in months[ym]])
    write_statement_a(out_dir, months[(2026, 11)])
    write_statement_b(out_dir, months[(2026, 10)])
    write_statement_c(out_dir, months[(2026, 9)])
    write_bad_rows(out_dir)
    write_categorisation_set(random.Random(SEED + 1), out_dir)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DIR)
