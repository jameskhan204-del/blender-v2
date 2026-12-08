"""Generate proportionally timed, one-word ASS subtitles without dependencies."""
import argparse
import re


def timestamp(seconds):
    centiseconds = round(seconds * 100)
    hours, centiseconds = divmod(centiseconds, 360000)
    minutes, centiseconds = divmod(centiseconds, 6000)
    seconds, centiseconds = divmod(centiseconds, 100)
    return f'{hours}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=float, required=True)
    parser.add_argument('--text', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--width', type=int, choices=(720,1080), default=720)
    args = parser.parse_args()
    if not 0.24 < args.duration < float('inf'):
        parser.error('duration must be finite and greater than 0.24 seconds')
    words = []
    for raw in args.text.split():
        clean = re.sub(r"[^\w'$]", '', raw).upper()
        if clean:
            pause = 1.5 if re.search(r'[.!?][\'"\)\]]*$', raw) else 0
            words.append((clean, len(clean), pause))
    if not words:
        parser.error('text contains no displayable words')
    # No trailing pause: the last word ends at duration - 0.12 seconds.
    total = sum(weight + (pause if i + 1 < len(words) else 0)
                for i, (_, weight, pause) in enumerate(words))
    scale = (args.duration - 0.24) / total
    t = 0.12
    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,DejaVu Sans,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,8,30,30,340,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
    if args.width == 1080:
        header = header.replace('PlayResX: 720', 'PlayResX: 1080').replace('PlayResY: 1280', 'PlayResY: 1920')
        header = header.replace('Sans,74,', 'Sans,111,').replace(',8,30,30,340,1', ',2,45,45,480,1')
    else:
        header = header.replace(',8,30,30,340,1', ',2,30,30,320,1')
    with open(args.out, 'w', encoding='utf-8') as out:
        out.write(header)
        for i, (word, weight, pause) in enumerate(words):
            end = t + weight * scale
            out.write(f'Dialogue: 0,{timestamp(t)},{timestamp(end)},Caption,,0,0,0,,{word}\n')
            t = end + (pause * scale if i + 1 < len(words) else 0)


if __name__ == '__main__':
    main()
