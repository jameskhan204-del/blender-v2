"""One-word ASS captions: Whisper from 16 kHz PCM, or timed script fallback."""
import json
import math
from pathlib import Path
import subprocess
import sys
import wave

SCRIPT = "My brother bought a haunted house for one dollar. He pointed at the creepy cottage. I'm a billionaire landlord now. Suddenly, the house got offended. Its windows flashed yellow. Poof! It turned into a classic Roblox house. My brother laughed. Upgrades already! Poof! Now it was a giant colonial mansion. He flexed so hard his donkey cap spun around. I stepped up to roast the ghost. Bro, this house is so broke, the ghost can't pay rent! The door slammed open. My girlfriend walked out swinging her tote bag. She wasn't scared at all. She kicked the ghost out, raised the rent to five thousand dollars, and locked us outside. Now we live on the sidewalk. Would you buy a one dollar haunted house? Comment yes or no!"

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,DejaVu Sans,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,3,8,30,30,340,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


def transcribe(wav_path, json_path):
    import numpy as np
    from faster_whisper import WhisperModel
    with wave.open(wav_path, 'rb') as wav:
        if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth(), wav.getcomptype()) != (1, 16000, 2, 'NONE'):
            raise ValueError('Expected 16 kHz mono 16-bit PCM WAV')
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2').astype(np.float32) / 32768.0
    if not samples.size:
        raise ValueError('Empty WAV')
    model = WhisperModel('tiny', device='cpu', compute_type='int8')
    segments, _ = model.transcribe(samples, language='en', word_timestamps=True, vad_filter=True, beam_size=1)
    words = []
    for segment in segments:
        for word in segment.words or []:
            text = word.word.strip()
            if text and math.isfinite(word.start) and math.isfinite(word.end) and word.end > word.start:
                parts = text.split()
                for i, part in enumerate(parts):
                    start = word.start + (word.end-word.start)*i/len(parts)
                    end = word.start + (word.end-word.start)*(i+1)/len(parts)
                    words.append([start, end, part])
    if not words:
        raise ValueError('Whisper yielded no word timestamps')
    Path(json_path).write_text(json.dumps(words), encoding='utf-8')


def stamp(seconds):
    cs = max(0, round(seconds * 100))
    hours, cs = divmod(cs, 360000)
    minutes, cs = divmod(cs, 6000)
    secs, cs = divmod(cs, 100)
    return f'{hours}:{minutes:02d}:{secs:02d}.{cs:02d}'


def generate(wav_path, output, duration):
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Audio duration must be positive and finite')
    result_path = Path('/tmp/episode_whisper_words.json')
    try:
        result_path.unlink(missing_ok=True)
        subprocess.run(['/tmp/cap_venv/bin/python', __file__, '--transcribe', wav_path, str(result_path)], check=True, timeout=300)
        words = json.loads(result_path.read_text(encoding='utf-8'))
        if not words:
            raise ValueError('Empty transcription')
        print(f'Using {len(words)} real Whisper word timestamps')
    except Exception as exc:
        print(f'Whisper unavailable ({type(exc).__name__}: {exc}); using evenly timed provided script', file=sys.stderr)
        tokens = SCRIPT.split()
        words = [(duration*i/len(tokens), duration*(i+1)/len(tokens), word) for i, word in enumerate(tokens)]
    lines=[]
    for start, end, text in words:
        clean = text.upper().replace('{','').replace('}','').replace('\\','')
        start=max(0.0, min(duration, float(start)))
        end=max(start, min(duration, float(end)))
        if clean and stamp(start) != stamp(end):
            lines.append(f'Dialogue: 0,{stamp(start)},{stamp(end)},Caption,,0,0,0,,{clean}\n')
    if not lines:
        raise ValueError('No caption events could be generated')
    Path(output).write_text(HEADER + ''.join(lines), encoding='utf-8')
    print(f'Wrote {len(lines)} one-word captions to {output}')


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--transcribe':
        transcribe(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4:
        generate(sys.argv[1], sys.argv[2], float(sys.argv[3]))
    else:
        raise SystemExit('Usage: make_captions.py WAV OUTPUT.ass DURATION')
