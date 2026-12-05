#!/usr/bin/env node
// Submit a Higgsfield generation and poll until it finishes, then print the mp4 URL.
// Usage: node higgsfield_generate.mjs "<prompt>" [imageUrl] [endpoint]
//   endpoint defaults to "wan/v2.7/image-to-video" (image-to-video needs imageUrl).
// Requires HF_API_KEY and HF_API_SECRET in the environment. Node 18+ (global fetch).
//
// NOTE: Higgsfield's exact request body, status field and result path vary per model and
// version. This script uses the documented common shape; if a field name differs, confirm
// it at https://docs.higgsfield.ai and adjust. Prefer the official SDK for production.

import { randomUUID } from "node:crypto";

const BASE = "https://api.higgsfield.ai";
const [, , prompt, imageUrl, endpoint = "wan/v2.7/image-to-video"] = process.argv;

const id = process.env.HF_API_KEY, secret = process.env.HF_API_SECRET;
if (!id || !secret) { console.error("Set HF_API_KEY and HF_API_SECRET first."); process.exit(1); }
if (!prompt) { console.error('Usage: node higgsfield_generate.mjs "prompt" [imageUrl] [endpoint]'); process.exit(1); }

const auth = { Authorization: `Key ${id}:${secret}` };

const input = { prompt, aspect_ratio: "9:16" };
if (imageUrl) input.image_url = imageUrl;

// 1) submit
const submit = await fetch(`${BASE}/${endpoint}`, {
  method: "POST",
  headers: { ...auth, "Content-Type": "application/json", "Idempotency-Key": randomUUID() },
  body: JSON.stringify(input),
});
if (!submit.ok) { console.error(`Submit ${submit.status}: ${await submit.text()}`); process.exit(1); }
const job = await submit.json();
const reqId = job.id || job.request_id;
const statusUrl = job.status_url || `${BASE}/jobs/${reqId}`;
console.log(`Submitted: ${reqId} (status: ${job.status ?? "?"})`);

// 2) poll
const started = Date.now();
const TIMEOUT_MS = 10 * 60 * 1000;
while (Date.now() - started < TIMEOUT_MS) {
  await new Promise((r) => setTimeout(r, 5000));
  const res = await fetch(statusUrl, { headers: auth });
  if (!res.ok) { console.error(`Poll ${res.status}: ${await res.text()}`); process.exit(1); }
  const s = await res.json();
  const status = s.status || s.state;
  process.stdout.write(`\r  status: ${status}        `);
  if (status === "completed" || status === "succeeded" || status === "success") {
    const url = s.results?.[0]?.url || s.result?.url || s.output?.url || s.url;
    console.log(`\nDone -> ${url}`);
    process.exit(url ? 0 : 3);
  }
  if (status === "failed" || status === "error" || status === "canceled") {
    console.error(`\nJob ${status}: ${JSON.stringify(s)}`);
    process.exit(1);
  }
}
console.error("\nTimed out waiting for the job.");
process.exit(1);
