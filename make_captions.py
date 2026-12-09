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

# Anchored directly to ep3_audio.mp3 (27.22s) silencedetect beats
SEGMENTS = [
    (0.02,  1.75, "I bought a shiny red sports car for my date"),
    (1.90,  2.60, "and told my brother,"),
    (2.75,  4.20, "Bro, give it a quick wash."),
    (4.70,  5.72, "The second I went inside,"),
    (5.86,  6.76, "he tossed the sponge,"),
    (6.92,  8.28, "grabbed a giant steel brush,"),
    (8.42,  9.86, "and scraped the paint right off!"),
    (10.68, 12.75, "Then he sprayed the whole car neon pink"),
    (12.75, 15.05, "and got a toilet plunger stuck on the hood!"),
    (15.05, 16.40, "When I walked out,"),
    (16.40, 18.15, "all four wheels fell off."),
    (18.15, 19.45, "My girlfriend showed up,"),
    (19.45, 21.85, "and my brother shoved the spray paint into my hands yelling,"),
    (21.85, 23.35, "He ruined your date!"),
    (23.35, 25.05, "Now I'm grounded for a month,"),
    (25.05, 26.15, "and my car is bright pink."),
    (26.15, 27.18, "Comment what you'd do!"),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=27.22)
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
Style: Default,DejaVu Sans,78,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,7,3,8,40,40,145,1
Style: Accent,DejaVu Sans,90,&H0000E5FF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,8,3,8,40,40,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hot_words = {
        "RED", "SPORTS", "CAR", "WASH", "SPONGE", "STEEL", "BRUSH",
        "SCRAPED", "PAINT", "NEON", "PINK", "PLUNGER", "STUCK",
        "FOUR", "WHEELS", "FELL", "RUINED", "DATE", "GROUNDED", "MONTH"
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
