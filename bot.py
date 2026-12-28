#!/usr/bin/env python3
"""Saves the price of everything on Steam once a day, and only writes what changed.

VIBE CODED: an AI (Claude) wrote this code from the owner's ideas. Please review it before you rely on it.

    python bot.py            save today's prices
    python bot.py --check    ask Steam for a few items and save nothing

Needs only Python. No key and no account. Countries are set with COUNTRIES, e.g. "SA,US".
"""
import gzip, html, json, os, sys, time, urllib.error, urllib.parse, urllib.request

API = os.environ.get("STEAM_API", "https://api.steampowered.com")
DATA = os.environ.get("DATA_DIR", "data")
COUNTRIES = [c.strip().upper() for c in os.environ.get("COUNTRIES", "SA").split(",") if c.strip()]
PAUSE = float(os.environ.get("PAUSE", "2"))  # seconds between requests, to be polite to Steam
AGENT = "steam-price-archive (+https://github.com/%s)" % os.environ.get("GITHUB_REPOSITORY", "unknown")
PAGE = 1000
KINDS = {"app": "appid", "sub": "packageid", "bundle": "bundleid"}
TYPES = {0: "game", 1: "demo", 2: "mod", 3: "movie", 4: "dlc", 5: "guide", 6: "software", 7: "video", 8: "series",
         9: "episode", 10: "hardware", 11: "music", 12: "beta", 13: "tool", 14: "advertising"}


class SteamError(Exception):
    pass


def ask(service, body):
    """One request to Steam. Waits longer after each failure and gives up after six."""
    url = f"{API}/{service}/v1/?input_json=" + urllib.parse.quote(json.dumps(body, separators=(",", ":")))
    problem = ""
    for attempt in range(6):
        time.sleep(PAUSE if not attempt else 0)
        wait = PAUSE * 5 * 2 ** attempt
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(request, timeout=90) as answer:
                raw = answer.read()
                if answer.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return json.loads(raw)["response"]
        except urllib.error.HTTPError as e:
            problem = f"HTTP {e.code}"
            after = e.headers.get("Retry-After", "")
            wait = max(wait, min(int(after), 900)) if after.isdigit() else wait
            if e.code in (400, 401, 403, 404):
                break  # asking again will not help
        except (OSError, ValueError, KeyError) as e:
            problem = f"{type(e).__name__}: {e}"
        if attempt < 5:
            time.sleep(wait)
    raise SteamError(problem)


def context(country):
    return {"language": "english", "country_code": country}


def price_of(option):
    """[price, full price, discount %, sale end], in cents."""
    price = int(option["final_price_in_cents"])
    cut = option.get("discount_pct") or 0
    ends = [d["discount_end_date"] for d in option.get("active_discounts") or [] if d.get("discount_end_date")]
    return [price, int(option.get("original_price_in_cents") or price), cut, min(ends) if cut and ends else None]


def read_item(item):
    """(kind, id, name, type, price) for the item itself and for the packages and bundles sold on its page."""
    found = []
    best = item.get("best_purchase_option") or {}
    kind = {0: "app", 1: "sub", 2: "bundle"}.get(item.get("item_type", 0))
    if best.get("final_price_in_cents") is not None:
        price = price_of(best)
    else:
        price = [0, 0, 0, None] if item.get("is_free") else None
    if kind and item.get("id") and item.get("success") == 1:
        found.append((kind, item["id"], item.get("name", ""), TYPES.get(item.get("type", 0), "other") if kind == "app" else kind, price))
    for option in item.get("purchase_options") or []:
        for other in ("sub", "bundle"):
            number = option.get(KINDS[other])
            # An app's own package costs the same as the app, so it is not saved twice.
            if number and number != best.get(KINDS[other]) and option.get("final_price_in_cents") is not None:
                found.append((other, number, option.get("purchase_option_name", ""), other, price_of(option)))
    return found


class Archive:
    """data/<country>/<kind>/<000-999>.json, one item per line. The file is (id // 10) % 1000."""

    def __init__(self, country):
        self.folder = os.path.join(DATA, country)
        self.items = {}
        self.dirty = set()
        self.changes = 0
        for kind in KINDS:
            folder = os.path.join(self.folder, kind)
            for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    for number, item in json.load(f).items():
                        self.items[kind, int(number)] = item

    def save_price(self, kind, number, name, type_, price, now):
        """Adds a line only when the price, the full price or the discount changed."""
        item = self.items.get((kind, number))
        if item is None:
            if price is None:
                return  # not for sale yet
            item = self.items[kind, number] = {"name": "", "type": type_, "prices": []}
        name = html.unescape(name or "").strip()
        if (name and name != item["name"]) or type_ != item["type"]:
            item.update(name=name or item["name"], type=type_)
            self.dirty.add((kind, number // 10 % 1000))
        rows = item["prices"]
        last = rows[-1] if rows else None
        row = [now, None] if price is None else [now] + (price if price[3] else price[:3])
        if last and last[1:4] == row[1:4]:
            old_end = last[4] if len(last) > 4 else None
            new_end = row[4] if len(row) > 4 else None
            if old_end == new_end or not new_end:
                return
            if not old_end or now <= old_end + 3600:
                last[4:] = [new_end]  # the same sale, but its end moved
                self.dirty.add((kind, number // 10 % 1000))
                return
            # The old sale had ended, so this is a new one at the same price.
        rows.append(row)
        self.changes += 1
        self.dirty.add((kind, number // 10 % 1000))

    def write(self):
        files = {}
        for (kind, number), item in self.items.items():
            place = (kind, number // 10 % 1000)
            if place in self.dirty:
                files.setdefault(place, []).append((number, item))
        for (kind, place), items in files.items():
            folder = os.path.join(self.folder, kind)
            os.makedirs(folder, exist_ok=True)
            lines = [f'"{n}":' + json.dumps(i, ensure_ascii=False, separators=(",", ":")) for n, i in sorted(items)]
            path = os.path.join(folder, f"{place:03}.json")
            with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
                f.write("{\n" + ",\n".join(lines) + "\n}\n")
            os.replace(path + ".tmp", path)
        self.dirty.clear()


def scan(country, filters, archive, seen):
    """Reads one whole list page by page. True if (almost) all of it was read."""
    start, total, size, got = 0, None, PAGE, set()
    while total is None or start < total:
        try:
            answer = ask("IStoreQueryService/Query", {
                "query": {"start": start, "count": size, "sort": 1, "filters": {"type_filters": filters}},
                "context": context(country), "data_request": {"include_all_purchase_options": True}})
        except SteamError as e:
            if size > 125:
                size //= 2
                print(f"  Trouble at {start} ({e}). Trying {size} at a time.", flush=True)
                continue
            print(f"  Stopped at {start} of {total}: {e}", flush=True)
            return False
        total = answer.get("metadata", {}).get("total_matching_records", 0)
        items = answer.get("store_items") or []
        if not items:
            break
        now = int(time.time())
        for item in items:
            got.add(item.get("id"))
            for kind, number, name, type_, price in read_item(item):
                seen.add((kind, number))
                archive.save_price(kind, number, name, type_, price, now)
        start += len(items)
        if start % 25000 < len(items):
            print(f"  {start} of {total}", flush=True)
    return bool(total) and len(got) >= total * 0.98


def check_missing(country, archive, seen):
    """Items that were for sale before but are not in today's lists: ask for each one before saying it is gone."""
    known = [key for key, item in archive.items.items() if item["prices"] and item["prices"][-1][1] is not None]
    missing = [key for key in known if key not in seen]
    if len(missing) > max(2000, len(known) * 0.1):
        print(f"  {len(missing)} items missing at once. That looks like a Steam problem, so nothing was marked.")
        return
    for i in range(0, len(missing), 200):
        part = missing[i:i + 200]
        try:
            answer = ask("IStoreBrowseService/GetItems", {
                "ids": [{KINDS[kind]: number} for kind, number in part], "context": context(country), "data_request": {}})
        except SteamError as e:
            print(f"  Could not check missing items: {e}")
            return
        now = int(time.time())
        kinds = {0: "app", 1: "sub", 2: "bundle"}
        for item in answer.get("store_items") or []:
            key = (kinds.get(item.get("item_type", 0)), item.get("id"))
            if key not in part:
                continue
            old = archive.items[key]
            price = next((f[4] for f in read_item(item) if f[:2] == key), None)
            archive.save_price(*key, item.get("name") or old["name"], old["type"], price, now)


def main():
    if "--check" in sys.argv:
        for country in COUNTRIES:
            answer = ask("IStoreBrowseService/GetItems", {
                "ids": [{"appid": 1245620}, {"appid": 2778580}], "context": context(country), "data_request": {}})
            for item in answer["store_items"]:
                print(country, item["name"], (item.get("best_purchase_option") or {}).get("formatted_final_price"))
            print("Steam answers. Everything on its list:", ask("IStoreQueryService/Query", {
                "query": {"count": 1, "filters": {"type_filters": {"include_apps": True}}},
                "context": context(country), "data_request": {}})["metadata"]["total_matching_records"])
        return 0

    path = os.path.join(DATA, "status.json")
    try:
        with open(path, encoding="utf-8") as f:
            status = json.load(f)
    except (OSError, ValueError):
        status = {}
    all_good = True
    for country in COUNTRIES:
        started = time.time()
        if os.environ.get("SKIP_IF_DONE") and started - status.get(country, {}).get("complete", 0) < 12 * 3600:
            print(f"{country}: already saved today")
            continue
        print(f"{country}: reading prices", flush=True)
        archive, seen = Archive(country), set()
        complete = scan(country, {"include_apps": True}, archive, seen)
        complete = scan(country, {"include_packages": True}, archive, seen) and complete
        if complete:
            check_missing(country, archive, seen)
        archive.write()
        old = status.get(country, {})
        status[country] = {"last_run": int(started), "complete": int(started) if complete else old.get("complete", 0),
                           "items": len(archive.items), "changes": archive.changes}
        os.makedirs(DATA, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(status, f, indent=1)
            f.write("\n")
        print(f"{country}: {len(archive.items)} items, {archive.changes} price changes, "
              f"{'complete' if complete else 'NOT complete'}, {round((time.time() - started) / 60)} minutes")
        all_good = all_good and complete
    return 0 if all_good else 1


if __name__ == "__main__":
    sys.exit(main())
