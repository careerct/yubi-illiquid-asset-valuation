"""Download explicitly configured direct public-file URLs.

No portal scraping or access-control bypass is attempted. Add only direct
download URLs permitted by the source provider.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]


def collect_manifest(manifest_path: Path):
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"{manifest_path} not found. Copy data/source_manifest.example.csv "
            "to data/source_manifest.csv and add verified direct URLs."
        )
    with manifest_path.open(newline="", encoding="utf-8-sig") as handle:
        entries = list(csv.DictReader(handle))
    results = []
    with httpx.Client(
        timeout=httpx.Timeout(45.0, connect=15.0),
        follow_redirects=True,
        headers={"User-Agent": "Yubi-Illiquid-Asset-Valuation/1.0"},
    ) as client:
        for entry in entries:
            name = (entry.get("source_name") or "").strip()
            url = (entry.get("url") or "").strip()
            relative = (entry.get("relative_path") or "").strip()
            if not name or not url.startswith(("https://", "http://")) or not relative:
                results.append({
                    "source_name": name, "url": url, "status": "skipped",
                    "reason": "source_name, HTTP(S) url and relative_path are required",
                })
                continue
            destination = (ROOT / relative).resolve()
            if ROOT.resolve() not in destination.parents:
                results.append({
                    "source_name": name, "url": url, "status": "rejected",
                    "reason": "relative_path must remain inside project root",
                })
                continue
            try:
                response = client.get(url)
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if "text/html" in content_type.lower():
                    raise ValueError(
                        "The URL returned HTML, not a direct dataset file. "
                        "Use a documented file URL or manually export the data."
                    )
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(response.content)
                results.append({
                    "source_name": name, "url": url, "status": "downloaded",
                    "saved_to": str(destination.relative_to(ROOT)),
                    "bytes": len(response.content),
                    "sha256": hashlib.sha256(response.content).hexdigest(),
                    "content_type": content_type,
                    "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                })
            except Exception as exc:
                results.append({
                    "source_name": name, "url": url, "status": "failed",
                    "reason": str(exc),
                })
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "download_manifest_report.json").write_text(
        json.dumps(results, indent=2)
    )
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest", default=str(ROOT / "data" / "source_manifest.csv")
    )
    args = parser.parse_args()
    result = collect_manifest(Path(args.manifest))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
