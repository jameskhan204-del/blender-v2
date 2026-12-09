"""Fixed preview frames for Episode 2."""
import sys

PREVIEW_FRAMES = (52, 150, 240, 330, 420, 510, 607, 705, 802, 892,
                  975, 1065, 1162, 1260, 1335, 1410, 1485, 1552, 1620, 1678)


def get_shot_ranges(total_frames):
    """Return labeled, adjacent ranges containing the requested preview frames."""
    if isinstance(total_frames, bool) or not isinstance(total_frames, int) or total_frames < PREVIEW_FRAMES[-1]:
        raise ValueError('total_frames must include all Episode 2 preview frames')
    boundaries = [0] + [(a + b) // 2 for a, b in zip(PREVIEW_FRAMES, PREVIEW_FRAMES[1:])] + [total_frames]
    return [(f'S{i+1:02d}', boundaries[i] + 1, boundaries[i+1], frame)
            for i, frame in enumerate(PREVIEW_FRAMES)]


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: shot_plan.py TOTAL_FRAMES')
    for _, _, _, frame in get_shot_ranges(int(sys.argv[1])):
        print(frame)
