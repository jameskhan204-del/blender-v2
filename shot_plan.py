"""Fixed preview frames for Episode 2 v4 (exact audio-locked midpoints)."""
import sys

PREVIEW_FRAMES = (
    40, 123, 200, 262, 318, 388, 478, 563, 651, 732,
    801, 888, 984, 1076, 1146, 1251, 1356, 1455, 1566, 1656
)

def get_shot_ranges(total_frames):
    if isinstance(total_frames, bool) or not isinstance(total_frames, int) or total_frames < PREVIEW_FRAMES[-1]:
        raise ValueError("total_frames must include all Episode 2 preview frames")
    boundaries = [0] + [(a + b) // 2 for a, b in zip(PREVIEW_FRAMES, PREVIEW_FRAMES[1:])] + [total_frames]
    return [(f"S{i+1:02d}", boundaries[i] + 1, boundaries[i+1], frame) for i, frame in enumerate(PREVIEW_FRAMES)]

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: shot_plan.py TOTAL_FRAMES")
    for _, _, _, frame in get_shot_ranges(int(sys.argv[1])):
        print(frame)
