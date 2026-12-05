---
name: "pixabay"
description: "Find and download free royalty-free stock b-roll (videos, photos) from the Pixabay API for any clip needing footage, backgrounds or overlays. Files drop into a Remotion or FFmpeg edit."
---

# Pixabay — free stock b-roll (API)

Pixabay serves free photos, illustrations and videos under the Pixabay Content License
(free for commercial use, **no attribution required**). Two GET endpoints, one free key.

## 1. Key & rules

Get a free key: log in at pixabay.com, open https://pixabay.com/api/docs/ — your key is
shown on that page. Store it as `PIXABAY_API_KEY`. Network host to allow: `pixabay.com`
(API + the CDN that serves the media files).

**Two hard rules from Pixabay's terms — follow them:**
1. **Do not hotlink** the returned media URLs in a permanent product. Download the file
   and serve/embed your own copy (which is exactly what the video pipeline does anyway —
   files go into `public/`).
2. **Cache API responses for 24 hours** — don't re-query the same search repeatedly.
   Rate limit is ~100 requests per 60 seconds by default.

## 2. Image search

```
GET https://pixabay.com/api/?key=KEY&q=mountain+sunrise&image_type=photo&orientation=vertical&per_page=20
```

| param | values | notes |
|---|---|---|
| `key` | your API key | required |
| `q` | URL-encoded search term, ≤100 chars | omit = featured |
| `lang` | `en`, `th`, ... | language of the query |
| `image_type` | `all` \| `photo` \| `illustration` \| `vector` | |
| `orientation` | `all` \| `horizontal` \| `vertical` | use `vertical` for 9:16 |
| `category` | backgrounds, nature, travel, people, food, business, music, ... | |
| `min_width` / `min_height` | px | request ≥1080 wide for HD |
| `colors` | grayscale, red, blue, ... | |
| `editors_choice` | `true` / `false` | curated quality |
| `safesearch` | `true` / `false` | |
| `order` | `popular` \| `latest` | |
| `page` / `per_page` | `per_page` 3–200 (default 20) | |

Image response (`hits[]`): `id`, `pageURL`, `tags`, `previewURL` (~150px),
`webformatURL` (~640px, watermarked-free preview), `largeImageURL` (~1280px),
`imageWidth`, `imageHeight`, `views`, `downloads`, `likes`, `user`. Top level:
`total`, `totalHits` (max reachable via pagination, ~500).

## 3. Video search (the useful one for clips)

```
GET https://pixabay.com/api/videos/?key=KEY&q=ocean+waves&video_type=film&per_page=12
```

Same shared params; video-specific: `video_type` = `all` | `film` | `animation`.

Video response (`hits[]`): each hit has a `videos` object with up to four renditions —
`large`, `medium`, `small`, `tiny` — and each rendition has `{ url, width, height, size,
thumbnail }`. Pick the smallest rendition that meets your target (for a 1080×1920 clip,
`large` or `medium` is usually enough) and download its `url`.

```jsonc
"videos": {
  "large":  { "url": "https://.../vid_large.mp4",  "width": 1920, "height": 1080, "size": 6553600, "thumbnail": "..." },
  "medium": { "url": "https://.../vid_medium.mp4", "width": 1280, "height": 720,  "size": 3014400, "thumbnail": "..." }
}
```

## 4. Download into the project

Use the helper or curl. Save into the `remotion` project's `public/pixabay/`:

```bash
node scripts/pixabay_fetch.mjs video "ocean waves" 3 ./public/pixabay
# or a single file:
curl -L "<videos.large.url>" -o public/pixabay/ocean.mp4
```

Then reference in Remotion with `<OffthreadVideo src={staticFile("pixabay/ocean.mp4")} />`
or feed to FFmpeg as a `-i` input.

## 5. Music / audio

Pixabay hosts royalty-free **music** on the site, but there is no public music search in
this API — download tracks from pixabay.com/music/ in the browser, or for an API-driven
audio source use Openverse via the `clip-editing-toolkit` skill. Always confirm the track's
license before using it in a published clip.

## 6. Licensing & honesty

Pixabay Content License: free for commercial use, no attribution required. **But**: you may
not sell/redistribute the asset unaltered, and you may not depict identifiable people or
brands in a bad/sensitive context or imply endorsement. Stock b-roll must not be presented
as if it were the user's own authentic footage when authenticity matters (see
`first-family-trip`). Verify the current license text at pixabay.com/service/license-summary/.

## Helper script
`scripts/pixabay_fetch.mjs` — search + download the top N results.
`node scripts/pixabay_fetch.mjs <image|video> "<query>" <count> <outDir> [vertical]`
Requires `PIXABAY_API_KEY`.

## Official docs
- API docs (key, full params): https://pixabay.com/api/docs/
- License: https://pixabay.com/service/license-summary/
