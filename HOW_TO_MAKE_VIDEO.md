# How to Make & Publish Daily 2D Imaan Videos (16:9 Hindi Documentary Cartoon)

This guide captures the exact production workflow observed in `Example.mp4` and required for **2D Imaan** (`UCkXUoYqiDa3LUmYSeq_l52A`).

## Non-Negotiable Rules
1. **16:9 Landscape Video (`1920x1080`)**: Never build 9:16 vertical videos. Always use `width="1920" height="1080"` (`aspect-ratio: 16 / 9`).
2. **High-CTR `1280x720` Thumbnail**: Generate a 16:9 high-CTR thumbnail directly with Gemini using the video title and the saved channel style reference images in `assets/thumb_ref_1.jpg` and `assets/thumb_ref_2.jpg` (clean 2D comic cartoon art, thick black outlines, vibrant contrast, split/comparison storytelling, bold 2–4 word hook text), falling back to dramatic frame-capture composite only if image generation is unavailable.
3. **Hindi Everywhere**:
   - **Spoken Voice-Over:** Natural Hindi (`hi-IN-MadhurNeural` via Edge Neural TTS, or Gemini `gemini-3.8-flash-tts` Hindi narration when `GEMINI_API_KEY` is set). Pass Devanagari Hindi `tts_text` to TTS for natural Indian pronunciation.
   - **YouTube Title & Description:** Written in engaging **Hindi** (or natural Hindi/Hinglish matching the channel's existing audience style—with Hindi/Hinglish keywords and `#2DImaan` tags).
   - **On-Screen Captions:** Crisp 1–3 word chunks timed to the exact spoken words, key words highlighted in yellow `#FFE030`.
4. **Channel Safety & Respect**:
   - Never depict any Prophet (Nabi) or Companion (Sahabi). Always use respectful golden light rays, mist, silhouette-free glow, or POV framing.
5. **Single Self-Contained 16:9 HTML (`< 110,000` chars) — Documentary + Cartoon Structure**:
   - **Step 1 Plan (before code):** Scene-by-scene table (`Part`, `Word Chunks`, `Scene & Location`, `Shot Size`, `Beat-by-Beat Action`) + `10–14` synthesized WebAudio SFX (`window.scheduleSfx`).
   - **Part 1 — Documentary Hook Board:** Dark textured grid board (`#1b140d` / amber grid), golden evidence cards with red pins & connecting red strings, sweeping spotlights, floating dust motes, and an animated historical map zoom.
   - **Parts 2–N — Deep Story Scenes (20+ scenes total):** Expressive 2D cartoon characters using a 2-bone IK leg solver (`solveIK`: human knees ALWAYS bend forward in facing direction; walking ground foot slides backward, lifted foot swings forward; bird joints bend backward), crowds, architecture/palaces/seas/storms/earthquakes, parallax layers, and dynamic lighting shifts per scene.
   - **Final Part — Conclusion:** Returns to the evidence board with rapid flashback reveals and fades cleanly.
   - **Voice Timing Alignment:** Dynamic-programming alignment of punctuation-split chunks to measured `-35 dB / >= 0.25s` speech stretches (`Voice timing: measured`), supporting Unicode/Hindi & ASCII letter counts (`\p{L}\p{N}`).
   - **Strict Tech:** Canvas 2D only, deterministic `window.renderAt(t)` (no `Date`, `performance.now`, `Math.random`, or frame-to-frame state), `window.DURATION`, `window.scheduleSfx(audioCtx, dest, startTime)`.

## 100% Hands-Free Daily 4:00 PM Pipeline
1. **Outlier Topic Selection:** Never pick random topics. Read `topic_history.json` and choose only proven high-CTR outlier concepts (`@TheVisualDeen` / 2D Islamic explainer outliers: *99% Fall Into This Trap*, *End-Times Signs*, *Unseen Realm/Shaytan Traps*, *Downfall of Past Nations*, *Levels of Iman*) with a gripping 3–5s opening hook.
2. **Research & Verify Trusted Sources (`research_sources.py` → `sources.json`):** BEFORE writing any script, live-fetch and verify authentic references from **The Noble Quran** (`api.alquran.cloud`) and **The 4 Famous Hadith Books** (**Sahih al-Bukhari**, **Sahih Muslim**, **Sunan Abi Dawud**, **Jami' at-Tirmidhi** via `hadith-api`). Discard any unverified or mismatched references—never guess a Surah:Ayah or Hadith number.
3. **Script & Metadata (`runs/YYYY-MM-DD/plan.json`):** Ground the script strictly in `sources.json`, citing the verified Quran & Hadith references naturally inside the Hindi narration and listing them in `description` followed by **2–3 focused hashtags**, plus 8–12 `tags`, `thumbnail_headline` (in Hindi), `thumb_badge`, `tts_text` (Devanagari Hindi with `<short pause>` cues for Gemini 3.8 TTS), `words` (exact matching Devanagari Hindi narration), and `one_line` summary.
3. **Generate Hindi Voice-Over First:** Run `tts_generate.py` to produce `voice.wav` (`hi-IN-MadhurNeural` / Gemini TTS).
4. **Build `video.html` (`1920x1080`):** Build the single 20+ scene self-contained 16:9 HTML around `words` and `one_line` following `prompt_template.md`.
5. **Validate, Render & Create High-CTR Thumbnail:** Run `run_daily.py --run-dir runs/YYYY-MM-DD`:
   - Validates `video.html` (`validate_html.py`)
   - Renders `1920x1080` 30 fps H.264/AAC MP4 (`render_pipeline.py`) with real measured audio timing and mixed WebAudio SFX
   - Creates `thumbnail.png` (`make_thumbnail.py`, `1280x720` High-CTR Hindi thumbnail)
6. **Hands-Free Upload to `2D Imaan` via Zapier:**
   - Start `serve_temp.py` daemon to expose `runs/YYYY-MM-DD` over a temporary `trycloudflare.com` HTTPS URL.
   - Verify `200 OK` on `final_video.mp4` and `thumbnail.png`.
   - Call Zapier `youtube_upload_video` on **2D Imaan** (`connection_id: 02a7e730-a212-804b-bddc-1af9d76353a0`) with `privacy_status: "public"`, `made_for_kids: "false"`, Hindi title, Hindi description, tags, video URL, and thumbnail URL.
   - Immediately kill the `serve_temp.py` daemon and log the published video URL into `topic_history.json`.
