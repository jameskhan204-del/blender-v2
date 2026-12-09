import argparse, re

def ass_time(t):
    t = max(0.0, float(t))
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

# Anchored directly to ep5_audio.mp3 (28.84s) silencedetect beats
SEGMENTS = [
    (0.02,  0.95, "I wore a tuxedo,"),
    (1.15,  3.35, "set up a fancy candlelit dinner for my girlfriend,"),
    (3.56,  4.30, "and told my brother,"),
    (4.58,  5.90, "Bro, when she walks in,"),
    (6.08,  7.40, "play my romantic love song on the speaker!"),
    (7.45,  9.05, "The second she arrived, he cranked the volume to max and blasted"),
    (9.15,  10.70, "loud fart noises!"),
    (10.85, 12.40, "Then a recording yelled,"),
    (12.50, 15.10, "I still sleep with a pink teddy bear!"),
    (15.20, 17.15, "and he shoved a giant teddy bear and a baby bottle into my hands!"),
    (17.42, 20.22, "My girlfriend just stared in pure cringe"),
    (20.60, 23.85, "and slowly backed out the door."),
    (24.26, 25.56, "Now the whole school calls me"),
    (26.06, 26.96, "Teddy bear boy."),
    (27.33, 28.45, "Comment what you'd do!"),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=28.84)
    p.add_argument("--text", type=str, default="")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--out", type=str, required=True)
    args = p.parse_args()

    res_x = 720
    res_y = 1280
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,76,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,8,3,8,40,40,256,1
Style: Accent,DejaVu Sans,88,&H001FDCFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,9,3,8,40,40,252,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hot_words = {
        "TUXEDO", "FANCY", "CANDLELIT", "DINNER", "ROMANTIC", "LOVE", "SONG",
        "SPEAKER", "MAX", "BLASTED", "LOUD", "FART", "NOISES", "PINK",
        "TEDDY", "BEAR", "GIANT", "BABY", "BOTTLE", "PURE", "CRINGE",
        "BACKED", "SCHOOL", "BOY"
    }
    lines = [header]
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
            t0, t1 = t, t + dt
            t = t1
            clean = w.upper()
            key = re.sub(r"[^A-Z0-9]", "", clean)
            style = "Accent" if key in hot_words else "Default"
            lines.append(
                f"Dialogue: 0,{ass_time(t0)},{ass_time(t1)},{style},,0,0,0,,{{\fscx114\fscy114\t(0,75,\fscx100\fscy100)}}{clean}\n"
            )

    with open(args.out, "w", encoding="utf-8") as f:
        f.writelines(lines)

if __name__ == "__main__":
    main()
