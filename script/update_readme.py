from datetime import datetime, timezone
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"
timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
content = README_PATH.read_text(encoding="utf-8")
content, count = re.subn(
    r"^Last successful fetch: \*\*.*?\*\*$",
    f"Last successful fetch: **{timestamp}**",
    content,
    count=1,
    flags=re.MULTILINE,
)
if count == 0:
    content = content.rstrip() + f"\n\nLast successful fetch: **{timestamp}**\n"
README_PATH.write_text(content.rstrip() + "\n", encoding="utf-8")
