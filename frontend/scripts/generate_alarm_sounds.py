"""Build the same short Cue chimes for Android and iOS notification resources."""
import math
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / 'public/sounds',
    ROOT / 'android/app/src/main/res/raw',
    ROOT / 'ios/App/App',
]
RATE = 22050
PATTERNS = {
    'cue': [(587.33, 0.0, .35), (880, .22, .35), (1174.66, .44, .55)],
    'soft': [(523.25, 0.0, .5), (659.25, .28, .65)],
    'urgent': [(784, 0.0, .3), (784, .4, .3), (1046.5, .8, .45)],
    'silent': [],
}

for name, notes in PATTERNS.items():
    duration = max((start + length for _, start, length in notes), default=.5) + .1
    frames = bytearray()
    for index in range(int(duration * RATE)):
        second = index / RATE
        value = 0.0
        for frequency, start, length in notes:
            elapsed = second - start
            if 0 <= elapsed < length:
                attack = min(1.0, elapsed / .015)
                release = min(1.0, (length - elapsed) / .08)
                value += math.sin(2 * math.pi * frequency * elapsed) * attack * release * .2
        frames.extend(struct.pack('<h', int(max(-1, min(1, value)) * 32767)))
    for target in TARGETS:
        target.mkdir(parents=True, exist_ok=True)
        with wave.open(str(target / f'cue_{name}.wav'), 'wb') as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(RATE)
            output.writeframes(frames)
