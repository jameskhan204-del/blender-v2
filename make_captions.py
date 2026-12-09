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

# Anchored directly to ep6_audio.mp3 (25.31s) exact silencedetect beats
SEGMENTS = [
    (0.02,  0.94, "I took my girlfriend"),
    (1.08,  2.78, "to the fancy shopping mall for our anniversary,"),
    (3.04,  5.52, "and my brother begged to plan a romantic surprise."),
    (6.02,  6.42, "Suddenly,"),
    (6.62,  9.78, "he jumped on the food court table with a giant megaphone and screamed,"),
    (10.22, 10.76, "Everyone,"),
    (11.04, 12.88, "my bro still needs a nightlight!"),
    (13.30, 16.62, "Then he pulled out a giant diaper and a sparkly pink pacifier,"),
    (16.80, 17.12, "yelling,"),
    (17.30, 18.42, "Who's a big baby?!"),
    (18.86, 20.78, "The whole mall started laughing and recording!"),
    (21.10, 23.68, "My girlfriend dropped her milkshake and sprinted out the exit."),
    (24.10, 25.10, "Comment what you'd do!"),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=25.31)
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
        "FANCY", "SHOPPING", "MALL", "ANNIVERSARY", "ROMANTIC", "SURPRISE",
        "JUMPED", "TABLE", "GIANT", "MEGAPHONE", "SCREAMED", "EVERYONE",
        "NIGHTLIGHT", "DIAPER", "SPARKLY", "PINK", "PACIFIER", "BIG", "BABY",
        "LAUGHING", "RECORDING", "DROPPED", "MILKSHAKE", "SPRINTED", "EXIT"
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
