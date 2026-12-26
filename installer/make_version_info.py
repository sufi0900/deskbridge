"""Generate PyInstaller Windows PE VersionInfo file for DeskBridge executables."""
from pathlib import Path
import re


def main():
    root = Path(__file__).resolve().parent.parent
    paths_text = (root / 'companion' / 'paths.py').read_text(encoding='utf-8')
    m = re.search(r"APP_VERSION\s*=\s*'([^']+)'", paths_text)
    version = m.group(1) if m else '1.2.0'
    parts = [int(x) for x in re.findall(r'\d+', version)[:3]]
    while len(parts) < 3:
        parts.append(0)
    ver_tuple = f'({parts[0]}, {parts[1]}, {parts[2]}, 0)'
    ver_str = f'{parts[0]}.{parts[1]}.{parts[2]}.0'

    content = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={ver_tuple},
    prodvers={ver_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'DeskBridge Contributors'),
          StringStruct('FileDescription', 'DeskBridge — Private Phone-to-PC Remote Control'),
          StringStruct('FileVersion', '{ver_str}'),
          StringStruct('InternalName', 'DeskBridge'),
          StringStruct('LegalCopyright', 'MIT License — DeskBridge Contributors'),
          StringStruct('OriginalFilename', 'DeskBridge.exe'),
          StringStruct('ProductName', 'DeskBridge'),
          StringStruct('ProductVersion', '{version}')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    dst = root / 'installer' / 'version_info.txt'
    dst.write_text(content, encoding='utf-8')
    print('Wrote', dst, 'for version', version)


if __name__ == '__main__':
    main()
