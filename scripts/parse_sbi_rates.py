#!/usr/bin/env python3
"""Parse SBI FOREX Card Rates PDFs into sbi-rates-data.json.

Data comes ONLY from SBI's official PDF archived in this repo.
Nothing is estimated: if a currency/rate is missing or zero in the PDF,
it is omitted. The JSON records the rate-card date printed inside the
PDF (rateDate) separately from the archive file date (fileDate).

Usage:
  parse_sbi_rates.py <pdf-or-txt> [<pdf-or-txt> ...]   # merge into JSON
Reads/writes sbi-rates-data.json in the repo root (cwd).
Text extraction: pdftotext if available, else pypdf.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

JSON_PATH = Path("sbi-rates-data.json")
ROW_RE = re.compile(
    r"([A-Z]{3})/INR\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)
DATE_RE = re.compile(r"Date\s+(\d{2})-(\d{2})-(\d{4})")
TIME_RE = re.compile(r"Time\s+([\d:]+\s*[AP]M)", re.I)
# Quoted per 100 foreign-currency units in the SBI card (see PDF note 3).
PER_100 = {"JPY", "THB", "KRW"}


def extract_text(path: Path) -> str:
    if path.suffix.lower() == ".txt":
        return path.read_text(errors="ignore")
    try:
        out = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            capture_output=True, text=True, timeout=60,
        )
        if out.returncode == 0 and "TT BUY" in out.stdout:
            return out.stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    from pypdf import PdfReader  # installed by run.sh when needed

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def parse_card(path: Path):
    text = extract_text(path)
    m = DATE_RE.search(text)
    if not m:
        return None
    rate_date = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    tm = TIME_RE.search(text)
    rates = {}
    for code, tt_buy, tt_sell, _bill_buy, _bill_sell in ROW_RE.findall(text):
        buy, sell = float(tt_buy), float(tt_sell)
        if buy <= 0 and sell <= 0:
            continue
        entry = {}
        if buy > 0:
            entry["ttBuy"] = buy
        if sell > 0:
            entry["ttSell"] = sell
        if code in PER_100:
            entry["per100"] = True
        rates[code] = entry
    if "USD" not in rates:
        return None
    file_date = path.stem if re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.stem) else rate_date
    y, mo = file_date[:4], file_date[5:7]
    return {
        "rateDate": rate_date,
        "rateTime": tm.group(1).strip() if tm else None,
        "fileDate": file_date,
        "sourcePdf": f"sbi-rates/{y}/{mo}/{file_date}.pdf",
        "rates": rates,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: parse_sbi_rates.py <pdf> [...]", file=sys.stderr)
        return 2
    data = {"latest": None, "history": []}
    if JSON_PATH.exists():
        try:
            data = json.loads(JSON_PATH.read_text())
        except json.JSONDecodeError:
            pass
    by_rate_date = {h["rateDate"]: h for h in data.get("history", [])}
    parsed = 0
    for arg in sys.argv[1:]:
        card = parse_card(Path(arg))
        if not card:
            print(f"skip (unparseable): {arg}")
            continue
        by_rate_date[card["rateDate"]] = card
        parsed += 1
    history = sorted(by_rate_date.values(), key=lambda h: h["rateDate"])[-400:]
    data = {
        "generatedFrom": "SBI official FOREX Card Rates PDF archived on taxbro.in",
        "latest": history[-1] if history else None,
        "history": history,
    }
    JSON_PATH.write_text(json.dumps(data, indent=1) + "\n")
    print(f"parsed {parsed} card(s); history={len(history)} latest={data['latest']['rateDate'] if history else None}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
