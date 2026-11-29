from datetime import datetime, timezone
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"
timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
data = json.loads((ROOT / "steamapp_list.json").read_text(encoding="utf-8"))
total = data["total"]
if total != len(data["apps"]):
    raise ValueError("Steam app total does not match the apps array")
content = README_PATH.read_text(encoding="utf-8")

updates = {
    r"^Steam apps: \*\*.*?\*\*$": f"Steam apps: **{total:,}**",
    r"^Last successful fetch: \*\*.*?\*\*$": f"Last successful fetch: **{timestamp}**",
}

for pattern, replacement in updates.items():
    content, count = re.subn(pattern, replacement, content, count=1, flags=re.MULTILINE)
    if count == 0:
        content = content.rstrip() + f"\n\n{replacement}\n"

README_PATH.write_text(content.rstrip() + "\n", encoding="utf-8")
