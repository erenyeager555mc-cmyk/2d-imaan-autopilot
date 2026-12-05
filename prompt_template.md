# 2D Imaan — Single-File 16:9 Hindi Documentary Cartoon Prompt Template

Build ONE self-contained `1920x1080` (16:9 landscape) animated documentary-cartoon HTML file around the Hindi voice-over, modeled directly on `Example.mp4`.

---

I attached my voice-over. Build an animated cartoon video around it, as ONE self-contained HTML file.

MY EXACT WORDS (Hindi / Hinglish matching voice-over word-for-word):
"[PASTE THE EXACT WORDS OF YOUR VOICE-OVER HERE]"

MY STORY IN ONE LINE:
[ONE SENTENCE: WHAT HAPPENS ACROSS THE DOCUMENTARY PARTS, AND THE MOOD.]

VOICE TIMING (the page works it out by itself; I give you no times):
1. Split my words into chunks at every punctuation mark (, . ? ! : ; ।). Give each chunk a weight: its letters plus its number of words, counting each digit as three letters (count both Unicode/Devanagari letters `\p{L}` and ASCII letters).
2. When I choose my voice file, the page decodes it and measures the stretches of speech: find every pause quieter than -35 dB that lasts 0.25 s or more; what lies between two pauses is one stretch.
3. Align chunks to stretches, in order, with dynamic programming. Each step takes either 1 to 4 chunks into one stretch, or one chunk across 1 to 3 stretches. Cost of a step = |ln(rate / average rate)| x the step's seconds of speech, where rate = weight per second of speech and average rate = total weight / total seconds of speech. Choose the alignment with the lowest total cost.
4. Inside each step, spread the words over the speaking time in proportion to (letters + 1), skipping the pauses. Now every word has a start and an end time.
5. Before a file is chosen, run the same code on your own estimate of the stretches.
6. Every caption, cut, action and sound gets its time from that word table at draw time (for example: a scene starts at the first word of its sentence, a sound lands on the word it belongs to). No hard-coded seconds anywhere. window.DURATION becomes the length of my file once it is loaded.
7. The status line shows "Voice timing: measured" after a file is loaded, otherwise "Voice timing: estimated".

STEP 1 - PLAN (short, before any code).
- Scene & Beat Plan (16:9 — 1920x1080): A markdown table covering 20+ scenes across multi-part chapters (Part 1 Documentary Hook Board -> Story Parts -> Final Conclusion), listing Word Chunks (Start -> End), Scene & Location, Shot Size, and Beat-by-Beat Action.
- Synthesized Sound Effects (`window.scheduleSfx`): List 10 to 14 layered SFX tied to exact word phrases.

STEP 2 - THE CARTOON. Rules:
- Keep the video size 16:9 (`1920x1080` canvas, `aspect-ratio: 16 / 9`).
- Documentary + Cartoon Style: Open on a dark textured documentary evidence board (golden cards, red pins, connecting strings, spotlights, animated historical map) before entering vivid animated story scenes, and return to the board in the conclusion.
- Respectful Islamic rules: NEVER depict any Prophet (Nabi) or Companion (Sahabi); represent their presence strictly through respectful golden light rays, mist, or POV framing.
- Mostly wide and medium shots: standing characters are 30 to 45% of frame height so there is room for action. Close shots only for face reactions.
- Fill the frame: ground line sits ~70% of the way down (`y ≈ 756`) and action happens in the middle of the frame. Show crowds when words mention many people.
- Every scene is a tiny story with start, middle, and end. Something moves or happens every second; nobody stands frozen.
- Look: bold cartoon with thick dark outlines, flat colors with one darker shaded side, cloth folds, and soft ground shadows. Consistent original characters across scenes.
- Legs must be right (use 2-bone `solveIK`):
  - People: knees ALWAYS bend FORWARD in the direction they face (`dir = +1` or `-1`), never backward.
  - Birds: the visible leg joint bends backward.
  - Walk & run cycles: planted ground foot slides backward against travel direction while lifted foot swings forward; never moonwalk.
- Real animation: blinking, squash and stretch, anticipation, ease in/out, continuous camera motion (slow push-ins, tracking pans, punch-ins, clean transitions), multi-layer parallax (sky, clouds, far, mid, characters, foreground), and scene-by-scene lighting changes.
- Captions on the words: 1 to 3 Hindi/Hinglish words at a time, key word in bright yellow (`#FFE030`), bold high-contrast text in the upper safe zone, never wider than 84% of the 1920px frame, never over a face.

SOUND EFFECTS (WebAudio synthesis only, no audio files):
- 10 to 14 effects, each tied to one word/phrase via `findWordTime`.
- Layer filtered noise with tones, fast attack and natural fade.
- All in one function: `window.scheduleSfx(audioCtx, destination, startTime)` working with both `AudioContext` and `OfflineAudioContext`.

TECH (strict):
- Canvas 2D only (`1920x1080`). No external files, libraries, fonts, images, or network requests.
- `window.DURATION` = estimated length until file load, then real audio length.
- `window.renderAt(t)` draws exact frame for time `t` in seconds. Deterministic: no `Date`, no `performance.now`, no state carried from earlier frames, no `Math.random` (use seeded PRNG).
- Three buttons: "Choose voice file", "Play", and "Save video". Loop silently before interaction with status "Choose your voice file, then press Play or Save video".
- Compact shared drawing helpers; keep total file under 110,000 characters.

Return the plan, then the full HTML in a single code block starting with ```html.
