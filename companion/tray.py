"""DeskBridge Windows System Tray application & Modern Control Panel."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import queue
import re
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw
import pystray
import uvicorn

from companion.app import create_app
from companion.install_extension import extension_ids, prepare_install
from companion.paths import APP_VERSION, GITHUB_REPO, default_data_dir, install_root, is_frozen, resource_root
from companion.preflight import collect as collect_readiness

HOST = '127.0.0.1'
PORT = 8765
BASE_URL = f'http://{HOST}:{PORT}'
WEBSITE_URL = 'https://deskbridge-web.vercel.app'
RUN_REG_PATH = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_REG_NAME = 'DeskBridge'

# DeskBridge Hardware-Editorial Dark Palette (matches deskbridge-web)
BG = '#090B0E'
SIDEBAR = '#0D1016'
CARD = '#11141B'
CARD_ALT = '#171C26'
BORDER = '#222938'
TEXT = '#F4F6FA'
MUTED = '#94A0B8'
SUBTLE = '#647087'
LIME = '#B5F26B'
LIME_HOVER = '#C8F78E'
CYAN = '#38BDF8'
CYAN_HOVER = '#7DD3FC'
AMBER = '#F59E0B'
RED = '#F87171'
RED_HOVER = '#FCA5A5'


def _enable_high_dpi() -> None:
    if os.name != 'nt':
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _enable_dark_titlebar(window: tk.Tk) -> None:
    if os.name != 'nt':
        return
    try:
        window.update()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        val = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE (20 on Win11 / Win10 20H1+, 19 on older Win10)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


def _parse_version(tag: str) -> tuple[int, ...]:
    nums = re.findall(r'\d+', tag or '')
    return tuple(int(n) for n in nums) if nums else (0,)


def _load_connection_origins(data_dir: Path) -> list[str]:
    cfg = data_dir / 'connection.json'
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding='utf-8'))
            origins = data.get('origins') or []
            if isinstance(origins, list) and origins:
                return [str(o) for o in origins]
        except Exception:
            pass
    return [f'http://{HOST}:{PORT}', f'http://localhost:{PORT}']


def _phone_url_from_origins(origins: list[str]) -> str | None:
    for origin in origins:
        if origin.startswith('https://'):
            return origin
    return None


def _protect_data_dir(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    if os.name != 'nt':
        return
    try:
        user = os.getenv('USERNAME') or ''
        domain = os.getenv('USERDOMAIN') or ''
        account = f'{domain}\\{user}' if domain and user else user
        if account:
            subprocess.run(
                ['icacls', str(data_dir), '/inheritance:r', '/grant:r', f'{account}:(OI)(CI)F', 'SYSTEM:(OI)(CI)F'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                timeout=10,
            )
    except Exception:
        pass


def _is_startup_enabled() -> bool:
    if os.name != 'nt':
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, RUN_REG_NAME)
            return True
    except OSError:
        return False


def _set_startup_enabled(enable: bool) -> None:
    if os.name != 'nt':
        return
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH) as key:
        if enable:
            if is_frozen():
                cmd = f'"{sys.executable}" --minimized'
            else:
                cmd = f'"{sys.executable}" -m companion.tray --minimized'
            winreg.SetValueEx(key, RUN_REG_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, RUN_REG_NAME)
            except FileNotFoundError:
                pass


def _load_tray_icon() -> Image.Image:
    for rel in ('assets/deskbridge.ico', 'apps/web/public/icon-192.png', 'apps/web/out/icon-192.png'):
        candidate = resource_root() / rel
        if candidate.is_file():
            try:
                return Image.open(candidate).convert('RGBA').resize((64, 64))
            except Exception:
                pass
    img = Image.new('RGBA', (64, 64), (9, 11, 14, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(181, 242, 107, 255))
    draw.rounded_rectangle((14, 14, 50, 50), radius=8, fill=(9, 11, 14, 255))
    draw.ellipse((24, 24, 40, 40), fill=(181, 242, 107, 255))
    return img


class ServerController:
    """Runs the local DeskBridge FastAPI server in a background thread."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.server: uvicorn.Server | None = None
        self.thread: threading.Thread | None = None
        self.owned = False
        self.last_error: str | None = None

    def check_health(self, timeout: float = 1.5) -> dict | None:
        try:
            with urllib.request.urlopen(f'{BASE_URL}/api/health', timeout=timeout) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except Exception:
            return None

    def start(self) -> tuple[bool, str]:
        self.last_error = None
        existing = self.check_health(timeout=1.2)
        if existing and existing.get('status') == 'online':
            self.owned = False
            return True, f"Connected to running instance (v{existing.get('release', '?')})"

        _protect_data_dir(self.data_dir)
        origins = _load_connection_origins(self.data_dir)
        os.environ['PC_ASSISTANT_DATA'] = str(self.data_dir)
        os.environ['PC_ASSISTANT_ORIGINS'] = ','.join(origins)

        app = create_app(data_dir=self.data_dir, origins=origins)
        config = uvicorn.Config(
            app,
            host=HOST,
            port=PORT,
            proxy_headers=False,
            ws_max_size=4096,
            access_log=False,
            log_config=None,
        )
        self.server = uvicorn.Server(config)
        self.server.install_signal_handlers = lambda: None
        self.owned = True

        def _run():
            try:
                self.server.run()
            except BaseException as exc:
                self.last_error = str(exc)

        self.thread = threading.Thread(target=_run, name='deskbridge-server', daemon=True)
        self.thread.start()

        deadline = time.time() + 8.0
        while time.time() < deadline:
            if self.last_error:
                return False, self.last_error
            if self.check_health(timeout=0.5):
                return True, 'Online on 127.0.0.1:8765'
            time.sleep(0.15)
        return False, self.last_error or 'Timed out waiting for local server on port 8765.'

    def stop(self) -> None:
        if self.owned and self.server is not None:
            self.server.should_exit = True
            if self.thread and self.thread.is_alive():
                self.thread.join(timeout=4.0)
        self.server = None
        self.thread = None
        self.owned = False

    def restart(self) -> tuple[bool, str]:
        if not self.owned:
            return False, 'An external DeskBridge instance is running on port 8765. Restart it to apply origin changes.'
        self.stop()
        time.sleep(0.3)
        return self.start()

    def owner_api(self, method: str, path: str, body: dict | None = None):
        key_file = self.data_dir / 'owner.key'
        if not key_file.is_file():
            raise RuntimeError('owner.key not found yet. Start DeskBridge first.')
        key = key_file.read_text(encoding='utf-8').strip()
        payload = json.dumps(body).encode('utf-8') if body is not None else None
        req = urllib.request.Request(
            f'{BASE_URL}/owner/{path}',
            data=payload,
            headers={'X-Owner-Key': key, 'Content-Type': 'application/json'},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode('utf-8'))

    def read_tool_permissions(self) -> dict[str, bool]:
        db_file = self.data_dir / 'state.sqlite3'
        if not db_file.is_file():
            return {}
        try:
            with sqlite3.connect(db_file, timeout=2) as conn:
                rows = conn.execute('SELECT device, enabled FROM tool_permissions').fetchall()
                return {str(r[0]): bool(r[1]) for r in rows}
        except Exception:
            return {}

    def read_registered_extensions(self) -> list[str]:
        cfg = self.data_dir / 'chrome-extension.json'
        if not cfg.is_file():
            return []
        try:
            return extension_ids(json.loads(cfg.read_text(encoding='utf-8')))
        except Exception:
            return []


class DeskBridgeApp:
    """Modern High-DPI Windows Control Panel + System Tray coordinator."""

    def __init__(self, data_dir: Path, start_minimized: bool = False):
        _enable_high_dpi()
        self.data_dir = data_dir
        self.start_minimized = start_minimized
        self.controller = ServerController(data_dir)
        self.ui_queue: queue.Queue = queue.Queue()
        self.tray: pystray.Icon | None = None
        self.quitting = False

        self.active_code: str | None = None
        self.code_expires_at: float = 0.0
        self.active_tab = 'overview'
        self.nav_buttons: dict[str, tk.Button] = {}
        self.views: dict[str, tk.Frame] = {}

        self.root = tk.Tk()
        self.root.title(f'DeskBridge v{APP_VERSION}')
        self.root.configure(bg=BG)
        self.root.geometry('840x610')
        self.root.minsize(760, 540)
        self.root.protocol('WM_DELETE_WINDOW', self.hide_window)

        self._set_window_icon()
        _enable_dark_titlebar(self.root)
        self._build_ui()
        self._select_tab('overview')

    def _set_window_icon(self) -> None:
        try:
            ico = resource_root() / 'assets' / 'deskbridge.ico'
            if ico.is_file():
                self.root.iconbitmap(default=str(ico))
        except Exception:
            pass

    def _btn(self, parent, text, command, variant='secondary', small=False):
        styles = {
            'primary': (LIME, BG, LIME_HOVER, BG),
            'cyan': (CYAN, BG, CYAN_HOVER, BG),
            'danger': (RED, BG, RED_HOVER, BG),
            'secondary': (CARD_ALT, TEXT, '#232A3A', TEXT),
            'ghost': (CARD, MUTED, CARD_ALT, TEXT),
        }
        bg, fg, hover_bg, hover_fg = styles.get(variant, styles['secondary'])
        pad_x = 12 if small else 16
        pad_y = 5 if small else 8
        font = ('Segoe UI Semibold', 9) if small else ('Segoe UI Semibold', 10)
        b = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=hover_fg,
            relief='flat',
            bd=0,
            padx=pad_x,
            pady=pad_y,
            cursor='hand2',
            font=font,
        )
        b.bind('<Enter>', lambda _e: b.configure(bg=hover_bg, fg=hover_fg))
        b.bind('<Leave>', lambda _e: b.configure(bg=bg, fg=fg))
        return b

    def _card(self, parent, title: str | None = None, subtitle: str | None = None):
        frame = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=15)
        frame.pack(fill='x', pady=(0, 12))
        if title:
            tk.Label(frame, text=title, bg=CARD, fg=TEXT, font=('Segoe UI Semibold', 11)).pack(anchor='w')
        if subtitle:
            tk.Label(frame, text=subtitle, bg=CARD, fg=MUTED, font=('Segoe UI', 9), wraplength=540, justify='left').pack(
                anchor='w', pady=(2, 10)
            )
        elif title:
            tk.Frame(frame, bg=CARD, height=8).pack()
        return frame

    def _build_ui(self) -> None:
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill='both', expand=True)

        # Left Navigation Sidebar
        sidebar = tk.Frame(shell, bg=SIDEBAR, width=215, highlightbackground=BORDER, highlightthickness=1)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)

        brand_box = tk.Frame(sidebar, bg=SIDEBAR, padx=18, pady=20)
        brand_box.pack(fill='x')
        title_row = tk.Frame(brand_box, bg=SIDEBAR)
        title_row.pack(anchor='w')
        tk.Label(title_row, text='Desk', bg=SIDEBAR, fg=TEXT, font=('Segoe UI Bold', 17)).pack(side='left')
        tk.Label(title_row, text='Bridge', bg=SIDEBAR, fg=LIME, font=('Segoe UI Bold', 17)).pack(side='left')
        tk.Label(brand_box, text=f'v{APP_VERSION} • Local-First', bg=SIDEBAR, fg=SUBTLE, font=('Consolas', 8)).pack(
            anchor='w', pady=(2, 0)
        )

        # Live status pill in sidebar
        self.status_pill = tk.Frame(sidebar, bg=CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        self.status_pill.pack(fill='x', padx=14, pady=(0, 16))
        self.status_dot = tk.Label(self.status_pill, text='●', bg=CARD, fg=AMBER, font=('Segoe UI', 10))
        self.status_dot.pack(side='left')
        self.status_lbl = tk.Label(self.status_pill, text='Starting…', bg=CARD, fg=MUTED, font=('Segoe UI', 9))
        self.status_lbl.pack(side='left', padx=(6, 0))

        # Nav items
        nav_items = [
            ('overview', 'Overview'),
            ('pairing', 'Pairing & Devices'),
            ('chrome', 'Chrome Bridge'),
            ('settings', 'Diagnostics & Settings'),
        ]
        nav_wrap = tk.Frame(sidebar, bg=SIDEBAR, padx=12)
        nav_wrap.pack(fill='x')
        for key, label in nav_items:
            btn = tk.Button(
                nav_wrap,
                text=f'  {label}',
                anchor='w',
                command=lambda k=key: self._select_tab(k),
                bg=SIDEBAR,
                fg=MUTED,
                activebackground=CARD_ALT,
                activeforeground=TEXT,
                relief='flat',
                bd=0,
                padx=10,
                pady=9,
                cursor='hand2',
                font=('Segoe UI Semibold', 10),
            )
            btn.pack(fill='x', pady=2)
            self.nav_buttons[key] = btn

        # Sidebar bottom links
        side_footer = tk.Frame(sidebar, bg=SIDEBAR, padx=14, pady=16)
        side_footer.pack(side='bottom', fill='x')
        self._btn(side_footer, 'Open Dashboard', self.open_dashboard, variant='primary', small=True).pack(
            fill='x', pady=(0, 6)
        )
        self._btn(side_footer, 'Help & Troubleshooting', lambda: webbrowser.open(f'{WEBSITE_URL}/troubleshooting'), variant='secondary', small=True).pack(
            fill='x', pady=(0, 6)
        )
        self._btn(side_footer, 'Quit DeskBridge', self.quit_app, variant='ghost', small=True).pack(fill='x')

        # Main Workspace Area
        right_shell = tk.Frame(shell, bg=BG)
        right_shell.pack(side='left', fill='both', expand=True)

        self.content_area = tk.Frame(right_shell, bg=BG, padx=24, pady=20)
        self.content_area.pack(fill='both', expand=True)

        # Toast bar at bottom of workspace
        toast_bar = tk.Frame(right_shell, bg=SIDEBAR, highlightbackground=BORDER, highlightthickness=1, padx=20, pady=8)
        toast_bar.pack(side='bottom', fill='x')
        self.toast_lbl = tk.Label(
            toast_bar,
            text='Tip: Closing this window keeps DeskBridge running quietly in your Windows System Tray.',
            bg=SIDEBAR,
            fg=MUTED,
            font=('Segoe UI', 8),
        )
        self.toast_lbl.pack(side='left')

        self._build_overview_view()
        self._build_pairing_view()
        self._build_chrome_view()
        self._build_settings_view()

    def _select_tab(self, key: str) -> None:
        self.active_tab = key
        for k, frame in self.views.items():
            if k == key:
                frame.pack(fill='both', expand=True)
            else:
                frame.pack_forget()
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(bg=CARD_ALT, fg=LIME)
            else:
                btn.configure(bg=SIDEBAR, fg=MUTED)
        self._refresh_phone_url()
        self.refresh_state()

    def _build_overview_view(self) -> None:
        v = tk.Frame(self.content_area, bg=BG)
        self.views['overview'] = v

        tk.Label(v, text='Overview', bg=BG, fg=TEXT, font=('Segoe UI Bold', 18)).pack(anchor='w')
        tk.Label(
            v,
            text='Your private phone-to-PC bridge is bound strictly to loopback — no third-party cloud relay.',
            bg=BG,
            fg=MUTED,
            font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(2, 16))

        # Endpoints Card
        conn = self._card(v, 'Connection Endpoints', 'Open the local URL on this PC, or the Tailscale HTTPS URL in Android Chrome.')

        r1 = tk.Frame(conn, bg=CARD_ALT, padx=12, pady=9)
        r1.pack(fill='x', pady=(0, 8))
        tk.Label(r1, text='LOCAL PC', bg=CARD_ALT, fg=SUBTLE, font=('Consolas', 8, 'bold'), width=11, anchor='w').pack(side='left')
        tk.Label(r1, text=BASE_URL, bg=CARD_ALT, fg=TEXT, font=('Consolas', 10)).pack(side='left', fill='x', expand=True)
        self._btn(r1, 'Copy', lambda: self._copy(BASE_URL, 'Local PC URL copied.'), small=True).pack(side='right')

        r2 = tk.Frame(conn, bg=CARD_ALT, padx=12, pady=9)
        r2.pack(fill='x')
        tk.Label(r2, text='PHONE HTTPS', bg=CARD_ALT, fg=CYAN, font=('Consolas', 8, 'bold'), width=11, anchor='w').pack(side='left')
        self.phone_url_lbl = tk.Label(r2, text='Not configured yet', bg=CARD_ALT, fg=MUTED, font=('Consolas', 9))
        self.phone_url_lbl.pack(side='left', fill='x', expand=True)
        self._btn(r2, 'Copy', self.copy_phone_url, small=True).pack(side='right', padx=(6, 0))
        self._btn(r2, 'Setup Tailscale', self.setup_tailscale, variant='cyan', small=True).pack(side='right')

        # Quick Actions Card
        qa = self._card(v, 'Quick Actions', 'Common tasks without touching PowerShell.')
        row = tk.Frame(qa, bg=CARD)
        row.pack(fill='x')
        self._btn(row, 'Generate Pairing Code', self._quick_generate_code, variant='primary').pack(side='left', padx=(0, 8))
        self._btn(row, 'Grant Folder Access', self.grant_folder).pack(side='left', padx=(0, 8))
        self._btn(row, 'Check Updates', self.check_updates).pack(side='left')

        # Summary stats card
        summary = self._card(v, 'System Summary')
        self.summary_lbl = tk.Label(
            summary,
            text='Loading paired devices & Chrome extension status…',
            bg=CARD,
            fg=MUTED,
            font=('Segoe UI', 9),
            justify='left',
        )
        self.summary_lbl.pack(anchor='w')

    def _build_pairing_view(self) -> None:
        v = tk.Frame(self.content_area, bg=BG)
        self.views['pairing'] = v

        tk.Label(v, text='Pairing & Devices', bg=BG, fg=TEXT, font=('Segoe UI Bold', 18)).pack(anchor='w')
        tk.Label(
            v,
            text='Generate a single-use 8-digit code, keep the phone waiting screen open, and click Approve.',
            bg=BG,
            fg=MUTED,
            font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(2, 16))

        # Pairing generator card
        pc = self._card(v, 'Pair a New Browser or Android Phone')
        top = tk.Frame(pc, bg=CARD)
        top.pack(fill='x')
        self._btn(top, 'Generate 8-Digit Code', self.generate_code, variant='primary').pack(side='left')
        self.code_lbl = tk.Label(top, text='— — — —   — — — —', bg=CARD, fg=TEXT, font=('Consolas', 17, 'bold'))
        self.code_lbl.pack(side='left', padx=16)
        self.code_timer_lbl = tk.Label(top, text='', bg=CARD, fg=AMBER, font=('Consolas', 9))
        self.code_timer_lbl.pack(side='right')

        self.auto_enable_tools_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            pc,
            text='Auto-enable Tools permission on Approve (required for files & phone-to-Chrome attachments)',
            variable=self.auto_enable_tools_var,
            bg=CARD,
            fg=MUTED,
            selectcolor=CARD_ALT,
            activebackground=CARD,
            activeforeground=TEXT,
            font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(10, 4))

        self.pending_frame = tk.Frame(pc, bg=CARD)
        self.pending_frame.pack(fill='x', pady=(6, 0))

        # Paired devices card
        dc = self._card(v, 'Active Paired Devices')
        self.devices_frame = tk.Frame(dc, bg=CARD)
        self.devices_frame.pack(fill='x')

    def _build_chrome_view(self) -> None:
        v = tk.Frame(self.content_area, bg=BG)
        self.views['chrome'] = v

        tk.Label(v, text='Chrome Attachment Bridge', bg=BG, fg=TEXT, font=('Segoe UI Bold', 18)).pack(anchor='w')
        tk.Label(
            v,
            text='Attach photos & files directly from Android into ChatGPT, Gemini, and other websites in PC Chrome.',
            bg=BG,
            fg=MUTED,
            font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(2, 16))

        steps = self._card(
            v,
            'Step 1 — Load the Unpacked Extension in Chrome',
            'Open chrome://extensions in Google Chrome, enable Developer mode, click "Load unpacked", and select the chrome-extension folder.',
        )
        self._btn(steps, 'Open chrome-extension Folder', self.open_extension_folder, variant='secondary').pack(anchor='w')

        reg = self._card(
            v,
            'Step 2 — Register Your 32-Letter Extension ID',
            'Paste the 32-letter ID shown on the DeskBridge extension card in chrome://extensions and click Register.',
        )
        entry_row = tk.Frame(reg, bg=CARD)
        entry_row.pack(fill='x')
        self.ext_id_var = tk.StringVar()
        entry = tk.Entry(
            entry_row,
            textvariable=self.ext_id_var,
            bg=BG,
            fg=TEXT,
            insertbackground=LIME,
            relief='flat',
            highlightbackground=BORDER,
            highlightcolor=LIME,
            highlightthickness=1,
            font=('Consolas', 10),
        )
        entry.pack(side='left', fill='x', expand=True, ipady=7, padx=(0, 8))
        self._btn(entry_row, 'Register Bridge', self.register_chrome_bridge, variant='primary').pack(side='right')

        self.ext_status_lbl = tk.Label(reg, text='', bg=CARD, fg=MUTED, font=('Consolas', 9), justify='left')
        self.ext_status_lbl.pack(anchor='w', pady=(10, 0))

    def _build_settings_view(self) -> None:
        v = tk.Frame(self.content_area, bg=BG)
        self.views['settings'] = v

        tk.Label(v, text='Diagnostics & Settings', bg=BG, fg=TEXT, font=('Segoe UI Bold', 18)).pack(anchor='w')
        tk.Label(
            v,
            text='Configure Windows startup, inspect local data, and verify system readiness.',
            bg=BG,
            fg=MUTED,
            font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(2, 16))

        prefs = self._card(v, 'Windows Preferences')
        self.startup_var = tk.BooleanVar(value=_is_startup_enabled())
        tk.Checkbutton(
            prefs,
            text='Start DeskBridge automatically when Windows starts (minimized to system tray)',
            variable=self.startup_var,
            command=self.toggle_startup,
            bg=CARD,
            fg=TEXT,
            selectcolor=CARD_ALT,
            activebackground=CARD,
            activeforeground=TEXT,
            font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(0, 10))

        btn_row = tk.Frame(prefs, bg=CARD)
        btn_row.pack(fill='x')
        self._btn(btn_row, 'Open Data Folder', self.open_data_folder).pack(side='left', padx=(0, 8))
        self._btn(btn_row, 'Check for Updates', self.check_updates).pack(side='left', padx=(0, 8))
        self._btn(btn_row, 'Run Readiness Check', self.run_readiness_check, variant='cyan').pack(side='left')

        diag = self._card(v, 'Local Readiness Diagnostics')
        self.diag_frame = tk.Frame(diag, bg=CARD)
        self.diag_frame.pack(fill='x')
        tk.Label(
            self.diag_frame,
            text='Click "Run Readiness Check" above to inspect Companion, Tailscale, and Chrome Native Bridge status.',
            bg=CARD,
            fg=MUTED,
            font=('Segoe UI', 9),
        ).pack(anchor='w')

    def _toast(self, msg: str, color: str = MUTED) -> None:
        self.toast_lbl.configure(text=msg, fg=color)

    def _copy(self, value: str, message: str = 'Copied to clipboard.') -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.root.update_idletasks()
        self._toast(message, LIME)

    def _refresh_phone_url(self) -> None:
        url = _phone_url_from_origins(_load_connection_origins(self.data_dir))
        if url:
            self.phone_url_lbl.configure(text=url, fg=TEXT)
        else:
            self.phone_url_lbl.configure(text='Not configured (click Setup Tailscale)', fg=MUTED)

    def copy_phone_url(self) -> None:
        url = _phone_url_from_origins(_load_connection_origins(self.data_dir))
        if url:
            self._copy(url, 'Phone HTTPS URL copied.')
        else:
            self._toast('Tailscale phone URL is not configured yet.', AMBER)

    def open_dashboard(self) -> None:
        webbrowser.open(BASE_URL)

    def open_data_folder(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if os.name == 'nt':
            os.startfile(str(self.data_dir))

    def open_extension_folder(self) -> None:
        ext_dir = install_root() / 'chrome-extension'
        if not ext_dir.is_dir():
            ext_dir = resource_root() / 'chrome-extension'
        if ext_dir.is_dir() and os.name == 'nt':
            os.startfile(str(ext_dir))
            self._toast('Opened chrome-extension folder.', LIME)
        else:
            messagebox.showwarning('Folder Not Found', f'Could not locate chrome-extension folder at {ext_dir}', parent=self.root)

    def _quick_generate_code(self) -> None:
        self._select_tab('pairing')
        self.generate_code()

    def generate_code(self) -> None:
        try:
            res = self.controller.owner_api('POST', 'code')
            code = res['code']
            self.active_code = code
            self.code_expires_at = time.time() + int(res.get('expires_in', 300))
            self.code_lbl.configure(text=f'{code[:4]}   {code[4:]}', fg=LIME)
            self._copy(code, f'Pairing code {code} copied to clipboard! Enter it on your phone or browser.')
        except Exception as exc:
            messagebox.showerror('Pairing Code Error', str(exc), parent=self.root)

    def approve_request(self, req_id: str, name: str) -> None:
        try:
            self.controller.owner_api('POST', f'approve/{urllib.parse.quote(req_id, safe="")}')
            self._toast(f'Approved "{name}"! Waiting for browser to claim session…', LIME)
            if self.auto_enable_tools_var.get():
                threading.Thread(target=self._auto_enable_tools_worker, args=(req_id,), daemon=True).start()
            self.refresh_state()
        except Exception as exc:
            messagebox.showerror('Approve Failed', str(exc), parent=self.root)

    def _auto_enable_tools_worker(self, device_id: str) -> None:
        for _ in range(20):
            time.sleep(0.5)
            try:
                self.controller.owner_api('POST', f'tools-on/{urllib.parse.quote(device_id, safe="")}')
                self.ui_queue.put(lambda: self._toast('Device paired & Tools permission enabled!', LIME))
                self.ui_queue.put(self.refresh_state)
                return
            except Exception:
                continue

    def toggle_tools(self, device_id: str, currently_enabled: bool) -> None:
        action = 'tools-off' if currently_enabled else 'tools-on'
        try:
            self.controller.owner_api('POST', f'{action}/{urllib.parse.quote(device_id, safe="")}')
            self._toast(f'Tools {"disabled" if currently_enabled else "enabled"} for device.', LIME)
            self.refresh_state()
        except Exception as exc:
            messagebox.showerror('Tools Permission Error', str(exc), parent=self.root)

    def revoke_device(self, device_id: str, name: str) -> None:
        if not messagebox.askyesno('Revoke Device', f'Revoke access for "{name}" ({device_id[:8]}…)?', parent=self.root):
            return
        try:
            self.controller.owner_api('POST', f'revoke/{urllib.parse.quote(device_id, safe="")}')
            self._toast(f'Revoked "{name}".', AMBER)
            self.refresh_state()
        except Exception as exc:
            messagebox.showerror('Revoke Failed', str(exc), parent=self.root)

    def grant_folder(self) -> None:
        folder = filedialog.askdirectory(title='Choose a folder to allow DeskBridge file access', parent=self.root)
        if not folder:
            return
        try:
            self.controller.owner_api('POST', 'grant', {'path': folder})
            self._toast(f'Granted folder: {folder}', LIME)
        except Exception as exc:
            messagebox.showerror('Grant Folder Failed', str(exc), parent=self.root)

    def setup_tailscale(self) -> None:
        try:
            proc = subprocess.run(
                ['tailscale', 'status', '--json'],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            if proc.returncode != 0:
                raise RuntimeError('Tailscale is not installed or not signed in.\nInstall Tailscale from https://tailscale.com first.')
            state = json.loads(proc.stdout)
            if state.get('BackendState') != 'Running':
                raise RuntimeError('Please sign in to Tailscale on this PC first.')
            dns = (state.get('Self', {}).get('DNSName') or '').rstrip('.')
            if not dns:
                raise RuntimeError('Tailscale MagicDNS hostname is unavailable. Enable MagicDNS in your Tailscale Admin Console.')
            origins = [f'http://{HOST}:{PORT}', f'http://localhost:{PORT}', f'https://{dns}']
            self.data_dir.mkdir(parents=True, exist_ok=True)
            (self.data_dir / 'connection.json').write_text(json.dumps({'origins': origins}, indent=2), encoding='utf-8')
            serve = subprocess.run(
                ['tailscale', 'serve', '--bg', BASE_URL],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            if serve.returncode != 0:
                raise RuntimeError(f'tailscale serve failed:\n{serve.stderr or serve.stdout}')
            self._refresh_phone_url()
            ok, msg = self.controller.restart()
            if ok:
                self._toast(f'Private HTTPS ready: https://{dns}', LIME)
                messagebox.showinfo(
                    'Tailscale Private Access Ready',
                    f'Open this URL in Chrome on your Android phone (with Tailscale ON):\n\nhttps://{dns}\n\n'
                    'Then generate an 8-digit code in Pairing & Devices.',
                    parent=self.root,
                )
            else:
                messagebox.showwarning('Restart Needed', msg, parent=self.root)
        except FileNotFoundError:
            messagebox.showerror(
                'Tailscale Not Found',
                'Tailscale CLI was not found.\nInstall Tailscale on Windows & Android from https://tailscale.com, then click Setup Tailscale again.',
                parent=self.root,
            )
        except Exception as exc:
            messagebox.showerror('Tailscale Setup Error', str(exc), parent=self.root)

    def register_chrome_bridge(self) -> None:
        ext_id = self.ext_id_var.get().strip()
        if not re.fullmatch(r'[a-p]{32}', ext_id):
            messagebox.showerror(
                'Invalid Extension ID',
                'Chrome extension IDs are exactly 32 lowercase letters (a–p).\nCopy the ID shown on chrome://extensions.',
                parent=self.root,
            )
            return
        try:
            import winreg
            manifest = prepare_install(ext_id, install_root(), self.data_dir)
            with winreg.CreateKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Google\Chrome\NativeMessagingHosts\com.pcassistant.attachments',
            ) as key:
                winreg.SetValueEx(key, '', 0, winreg.REG_SZ, str(manifest))
            self.ext_id_var.set('')
            self._toast('Chrome native bridge registered successfully!', LIME)
            self.refresh_state()
            messagebox.showinfo(
                'Chrome Bridge Registered',
                'DeskBridge Chrome Native Host is now registered!\n\n'
                '1. Visit a website (like ChatGPT).\n'
                '2. Click the DeskBridge toolbar icon -> Enable this website.\n'
                '3. Reload that website tab once.',
                parent=self.root,
            )
        except Exception as exc:
            messagebox.showerror('Registration Failed', str(exc), parent=self.root)

    def run_readiness_check(self) -> None:
        for child in self.diag_frame.winfo_children():
            child.destroy()
        try:
            report = collect_readiness(install_root(), self.data_dir)
            for item in report.get('checks', []):
                st = item.get('status', 'pending')
                color = LIME if st == 'pass' else (RED if st == 'fail' else AMBER)
                row = tk.Frame(self.diag_frame, bg=CARD)
                row.pack(fill='x', pady=2)
                tk.Label(row, text=st.upper(), bg=CARD, fg=color, font=('Consolas', 8, 'bold'), width=8, anchor='w').pack(side='left')
                tk.Label(row, text=item.get('check', ''), bg=CARD, fg=TEXT, font=('Consolas', 8), width=22, anchor='w').pack(side='left')
                tk.Label(row, text=item.get('message', ''), bg=CARD, fg=MUTED, font=('Segoe UI', 8), anchor='w').pack(side='left', fill='x', expand=True)
            self._toast('Readiness diagnostics updated.', LIME)
        except Exception as exc:
            tk.Label(self.diag_frame, text=f'Diagnostics error: {exc}', bg=CARD, fg=RED, font=('Segoe UI', 9)).pack(anchor='w')

    def toggle_startup(self) -> None:
        try:
            enabled = bool(self.startup_var.get())
            _set_startup_enabled(enabled)
            self._toast('Start on Windows login enabled.' if enabled else 'Start on Windows login disabled.', LIME)
        except Exception as exc:
            messagebox.showerror('Startup Setting Failed', str(exc), parent=self.root)

    def check_updates(self, silent_if_current: bool = False) -> None:
        def _worker():
            try:
                req = urllib.request.Request(
                    f'https://api.github.com/repos/{GITHUB_REPO}/releases/latest',
                    headers={'User-Agent': f'DeskBridge/{APP_VERSION}'},
                )
                with urllib.request.urlopen(req, timeout=6) as resp:
                    data = json.loads(resp.read().decode('utf-8'))
                tag = data.get('tag_name', '')
                url = data.get('html_url') or f'https://github.com/{GITHUB_REPO}/releases/latest'
                if _parse_version(tag) > _parse_version(APP_VERSION):
                    def _prompt():
                        if messagebox.askyesno(
                            'Update Available',
                            f'DeskBridge {tag} is available (you have v{APP_VERSION}).\n\nOpen the download page now?',
                            parent=self.root,
                        ):
                            webbrowser.open(url)
                    self.ui_queue.put(_prompt)
                elif not silent_if_current:
                    self.ui_queue.put(lambda: messagebox.showinfo('Up to Date', f'DeskBridge v{APP_VERSION} is the latest version.', parent=self.root))
            except Exception as exc:
                if not silent_if_current:
                    self.ui_queue.put(lambda: self._toast(f'Update check failed: {exc}', AMBER))

        threading.Thread(target=_worker, daemon=True).start()

    def refresh_state(self) -> None:
        if self.quitting:
            return
        if self.active_code:
            rem = int(self.code_expires_at - time.time())
            if rem > 0:
                self.code_timer_lbl.configure(text=f'Expires in {rem // 60}:{rem % 60:02d}', fg=AMBER)
            else:
                self.active_code = None
                self.code_lbl.configure(text='— — — —   — — — —', fg=SUBTLE)
                self.code_timer_lbl.configure(text='Expired', fg=RED)

        if not self.root.winfo_viewable():
            return

        # Chrome extension status
        ids = self.controller.read_registered_extensions()
        if ids:
            self.ext_status_lbl.configure(text=f'Registered Extension IDs ({len(ids)}): ' + ', '.join(ids), fg=LIME)
        else:
            self.ext_status_lbl.configure(text='No Chrome extension ID registered yet.', fg=MUTED)

        # Pending requests & Paired devices
        active_devs = []
        try:
            pending = self.controller.owner_api('GET', 'requests')
            for child in self.pending_frame.winfo_children():
                child.destroy()
            if pending:
                tk.Label(self.pending_frame, text='Pending Approval:', bg=CARD, fg=AMBER, font=('Segoe UI Semibold', 9)).pack(
                    anchor='w', pady=(4, 4)
                )
                for req in pending:
                    row = tk.Frame(self.pending_frame, bg=CARD_ALT, padx=12, pady=8)
                    row.pack(fill='x', pady=2)
                    tk.Label(row, text=f"{req['name']}  ({req['id'][:10]}…)", bg=CARD_ALT, fg=TEXT, font=('Segoe UI', 9)).pack(side='left')
                    self._btn(row, 'Approve', lambda r=req: self.approve_request(r['id'], r['name']), variant='primary', small=True).pack(
                        side='right'
                    )

            active_devs = [d for d in self.controller.owner_api('GET', 'devices') if not d.get('revoked')]
            perms = self.controller.read_tool_permissions()
            for child in self.devices_frame.winfo_children():
                child.destroy()
            if not active_devs:
                tk.Label(self.devices_frame, text='No paired devices yet. Generate an 8-digit code above to pair.', bg=CARD, fg=MUTED, font=('Segoe UI', 9)).pack(
                    anchor='w'
                )
            else:
                for dev in active_devs[:6]:
                    did = dev['id']
                    enabled = perms.get(did, False)
                    row = tk.Frame(self.devices_frame, bg=CARD_ALT, padx=12, pady=8)
                    row.pack(fill='x', pady=3)
                    tk.Label(row, text=f"{dev['name']}  ({did[:8]}…)", bg=CARD_ALT, fg=TEXT, font=('Segoe UI Semibold', 9)).pack(side='left')
                    self._btn(row, 'Revoke', lambda d=dev: self.revoke_device(d['id'], d['name']), variant='danger', small=True).pack(
                        side='right', padx=(6, 0)
                    )
                    self._btn(
                        row,
                        'Tools OFF' if enabled else 'Tools ON',
                        lambda d=did, e=enabled: self.toggle_tools(d, e),
                        variant='secondary',
                        small=True,
                    ).pack(side='right', padx=(6, 0))
                    tk.Label(
                        row,
                        text='TOOLS ON' if enabled else 'TOOLS OFF',
                        bg=CARD_ALT,
                        fg=LIME if enabled else SUBTLE,
                        font=('Consolas', 8, 'bold'),
                    ).pack(side='right', padx=8)
        except Exception:
            pass

        # Update overview summary
        phone_url = _phone_url_from_origins(_load_connection_origins(self.data_dir))
        self.summary_lbl.configure(
            text=(
                f'Active paired devices: {len(active_devs)}   •   '
                f'Tailscale HTTPS: {"Configured" if phone_url else "Not configured"}   •   '
                f'Chrome Bridge IDs: {len(ids)}\n'
                f'Data folder: {self.data_dir}'
            ),
            fg=MUTED,
        )

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self._refresh_phone_url()
        self.refresh_state()

    def hide_window(self) -> None:
        self.root.withdraw()

    def _start_tray(self) -> None:
        icon_img = _load_tray_icon()

        def _on_open(icon, item):
            self.ui_queue.put(self.show_window)

        def _on_dash(icon, item):
            webbrowser.open(BASE_URL)

        def _on_code(icon, item):
            def _do():
                self.show_window()
                self._quick_generate_code()
            self.ui_queue.put(_do)

        def _on_update(icon, item):
            self.ui_queue.put(self.check_updates)

        def _on_quit(icon, item):
            self.ui_queue.put(self.quit_app)

        menu = pystray.Menu(
            pystray.MenuItem('Open DeskBridge Control Panel', _on_open, default=True),
            pystray.MenuItem('Open Dashboard in Browser', _on_dash),
            pystray.MenuItem('Generate Pairing Code', _on_code),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Check for Updates', _on_update),
            pystray.MenuItem('Quit DeskBridge', _on_quit),
        )
        self.tray = pystray.Icon('DeskBridge', icon_img, f'DeskBridge v{APP_VERSION}', menu)
        self.tray.run_detached()

    def _pump(self) -> None:
        while True:
            try:
                fn = self.ui_queue.get_nowait()
                fn()
            except queue.Empty:
                break
        if not self.quitting:
            self.root.after(200, self._pump)

    def _periodic_refresh(self) -> None:
        if not self.quitting:
            self.refresh_state()
            self.root.after(2000, self._periodic_refresh)

    def quit_app(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        try:
            if self.tray is not None:
                self.tray.stop()
        except Exception:
            pass
        self.controller.stop()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        self._refresh_phone_url()
        self._start_tray()
        if self.start_minimized:
            self.root.withdraw()

        def _boot():
            ok, msg = self.controller.start()
            def _update_status():
                if ok:
                    self.status_dot.configure(fg=LIME)
                    self.status_lbl.configure(text='Online (:8765)', fg=TEXT)
                    self._toast(msg, LIME)
                    self.refresh_state()
                else:
                    self.status_dot.configure(fg=RED)
                    self.status_lbl.configure(text='Error', fg=RED)
                    self._toast(f'Startup error: {msg}', RED)
            self.ui_queue.put(_update_status)

        threading.Thread(target=_boot, daemon=True).start()
        self.root.after(200, self._pump)
        self.root.after(1500, self._periodic_refresh)
        self.root.after(6000, lambda: self.check_updates(silent_if_current=True))
        self.root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description='DeskBridge System Tray & Control Panel')
    parser.add_argument('--minimized', action='store_true', help='Start minimized in the system tray')
    parser.add_argument('--data-dir', type=Path, default=None, help='Override data directory')
    args = parser.parse_args()
    data_dir = args.data_dir or default_data_dir()
    DeskBridgeApp(data_dir=data_dir, start_minimized=args.minimized).run()


if __name__ == '__main__':
    main()
