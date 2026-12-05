---
name: "higgsfield"
description: "Generate AI video clips with Higgsfield: image-to-video and text-to-video with cinematic motion (Wan, Kling, Seedance). Async credit-based API; the mp4 feeds a Remotion or FFmpeg edit."
---

# Higgsfield — AI video generation (async API)

Higgsfield turns a prompt (text-to-video) or a prompt + still image (image-to-video) into a
short cinematic clip, with model choices (Wan, Kling, Seedance). The API is **asynchronous**:
you submit a job, get a request id, poll until it finishes, then download the mp4.

Use it for shots you can't film — a stylized intro, an impossible camera move, AI b-roll —
**not** to fabricate real events or put words/actions on real people when authenticity
matters (see the `first-family-trip` rules). Label AI-generated shots as such to yourself.

## 1. Keys & auth

Create API credentials in the Higgsfield Console: https://console.higgsfield.ai — a key has
two parts, a **key id** and a **secret**, shown in full only once. Keep them server-side
(the API blocks browser/mobile use to avoid leaking credentials). Store them as env vars:

```bash
export HF_API_KEY="<key-id>"
export HF_API_SECRET="<key-secret>"
# or combined:
export HF_CREDENTIALS="<key-id>:<key-secret>"
```

In a cloud session, request each through the secure credential form (host
`api.higgsfield.ai`) rather than pasting in chat. Network host to allow: `api.higgsfield.ai`.

**Auth header (current):** send id and secret in one `Authorization` header:

```
Authorization: Key <key-id>:<key-secret>
```

(Legacy `hf-api-key` + `hf-secret` headers are still accepted but the `Authorization` form
is preferred for new code.) Bad/missing credentials return `401 Invalid credentials`.

## 2. The async lifecycle

1. **Submit** a JSON body to a model endpoint under `https://api.higgsfield.ai/...`.
2. Store the returned **`request_id`** (and the `status_url`).
3. **Poll** the status (or register a webhook) until `status` is `completed` (or `failed`).
4. Read the **result** — the finished mp4 URL — and download it.

Send an `Idempotency-Key` header so a retried submit doesn't double-charge.

### curl: image-to-video (Wan 2.7 shown; Kling/Seedance follow the same shape)

```bash
# 1) submit
curl -X POST "https://api.higgsfield.ai/wan/v2.7/image-to-video" \
  -H "Authorization: Key $HF_API_KEY:$HF_API_SECRET" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  --data '{
    "prompt": "slow cinematic push-in, warm morning light",
    "image_url": "https://your-host/frame.jpg",
    "duration": 5,
    "aspect_ratio": "9:16",
    "seed": 42
  }'
# -> { "id": "req_...", "status": "queued", "status_url": "https://api.higgsfield.ai/..." }

# 2) poll
curl "https://api.higgsfield.ai/jobs/req_..." \
  -H "Authorization: Key $HF_API_KEY:$HF_API_SECRET"
# -> when done: { "status": "completed", "results": [{ "url": "https://.../out.mp4" }] }
```

Exact body fields and the results path vary per model — **confirm against the model's doc
page** (listed below). Common body fields: `prompt`, `image_url` (image-to-video),
`duration` (seconds), `aspect_ratio` / resolution, `seed`, and model-specific motion/quality
options. Text-to-video omits `image_url` and relies on the prompt.

## 3. Models & endpoint fragments

Each model has its own path under `api.higgsfield.ai`. Known families:

| Model | Kind | Path fragment (confirm in docs) |
|---|---|---|
| Wan 2.7 | image-to-video | `/wan/v2.7/image-to-video` |
| Kling 3.0 Standard | image-to-video | `/kling-video/v3.0/std/image-to-video` |
| Kling 3.0 Turbo | image-to-video | `/kling-video/v3.0/turbo/image-to-video` |
| Kling 2.6 Pro | image-to-video | `/kling-2-6/pro/image-to-video` |
| Seedance 2.5 | reference/text-to-video | `/seedance/...` |

For text-to-video use the model's text-to-video endpoint variant (same auth + async flow).
The Models section of the docs is the source of truth for exact paths and bodies.

## 4. Official SDKs

Prefer the SDK — it handles submit + polling for you.

**Python** (`higgsfield-client`): client configured from `HF_API_KEY`/`HF_API_SECRET` (or
`HF_CREDENTIALS`), then `submit(endpoint, input=...)` -> `poll_request_status` /
`subscribe(...)` -> `result`. `cancel` to stop a job.

```bash
pip install higgsfield-client
```

**TypeScript** (`@higgsfield/client`, server-side only):

```bash
npm install @higgsfield/client
```

```ts
import { HiggsfieldClient } from "@higgsfield/client/v2";

const client = new HiggsfieldClient({ apiKey: process.env.HF_API_KEY, apiSecret: process.env.HF_API_SECRET });

const result = await client.generate({
  endpoint: "wan/v2.7/image-to-video",
  input: { prompt: "slow push-in, golden hour", image_url: "https://.../frame.jpg", aspect_ratio: "9:16" },
  withPolling: true,     // resolves only when the job finishes
});
// download result.url / result.results[0].url
```

SDK import paths and method names differ between versions — **check
https://docs.higgsfield.ai/docs/how-to/sdk** and the `higgsfield-ai/higgsfield-client`
repo for the exact current signatures before relying on them.

## 5. Cost & honesty

The API is billed **separately** from a higgsfield.ai web subscription: you top up a balance
and pay **per generation** at published per-model rates; generation stops when the balance
hits zero. Costs vary a lot by model/resolution/duration — check current rates in the
Console and do not promise a price. Generations are stochastic; the same prompt+seed is
reproducible, different seeds are not. Inspect each returned clip before using it.

## Helper script
`scripts/higgsfield_generate.mjs` — submit a job and poll to completion, printing the mp4
URL. `node scripts/higgsfield_generate.mjs "<prompt>" [imageUrl] [endpoint]`
Requires `HF_API_KEY` + `HF_API_SECRET`.

## Official docs (verify endpoints/bodies — this API is new and moving)
- Overview / full LLM docs: https://docs.higgsfield.ai/docs/llms-full.txt
- Authentication: https://docs.higgsfield.ai/docs/authentication
- Quickstart: https://docs.higgsfield.ai/docs/quickstart
- SDK: https://docs.higgsfield.ai/docs/how-to/sdk
- Models (per-model endpoints & bodies): https://docs.higgsfield.ai/docs (Models section)
