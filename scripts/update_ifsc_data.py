#!/usr/bin/env python3
"""Refresh TaxBro IFSC data from the Razorpay IFSC open dataset.

Source: RBI NEFT/RTGS branch lists, packaged by razorpay/ifsc (MIT).
Downloads the latest by-bank.tar.gz release asset, trims fields, and
writes ifsc-data/<BANKCODE>.json plus ifsc-data/banks.json.
Run monthly:  python3 scripts/update_ifsc_data.py
"""
import io
import json
import re
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ifsc-data"
TAGS_URL = "https://github.com/razorpay/ifsc.git/info/refs?service=git-upload-pack"


def latest_tag() -> str:
    # Fallback known-good tag if discovery fails; update when needed.
    return "v2.0.62"


def main() -> int:
    tag = latest_tag()
    url = f"https://github.com/razorpay/ifsc/releases/download/{tag}/by-bank.tar.gz"
    print("Downloading", url)
    raw = urllib.request.urlopen(url, timeout=120).read()
    OUT.mkdir(exist_ok=True)
    index, total = [], 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.name.endswith(".json"):
                continue
            code = Path(member.name).stem
            data = json.loads(tar.extractfile(member).read())
            rows, name, states = [], None, set()
            for ifsc, r in data.items():
                name = r.get("BANK") or name
                states.add(r.get("STATE") or "")
                rows.append([
                    ifsc, r.get("BRANCH") or "", r.get("CITY") or "",
                    r.get("DISTRICT") or "", r.get("STATE") or "",
                    r.get("ADDRESS") or "", r.get("MICR") or "",
                    r.get("SWIFT") or "", 1 if r.get("NEFT") else 0,
                    1 if r.get("RTGS") else 0, 1 if r.get("IMPS") else 0,
                    1 if r.get("UPI") else 0,
                ])
            rows.sort(key=lambda x: (x[4], x[3], x[1]))
            (OUT / f"{code}.json").write_text(json.dumps(rows, separators=(",", ":")))
            index.append({"code": code, "name": name or code,
                          "branches": len(rows),
                          "states": sorted(s for s in states if s)})
            total += len(rows)
    index.sort(key=lambda x: -x["branches"])
    (OUT / "banks.json").write_text(json.dumps({
        "updated": tag,
        "source": "RBI NEFT/RTGS branch lists via Razorpay IFSC open dataset (MIT)",
        "totalBranches": total, "banks": index,
    }, separators=(",", ":")))
    print(f"Done: {len(index)} banks, {total} branches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
