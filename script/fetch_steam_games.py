import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
API_KEY = os.getenv("STEAM_API_KEY")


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


def main():
    if not API_KEY:
        raise SystemExit("API key ga ketemu! Pastiin STEAM_API_KEY tersedia di environment atau .env")

    games = fetch_all_games()
    if not games:
        raise RuntimeError("Fetch selesai tanpa data game; file lama tidak akan ditimpa")

    compact_output = {
        "total": len(games),
        "apps": [{"i": game["appid"], "n": game["name"]} for game in games],
    }
    full_output = {"total": len(games), "apps": games}

    compact_path = ROOT / "steamapp_list.json"
    full_path = ROOT / "steamapp_list_full.json"
    compact_temp = compact_path.with_suffix(".json.tmp")
    full_temp = full_path.with_suffix(".json.tmp")

    try:
        compact_temp.write_text(
            json.dumps(compact_output, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        full_temp.write_text(
            json.dumps(full_output, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        compact_temp.replace(compact_path)
        full_temp.replace(full_path)
    finally:
        compact_temp.unlink(missing_ok=True)
        full_temp.unlink(missing_ok=True)

    print(f"\nDone! Total {len(games)} games disimpen ke kedua file JSON")


if __name__ == "__main__":
    main()
