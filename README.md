# Steam App List

A periodically updated list of Steam games and software from the Steam Store API.

## Files

| File | Format | Description |
|---|---|---|
| [`steamapp_list.json`](steamapp_list.json) | Compact JSON | Smaller file using `i` for app ID and `n` for name. |
| [`steamapp_list_full.json`](steamapp_list_full.json) | Pretty JSON | Readable JSON using `appid` and `name`. |

Both files contain a `total` count and an `apps` array. DLC, videos, and hardware are excluded; games and software are included.

## Updates

GitHub Actions fetches the list daily at 00:00 UTC (07:00 WIB) and commits changes automatically.

Steam apps: **207,170**

Last successful fetch: **2026-12-06 04:52:53 UTC**

You can also trigger an update manually from the [Actions tab](../../actions/workflows/update-steam-games.yml).
