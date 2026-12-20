import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()

if not PAGE_ID or not ACCESS_TOKEN:
    raise SystemExit("Missing FB_PAGE_ID or FB_PAGE_ACCESS_TOKEN repository secrets.")

fields = "id,message,created_time,permalink_url,full_picture,attachments{media_type,media,url,subattachments}"
query = urlencode({"fields": fields, "limit": 2, "access_token": ACCESS_TOKEN})
endpoint = f"https://graph.facebook.com/v27.0/{PAGE_ID}/posts?{query}"
request = Request(endpoint, headers={"User-Agent": "RyuseiTridentsWebsiteFeed/1.0"})

try:
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
except HTTPError as exc:
    detail = exc.read().decode("utf-8", errors="replace")
    try:
        error = json.loads(detail).get("error", {})
        message = error.get("message", "Facebook Graph API request failed")
        code = error.get("code", "unknown")
    except Exception:
        message, code = "Facebook Graph API request failed", "unknown"
    raise SystemExit(f"Facebook API error {code}: {message}") from None
except (URLError, TimeoutError) as exc:
    raise SystemExit(f"Could not reach Facebook Graph API: {exc}") from None

if "error" in payload:
    error = payload["error"]
    raise SystemExit(f"Facebook API error {error.get('code', 'unknown')}: {error.get('message', 'Unknown error')}")

def first_image(post):
    if post.get("full_picture"):
        return post["full_picture"]
    attachments = (post.get("attachments") or {}).get("data") or []
    for attachment in attachments:
        media = attachment.get("media") or {}
        image = media.get("image") or {}
        if image.get("src"):
            return image["src"]
        for sub in (attachment.get("subattachments") or {}).get("data") or []:
            sub_image = ((sub.get("media") or {}).get("image") or {}).get("src")
            if sub_image:
                return sub_image
    return None

posts = []
for item in payload.get("data", []):
    post_id = item.get("id")
    if not post_id:
        continue
    posts.append({
        "id": post_id,
        "message": item.get("message", ""),
        "created_time": item.get("created_time"),
        "permalink_url": item.get("permalink_url") or f"https://www.facebook.com/{post_id}",
        "image": first_image(item),
    })

feed = {
    "page": "Ryusei Tridents",
    "page_url": "https://www.facebook.com/ryuseitridents",
    "updated_at": datetime.now(timezone.utc).isoformat(),
    "posts": posts,
}
output = Path("facebook-feed.json")
output.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Saved {len(posts)} Facebook posts to {output}.")
