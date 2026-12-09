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

# Anchored to the real ep2_audio.mp3 timings so captions never drift
SEGMENTS = [
    (0.05,  2.65, "My girlfriend left me and my brother alone for 10 minutes."),
    (2.65,  4.35, "She hung a giant sign in the kitchen."),
    (4.35,  5.55, "Rule one: no cooking."),
    (5.55,  7.75, "Rule two: do not touch the toaster."),
    (7.75,  9.55, "The second she walked out,"),
    (9.55, 11.45, "my brother put on a chef hat."),
    (11.45, 14.25, "He said, Bro, I'm making gourmet toast."),
    (14.25, 17.55, "He shoved an entire loaf of bread inside."),
    (17.55, 19.95, "The toaster started shaking like a rocket."),
    (19.95, 20.65, "BOOM!"),
    (20.65, 23.45, "Five burnt slices blasted straight through the ceiling."),
    (23.45, 25.35, "Then he tried making pizza."),
    (25.35, 28.05, "He turned the oven up to 9,000 degrees."),
    (28.05, 31.15, "Smoke filled the room, the fire alarm started screaming,"),
    (31.15, 34.45, "and 50 burnt black pizzas exploded out onto the floor."),
    (34.45, 37.25, "I yelled, Bro, the kitchen looks like a volcano!"),
    (37.25, 39.15, "He didn't even blink."),
    (39.15, 40.75, "Just then, the front door opened."),
    (40.75, 44.25, "My girlfriend walked in and stared at the mountain of burnt pizzas."),
    (44.25, 46.15, "Before I could say a word,"),
    (46.15, 49.45, "my brother held up a giant sign: HERO DID IT!"),
    (50.85, 53.55, "Now I have to wash dishes for a year."),
    (53.65, 56.65, "Comment what you'd do if your brother did this."),
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=56.84)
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
Style: Default,DejaVu Sans,78,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,7,3,8,40,40,150,1
Style: Accent,DejaVu Sans,90,&H0000E5FF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,8,3,8,40,40,145,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hot_words = {
        "BOOM", "NO", "TOASTER", "CHEF", "GOURMET", "ROCKET", "CEILING",
        "9000", "50", "VOLCANO", "HERO", "DID", "IT", "YEAR", "BURNT"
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
