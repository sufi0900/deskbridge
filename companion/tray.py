"""DeskBridge Windows System Tray application & Control Panel."""
import argparse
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
from tkinter import filedialog, messagebox, simpledialog

from PIL import Image, ImageDraw
import pystray
import uvicorn

from companion.app import create_app
from companion.install_extension import prepare_install
from companion.paths import APP_VERSION, GITHUB_REPO, default_data_dir, install_root, is_frozen, resource_root

HOST = '127.0.0.1'
PORT = 8765
BASE_URL = f'http://{HOST}:{PORT}'
RUN_REG_PATH = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_REG_NAME = 'DeskBridge'

# Palette matching DeskBridge web dashboard
BG = '#101116'
CARD = '#181a22'
CARD_ALT = '#1f222d'
BORDER = '#2a2e3d'
TEXT = '#f2f4f8'
MUTED = '#98a0b3'
ACCENT = '#a78bfa'
ACCENT_DARK = '#7c5dfa'
GREEN = '#34d399'
RED = '#f87171'
AMBER = '#fbbf24'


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
    for rel in ('apps/web/public/icon-192.png', 'apps/web/out/icon-192.png'):
        candidate = resource_root() / rel
        if candidate.is_file():
            try:
                return Image.open(candidate).convert('RGBA').resize((64, 64))
            except Exception:
                pass
    img = Image.new('RGBA', (64, 64), (16, 17, 22, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(167, 139, 250, 255))
    draw.rounded_rectangle((14, 14, 50, 50), radius=8, fill=(16, 17, 22, 255))
    draw.ellipse((24, 24, 40, 40), fill=(167, 139, 250, 255))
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
                return True, 'Online'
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


class DeskBridgeApp:
    """Main Tkinter Control Panel + System Tray coordinator."""

    def __init__(self, data_dir: Path, start_minimized: bool = False):
        self.data_dir = data_dir
        self.start_minimized = start_minimized
        self.controller = ServerController(data_dir)
        self.ui_queue: queue.Queue = queue.Queue()
        self.tray: pystray.Icon | None = None
        self.quitting = False

        self.active_code: str | None = None
        self.code_expires_at: float = 0.0
        self.auto_enable_tools_var: tk.BooleanVar | None = None
        self.startup_var: tk.BooleanVar | None = None

        self.root = tk.Tk()
        self.root.title(f'DeskBridge v{APP_VERSION}')
        self.root.configure(bg=BG)
        self.root.geometry('580x680')
        self.root.minsize(520, 600)
        self.root.protocol('WM_DELETE_WINDOW', self.hide_window)

        self._set_window_icon()
        self._build_ui()

    def _set_window_icon(self) -> None:
        try:
            ico = resource_root() / 'assets' / 'deskbridge.ico'
            if ico.is_file():
                self.root.iconbitmap(default=str(ico))
        except Exception:
            pass

    def _btn(self, parent, text, command, primary=False, danger=False, small=False):
        bg = ACCENT if primary else (RED if danger else CARD_ALT)
        fg = '#101116' if (primary or danger) else TEXT
        active_bg = ACCENT_DARK if primary else ('#ef4444' if danger else '#2c3142')
        pad_x = 10 if small else 14
        pad_y = 4 if small else 7
        font = ('Segoe UI', 9, 'bold') if (primary or small) else ('Segoe UI', 9)
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=TEXT if not primary else '#101116',
            relief='flat',
            bd=0,
            padx=pad_x,
            pady=pad_y,
            cursor='hand2',
            font=font,
        )

    def _card(self, parent, title: str):
        frame = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=12)
        frame.pack(fill='x', pady=(0, 10))
        tk.Label(frame, text=title, bg=CARD, fg=ACCENT, font=('Segoe UI', 9, 'bold')).pack(anchor='w', pady=(0, 8))
        return frame

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BG, padx=18, pady=16)
        outer.pack(fill='both', expand=True)

        # Header
        header = tk.Frame(outer, bg=BG)
        header.pack(fill='x', pady=(0, 12))
        left = tk.Frame(header, bg=BG)
        left.pack(side='left', fill='x', expand=True)
        tk.Label(left, text='DeskBridge', bg=BG, fg=TEXT, font=('Segoe UI', 18, 'bold')).pack(anchor='w')
        self.status_lbl = tk.Label(left, text='● Starting local server…', bg=BG, fg=AMBER, font=('Segoe UI', 9))
        self.status_lbl.pack(anchor='w')

        right = tk.Frame(header, bg=BG)
        right.pack(side='right')
        self._btn(right, 'Open Dashboard', self.open_dashboard, primary=True).pack(side='left', padx=(0, 6))
        self._btn(right, 'Check Updates', self.check_updates).pack(side='left')

        # Connection card
        conn_card = self._card(outer, 'CONNECTION')
        row1 = tk.Frame(conn_card, bg=CARD)
        row1.pack(fill='x', pady=(0, 6))
        tk.Label(row1, text='Local PC:', bg=CARD, fg=MUTED, width=12, anchor='w', font=('Segoe UI', 9)).pack(side='left')
        tk.Label(row1, text=BASE_URL, bg=CARD, fg=TEXT, font=('Consolas', 10)).pack(side='left', fill='x', expand=True)
        self._btn(row1, 'Copy', lambda: self._copy(BASE_URL, 'Local URL copied.'), small=True).pack(side='right')

        row2 = tk.Frame(conn_card, bg=CARD)
        row2.pack(fill='x')
        tk.Label(row2, text='Phone HTTPS:', bg=CARD, fg=MUTED, width=12, anchor='w', font=('Segoe UI', 9)).pack(side='left')
        self.phone_url_lbl = tk.Label(row2, text='Not configured (Tailscale)', bg=CARD, fg=MUTED, font=('Consolas', 9))
        self.phone_url_lbl.pack(side='left', fill='x', expand=True)
        self._btn(row2, 'Copy', self.copy_phone_url, small=True).pack(side='right', padx=(4, 0))
        self._btn(row2, 'Setup Tailscale', self.setup_tailscale, small=True).pack(side='right')

        # Pairing card
        pair_card = self._card(outer, 'PAIR NEW DEVICE')
        pair_top = tk.Frame(pair_card, bg=CARD)
        pair_top.pack(fill='x')
        self._btn(pair_top, 'Generate 8-Digit Code', self.generate_code, primary=True).pack(side='left')
        self.code_lbl = tk.Label(pair_top, text='— — — — — — — —', bg=CARD, fg=TEXT, font=('Consolas', 15, 'bold'))
        self.code_lbl.pack(side='left', padx=14)
        self.code_timer_lbl = tk.Label(pair_top, text='', bg=CARD, fg=MUTED, font=('Segoe UI', 9))
        self.code_timer_lbl.pack(side='right')

        self.auto_enable_tools_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            pair_card,
            text='Automatically enable Tools permission on approve (needed for files & phone-to-Chrome attachments)',
            variable=self.auto_enable_tools_var,
            bg=CARD,
            fg=MUTED,
            selectcolor=CARD_ALT,
            activebackground=CARD,
            activeforeground=TEXT,
            font=('Segoe UI', 8),
        ).pack(anchor='w', pady=(8, 4))

        self.pending_frame = tk.Frame(pair_card, bg=CARD)
        self.pending_frame.pack(fill='x', pady=(4, 0))

        # Paired devices card
        dev_card = self._card(outer, 'PAIRED DEVICES')
        self.devices_frame = tk.Frame(dev_card, bg=CARD)
        self.devices_frame.pack(fill='x')

        # Tools & Settings card
        tools_card = self._card(outer, 'CHROME BRIDGE & SETTINGS')
        btn_row = tk.Frame(tools_card, bg=CARD)
        btn_row.pack(fill='x', pady=(0, 8))
        self._btn(btn_row, 'Register Chrome Extension', self.register_chrome_bridge).pack(side='left', padx=(0, 6))
        self._btn(btn_row, 'Grant Folder Access', self.grant_folder).pack(side='left', padx=(0, 6))
        self._btn(btn_row, 'Open Data Folder', self.open_data_folder).pack(side='left')

        bottom_opts = tk.Frame(tools_card, bg=CARD)
        bottom_opts.pack(fill='x')
        self.startup_var = tk.BooleanVar(value=_is_startup_enabled())
        tk.Checkbutton(
            bottom_opts,
            text='Start DeskBridge automatically when Windows starts (minimized to tray)',
            variable=self.startup_var,
            command=self.toggle_startup,
            bg=CARD,
            fg=TEXT,
            selectcolor=CARD_ALT,
            activebackground=CARD,
            activeforeground=TEXT,
            font=('Segoe UI', 9),
        ).pack(side='left')

        # Footer
        footer = tk.Frame(outer, bg=BG)
        footer.pack(fill='x', pady=(4, 0))
        self.toast_lbl = tk.Label(
            footer,
            text='Closing this window keeps DeskBridge running in the system tray.',
            bg=BG,
            fg=MUTED,
            font=('Segoe UI', 8),
        )
        self.toast_lbl.pack(side='left')
        self._btn(footer, 'Quit DeskBridge', self.quit_app, danger=True, small=True).pack(side='right')

    def _toast(self, msg: str, color: str = MUTED) -> None:
        self.toast_lbl.configure(text=msg, fg=color)

    def _copy(self, value: str, message: str = 'Copied to clipboard.') -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.root.update_idletasks()
        self._toast(message, GREEN)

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

    def generate_code(self) -> None:
        try:
            res = self.controller.owner_api('POST', 'code')
            code = res['code']
            self.active_code = code
            self.code_expires_at = time.time() + int(res.get('expires_in', 300))
            self.code_lbl.configure(text=f'{code[:4]} {code[4:]}', fg=GREEN)
            self._copy(code, f'Pairing code {code} copied! Enter it on your phone or browser.')
        except Exception as exc:
            messagebox.showerror('Pairing Code Error', str(exc), parent=self.root)

    def approve_request(self, req_id: str, name: str) -> None:
        try:
            self.controller.owner_api('POST', f'approve/{urllib.parse.quote(req_id, safe="")}')
            self._toast(f'Approved "{name}"! Waiting for browser to claim session…', GREEN)
            if self.auto_enable_tools_var and self.auto_enable_tools_var.get():
                # Wait briefly for the phone browser to claim its session, then enable tools
                threading.Thread(target=self._auto_enable_tools_worker, args=(req_id,), daemon=True).start()
            self.refresh_state()
        except Exception as exc:
            messagebox.showerror('Approve Failed', str(exc), parent=self.root)

    def _auto_enable_tools_worker(self, device_id: str) -> None:
        for _ in range(20):
            time.sleep(0.5)
            try:
                self.controller.owner_api('POST', f'tools-on/{urllib.parse.quote(device_id, safe="")}')
                self.ui_queue.put(lambda: self._toast('Device claimed & Tools permission enabled!', GREEN))
                self.ui_queue.put(self.refresh_state)
                return
            except Exception:
                continue

    def toggle_tools(self, device_id: str, currently_enabled: bool) -> None:
        action = 'tools-off' if currently_enabled else 'tools-on'
        try:
            self.controller.owner_api('POST', f'{action}/{urllib.parse.quote(device_id, safe="")}')
            self._toast(f'Tools {"disabled" if currently_enabled else "enabled"} for device.', GREEN)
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
            self._toast(f'Granted folder: {folder}', GREEN)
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
                raise RuntimeError('Tailscale MagicDNS hostname is unavailable.')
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
                self._toast(f'Private HTTPS ready: https://{dns}', GREEN)
                messagebox.showinfo(
                    'Tailscale Private Access Ready',
                    f'Open this URL on your Android phone (with Tailscale ON):\n\nhttps://{dns}\n\n'
                    'Then click "Generate 8-Digit Code" to pair your phone.',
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
        ext_dir = install_root() / 'chrome-extension'
        if not ext_dir.is_dir():
            ext_dir = resource_root() / 'chrome-extension'
        if ext_dir.is_dir() and os.name == 'nt':
            if messagebox.askyesno(
                'Chrome Extension Bridge',
                'Step 1: Open chrome://extensions in Chrome, enable Developer mode, click "Load unpacked", and select the chrome-extension folder.\n\n'
                'Open the chrome-extension folder now?',
                parent=self.root,
            ):
                os.startfile(str(ext_dir))

        ext_id = simpledialog.askstring(
            'Register Chrome Extension',
            'Paste the 32-letter Extension ID shown in chrome://extensions:',
            parent=self.root,
        )
        if not ext_id:
            return
        ext_id = ext_id.strip()
        if not re.fullmatch(r'[a-p]{32}', ext_id):
            messagebox.showerror('Invalid Extension ID', 'Chrome extension IDs are exactly 32 lowercase letters (a–p).', parent=self.root)
            return
        try:
            import winreg
            manifest = prepare_install(ext_id, install_root(), self.data_dir)
            with winreg.CreateKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Google\Chrome\NativeMessagingHosts\com.pcassistant.attachments',
            ) as key:
                winreg.SetValueEx(key, '', 0, winreg.REG_SZ, str(manifest))
            self._toast('Chrome native bridge registered!', GREEN)
            messagebox.showinfo(
                'Chrome Bridge Registered',
                'DeskBridge Chrome Native Host is now registered!\n\n'
                'Reload your website tab (e.g. ChatGPT), click the DeskBridge toolbar icon to enable that site, and reload once more.',
                parent=self.root,
            )
        except Exception as exc:
            messagebox.showerror('Registration Failed', str(exc), parent=self.root)

    def toggle_startup(self) -> None:
        try:
            enabled = bool(self.startup_var.get()) if self.startup_var else False
            _set_startup_enabled(enabled)
            self._toast('Start on Windows login enabled.' if enabled else 'Start on Windows login disabled.', GREEN)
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
        # Update pairing code countdown
        if self.active_code:
            rem = int(self.code_expires_at - time.time())
            if rem > 0:
                self.code_timer_lbl.configure(text=f'Expires in {rem // 60}:{rem % 60:02d}', fg=MUTED)
            else:
                self.active_code = None
                self.code_lbl.configure(text='— — — — — — — —', fg=MUTED)
                self.code_timer_lbl.configure(text='Expired', fg=AMBER)

        if not self.root.winfo_viewable():
            return

        # Pending requests
        for child in self.pending_frame.winfo_children():
            child.destroy()
        try:
            pending = self.controller.owner_api('GET', 'requests')
            if pending:
                tk.Label(self.pending_frame, text='Pending approval:', bg=CARD, fg=AMBER, font=('Segoe UI', 9, 'bold')).pack(anchor='w', pady=(2, 4))
                for req in pending:
                    row = tk.Frame(self.pending_frame, bg=CARD_ALT, padx=10, pady=6)
                    row.pack(fill='x', pady=2)
                    tk.Label(row, text=f"{req['name']}  ({req['id'][:10]}…)", bg=CARD_ALT, fg=TEXT, font=('Segoe UI', 9)).pack(side='left')
                    self._btn(row, 'Approve', lambda r=req: self.approve_request(r['id'], r['name']), primary=True, small=True).pack(side='right')
        except Exception:
            pass

        # Paired devices
        for child in self.devices_frame.winfo_children():
            child.destroy()
        try:
            devs = [d for d in self.controller.owner_api('GET', 'devices') if not d.get('revoked')]
            perms = self.controller.read_tool_permissions()
            if not devs:
                tk.Label(self.devices_frame, text='No active paired devices yet.', bg=CARD, fg=MUTED, font=('Segoe UI', 9)).pack(anchor='w')
            else:
                for dev in devs[:6]:
                    did = dev['id']
                    enabled = perms.get(did, False)
                    row = tk.Frame(self.devices_frame, bg=CARD_ALT, padx=10, pady=6)
                    row.pack(fill='x', pady=2)
                    badge = 'Tools: ON' if enabled else 'Tools: OFF'
                    badge_fg = GREEN if enabled else MUTED
                    tk.Label(row, text=f"{dev['name']}  ({did[:8]}…)", bg=CARD_ALT, fg=TEXT, font=('Segoe UI', 9)).pack(side='left')
                    self._btn(row, 'Revoke', lambda d=dev: self.revoke_device(d['id'], d['name']), danger=True, small=True).pack(side='right', padx=(6, 0))
                    self._btn(row, 'Tools OFF' if enabled else 'Tools ON', lambda d=did, e=enabled: self.toggle_tools(d, e), small=True).pack(side='right', padx=(6, 0))
                    tk.Label(row, text=badge, bg=CARD_ALT, fg=badge_fg, font=('Segoe UI', 8, 'bold')).pack(side='right', padx=6)
        except Exception:
            tk.Label(self.devices_frame, text='Waiting for local server…', bg=CARD, fg=MUTED, font=('Segoe UI', 9)).pack(anchor='w')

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
                self.generate_code()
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
                    self.status_lbl.configure(text=f'● {msg}  •  v{APP_VERSION}', fg=GREEN)
                    self.refresh_state()
                else:
                    self.status_lbl.configure(text=f'● Error: {msg}', fg=RED)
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
