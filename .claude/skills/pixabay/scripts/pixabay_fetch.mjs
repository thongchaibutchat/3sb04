#!/usr/bin/env node
// Search Pixabay and download the top N results into a folder.
// Usage: node pixabay_fetch.mjs <image|video> "<query>" <count> <outDir> [vertical]
// Requires PIXABAY_API_KEY in the environment. Node 18+ (global fetch).

import { mkdirSync, createWriteStream } from "node:fs";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { join } from "node:path";

const [, , kind = "video", query = "", countArg = "3", outDir = "./downloads", vertical] = process.argv;
const count = Math.max(1, Math.min(50, parseInt(countArg, 10) || 3));
const key = process.env.PIXABAY_API_KEY;

if (!key) { console.error("Set PIXABAY_API_KEY first."); process.exit(1); }
if (!query) { console.error('Usage: node pixabay_fetch.mjs <image|video> "query" count outDir [vertical]'); process.exit(1); }

const base = kind === "image" ? "https://pixabay.com/api/" : "https://pixabay.com/api/videos/";
const params = new URLSearchParams({ key, q: query, per_page: String(Math.max(3, count)), safesearch: "true" });
if (vertical === "vertical" && kind === "image") params.set("orientation", "vertical");

const res = await fetch(`${base}?${params}`);
if (!res.ok) { console.error(`Pixabay API ${res.status}: ${await res.text()}`); process.exit(1); }
const data = await res.json();
const hits = (data.hits || []).slice(0, count);
if (!hits.length) { console.error(`No results for "${query}". totalHits=${data.totalHits ?? 0}`); process.exit(2); }

mkdirSync(outDir, { recursive: true });

for (const [i, hit] of hits.entries()) {
  let url, ext;
  if (kind === "image") {
    url = hit.largeImageURL || hit.webformatURL;
    ext = "jpg";
  } else {
    const v = hit.videos || {};
    const pick = v.large || v.medium || v.small || v.tiny;
    url = pick?.url;
    ext = "mp4";
  }
  if (!url) { console.warn(`  skip #${i}: no url`); continue; }
  const file = join(outDir, `${query.replace(/\s+/g, "_")}_${hit.id}.${ext}`);
  const dl = await fetch(url);
  if (!dl.ok) { console.warn(`  skip #${i}: download ${dl.status}`); continue; }
  await pipeline(Readable.fromWeb(dl.body), createWriteStream(file));
  console.log(`  saved ${file}`);
}
console.log(`Done. ${hits.length} item(s) from Pixabay. Remember: cache/download (no hotlinking).`);
