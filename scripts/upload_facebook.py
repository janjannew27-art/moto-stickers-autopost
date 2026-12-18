"""
Upload a vertical MP4 video directly to a Facebook Page as a Reel
using the Meta Graph API (v21.0).

Required environment variables (set as GitHub Repository Secrets):
  FB_PAGE_ID
  FB_PAGE_ACCESS_TOKEN  (Long-lived Page Access Token with pages_manage_posts)
"""

import os
from typing import Dict

GRAPH_VERSION = "v21.0"


def upload_to_facebook_reel(
    video_path: str,
    title: str,
    description: str,
) -> Dict[str, str]:
    import requests

    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    page_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()

    if not (page_id and page_token):
        raise RuntimeError(
            "Missing Facebook credentials. Set FB_PAGE_ID and FB_PAGE_ACCESS_TOKEN."
        )

    base = f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/video_reels"

    # Step 1: Initialize Reel upload session
    init_resp = requests.post(
        base,
        data={"upload_phase": "start", "access_token": page_token},
        timeout=30,
    )
    init_resp.raise_for_status()
    init_data = init_resp.json()
    video_id = init_data["video_id"]
    upload_url = init_data["upload_url"]

    # Step 2: Upload binary MP4 bytes
    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as f:
        data = f.read()

    up_resp = requests.post(
        upload_url,
        headers={
            "Authorization": f"OAuth {page_token}",
            "offset": "0",
            "file_size": str(file_size),
        },
        data=data,
        timeout=180,
    )
    up_resp.raise_for_status()

    # Step 3: Publish Reel with SEO description
    full_desc = f"{title.strip()}\n\n{description.strip()}"[:2200]
    fin_resp = requests.post(
        base,
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": full_desc,
            "access_token": page_token,
        },
        timeout=60,
    )
    fin_resp.raise_for_status()

    url = f"https://www.facebook.com/reel/{video_id}"
    print(f"[facebook] Reel published successfully! {url}")
    return {"video_id": str(video_id), "url": url}
