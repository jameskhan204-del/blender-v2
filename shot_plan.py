"""Pure-Python frame-accurate shared shot plan for Episode 1."""
import sys

# Equal, adjacent 5% story intervals. Fractions are metadata; frame partitioning
# below uses integer arithmetic so every frame belongs to exactly one shot.
_DESCRIPTIONS = (
    ('wide', 'Village establishing'), ('brother', 'Landlord boasts'),
    ('brother', 'Proud pointing'), ('hero', 'Nervous house shake'),
    ('brother', 'Surprised flashing windows'), ('wide', 'Poof classic reveal'),
    ('brother', 'Upgrades laugh'), ('brother', 'Flexes proudly'),
    ('wide', 'Poof colonial reveal'), ('brother', 'Cap spin'),
    ('hero', 'Roast setup'), ('hero', 'Roaring punchline'),
    ('hero', 'Roast reaction'), ('gf', 'GF exits mansion'),
    ('gf', 'GF wink'), ('gf_sign', 'Rent sign reveal'),
    ('gf', 'GF proud by mansion'), ('hero', 'Hero shocked'),
    ('brother', 'Brother sad'), ('wide', 'Sidewalk aftermath'),
)
SHOTS = tuple({'id':f'S{i+1:02d}','start':i/20,'end':(i+1)/20,
               'subject':subject,'description':description}
              for i,(subject,description) in enumerate(_DESCRIPTIONS))


def get_shot_ranges(total_frames):
    """Return S01..S20, inclusive start/end and integer midpoint, no gaps."""
    if isinstance(total_frames,bool) or not isinstance(total_frames,int) or total_frames < 20:
        raise ValueError('total_frames must be an integer >= 20')
    return [(shot['id'],i*total_frames//20+1,(i+1)*total_frames//20,
             (i*total_frames//20+1+(i+1)*total_frames//20)//2)
            for i,shot in enumerate(SHOTS)]


if __name__ == '__main__':
    if len(sys.argv)!=2: raise SystemExit('usage: shot_plan.py TOTAL_FRAMES')
    for _,_,_,midpoint in get_shot_ranges(int(sys.argv[1])):
        print(midpoint)
