"""
Upload a vertical MP4 Short to YouTube using YouTube Data API v3 and a stored OAuth refresh token.

Required environment variables (set as GitHub Repository Secrets):
  YOUTUBE_CLIENT_ID
  YOUTUBE_CLIENT_SECRET
  YOUTUBE_REFRESH_TOKEN

Optional:
  YOUTUBE_PRIVACY_STATUS  ('public', 'unlisted', or 'private'; default: 'public')
"""

import os
from typing import Dict, List

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def upload_to_youtube(
    video_path: str,
    title: str,
    description: str,
    tags: List[str],
    category_id: str = "22",
) -> Dict[str, str]:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    privacy = os.environ.get("YOUTUBE_PRIVACY_STATUS", "public").strip() or "public"

    if not (client_id and client_secret and refresh_token):
        raise RuntimeError(
            "Missing YouTube credentials. Set YOUTUBE_CLIENT_ID, "
            "YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN."
        )

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )
    creds.refresh(Request())

    youtube = build("youtube", "v3", credentials=creds)

    clean_title = title.strip()[:100]
    clean_tags: List[str] = []
    total_len = 0
    for tag in tags:
        t = tag.strip()
        if not t:
            continue
        if total_len + len(t) + 1 > 450:
            break
        clean_tags.append(t)
        total_len += len(t) + 1

    body = {
        "snippet": {
            "title": clean_title,
            "description": description.strip()[:5000],
            "tags": clean_tags,
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[youtube] Upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    url = f"https://www.youtube.com/shorts/{video_id}"
    print(f"[youtube] Uploaded successfully! {url}")
    return {"video_id": video_id, "url": url}
