# Moto Stickers — Beginner Step-by-Step Guide (Free GitHub Auto-Post)

This system automatically creates a **new vertical stickman Short every 4 hours** (6 videos/day) with:
- A **new 3-word mindset topic** (36 built-in + optional infinite topics with free Gemini API)
- A **new visual scene** (cycles through **12 different scenes** so consecutive videos always look fresh!)
- A **new accent color** (`Gold`, `Green`, `Blue`, `Purple`, `Orange`, `Cyan`)
- **SEO title, description, hashtags, and tags**
- Direct automatic upload to **YouTube Shorts** and your **Facebook Page (Reels)**

### All 12 Rotating Scenes
1. `falling_floor` — Crumbling tiles over the void
2. `burning_rope` — Fire eating across a burning rope
3. `rising_water` — Floodwater rising around stepping pillars
4. `steep_climb` — Steep mountain slope with wind streaks
5. `breaking_bridge` — Glass panels shattering downward
6. `wall_breaker` — Stone walls blocking the finish line
7. `laser_gates` — Pulsing security laser gates sweeping the corridor
8. `moving_trains` — Speeding express trains with headlights
9. `collapsing_bridge` — Suspension bridge snapping plank by plank
10. `spike_pit` — Narrow ledges stretched over razor-sharp spikes
11. `rolling_boulder` — Giant rotating stone boulder chasing the runners
12. `moving_platforms` — Hovering sky platforms drifting up and down

---

## Step 1: Create Your Free GitHub Repository
1. Go to [github.com](https://github.com/) and create a free account.
2. Click the **+** icon (top right) → **New repository**.
3. Name it `moto-stickers-autopost`, select **Public** (free unlimited automation minutes), and click **Create repository**.
4. Unzip the downloaded folder on your computer.
5. In your new GitHub repo, click **Add file → Upload files**, drag everything inside the unzipped folder (including the hidden `.github` folder!), and click **Commit changes**.

*(Tip: On Windows/Mac, press `Ctrl+H` or `Cmd+Shift+.` if you can't see `.github`.)*

---

## Step 2: Connect Your YouTube Channel (Free)
1. Go to [console.cloud.google.com](https://console.cloud.google.com/) and sign in with your Google account.
2. Click **Select a project → New Project** → name it `MotoStickersAuto` → click **Create**.
3. Open **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
4. Go to **APIs & Services → OAuth consent screen**:
   - Choose **External** → fill App name (`MotoStickersAuto`) and your email → save.
   - Under **Test users**, add your own YouTube channel Gmail address.
5. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Desktop app** → click **Create**.
   - Click **Download JSON** and rename the file to `client_secret.json`.
6. Put `client_secret.json` in your unzipped project folder, open Terminal / Command Prompt in that folder, and run:
   ```bash
   pip install -r requirements.txt
   python3 scripts/get_youtube_token.py
   ```
7. A browser window opens — sign in to your YouTube channel and allow access. Copy the 3 values printed in Terminal:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`

---

## Step 3: Connect Your Facebook Page (Free)
1. Go to [developers.facebook.com](https://developers.facebook.com/) and sign in.
2. Click **My Apps → Create App** → choose **Other → Business** → give it a name and click **Create**.
3. Open **Tools → Graph API Explorer** (top menu).
4. Select your new app, click **User or Page → Get Page Access Token**, and add these permissions:
   - `pages_manage_posts`
   - `pages_read_engagement`
   - `pages_show_list`
5. Click **Generate Access Token**, approve your Page, and select your Page from the dropdown.
6. Copy:
   - `FB_PAGE_ID` (your Page's numeric ID, found in Page → About → Page Transparency)
   - `FB_PAGE_ACCESS_TOKEN` (the generated Page token)

*(For a token that does not expire after 1 hour, exchange it via Meta's Access Token Debugger → **Extend Access Token**.)*

---

## Step 4: (Optional) Infinite AI Topics & SEO for Free
1. Go to [aistudio.google.com](https://aistudio.google.com/) and click **Get API key → Create API key**.
2. Copy the key (`GEMINI_API_KEY`). If you skip this step, the system still works using the 36 built-in topics and SEO templates.

---

## Step 5: Paste Your Secrets into GitHub
1. Open your GitHub repository → click **Settings** tab (top).
2. Left menu: **Secrets and variables → Actions**.
3. Click **New repository secret** and add each one:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`
   - `FB_PAGE_ID`
   - `FB_PAGE_ACCESS_TOKEN`
   - `GEMINI_API_KEY` *(optional)*

---

## Step 6: Test Once & Turn On Autopilot
1. Click the **Actions** tab in your GitHub repo.
2. Click **Moto Stickers Auto-Post (YouTube + Facebook)** on the left.
3. Click **Run workflow** → set `dry_run` to **`true`** → click **Run workflow**.
4. Wait ~2 minutes, click the finished run, and download **`latest-short-*`** at the bottom to watch your generated video (`short.mp4`) and check `metadata.json`.
5. Once it looks good, do nothing — GitHub automatically creates and posts a brand-new video **every 4 hours (6 videos/day)**!
