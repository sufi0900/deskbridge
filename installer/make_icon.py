"""Generate multi-resolution Windows .ico from apps/web/public/icon-192.png."""
from pathlib import Path
from PIL import Image


def main():
    root = Path(__file__).resolve().parent.parent
    src = root / 'apps' / 'web' / 'public' / 'icon-192.png'
    dst = root / 'assets' / 'deskbridge.ico'
    dst.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(src).convert('RGBA')
    img.save(dst, format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('Wrote', dst)


if __name__ == '__main__':
    main()
