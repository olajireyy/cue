"""Create native launcher icons from Cue's PWA mark."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Image.open(ROOT / 'public/icon-512.png').convert('RGBA')
NAVY = '#101b2d'

def opaque_icon(size):
    background = Image.new('RGBA', (size, size), NAVY)
    mark = SOURCE.resize((size, size), Image.Resampling.LANCZOS)
    background.alpha_composite(mark)
    return background.convert('RGB')

ios_icon = ROOT / 'ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png'
opaque_icon(1024).save(ios_icon)

for density, size in [('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)]:
    folder = ROOT / f'android/app/src/main/res/mipmap-{density}'
    flat = opaque_icon(size)
    flat.save(folder / 'ic_launcher.png')
    round_icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    round_icon.paste(flat, (0, 0), mask)
    round_icon.save(folder / 'ic_launcher_round.png')
    foreground = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    mark_size = int(size * .65)
    mark = SOURCE.resize((mark_size, mark_size), Image.Resampling.LANCZOS)
    foreground.alpha_composite(mark, ((size - mark_size) // 2, (size - mark_size) // 2))
    foreground.save(folder / 'ic_launcher_foreground.png')
