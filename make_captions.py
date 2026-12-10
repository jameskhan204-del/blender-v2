import argparse, re

FPS = 30

def ass_time_frame(f):
    t = max(0.0, float(f) / FPS)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

SEGMENTS = [
    (0.02,  4.27, "I challenged the school jock to a one-on-one basketball game to impress my girlfriend on the bleachers,"),
    (4.56,  6.25, "and my brother offered to run the scoreboard."),
    (6.72,  7.83, "Right as I jumped for a dunk,"),
    (8.10,  9.37, "he hit the PA mic and yelled,"),
    (9.71,  10.08, "Look out,"),
    (10.37, 11.97, "Mommy's little champ needs his nap!"),
    (12.32, 14.56, "Then the jumbotron flashed BABY BALLER,"),
    (14.90, 18.09, "and he sprinted onto the court with a giant juice box and a pink bib!"),
    (18.56, 20.41, "The entire bleachers burst out laughing!"),
    (20.90, 23.06, "My girlfriend covered her face and walked out of the gym."),
    (23.58, 24.48, "Comment what you'd do!"),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=25.03)
    p.add_argument("--text", type=str, default="")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--out", type=str, required=True)
    args = p.parse_args()

    res_x = 720
    res_y = 1280
    # MarginV=115 places single-word captions cleanly in upper safe zone above Jumbotron (zero overlap!)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,74,&H00FFFFFF,&H0000FFFF,&H00000000,&HB0000000,-1,0,0,0,100,100,0,0,1,8,3,8,40,40,115,1
Style: Accent,DejaVu Sans,84,&H001FDCFF,&H0000FFFF,&H00000000,&HB0000000,-1,0,0,0,100,100,0,0,1,9,3,8,40,40,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hot_words = {
        "SCHOOL", "JOCK", "BASKETBALL", "GIRLFRIEND", "BLEACHERS", "BROTHER",
        "SCOREBOARD", "JUMPED", "DUNK", "MIC", "YELLED", "MOMMYS", "LITTLE",
        "CHAMP", "NAP", "JUMBOTRON", "FLASHED", "BABY", "BALLER", "SPRINTED",
        "COURT", "GIANT", "JUICE", "BOX", "PINK", "BIB", "LAUGHING", "WALKED", "GYM"
    }

    # Build strict integer-frame word spans so two words NEVER overlap on any frame!
    raw_words = []
    for s0, s1, seg_text in SEGMENTS:
        words = [w for w in re.split(r"\s+", seg_text.strip()) if w]
        if not words:
            continue
        weights = [max(2.0, len(re.sub(r"[^A-Za-z0-9]", "", w)) * 0.75) for w in words]
        total_w = sum(weights) or 1.0
        dur = max(0.15, s1 - s0)
        t = s0
        for w, wt in zip(words, weights):
            dt = (wt / total_w) * dur
            raw_words.append((t, t + dt, w))
            t += dt

    lines = [header]
    prev_end_f = -1
    for i, (t0, t1, w) in enumerate(raw_words):
        f0 = max(prev_end_f + 1, int(round(t0 * FPS)))
        if i + 1 < len(raw_words):
            next_f0 = int(round(raw_words[i + 1][0] * FPS))
            f1 = max(f0 + 1, min(int(round(t1 * FPS)), next_f0 - 1))
        else:
            f1 = max(f0 + 2, int(round(t1 * FPS)))
        prev_end_f = f1

        clean = w.upper()
        key = re.sub(r"[^A-Z0-9]", "", clean)
        style = "Accent" if key in hot_words else "Default"
        lines.append(
            f"Dialogue: 0,{ass_time_frame(f0)},{ass_time_frame(f1)},{style},,0,0,0,,{{\an8\pos(360,112)\fscx112\fscy112\t(0,65,\fscx100\fscy100)}}{clean}\n"
        )

    with open(args.out, "w", encoding="utf-8") as f:
        f.writelines(lines)

if __name__ == "__main__":
    main()
