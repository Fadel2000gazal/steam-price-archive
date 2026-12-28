#!/usr/bin/env python3
"""Copies the archive into Open-SteamDB's file layout, so it can be imported there.

VIBE CODED: an AI (Claude) wrote this code from the owner's ideas. Please review it before you rely on it.

    pip install brotli
    python export_osdb.py SA SAR out        all apps
    python export_osdb.py SA SAR out dlc    only one type

Writes out/<folder>/<AppID>/prices/<CURRENCY>.json.br with the same "history" fields. Packages and bundles
have no place in that layout, so they are left out.
"""
import datetime, glob, json, os, sys

import brotli


def main(country, currency, out, only=None):
    count = 0
    for path in glob.glob(os.path.join("data", country, "app", "*.json")):
        with open(path, encoding="utf-8") as f:
            items = json.load(f)
        for number, item in items.items():
            if only and item["type"] != only:
                continue
            history = []
            for at, price, *rest in item["prices"]:
                time = datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
                history.append({"at": time, "current": price, "regular": rest[0] if rest else None, "discount": rest[1] if rest else 0,
                                "currency": currency, "price_status": "unavailable" if price is None else "available" if price else "free",
                                "steam_url": f"https://store.steampowered.com/app/{number}/?cc={country.lower()}"})
            folder = os.path.join(out, f"{int(number) % 256:02x}", number, "prices")
            os.makedirs(folder, exist_ok=True)
            data = {"appid": int(number), "country": country, "currency": currency, "group": currency, "unit": "scale100", "history": history}
            with open(os.path.join(folder, currency + ".json.br"), "wb") as f:
                f.write(brotli.compress(json.dumps(data, separators=(",", ":")).encode()))
            count += 1
    print(count, "items written to", out)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:5])
