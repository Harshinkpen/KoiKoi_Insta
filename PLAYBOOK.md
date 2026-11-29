# Daily content playbook (for the scheduled Claude run)

Account: @twogether_koikoiapp (Koi Koi, personalised digital gift cards: birthday, sorry, anniversary,
proposal, photo puzzle, gratitude, bro, saheli). Audience: Gen Z India. Captions in Hinglish.

## Every day
1. Read `data/metrics.csv`, `data/published.json`, `data/stories_published.json`, `data/engaged.json`.
2. Once a week (Mondays) or when 3+ new posts have 3 days of data: update `LEARNINGS.md` with which
   hooks / cards / music / lengths get the most views, reach, shares and saves, and what to try next.
   Keep ~70% of new content on what works, ~30% experiments.
3. Make ONE new reel as a pull request (never merge it; Harsh approves by merging):
   - House format only: `scripts/make_laptop_reel.py` (laptop preview). Use footage in `assets/footage/`.
     If a new card's footage appears there, prioritise it. Festival launches get festival hooks.
   - New hook every time (check hooks already used in `posts/*/reel.json`). Hook = one short line + 1-2 emoji.
   - CTA box: `Comment "<Keyword>" For link`, where Keyword exists in `assets/links.json`.
   - Music: if `scripts/ig.py music` returns tracks, set `music_query` (+ `music_artist` for an exact
     song) using Bollywood picks from `assets/music.json`, `needs_music: true`, no `audio` field.
     Otherwise use `"audio": "assets/audio/birthday-ref-K584.m4a"` (or another file in `assets/audio/`).
   - Caption: Hinglish hook line, one benefit line, CTA "Comment or DM \"<Keyword>\" for the link" (DMs catch private accounts), 10-12 relevant hashtags incl. #koikoi.
   - Tags in post.json: format, card, hook (short slug), cta, music.
   - Folder `posts/<YYYY-MM-DD>-<card>-laptop-<nn>/`, branch `post/<folder>`, PR title `Reel (laptop): <hook>`,
     PR body with caption and "Merging publishes this reel".
4. Add ONE story to `stories/` for tomorrow (`post_on` = tomorrow IST), committed straight to main
   (stories auto-publish at 19:47 IST). 10-15 s trim of footage, story hook, CTA `DM "<Keyword>" for link`.
5. If `data/engaged.json` `to_review` has new comments, or `invisible` shows comments the API cannot see (private accounts), tell Harsh so he answers them in the app.

## Rules
- No invented claims, numbers, testimonials or reviews. No "forever", "best-selling" etc. unless confirmed.
- Never bake copyrighted songs into videos. Only Instagram-attached music or audio in `assets/audio/`.
- Don't post more than one reel a day; don't merge PRs; don't touch secrets.
- Commit messages end with the attribution lines used in this repo.
