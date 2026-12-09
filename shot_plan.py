"""Fixed preview frames for Episode 4 v3 (14 exact audio-synced shot midpoints)."""
import sys

PREVIEW_FRAMES = (
    45, 136, 198, 236, 286, 345, 405, 472, 535, 605, 654, 695, 760, 848
)

def get_shot_ranges(total_frames):
    if isinstance(total_frames, bool) or not isinstance(total_frames, int) or total_frames < PREVIEW_FRAMES[-1]:
        raise ValueError("total_frames must include all Episode 4 preview frames")
    boundaries = [0] + [(a + b) // 2 for a, b in zip(PREVIEW_FRAMES, PREVIEW_FRAMES[1:])] + [total_frames]
    return [(f"S{i+1:02d}", boundaries[i] + 1, boundaries[i+1], frame) for i, frame in enumerate(PREVIEW_FRAMES)]

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: shot_plan.py TOTAL_FRAMES")
    for _, _, _, frame in get_shot_ranges(int(sys.argv[1])):
        print(frame)
