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

# Anchored directly to ep4_audio.mp3 (29.23s) silencedetect beats
SEGMENTS = [
    (0.02,  1.12, "While I went grocery shopping,"),
    (1.22,  4.05, "my brother turned our living room into a fake five-star restaurant"),
    (4.18,  5.92, "and invited my girlfriend as a VIP."),
    (6.34,  8.32, "He charged her five thousand dollars"),
    (8.46,  10.48, "and served tap water in a gold trophy,"),
    (10.68, 12.00, "calling it diamond soup!"),
    (12.26, 14.65, "Then he tried carrying a giant tower of thirty burgers,"),
    (14.65, 16.15, "tripped on the rug,"),
    (16.15, 18.80, "and launched every single one straight onto her lap!"),
    (19.65, 20.92, "Right when I walked in holding groceries,"),
    (21.08, 23.05, "my brother yelled, Hero cooked it!"),
    (23.80, 26.58, "My girlfriend slapped a giant one-star sticker on my forehead"),
    (26.74, 27.35, "and walked out."),
    (27.75, 28.55, "Comment what you'd do!"),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=29.23)
    p.add_argument("--text", type=str, default="")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--out", type=str, required=True)
    args = p.parse_args()

    res_x = 720
    res_y = 1280
    # Alignment 2 = bottom-center, MarginV 280 -> sits cleanly at Y = 78% down from top (lower third)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,76,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,7,3,2,40,40,280,1
Style: Accent,DejaVu Sans,88,&H001FDCFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,8,3,2,40,40,275,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hot_words = {
        "GROCERY", "FAKE", "FIVESTAR", "RESTAURANT", "VIP", "FIVE", "THOUSAND",
        "DOLLARS", "TAP", "WATER", "GOLD", "TROPHY", "DIAMOND", "SOUP",
        "THIRTY", "BURGERS", "TRIPPED", "RUG", "LAUNCHED", "LAP",
        "HERO", "COOKED", "ONESTAR", "STICKER", "FOREHEAD"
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
