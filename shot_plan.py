"""Fixed preview frames for Episode 5 v6 (14 exact audio-synced shot midpoints)."""
import sys

PREVIEW_FRAMES = (
    24, 76, 142, 202, 248, 278, 348, 415, 488, 565, 642, 698, 770, 840
)

def get_shot_ranges(total_frames):
    if isinstance(total_frames, bool) or not isinstance(total_frames, int) or total_frames < PREVIEW_FRAMES[-1]:
        raise ValueError("total_frames must include all Episode 5 preview frames")
    boundaries = [0] + [(a + b) // 2 for a, b in zip(PREVIEW_FRAMES, PREVIEW_FRAMES[1:])] + [total_frames]
    return [(f"S{i+1:02d}", boundaries[i] + 1, boundaries[i+1], frame) for i, frame in enumerate(PREVIEW_FRAMES)]

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: shot_plan.py TOTAL_FRAMES")
    for _, _, _, frame in get_shot_ranges(int(sys.argv[1])):
        print(frame)
