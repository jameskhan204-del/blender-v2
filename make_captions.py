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

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=56.84)
    p.add_argument("--text", type=str, default="")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--out", type=str, required=True)
    args = p.parse_args()

    default_text = (
        "My girlfriend left me and my brother alone for ten minutes. "
        "She hung a giant sign in the kitchen. Rule one: no cooking. "
        "Rule two: do not touch the toaster. The second she walked out, "
        "my brother put on a chef hat. He said, Bro, I'm making gourmet toast. "
        "He shoved an entire loaf of bread inside. The toaster started shaking like a rocket. "
        "BOOM! Five burnt slices blasted straight through the ceiling. "
        "Then he tried making pizza. He turned the oven up to nine thousand degrees. "
        "Smoke filled the room, the fire alarm started screaming, "
        "and fifty burnt black pizzas exploded out onto the floor. "
        "I yelled, Bro, the kitchen looks like a volcano! He didn't even blink. "
        "Just then, the front door opened. My girlfriend walked in and stared at the mountain of burnt pizzas. "
        "Before I could say a word, my brother held up a giant sign: HERO DID IT. "
        "Now I have to wash dishes for a year. Comment what you'd do if your brother did this."
    )
    script = args.text.strip() or default_text
    words = [w for w in re.split(r"\s+", script) if w]

    res_x = 720
    res_y = 1280
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,78,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,7,3,8,40,40,160,1
Style: Accent,DejaVu Sans,88,&H0000E5FF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,8,3,8,40,40,155,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    weights = []
    for w in words:
        base = max(2.2, len(re.sub(r"[^A-Za-z0-9]", "", w)) * 0.72)
        if w.endswith((".", "!", "?")):
            base += 2.6
        elif w.endswith((",", ":")):
            base += 1.2
        weights.append(base)
    total_w = sum(weights) or 1.0
    usable_dur = max(1.0, args.duration - 0.4)

    hot_words = {"BOOM", "NO", "TOASTER", "CHEF", "GOURMET", "ROCKET", "CEILING", "NINE", "THOUSAND", "FIFTY", "VOLCANO", "HERO", "DID", "IT", "YEAR"}
    lines = [header]
    t = 0.2
    for w, wt in zip(words, weights):
        dt = (wt / total_w) * usable_dur
        t0, t1 = t, t + dt
        t = t1
        clean = w.upper()
        key = re.sub(r"[^A-Z0-9]", "", clean)
        style = "Accent" if key in hot_words else "Default"
        lines.append(
            f"Dialogue: 0,{ass_time(t0)},{ass_time(t1)},{style},,0,0,0,,{{\fscx112\fscy112\t(0,80,\fscx100\fscy100)}}{clean}\n"
        )

    with open(args.out, "w", encoding="utf-8") as f:
        f.writelines(lines)

if __name__ == "__main__":
    main()
