# Koi Koi Instagram automation

Makes, publishes, and learns from Instagram content for the Koi Koi page. Runs entirely on GitHub; no computer needs to stay on.

## How it works

1. Claude adds a new post as a folder under `posts/` (media + `post.json`) and opens a pull request.
2. **Merging the pull request is the approval.** Approved reels go live at **19:00 IST**, one per day, oldest first (the always-on `Engage` loop runs `scripts/ig.py due`). To post immediately, run `Publish approved posts NOW` by hand.
3. The `Collect insights` workflow runs daily at 09:00 IST and appends a snapshot per post (first 30 days) to `data/metrics.csv`.
4. Claude reads `data/metrics.csv`, updates `LEARNINGS.md`, and shapes the next posts around what is working.

## Making a reel

**House format: laptop preview.** `python scripts/make_laptop_reel.py posts/<post-id>` puts a hook line on the black top band and the yellow `Comment "..." For link` box over laptop footage of a card playing (footage in `assets/footage/`). One footage clip per card; new hooks and music make new reels.

Older text-only style: 
`python scripts/make_reel.py posts/<post-id>` renders `reel.mp4` and `cover.jpg` from the folder's `reel.json`, using the Koi Koi brand guideline (fonts in `assets/fonts`, logo in `assets/logo_icon.png`). See the docstring in `scripts/make_reel.py` for the spec.

## Post format

One folder per post, e.g. `posts/2026-12-01-sorry-card-01/`, containing the media and a `post.json` (see `posts/_example/post.json`).

- `type`: `reel`, `image`, or `carousel`
- `media`: file names in the folder (one for reel/image, 2-10 for carousel). Images must be JPEG.
- `audio_id`: Instagram music to attach (from the `Find music` workflow). `needs_music: true` blocks publishing until one is set.
- `cover`: optional JPEG used as the reel's cover.
- `tags`: free-form labels used for learning (topic, hook, format, length). Keep the vocabulary consistent.
- Folders starting with `_` are ignored.

## One-time setup

1. **Repo must be public.** Instagram downloads media from a public URL, and the workflow serves it from this repo's raw file URL. (Everything in it is content headed for Instagram anyway; the token lives in secrets, never in files.)
2. **Create the token (Unified login).** In the Meta developer app, under the Instagram use case -> API setup with Unified login, create a configuration with a system-user access token. Assign only the Koi Koi automation Instagram account (no ad account). Permissions needed: `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`. The new Instagram account must first be added to the app's own business portfolio (not the Inkpen one).
3. **Add two repository secrets** (Settings -> Secrets and variables -> Actions):
   - `IG_TOKEN`: the long-lived token
   - `IG_USER_ID`: the Instagram account ID shown next to the token
4. **Check it.** Run the `Check token` workflow from the Actions tab. It prints the username the token will post to. System-user tokens do not expire.

## Testing without posting

`DRY_RUN=1 MEDIA_BASE_URL=https://example.com python scripts/ig.py publish` prints the API calls without making them.
