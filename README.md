# Steam App List

A periodically updated list of Steam games and software from the Steam Store API.

## Files

| File | Format | Description |
|---|---|---|
| [`steamapp_list.json`](steamapp_list.json) | Compact JSON | Smaller file using `i` for app ID, `n` for name, optional `p: 0` when no poster is available, and optional `t` for indexes into the top-level `tags` palette. |
| [`steamapp_posters.json`](steamapp_posters.json) | Compact JSON | Maps app IDs to poster suffixes that differ from `steam/apps/<appid>/library_600x900.jpg`, relative to `https://shared.fastly.steamstatic.com/store_item_assets/`. |
| [`steamapp_list_full.json`](steamapp_list_full.json) | Pretty JSON | Readable JSON using `appid`, `name`, `poster`, and `tag_ids`. |

The list files contain a `total` count, tag metadata, and an `apps` array. In the compact file, `tags` is an array of `[tag_id, name]` pairs ordered by popularity and `t` holds indexes into that array. In the full file, `tags` maps tag IDs to names and each app includes up to 10 `tag_ids` plus its `poster` path relative to `https://shared.fastly.steamstatic.com/store_item_assets/`. The posters file contains an `apps` object with app ID keys and poster suffixes; apps not listed use `library_600x900.jpg` under `https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/<appid>/`. Query timestamps are omitted. DLC, videos, and hardware are excluded; games and software are included.

## Updates

GitHub Actions fetches the list daily at 00:00 UTC (07:00 WIB) and commits changes automatically. Poster and tag metadata is fetched from Steam's store browse API and cached from the previous run, so later runs only fetch new apps.

Steam apps: **215,587**

Last successful fetch: **2027-01-02 01:56:38 UTC**

You can also trigger an update manually from the [Actions tab](../../actions/workflows/update-steam-games.yml).
