# Koi Koi Instagram automation

Makes, publishes, and learns from Instagram content for the Koi Koi page. Runs entirely on GitHub; no computer needs to stay on.

## How it works

1. Claude adds a new post as a folder under `posts/` (media + `post.json`) and opens a pull request.
2. **Merging the pull request is the approval.** The `Publish approved posts` workflow then publishes it to Instagram and records it in `data/published.json`.
3. The `Collect insights` workflow runs daily at 09:00 IST and appends a snapshot per post (first 30 days) to `data/metrics.csv`.
4. Claude reads `data/metrics.csv`, updates `LEARNINGS.md`, and shapes the next posts around what is working.

## Post format

One folder per post, e.g. `posts/2026-12-01-sorry-card-01/`, containing the media and a `post.json` (see `posts/_example/post.json`).

- `type`: `reel`, `image`, or `carousel`
- `media`: file names in the folder (one for reel/image, 2-10 for carousel). Images must be JPEG.
- `tags`: free-form labels used for learning (topic, hook, format, length). Keep the vocabulary consistent.
- Folders starting with `_` are ignored.

## One-time setup

1. **Repo must be public.** Instagram downloads media from a public URL, and the workflow serves it from this repo's raw file URL. (Everything in it is content headed for Instagram anyway; the token lives in secrets, never in files.)
2. **Create the Instagram token.** In the Meta developer dashboard, create an app, add the Instagram product ("API setup with Instagram login"), add the Koi Koi account, and generate a long-lived token with `instagram_business_basic`, `instagram_business_content_publish`, and `instagram_business_manage_insights`.
3. **Add two repository secrets** (Settings -> Secrets and variables -> Actions):
   - `IG_TOKEN`: the long-lived token
   - `IG_USER_ID`: the Instagram account ID shown next to the token
4. **Token expiry.** Long-lived tokens last 60 days. Before then, run `IG_TOKEN=... IG_USER_ID=... python scripts/ig.py refresh` and replace the `IG_TOKEN` secret with the printed value.

## Testing without posting

`DRY_RUN=1 MEDIA_BASE_URL=https://example.com python scripts/ig.py publish` prints the API calls without making them.
