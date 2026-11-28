# Kimagine Reels

Turns approved Kimagine photos into branded Instagram Reels (10s for one photo, longer for albums) with music (logo intro, moving photo card, end card).

- n8n sends a `render-reel` event (row_id + photo link) when Kimia approves a draft in Telegram.
- `.github/workflows/render-reel.yml` runs `render.py` (Pillow + ffmpeg) with fonts in `assets/` and music from `music/`.
- The video is saved in `reels/` and n8n is told it is ready; n8n posts it to Instagram on the next posting day.

Music: royalty-free tracks from Pixabay (Pixabay Content License).
