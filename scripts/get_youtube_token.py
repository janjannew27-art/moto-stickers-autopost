"""
One-time helper script to generate a YouTube OAuth Refresh Token
for your GitHub Actions secrets.

Run this ONCE on your local computer:
  1. Download OAuth Desktop credentials JSON from Google Cloud Console
     and save it as client_secret.json in this folder.
  2. Run: python3 scripts/get_youtube_token.py
  3. Sign in with your YouTube channel Google account.
  4. Copy the printed YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and
     YOUTUBE_REFRESH_TOKEN into your GitHub Repo -> Settings -> Secrets.
"""

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main():
    flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print("\n=== Copy these into GitHub Secrets ===")
    print(f"YOUTUBE_CLIENT_ID     = {creds.client_id}")
    print(f"YOUTUBE_CLIENT_SECRET = {creds.client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN = {creds.refresh_token}")


if __name__ == "__main__":
    main()
