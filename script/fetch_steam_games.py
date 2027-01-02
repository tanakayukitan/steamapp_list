import json
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
API_KEY = os.getenv("STEAM_API_KEY")

STORE_ITEMS_URL = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/"
TAG_LIST_URL = "https://store.steampowered.com/tagdata/populartags/english"
BATCH_SIZE = 200
MAX_WORKERS = 8
MAX_ATTEMPTS = 6
MAX_TAGS_PER_APP = 10
MIN_REQUEST_INTERVAL = 0.35

_thread_state = threading.local()
_rate_lock = threading.Lock()
_next_request_at = 0.0
_cooldown_until = 0.0


def get_session():
    session = getattr(_thread_state, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": "YukiTool-SteamAppList/1.0"})
        _thread_state.session = session
    return session


def request_json(url, params=None, timeout=30):
    global _next_request_at, _cooldown_until
    last_error = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        with _rate_lock:
            now = time.time()
            start_at = max(now, _next_request_at, _cooldown_until)
            _next_request_at = start_at + MIN_REQUEST_INTERVAL
        wait = start_at - now
        if wait > 0:
            time.sleep(wait)
        try:
            response = get_session().get(url, params=params, timeout=timeout)
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else None
                except ValueError:
                    delay = None
                if delay is None or delay <= 0:
                    delay = min(30.0, 4.0 * attempt)
                with _rate_lock:
                    _cooldown_until = max(_cooldown_until, time.time() + delay)
                raise RuntimeError("HTTP 429")
            if response.status_code in (500, 502, 503, 504):
                raise RuntimeError(f"HTTP {response.status_code}")
            response.raise_for_status()
            return response.json()
        except Exception as error:
            last_error = error
            if attempt < MAX_ATTEMPTS:
                time.sleep(random.uniform(0.2, 0.6))
    raise RuntimeError(f"Request failed after {MAX_ATTEMPTS} attempts: {last_error}")


def fetch_all_games():
    all_apps = []
    last_appid = None
    page = 1

    print("Mulai fetch semua game Steam (no DLC)...")

    while True:
        print(f"  Fetching page {page}...")
        params = {
            "key": API_KEY,
            "max_results": 50000,
            "include_games": 1,
            "include_dlc": 0,
            "include_software": 1,
            "include_videos": 0,
            "include_hardware": 0,
        }

        if last_appid:
            params["last_appid"] = last_appid

        try:
            response = requests.get(
                "https://api.steampowered.com/IStoreService/GetAppList/v1/",
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
        except Exception as error:
            raise RuntimeError(f"Gagal mengambil page {page}: {error}") from error

        result = data.get("response")
        if not isinstance(result, dict):
            raise RuntimeError(f"Respons Steam API tidak valid pada page {page}")

        apps = result.get("apps", [])
        if not apps:
            if result.get("have_more_results", False):
                raise RuntimeError(f"Steam API mengembalikan data kosong pada page {page} tetapi masih ada hasil berikutnya")
            print("  Ga ada data lagi, selesai!")
            break

        for app in apps:
            all_apps.append({"appid": app["appid"], "name": app["name"]})

        print(f"  Dapet {len(apps)} games | Total: {len(all_apps)}")
        have_more = result.get("have_more_results", False)
        last_appid = result.get("last_appid")

        if not have_more or not last_appid:
            print("  Semua data udah ke-fetch!")
            break

        page += 1
        time.sleep(1)

    return all_apps


def fetch_tag_names():
    tags = request_json(TAG_LIST_URL, timeout=30)
    if not isinstance(tags, list):
        raise RuntimeError("Respons tag Steam tidak valid")
    return {int(tag["tagid"]): tag["name"] for tag in tags if "tagid" in tag and "name" in tag}


def fetch_store_metadata_batch(appids):
    payload = {
        "ids": [{"appid": appid} for appid in appids],
        "context": {"country_code": "US", "language": "english"},
        "data_request": {
            "include_assets": True,
            "include_tag_count": True,
        },
    }
    data = request_json(STORE_ITEMS_URL, params={"input_json": json.dumps(payload, separators=(",", ":"))}, timeout=60)
    response = data.get("response")
    if not isinstance(response, dict):
        raise RuntimeError("Respons metadata toko Steam tidak valid")
    items = response.get("store_items", [])
    result = {}
    for item in items:
        appid = item.get("appid")
        if appid is not None and item.get("success", 0):
            result[int(appid)] = item
    return result


def build_poster_path(item):
    assets = item.get("assets") if item else None
    if not isinstance(assets, dict):
        return None
    filename = assets.get("library_capsule") or assets.get("header")
    if not filename:
        return None
    url_format = assets.get("asset_url_format")
    if url_format:
        return url_format.replace("${FILENAME}", filename)
    appid = item.get("appid")
    if appid is not None:
        return f"steam/apps/{appid}/{filename}"
    return None


def build_poster_override(appid, poster):
    if not poster:
        return None
    path = poster.split("?", 1)[0]
    prefix = f"steam/apps/{appid}/"
    suffix = path[len(prefix):] if path.startswith(prefix) else path
    if suffix == "library_600x900.jpg":
        return None
    return suffix


def load_existing_metadata():
    full_path = ROOT / "steamapp_list_full.json"
    if not full_path.exists():
        return {}
    try:
        data = json.loads(full_path.read_text(encoding="utf-8"))
    except Exception as error:
        print(f"Warning: gagal baca cache metadata lama: {error}")
        return {}
    cached = {}
    for app in data.get("apps", []):
        if not isinstance(app, dict):
            continue
        if "poster" not in app or not isinstance(app.get("tag_ids"), list):
            continue
        poster = app.get("poster")
        tag_ids = app.get("tag_ids", [])
        if not poster and not tag_ids:
            continue
        appid = app.get("appid")
        if appid is not None:
            cached[int(appid)] = {"poster": poster, "tag_ids": tag_ids}
    return cached


def fetch_store_metadata(appids):
    batches = [appids[i:i + BATCH_SIZE] for i in range(0, len(appids), BATCH_SIZE)]
    metadata = {}
    failed_appids = set()
    completed = 0
    failed_batches = 0

    print(f"Fetch poster & tag buat {len(appids)} app dalam {len(batches)} batch...")
    if not batches:
        return metadata, failed_appids, failed_batches
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(fetch_store_metadata_batch, batch): batch for batch in batches}
        for future in as_completed(futures):
            batch = futures[future]
            try:
                metadata.update(future.result())
            except Exception as error:
                failed_batches += 1
                failed_appids.update(int(appid) for appid in batch)
                print(f"  Warning: batch gagal ({len(batch)} app): {error}")
            completed += 1
            if completed % 25 == 0 or completed == len(batches):
                print(f"  Progress batch {completed}/{len(batches)} | metadata: {len(metadata)}")

    return metadata, failed_appids, failed_batches


def main():
    if not API_KEY:
        raise SystemExit("API key ga ketemu! Pastiin STEAM_API_KEY tersedia di environment atau .env")

    games = fetch_all_games()
    if not games:
        raise RuntimeError("Fetch selesai tanpa data game; file lama tidak akan ditimpa")

    tag_names = fetch_tag_names()
    cached_metadata = load_existing_metadata()
    appids = [game["appid"] for game in games]
    pending_appids = [appid for appid in appids if appid not in cached_metadata]
    print(f"Cache metadata: {len(appids) - len(pending_appids)} app | perlu fetch: {len(pending_appids)} app")
    metadata, failed_appids, failed_batches = fetch_store_metadata(pending_appids)

    game_records = []
    tag_counts = {}
    poster_count = 0
    tagged_count = 0

    for game in games:
        appid = game["appid"]
        name = game["name"]
        cached = cached_metadata.get(appid)
        if cached is not None:
            poster = cached["poster"]
            tag_ids = []
            for raw_tag in cached["tag_ids"]:
                try:
                    tag_id = int(raw_tag)
                except (TypeError, ValueError):
                    continue
                if tag_id in tag_names and tag_id not in tag_ids:
                    tag_ids.append(tag_id)
                if len(tag_ids) >= MAX_TAGS_PER_APP:
                    break
        else:
            item = metadata.get(appid, {})
            poster = build_poster_path(item)

            raw_tags = item.get("tagids") if item else None
            tag_ids = []
            if isinstance(raw_tags, list):
                for raw_tag in raw_tags:
                    try:
                        tag_id = int(raw_tag)
                    except (TypeError, ValueError):
                        continue
                    if tag_id in tag_names and tag_id not in tag_ids:
                        tag_ids.append(tag_id)
                    if len(tag_ids) >= MAX_TAGS_PER_APP:
                        break

        if poster:
            poster_count += 1
        if tag_ids:
            tagged_count += 1
            for tag_id in tag_ids:
                tag_counts[tag_id] = tag_counts.get(tag_id, 0) + 1

        game_records.append((appid, name, poster, tag_ids))

    palette_ids = sorted(tag_counts, key=lambda tag_id: (-tag_counts[tag_id], tag_names[tag_id]))
    tag_index = {tag_id: index for index, tag_id in enumerate(palette_ids)}

    compact_tags = [[tag_id, tag_names[tag_id]] for tag_id in palette_ids]
    full_tags = {str(tag_id): tag_names[tag_id] for tag_id in sorted(palette_ids)}

    compact_apps = []
    full_apps = []
    poster_overrides = {}
    for appid, name, poster, tag_ids in game_records:
        compact_app = {"i": appid, "n": name}
        if not poster:
            compact_app["p"] = 0
        if tag_ids:
            compact_app["t"] = [tag_index[tag_id] for tag_id in tag_ids]
        compact_apps.append(compact_app)

        full_app = {"appid": appid, "name": name, "poster": poster, "tag_ids": tag_ids}
        full_apps.append(full_app)

        override = build_poster_override(appid, poster)
        if override:
            poster_overrides[str(appid)] = override

    compact_output = {"total": len(games), "tags": compact_tags, "apps": compact_apps}
    full_output = {"total": len(games), "tags": full_tags, "apps": full_apps}
    posters_output = {"apps": poster_overrides}

    compact_path = ROOT / "steamapp_list.json"
    full_path = ROOT / "steamapp_list_full.json"
    posters_path = ROOT / "steamapp_posters.json"
    compact_temp = compact_path.with_suffix(".json.tmp")
    full_temp = full_path.with_suffix(".json.tmp")
    posters_temp = posters_path.with_suffix(".json.tmp")

    try:
        compact_temp.write_text(
            json.dumps(compact_output, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        full_temp.write_text(
            json.dumps(full_output, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        posters_temp.write_text(
            json.dumps(posters_output, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        compact_temp.replace(compact_path)
        full_temp.replace(full_path)
        posters_temp.replace(posters_path)
    finally:
        compact_temp.unlink(missing_ok=True)
        full_temp.unlink(missing_ok=True)
        posters_temp.unlink(missing_ok=True)

    print(
        f"\nDone! Total {len(games)} games | poster: {poster_count} | poster overrides: {len(poster_overrides)} "
        f"| tags: {tagged_count} | unique tags: {len(compact_tags)} | failed batches: {failed_batches} "
        f"| failed apps: {len(failed_appids)}"
    )


if __name__ == "__main__":
    main()
