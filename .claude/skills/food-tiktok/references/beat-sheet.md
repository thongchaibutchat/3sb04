# Beat sheet: 90-second food clip (tested on a 3-menu night-market clip)

| Time | Part | Shots and techniques | Sound |
|---|---|---|---|
| 0.0–3.0 | **Hook** | Slow-mo 0.5x of the sauce drizzle or the most delicious-looking moment. A `pill` with the market/shop name plus a `hook` like "3 เมนูเด็ด!" | whoosh, boom, riser into the logo |
| 3.0–4.4 | **Logo intro** | `logofx intro --next <first frame of the next shot>` so the zoom runs straight into the content | the logo's own sfx; music `stop` |
| 4.4–10 | **Opening talk** | Use the shots where the host speaks, with real voice and `say` subtitles. A `chip` with 📍 slides in. Add 1–2 shots of the market atmosphere at 1.2–1.6x | music `drop` |
| 10–30 | **Menu 1** | `step` "เมนู 1" + a narration line → ramp slow at the start of each action (slice/pour) → fast inserts 1–1.5 s with `label` → speed up 1.5x on repetitive steps with a "ปุ๊บ ปุ๊บ" meme → first bite in slow-mo → `freeze` + meme | groove/half/hype, alternating |
| 30–45 | **Menu 2** | Same pattern; a fast blender shot at 2.2x, then a slow topping shot with ✨ sparkles; a slow-mo sip; freeze + a reaction line | |
| 45–68 | **Menu 3 (main dish)** | Show every step: dough → oil → toss (ramp) → crack the egg (slow) → fold (2x) → plate (ramp) → cut → sauce (slow) → sugar → serve | sizzle, crunch, pop |
| 68–76 | **Tasting ceremony** | Look at the table ("ไหนขอลองชิมซิ") → first bite in slow-mo with a heartbeat → freeze "!!!" → the real reaction lines | slow → stop → drop |
| 76–85 | **Recap** | Hero shot of the table with every menu, "ครบ 3 เมนู!", a `boxed` sticker listing the menus | drumroll, tada |
| 85–90 | **End card** | `logofx outro` (follow button) | soft |

## Pacing tips
- Change the shot every 1–2.5 s. Never hold a shot more than 3 s unless someone is still speaking.
- Alternate music modes groove → half (slow-mo) → hype (sped up) → stop (freeze) → drop (start of each section). The rhythm comes from the music modes changing.
- Use `cut:"smash"` (punch at the cut) only at the start of a section or after a freeze. Using it everywhere gets tiring.
- Use slow-mo only on actions with motion (pour, flip, crack, bite). A still shot in slow-mo just feels draggy.
- 60 fps source: 0.5x uses real frames, which is sharper. Below 0.5x the script interpolates frames automatically (mci).
