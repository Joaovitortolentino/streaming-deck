# -*- coding: utf-8 -*-
"""
STREAMING DECK - servidor local (somente biblioteca padrao do Python).

- Serve a interface do celular (/) e o editor (/editor) em http://localhost:8765
- Executa os atalhos no Windows
- Mantem o "adb reverse" ativo: o celular conectado via USB acessa o notebook pelo cabo
"""
import base64
import ctypes
import hashlib
import ipaddress
import secrets
import json
import logging
import mimetypes
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / "server"
WEB_DIR = ROOT / "web"
CONFIG_DIR = ROOT / "config"
CONFIG_FILE = CONFIG_DIR / "deck.json"
ICON_DIR = CONFIG_DIR / "icons"
LOG_DIR = ROOT / "logs"
ADB = ROOT / "tools" / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
PORT = 8765
IS_WIN = os.name == "nt"
NO_WINDOW = 0x08000000 if IS_WIN else 0

for _d in (CONFIG_DIR, ICON_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(LOG_DIR / "server.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)
log = logging.getLogger("deck")

DEFAULT_CONFIG = {
    "version": 1,
    "theme": {
        "bg1": "#6b3214",
        "bg2": "#140a05",
        "glow": "#ff9a52",
        "tile": "#ffffff",
        "tileAlpha": 0.12,
        "radius": 26,
        "iconScale": 0.62,
        "showLabels": False,
    },
    "grid": {"cols": 4, "rows": 2},
    "phone": {"autoOpen": True, "stayAwake": True},
    "pages": [{"id": "p1", "name": "Principal", "buttons": []}],
}

# Programas sugeridos para preencher a primeira pagina na primeira execucao
SEED_PATTERNS = [
    r"^(explorador de arquivos|file explorer)$",
    r"^google chrome$",
    r"premiere pro",
    r"after effects",
    r"photoshop",
    r"davinci resolve",
    r"^capcut",
    r"coreldraw",
    r"whatsapp",
    r"spotify",
    r"^visual studio code",
    r"^(calculadora|calculator)$",
    r"^microsoft edge$",
]


def run_ps(script, *args, timeout=60):
    """Executa um script PowerShell da pasta server/ e devolve stdout (utf-8)."""
    cmd = [
        "powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(SERVER_DIR / script), *args,
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    out = r.stdout.decode("utf-8", "replace").strip()
    if r.returncode != 0:
        log.warning("%s falhou: %s", script, r.stderr.decode("utf-8", "replace")[:500])
    return out


# --------------------------------------------------------------------------- config
_cfg_lock = threading.Lock()


ACTIVITY = {"t": time.time()}      # ultimo uso (toque, controle, YouTube)


def touch_activity():
    ACTIVITY["t"] = time.time()


_cfg_mem = {"cfg": None, "json": None}  # config em memoria: o caminho do toque nao toca no disco
_on_config_saved = []  # callbacks (ex.: avisar os celulares conectados via WebSocket)


def load_config():
    """Copia editavel da config (para quem vai alterar e salvar)."""
    with _cfg_lock:
        if not CONFIG_FILE.exists():
            return json.loads(json.dumps(DEFAULT_CONFIG))
        try:
            return json.loads(CONFIG_FILE.read_text("utf-8"))
        except Exception:
            log.exception("config corrompida, usando padrao")
            return json.loads(json.dumps(DEFAULT_CONFIG))


def get_config():
    """Config somente leitura, em memoria (rapida)."""
    if _cfg_mem["cfg"] is None:
        cfg = load_config()
        _cfg_mem.update(cfg=cfg, json=json.dumps(cfg, ensure_ascii=False))
    return _cfg_mem["cfg"]


def get_config_json():
    get_config()
    return _cfg_mem["json"]


def save_config(cfg, bump=True):
    with _cfg_lock:
        old_version = (_cfg_mem["cfg"] or {}).get("version", 0)
        if not old_version and CONFIG_FILE.exists():
            try:
                old_version = json.loads(CONFIG_FILE.read_text("utf-8")).get("version", 0)
            except Exception:
                pass
        if bump:
            cfg["version"] = max(old_version, int(cfg.get("version", 0))) + 1
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf-8")
        os.replace(tmp, CONFIG_FILE)
        snapshot = json.loads(json.dumps(cfg))
        _cfg_mem.update(cfg=snapshot, json=json.dumps(snapshot, ensure_ascii=False))
    for cb in list(_on_config_saved):
        try:
            cb(cfg["version"])
        except Exception:
            log.exception("callback de config")
    return cfg["version"]


def current_version():
    return get_config().get("version", 0)


def find_button(cfg, bid):
    for p in cfg.get("pages", []):
        for b in p.get("buttons", []):
            if b and b.get("id") == bid:
                return b
    return None


# --------------------------------------------------------------------------- Windows: foco e execucao
if IS_WIN:
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetWindow.restype = wintypes.HWND
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]
    user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    IGNORED_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

    def _proc_name(pid):
        h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value).lower()
            return ""
        finally:
            kernel32.CloseHandle(h)

    def unlock_foreground():
        """Movimento de mouse 'zero' faz o Windows liberar a troca de foco para o app aberto."""
        try:
            user32.mouse_event(0x0001, 0, 0, 0, 0)
            user32.AllowSetForegroundWindow(0xFFFFFFFF)
        except Exception:
            pass

    def focus_existing(exe_path):
        name = os.path.basename(exe_path).lower()
        if not name.endswith(".exe"):
            return False
        names = {}
        found = []

        def cb(hwnd, _):
            if not user32.IsWindowVisible(hwnd) or user32.GetWindowTextLengthW(hwnd) == 0:
                return True
            if user32.GetWindow(hwnd, 4):  # GW_OWNER: janelas filhas/dialogos
                return True
            if user32.GetWindowLongW(hwnd, -20) & 0x80:  # WS_EX_TOOLWINDOW
                return True
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            if cls.value in IGNORED_CLASSES:
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value not in names:
                names[pid.value] = _proc_name(pid.value)
            if names[pid.value] == name:
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        if not found:
            return False
        hwnd = found[0]
        unlock_foreground()
        fg = user32.GetForegroundWindow()
        fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        me = kernel32.GetCurrentThreadId()
        attached = bool(fg_thread and fg_thread != me and user32.AttachThreadInput(fg_thread, me, True))
        try:
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(fg_thread, me, False)
        return True
else:
    def unlock_foreground():
        pass

    def focus_existing(exe_path):
        return False


def launch(btn):
    btype = btn.get("type", "path")
    target = (btn.get("target") or "").strip()
    if btype == "sys":
        st = SYS.action(btn.get("action", ""))
        if st is not None:
            broadcast({"t": "sys", **st})
        return "ok"
    if btype == "youtube":
        return YT.launch()
    if not target:
        raise ValueError("Atalho sem destino")
    exe = btn.get("exe") or (target if target.lower().endswith(".exe") else "")
    if btn.get("focusIfOpen", True) and exe and focus_existing(exe):
        return "focado"
    if not IS_WIN:
        raise RuntimeError("Execucao disponivel apenas no Windows")
    com_init()
    unlock_foreground()
    if btype == "app":
        if exe and os.path.isfile(exe):
            # direto pelo .exe: evita criar um processo explorer.exe intermediario
            _startfile(exe, "", os.path.dirname(exe))
        else:
            try:
                os.startfile("shell:AppsFolder\\" + target)
            except OSError:
                subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + target], creationflags=NO_WINDOW)
    elif btype == "url":
        os.startfile(target)
    else:
        args = (btn.get("args") or "").strip()
        workdir = os.path.dirname(target) if os.path.isfile(target) else None
        _startfile(target, args, workdir)
    return "aberto"


def _startfile(path, args="", workdir=None):
    try:
        os.startfile(path, "open", args or "", workdir)
    except TypeError:  # Python < 3.10
        os.startfile(path)


_com_local = threading.local()


def com_init():
    """ShellExecute deve rodar com COM inicializado na thread."""
    if IS_WIN and not getattr(_com_local, "ok", False):
        try:
            ctypes.windll.ole32.CoInitializeEx(None, 0x2 | 0x4)  # APARTMENTTHREADED | DISABLE_OLE1DDE
        except Exception:
            pass
        _com_local.ok = True


_launch_pool = None


def launch_async(btn, on_done):
    """Executa em paralelo: o celular recebe a confirmacao sem esperar o programa abrir."""
    global _launch_pool
    if _launch_pool is None:
        from concurrent.futures import ThreadPoolExecutor
        _launch_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="launch")

    def job():
        t0 = time.perf_counter()
        try:
            how = launch(btn)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            log.info("launch %s (%s) %sms", btn.get("name"), how, ms)
            on_done(True, how, ms, "")
        except Exception as e:
            log.exception("falha ao abrir %s", btn.get("name"))
            on_done(False, "", 0, str(e))
    _launch_pool.submit(job)


# --------------------------------------------------------------------------- apps e icones
_apps_cache = {"t": 0, "data": None}
_apps_lock = threading.Lock()


def list_apps(refresh=False):
    with _apps_lock:
        if not refresh and _apps_cache["data"] is not None and time.time() - _apps_cache["t"] < 600:
            return _apps_cache["data"]
        if not IS_WIN:
            data = [{"name": "Exemplo (somente Windows)", "appid": "demo", "exe": ""}]
        else:
            raw = run_ps("apps.ps1", timeout=90)
            try:
                data = json.loads(raw) if raw else []
                if isinstance(data, dict):
                    data = [data]
            except Exception:
                log.exception("apps.ps1 retornou JSON invalido")
                data = []
            bad = re.compile(r"(uninstall|desinstal|readme|leia-me|help|ajuda|release notes)", re.I)
            data = [a for a in data if a.get("name") and not bad.search(a["name"])]
            data.sort(key=lambda a: a["name"].lower())
        _apps_cache.update(t=time.time(), data=data)
        return data


def icon_name(btype, target):
    return hashlib.sha1(f"{btype}|{target}".encode("utf-8")).hexdigest()[:16] + ".png"


def make_icon(btype, target, force=False):
    fn = icon_name(btype, target)
    out = ICON_DIR / fn
    if out.exists() and not force:
        return fn
    if out.exists():
        out.unlink()
    try:
        if btype == "url":
            host = urlparse(target if "://" in target else "https://" + target).netloc
            url = f"https://www.google.com/s2/favicons?domain={host}&sz=256"
            with urllib.request.urlopen(url, timeout=8) as r:
                out.write_bytes(r.read())
        elif IS_WIN:
            parse = "shell:AppsFolder\\" + target if btype == "app" else target
            run_ps("icon.ps1", "-Target", parse, "-Out", str(out), "-Size", "256", timeout=45)
    except Exception:
        log.exception("falha ao gerar icone de %s", target)
    return fn if out.exists() else None


def seed_first_page():
    """Na primeira execucao, preenche a pagina 1 com programas que voce ja tem instalados."""
    try:
        apps = list_apps()
        cfg = load_config()
        cap = cfg["grid"]["cols"] * cfg["grid"]["rows"]
        chosen = []
        for pat in SEED_PATTERNS:
            rx = re.compile(pat, re.I)
            for a in apps:
                if rx.search(a["name"]) and a not in chosen:
                    chosen.append(a)
                    break
            if len(chosen) >= cap:
                break
        buttons = []
        for a in chosen:
            explorer = "explorer" in a["name"].lower() or "explorador" in a["name"].lower()
            buttons.append({
                "id": uuid.uuid4().hex[:10], "name": a["name"], "type": "app",
                "target": a["appid"], "exe": a.get("exe", ""), "args": "",
                "focusIfOpen": not explorer, "icon": make_icon("app", a["appid"]),
            })
        cfg = load_config()
        if not any(b for p in cfg["pages"] for b in p.get("buttons", [])):
            cfg["pages"][0]["buttons"] = buttons + [None] * (cap - len(buttons))
            save_config(cfg)
            log.info("pagina inicial preenchida com %d programas", len(buttons))
    except Exception:
        log.exception("seed falhou")


def heal_icons():
    """Gera os icones que ficaram faltando (ex.: falha anterior na extracao)."""
    try:
        cfg = load_config()
        changed = False
        for p in cfg.get("pages", []):
            for b in p.get("buttons", []):
                if b and b.get("type") in ("app", "path") and b.get("target") and (not b.get("icon") or not (ICON_DIR / b["icon"]).exists()):
                    fn = make_icon(b.get("type", "path"), b.get("target", ""))
                    if fn:
                        b["icon"] = fn
                        changed = True
        if changed:
            latest = load_config()
            icons = {b["id"]: b["icon"] for p in cfg["pages"] for b in p["buttons"] if b and b.get("icon")}
            for p in latest.get("pages", []):
                for b in p.get("buttons", []):
                    if b and b.get("id") in icons and not b.get("icon"):
                        b["icon"] = icons[b["id"]]
            save_config(latest)
            log.info("icones recuperados")
    except Exception:
        log.exception("heal_icons falhou")


def browse(kind):
    if not IS_WIN:
        return ""
    return run_ps("browse.ps1", "-Kind", kind, timeout=600).strip()


# --------------------------------------------------------------------------- ADB
class AdbWatcher(threading.Thread):
    """Detecta o celular na hora (adb track-devices) e mantem o tunel USB (adb reverse)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.status = {"adb": ADB.exists(), "devices": [], "message": ""}
        self.ready = set()
        self.lock = threading.Lock()

    def adb(self, *args, timeout=20):
        return subprocess.run([str(ADB), *args], capture_output=True, text=True,
                              timeout=timeout, creationflags=NO_WINDOW)

    def run(self):
        if not ADB.exists():
            self.status["message"] = "ADB nao encontrado. Rode tools\\instalar_adb.bat."
            return
        self.adb("start-server", timeout=40)
        threading.Thread(target=self.keep_reverse, daemon=True).start()
        while True:
            try:
                self.track()
            except Exception:
                log.exception("track-devices")
            time.sleep(1)

    def track(self):
        p = subprocess.Popen([str(ADB), "track-devices"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        buf = bytearray()

        def read_exact(k):
            # no Windows o adb troca \n por \r\n na saida, mas o tamanho declarado conta so o \n
            while len(buf) < k:
                chunk = p.stdout.read1(4096)
                if not chunk:
                    raise EOFError
                buf.extend(chunk.replace(b"\r", b""))
            out = bytes(buf[:k])
            del buf[:k]
            return out

        try:
            while True:
                n = int(read_exact(4), 16)
                payload = read_exact(n).decode("utf-8", "replace") if n else ""
                self.update(payload)
        except EOFError:
            pass
        finally:
            p.kill()

    def update(self, payload):
        devs = []
        for line in payload.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                devs.append({"serial": parts[0], "state": parts[1]})
        online = {d["serial"] for d in devs if d["state"] == "device"}
        with self.lock:
            self.ready &= online
            new = online - self.ready
            self.ready |= new
        self.status["devices"] = devs
        if any(d["state"] == "unauthorized" for d in devs):
            self.status["message"] = "Autorize a depuracao USB na tela do celular."
        elif online:
            self.status["message"] = "Celular conectado"
        else:
            self.status["message"] = "Nenhum celular detectado"
        for s in new:
            threading.Thread(target=self.on_connect, args=(s,), daemon=True).start()

    def ensure_reverse(self, serial):
        rev = self.adb("-s", serial, "reverse", "--list").stdout
        if f"tcp:{PORT}" not in rev:
            r = self.adb("-s", serial, "reverse", f"tcp:{PORT}", f"tcp:{PORT}")
            log.info("adb reverse %s -> %s %s", serial, r.returncode, r.stderr.strip())

    def keep_reverse(self):
        """Seguranca extra: se o servidor do adb reiniciar, recria o tunel."""
        while True:
            time.sleep(5)
            for s in list(self.ready):
                try:
                    self.ensure_reverse(s)
                except Exception:
                    pass

    def on_connect(self, serial):
        t0 = time.perf_counter()
        try:
            self.ensure_reverse(serial)
            phone = get_config().get("phone", {})
            if phone.get("autoOpen", True):
                self.adb("-s", serial, "shell", "input keyevent KEYCODE_WAKEUP")
                pkg = phone.get("webapk") or ""
                opened = False
                if pkg:
                    out = self.adb("-s", serial, "shell",
                                   f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1").stdout
                    opened = "Events injected" in out
                if not opened:
                    pkg = self.find_webapk(serial)
                    if pkg:
                        self.adb("-s", serial, "shell",
                                 f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")
                    else:
                        self.adb("-s", serial, "shell",
                                 f"am start -a android.intent.action.VIEW -d http://localhost:{PORT}/")
                    if pkg != phone.get("webapk"):
                        cfg = load_config()
                        cfg.setdefault("phone", {})["webapk"] = pkg
                        save_config(cfg)
                log.info("painel aberto no celular (%s) em %dms", pkg or "navegador",
                         (time.perf_counter() - t0) * 1000)
            if phone.get("stayAwake", True):
                self.adb("-s", serial, "shell", "svc power stayon usb")
            log.info("celular conectado: %s", serial)
        except Exception:
            log.exception("on_connect")

    def find_webapk(self, serial):
        """Procura o app 'Streaming Deck' criado pelo Chrome (WebAPK) que aponta para localhost."""
        out = self.adb("-s", serial, "shell", "pm list packages webapk").stdout
        for line in out.splitlines():
            pkg = line.replace("package:", "").strip()
            if pkg and "localhost" in self.adb("-s", serial, "shell", f"dumpsys package {pkg}").stdout:
                return pkg
        return ""


watcher = AdbWatcher()


# --------------------------------------------------------------------------- WebSocket (canal permanente com o celular)
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class WsClient:
    def __init__(self, sock, ip=""):
        self.ip = ip
        self.sock = sock
        self.lock = threading.Lock()

    def send(self, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        n = len(data)
        if n < 126:
            hdr = bytes([0x81, n])
        elif n < 65536:
            hdr = bytes([0x81, 126]) + struct.pack(">H", n)
        else:
            hdr = bytes([0x81, 127]) + struct.pack(">Q", n)
        with self.lock:
            self.sock.sendall(hdr + data)

    def send_raw_json(self, text_json):
        data = text_json.encode("utf-8")
        n = len(data)
        hdr = bytes([0x81, n]) if n < 126 else (bytes([0x81, 126]) + struct.pack(">H", n) if n < 65536
                                               else bytes([0x81, 127]) + struct.pack(">Q", n))
        with self.lock:
            self.sock.sendall(hdr + data)


_ws_clients = set()


def _broadcast_version(version):
    for c in list(_ws_clients):
        try:
            c.send({"t": "v", "v": version})
        except Exception:
            _ws_clients.discard(c)


_on_config_saved.append(_broadcast_version)


def ws_read_frame(rfile):
    h = rfile.read(2)
    if len(h) < 2:
        return None, None
    op, ln = h[0] & 0x0F, h[1] & 0x7F
    if ln == 126:
        ln = struct.unpack(">H", rfile.read(2))[0]
    elif ln == 127:
        ln = struct.unpack(">Q", rfile.read(8))[0]
    mask = rfile.read(4) if h[1] & 0x80 else b""
    data = bytearray(rfile.read(ln))
    if mask:
        for i in range(ln):
            data[i] ^= mask[i & 3]
    return op, bytes(data)


# --------------------------------------------------------------------------- controles do sistema
import queue as _queue

VK = {"media_play": 0xB3, "media_next": 0xB0, "media_prev": 0xB1,
      "vol_up": 0xAF, "vol_down": 0xAE, "vol_mute": 0xAD}


def press_vk(vk):
    if IS_WIN:
        ctypes.windll.user32.keybd_event(vk, 0, 1, 0)       # KEYEVENTF_EXTENDEDKEY
        ctypes.windll.user32.keybd_event(vk, 0, 1 | 2, 0)   # + KEYUP


class SysHost:
    """PowerShell persistente (sistema.ps1): volume, microfone e brilho com resposta em milissegundos."""

    def __init__(self):
        self.p = None
        self.q = None
        self.lock = threading.Lock()
        self.state = {}
        self.last_use = 0.0

    def alive(self):
        return self.p is not None and self.p.poll() is None

    def stop(self):
        with self.lock:
            if self.alive():
                try:
                    self.p.stdin.close()
                    self.p.kill()
                except Exception:
                    pass
                log.info("controlador de volume/brilho desligado (ocioso)")
            self.p = None

    def _start(self):
        self.q = _queue.Queue()
        self.p = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(SERVER_DIR / "sistema.ps1")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW, text=True, encoding="utf-8", bufsize=1)
        q, out = self.q, self.p.stdout

        def reader():
            for line in out:
                q.put(line)
        threading.Thread(target=reader, daemon=True).start()

    def cmd(self, line, timeout=4.0):
        if not IS_WIN:
            return dict(self.state)
        self.last_use = time.time()
        with self.lock:
            first = self.p is None or self.p.poll() is not None
            if first:
                self._start()
            try:
                self.p.stdin.write(line + "\n")
                self.p.stdin.flush()
                res = json.loads(self.q.get(timeout=20 if first else timeout))
            except Exception:
                log.exception("sistema.ps1 nao respondeu a %r", line)
                try:
                    self.p.kill()
                except Exception:
                    pass
                self.p = None
                return dict(self.state)
        err = res.pop("err", None)
        if err:
            log.warning("sistema %s: %s", line, err)
        self.state.update({k: v for k, v in res.items() if v is not None})
        return dict(self.state)

    def action(self, a):
        if a in ("media_play", "media_next", "media_prev"):
            press_vk(VK[a])
            return None
        if a == "reboot_linux":
            r = subprocess.run(["schtasks", "/run", "/tn", r"\StreamingDeck\Reiniciar no Linux"],
                               capture_output=True, text=True, creationflags=NO_WINDOW)
            if r.returncode != 0:
                raise RuntimeError("Botao Linux nao configurado: rode tools\\configurar_dualboot.bat")
            log.info("reiniciando no Linux")
            return None
        if a in ("vol_up", "vol_down", "vol_mute"):
            # teclas de volume do proprio Windows: aparece o indicador nativo de volume na tela
            for _ in range(1 if a == "vol_mute" else 2):   # 2 toques = 4%
                press_vk(VK[a])
            time.sleep(0.06)
            return self.cmd("quick")
        mapping = {"bright_up": "bright 10", "bright_down": "bright -10",
                   "mic_toggle": "mic toggle", "mic_on": "mic on", "mic_off": "mic off"}
        if a not in mapping:
            raise ValueError(f"acao desconhecida: {a}")
        st = self.cmd(mapping[a])
        if a.startswith("bright") and st.get("bright") is not None:
            OSD.show("bright", st["bright"])
        elif a.startswith("mic") and st.get("mic") is not None:
            OSD.show("mic", st["mic"])
        return st


class Osd:
    """Indicador na tela do PC (estilo Windows 11) para brilho e microfone.
    Nao rouba o foco e deixa os cliques passarem."""

    def __init__(self):
        self.q = _queue.Queue()
        self.started = False
        self.last = 0.0

    def show(self, kind, value):
        if not IS_WIN:
            return
        self.last = time.time()
        if not self.started:
            self.started = True
            threading.Thread(target=self._run, daemon=True).start()
        self.q.put((kind, value))

    def _run(self):
        try:
            import tkinter as tk
        except Exception:
            log.warning("tkinter indisponivel: indicador de brilho/microfone desativado")
            return
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        KEY = "#010203"   # cor transparente (cantos arredondados)
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.0)
        root.configure(bg=KEY)
        try:
            root.attributes("-transparentcolor", KEY)
        except Exception:
            pass
        sc = root.winfo_fpixels("1i") / 96.0
        W, H = int(232 * sc), int(52 * sc)
        cv = tk.Canvas(root, width=W, height=H, bg=KEY, highlightthickness=0)
        cv.pack()
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{W}x{H}+{(sw - W) // 2}+{sh - H - int(72 * sc)}")
        root.update_idletasks()
        try:  # sem foco, fora da barra de tarefas, clique atravessa
            hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
            ex = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, ex | 0x80 | 0x20 | 0x08000000 | 0x80000)
        except Exception:
            pass
        import tkinter.font as tkfont
        fams = set(tkfont.families(root))
        state = {"hide": None, "alpha": 0.0,
                 "icons": "Segoe Fluent Icons" if "Segoe Fluent Icons" in fams else "Segoe MDL2 Assets"}

        def rrect(x1, y1, x2, y2, r, **kw):
            pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                   x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
            return cv.create_polygon(pts, smooth=True, **kw)

        def draw(kind, value):
            cv.delete("all")
            rrect(1, 1, W - 1, H - 1, int(16 * sc), fill="#202020", outline="#3a3a3a")
            icon_font = (state["icons"], 14, "normal")
            txt_font = ("Segoe UI Variable Text", int(10), "normal")
            cx, cy = int(28 * sc), H // 2
            if kind == "bright":
                cv.create_text(cx, cy, text="\uE706", fill="#ffffff", font=icon_font)
                x1, x2 = int(52 * sc), W - int(52 * sc)
                cv.create_line(x1, cy, x2, cy, fill="#5c5c5c", width=max(2, int(4 * sc)), capstyle="round")
                xv = x1 + (x2 - x1) * max(0, min(100, value)) / 100
                cv.create_line(x1, cy, xv, cy, fill="#4cc2ff", width=max(2, int(4 * sc)), capstyle="round")
                cv.create_oval(xv - 8 * sc, cy - 8 * sc, xv + 8 * sc, cy + 8 * sc, fill="#4cc2ff", outline="#2b2b2b", width=max(2, int(3 * sc)))
                cv.create_text(W - int(26 * sc), cy, text=str(int(value)), fill="#ffffff", font=txt_font)
            else:
                on = bool(value)
                cv.create_text(cx, cy, text="\uE720" if on else "\uEC54", fill="#ffffff" if on else "#ff6b6b", font=icon_font)
                cv.create_text(int(52 * sc), cy, anchor="w", font=txt_font, fill="#ffffff",
                               text="Microfone ligado" if on else "Microfone mudo")

        def fade():
            state["alpha"] = max(0.0, state["alpha"] - 0.12)
            root.attributes("-alpha", state["alpha"])
            if state["alpha"] > 0:
                root.after(16, fade)

        def poll():
            item = None
            try:
                while True:
                    item = self.q.get_nowait()
            except _queue.Empty:
                pass
            if item:
                draw(*item)
                root.attributes("-topmost", True)
                state["alpha"] = 0.97
                root.attributes("-alpha", state["alpha"])
                if state["hide"]:
                    root.after_cancel(state["hide"])
                state["hide"] = root.after(1500, fade)
            if not item and state["alpha"] <= 0 and time.time() - self.last > 300:
                root.destroy()          # ocioso: libera a memoria do indicador
                return
            root.after(25 if state["alpha"] > 0 or time.time() - self.last < 3 else 150, poll)

        poll()
        root.mainloop()
        self.started = False
        log.info("indicador de tela desligado (ocioso)")


OSD = Osd()


SYS = SysHost()


def broadcast(obj):
    raw = json.dumps(obj, ensure_ascii=False)
    for c in list(_ws_clients):
        try:
            c.send_raw_json(raw)
        except Exception:
            _ws_clients.discard(c)


def sys_poll():
    """Mantem o estado (volume/microfone/brilho) atualizado mesmo se mudar pelo teclado."""
    tick = 0
    while True:
        time.sleep(2)
        if not _ws_clients or not IS_WIN or not SYS.alive():
            continue
        tick += 1
        before = dict(SYS.state)
        keep = SYS.last_use
        st = SYS.cmd("state" if tick % 5 == 0 else "quick")
        SYS.last_use = keep   # acompanhar nao conta como uso
        if st != before:
            broadcast({"t": "sys", **st})


# --------------------------------------------------------------------------- YouTube com mini player
YT_PORT = 9229
YT_URL = "https://www.youtube.com"
YT_PROFILE = CONFIG_DIR / "youtube-perfil"

YT_FRAME_JS = r"""(() => {
  const v = document.querySelector('video.html5-main-video') || document.querySelector('video');
  const p = document.getElementById('movie_player');
  const title0 = document.title.replace(/ - YouTube$/, '');
  const watching = /^\/(watch|shorts|live)/.test(location.pathname);
  if (!v || !watching || !v.videoWidth) return { none: true, title: title0, focus: document.hasFocus() };
  const W = 480, H = Math.round(W * v.videoHeight / v.videoWidth);
  const c = window.__deckCanvas || (window.__deckCanvas = document.createElement('canvas'));
  if (c.width !== W || c.height !== H) { c.width = W; c.height = H; }
  c.getContext('2d').drawImage(v, 0, 0, W, H);
  let vol = Math.round(v.volume * 100), muted = v.muted, title = title0;
  try { vol = p.getVolume(); muted = p.isMuted(); title = p.getVideoData().title || title0; } catch (e) {}
  return { f: c.toDataURL('image/jpeg', 0.62), cur: v.currentTime, dur: v.duration || 0, paused: v.paused,
           vol, muted, title, focus: document.hasFocus() };
})()"""

YT_CMDS = {
    "toggle": """(() => { const p = document.getElementById('movie_player'), v = document.querySelector('video.html5-main-video') || document.querySelector('video');
        if (!v) return; if (v.paused) { try { p.playVideo() } catch (e) { v.play() } } else { try { p.pauseVideo() } catch (e) { v.pause() } } })()""",
    "next": """(() => { const b = document.querySelector('.ytp-next-button');
        if (b && b.offsetParent !== null && b.getAttribute('aria-disabled') !== 'true') { b.click(); return }
        try { document.getElementById('movie_player').nextVideo() } catch (e) {} })()""",
    "prev": """(() => { const v = document.querySelector('video.html5-main-video') || document.querySelector('video');
        if (v && v.currentTime > 5) { v.currentTime = 0; return }
        const b = document.querySelector('.ytp-prev-button');
        if (b && b.offsetParent !== null && b.getAttribute('aria-disabled') !== 'true') { b.click(); return }
        history.back() })()""",
    "vol": """((d) => { const p = document.getElementById('movie_player'), v = document.querySelector('video');
        try { const n = Math.max(0, Math.min(100, p.getVolume() + d)); p.setVolume(n); if (n > 0) p.unMute(); return n }
        catch (e) { v.volume = Math.max(0, Math.min(1, v.volume + d / 100)); return Math.round(v.volume * 100) } })(%d)""",
    "seek": """((f) => { const p = document.getElementById('movie_player'), v = document.querySelector('video.html5-main-video') || document.querySelector('video');
        const t = (v.duration || 0) * f; try { p.seekTo(t, true) } catch (e) { v.currentTime = t } })(%f)""",
    "skip": """((s) => { const v = document.querySelector('video.html5-main-video') || document.querySelector('video');
        v.currentTime = Math.max(0, v.currentTime + s) })(%d)""",
}


def ws_read_message(f):
    """Le uma mensagem completa (junta fragmentos) de um WebSocket."""
    chunks, first_op = [], None
    while True:
        h = f.read(2)
        if len(h) < 2:
            raise ConnectionError("cdp fechado")
        fin, op, ln = h[0] & 0x80, h[0] & 0x0F, h[1] & 0x7F
        if ln == 126:
            ln = struct.unpack(">H", f.read(2))[0]
        elif ln == 127:
            ln = struct.unpack(">Q", f.read(8))[0]
        mask = f.read(4) if h[1] & 0x80 else b""
        data = f.read(ln)
        if mask:
            data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
        if op in (0x8, 0x9, 0xA):
            if op == 0x8:
                raise ConnectionError("cdp fechado")
            continue
        if first_op is None:
            first_op = op
        chunks.append(data)
        if fin:
            return b"".join(chunks)


class CdpClient:
    """Cliente minimo do Chrome DevTools Protocol (controla a janela do YouTube)."""

    def __init__(self, ws_url):
        u = urlparse(ws_url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(req.encode())
        self.f = self.sock.makefile("rb")
        status = self.f.readline()
        if b" 101 " not in status:
            raise ConnectionError(status.decode(errors="replace"))
        while self.f.readline() not in (b"\r\n", b""):
            pass
        self.n = 0
        self.lock = threading.Lock()

    def _send(self, obj):
        data = json.dumps(obj).encode()
        n = len(data)
        hdr = bytearray([0x81])
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr += struct.pack(">H", n)
        else:
            hdr.append(0x80 | 127)
            hdr += struct.pack(">Q", n)
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
        self.sock.sendall(bytes(hdr) + mask + masked)

    def call(self, method, params=None, timeout=5):
        with self.lock:
            self.n += 1
            i = self.n
            self.sock.settimeout(timeout)
            self._send({"id": i, "method": method, "params": params or {}})
            while True:
                msg = json.loads(ws_read_message(self.f))
                if msg.get("id") == i:
                    if "error" in msg:
                        raise RuntimeError(msg["error"].get("message"))
                    return msg.get("result", {})

    def eval(self, expr):
        r = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "userGesture": True})
        return (r.get("result") or {}).get("value")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def _http_json(path, method="GET", timeout=0.5):
    req = urllib.request.Request(f"http://127.0.0.1:{YT_PORT}{path}", method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class YouTube:
    def __init__(self):
        self.page = None
        self.browser = None
        self.target_id = None
        self.subs = set()
        self.loop_on = False
        self.hidden = False
        self.saved = None
        self.armed = False
        self.lock = threading.Lock()

    @staticmethod
    def browser_exe():
        custom = (get_config().get("youtube") or {}).get("browser")
        pf, pf86, la = (os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))
        cands = [custom] if custom else []
        for base in (pf, pf86, la):
            cands += [os.path.join(base, r"BraveSoftware\Brave-Browser\Application\brave.exe"),
                      os.path.join(base, r"Google\Chrome\Application\chrome.exe")]
        for base in (pf86, pf):
            cands.append(os.path.join(base, r"Microsoft\Edge\Application\msedge.exe"))
        return next((c for c in cands if c and os.path.isfile(c)), "")

    def alive(self):
        try:
            _http_json("/json/version", timeout=0.4)
            return True
        except Exception:
            return False

    def launch(self):
        if self.alive():
            if not self._page_target():
                _http_json(f"/json/new?{YT_URL}", method="PUT", timeout=2)
            return "ja aberto"
        exe = self.browser_exe()
        if not exe:
            raise RuntimeError("Nenhum navegador compativel (Brave, Chrome ou Edge) encontrado")
        YT_PROFILE.mkdir(parents=True, exist_ok=True)
        subprocess.Popen([
            exe, f"--remote-debugging-port={YT_PORT}", f"--user-data-dir={YT_PROFILE}", f"--app={YT_URL}",
            "--no-first-run", "--no-default-browser-check", "--window-size=1180,720",
            # mantem o video desenhando mesmo com a janela escondida
            "--disable-features=CalculateNativeWinOcclusion,BackgroundVideoTrackOptimization",
            "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
            "--disable-background-timer-throttling", "--autoplay-policy=no-user-gesture-required",
        ])
        self.hidden = False
        return "aberto"

    def _page_target(self):
        try:
            pages = [t for t in _http_json("/json/list") if t.get("type") == "page"]
        except Exception:
            return None
        yt = [t for t in pages if "youtube.com" in t.get("url", "")]
        return (yt or pages or [None])[0]

    def ensure(self):
        if self.page:
            return
        t = self._page_target()
        if not t:
            raise ConnectionError("youtube fechado")
        self.page = CdpClient(t["webSocketDebuggerUrl"])
        self.target_id = t["id"]
        self.browser = CdpClient(_http_json("/json/version")["webSocketDebuggerUrl"])

    def reset(self):
        for c in (self.page, self.browser):
            if c:
                c.close()
        self.page = self.browser = None

    # janela: "esconder" = mover para fora da tela (continua desenhando o video)
    def _window(self):
        w = self.browser.call("Browser.getWindowForTarget", {"targetId": self.target_id})
        return w["windowId"], w["bounds"]

    def hide(self):
        wid, b = self._window()
        state = b.get("windowState", "normal")
        if state == "minimized":
            self.browser.call("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
            wid, b = self._window()
            state = "normal"
        if not self.saved or state != "minimized":
            self.saved = {"state": state, "left": b["left"], "top": b["top"],
                          "width": b["width"], "height": b["height"]}
        if state != "normal":
            self.browser.call("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
        self.browser.call("Browser.setWindowBounds", {"windowId": wid, "bounds": {
            "left": -20000, "top": 0, "width": self.saved["width"], "height": self.saved["height"]}})
        self.hidden = True
        self.armed = False

    def show(self):
        wid, _ = self._window()
        s = self.saved or {"state": "normal", "left": 80, "top": 60, "width": 1180, "height": 720}
        self.browser.call("Browser.setWindowBounds", {"windowId": wid, "bounds": {
            "windowState": "normal", "left": s["left"], "top": s["top"], "width": s["width"], "height": s["height"]}})
        if s["state"] == "maximized":
            self.browser.call("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "maximized"}})
        try:
            self.page.call("Page.bringToFront")
        except Exception:
            pass
        self.hidden = False

    def check_window(self, data):
        """Se voce minimizar a janela no notebook, ela vira 'escondida' (o video continua no deck).
        Se clicar nela na barra de tarefas, volta para a tela."""
        wid, b = self._window()
        if not self.hidden and b.get("left", 0) < -10000:
            # janela ficou escondida de uma sessao anterior do servidor
            self.hidden, self.armed = True, False
            self.saved = {"state": "normal", "left": 80, "top": 60, "width": b["width"], "height": b["height"]}
            return
        if b.get("windowState") == "minimized" and self.subs:
            self.hide()
        elif self.hidden and data:
            if not data.get("focus"):
                self.armed = True          # janela perdeu o foco depois de esconder
            elif self.armed:
                self.show()                # clicou nela na barra de tarefas: volta para a tela

    def command(self, a, v=None):
        with self.lock:
            self.ensure()
            if a == "vol":
                return self.page.eval(YT_CMDS["vol"] % int(v or 0))
            if a == "seek":
                return self.page.eval(YT_CMDS["seek"] % max(0.0, min(1.0, float(v or 0))))
            if a == "skip":
                return self.page.eval(YT_CMDS["skip"] % int(v or 0))
            if a == "hide":
                return self.hide()
            if a == "show":
                return self.show()
            if a in YT_CMDS:
                return self.page.eval(YT_CMDS[a])

    def subscribe(self, client, on):
        if on:
            self.subs.add(client)
            if not self.loop_on:
                self.loop_on = True
                threading.Thread(target=self.loop, daemon=True).start()
        else:
            self.subs.discard(client)

    def loop(self):
        last_win = 0
        try:
            while self.subs:
                t0 = time.perf_counter()
                try:
                    with self.lock:
                        self.ensure()
                        data = self.page.eval(YT_FRAME_JS) or {"none": True}
                        if time.time() - last_win > 0.6:
                            last_win = time.time()
                            self.check_window(data)
                    data["hidden"] = self.hidden
                    raw = json.dumps({"t": "yt", **data}, ensure_ascii=False)
                    delay = 0.08
                except Exception:
                    self.reset()
                    raw = json.dumps({"t": "yt", "off": True})
                    delay = 1.0
                for c in list(self.subs):
                    try:
                        c.send_raw_json(raw)
                    except Exception:
                        self.subs.discard(c)
                time.sleep(max(0.0, delay - (time.perf_counter() - t0)))
        finally:
            self.loop_on = False


YT = YouTube()


def migrate_v4():
    """Adiciona a pagina 'Sistema' com o botao de reiniciar no Linux (uma vez so)."""
    cfg = load_config()
    if cfg.get("features", {}).get("v4"):
        return
    try:
        tem_tarefa = subprocess.run(["schtasks", "/query", "/tn", r"\StreamingDeck\Reiniciar no Linux"],
                                    capture_output=True, creationflags=NO_WINDOW).returncode == 0
    except OSError:
        tem_tarefa = False
    if not tem_tarefa:   # so cria a pagina se o dual boot estiver configurado
        cfg.setdefault("features", {})["v4"] = True
        save_config(cfg)
        return
    cap = cfg["grid"]["cols"] * cfg["grid"]["rows"]
    btn = {"id": uuid.uuid4().hex[:10], "name": "Linux", "type": "sys", "action": "reboot_linux",
           "args": "", "focusIfOpen": False, "icon": None, "exe": "", "target": ""}
    cfg["pages"].append({"id": uuid.uuid4().hex[:10], "name": "Sistema", "buttons": [btn] + [None] * (cap - 1)})
    cfg.setdefault("features", {})["v4"] = True
    save_config(cfg)
    log.info("pagina Sistema adicionada")


def migrate_v3():
    """Adiciona a pagina 'Controles' e o botao do YouTube (uma vez so)."""
    cfg = load_config()
    if cfg.get("features", {}).get("v3"):
        return
    cap = cfg["grid"]["cols"] * cfg["grid"]["rows"]
    mk = lambda **kw: {"id": uuid.uuid4().hex[:10], "args": "", "focusIfOpen": False, "icon": None, "exe": "", "target": "", **kw}
    controls = [mk(name="Anterior", type="sys", action="media_prev"),
                mk(name="Play / Pausar", type="sys", action="media_play"),
                mk(name="Próximo", type="sys", action="media_next"),
                mk(name="Microfone", type="sys", action="mic_toggle"),
                mk(name="Volume −", type="sys", action="vol_down"),
                mk(name="Volume +", type="sys", action="vol_up"),
                mk(name="Brilho −", type="sys", action="bright_down"),
                mk(name="Brilho +", type="sys", action="bright_up")]
    cfg["pages"].append({"id": uuid.uuid4().hex[:10], "name": "Controles",
                         "buttons": (controls + [None] * cap)[:max(cap, len(controls))]})
    yt = mk(name="YouTube", type="youtube", target=YT_URL)
    placed = False
    for p in cfg["pages"]:
        btns = p.setdefault("buttons", [])
        btns += [None] * (cap - len(btns))
        for i in range(cap):
            if btns[i] is None:
                btns[i] = yt
                placed = True
                break
        if placed:
            break
    if not placed:
        cfg["pages"].insert(1, {"id": uuid.uuid4().hex[:10], "name": "YouTube", "buttons": [yt] + [None] * (cap - 1)})
    cfg.setdefault("features", {})["v3"] = True
    save_config(cfg)
    log.info("pagina Controles e botao YouTube adicionados")


# --------------------------------------------------------------------------- Wi-Fi: pareamento
LOCAL_NAMES = {"localhost", "127.0.0.1", "[::1]"}
_fail = {}   # ip -> [tentativas, bloqueado_ate]


def wifi_cfg():
    return get_config().get("wifi") or {}


def lan_ips():
    ips = []
    try:
        s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s_.connect(("10.255.255.255", 1))          # nao envia nada; so descobre a interface de saida
        ips.append(s_.getsockname()[0])
        s_.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    out = []
    for ip in ips:
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a.is_private and not a.is_loopback and not a.is_link_local and ip not in out:
            out.append(ip)
    return out


def new_pairing(cfg):
    cfg.setdefault("wifi", {})
    cfg["wifi"]["pin"] = f"{secrets.randbelow(1000000):06d}"
    cfg["wifi"]["secret"] = secrets.token_hex(24)
    return cfg


def pin_try(ip, pin):
    """Confere o PIN com limite de tentativas (5 erros = 2 minutos bloqueado)."""
    n, until = _fail.get(ip, [0, 0])
    if time.time() < until:
        return False, "Muitas tentativas. Aguarde 2 minutos."
    if secrets.compare_digest(str(pin).strip(), str(wifi_cfg().get("pin", ""))):
        _fail.pop(ip, None)
        return True, ""
    n += 1
    _fail[ip] = [0, time.time() + 120] if n >= 5 else [n, 0]
    return False, "PIN incorreto."


def migrate_v5():
    """Modo sem fio: liga o Wi-Fi, cria o PIN e deixa o cabo como opcional."""
    cfg = load_config()
    if cfg.get("features", {}).get("v5"):
        return
    new_pairing(cfg)
    cfg["wifi"]["enabled"] = True
    cfg.setdefault("phone", {})["usb"] = False
    cfg.setdefault("features", {})["v5"] = True
    save_config(cfg)
    log.info("modo Wi-Fi ativado")


def housekeeping():
    """Tarefas leves a cada 5 s: atualizacao do app e desligar o que esta ocioso."""
    build = app_build()
    trimmed = False
    while True:
        time.sleep(5)
        try:
            b = app_build()
            if b != build:
                broadcast({"t": "build", "b": b})   # arquivos do app mudaram: celulares recarregam
            build = b
            flag = ROOT / "tools" / "bench.flag"
            if flag.exists():
                flag.unlink()
                broadcast({"t": "bench"})
            ytflag = ROOT / "tools" / "yt.url"
            if ytflag.exists():
                url = ytflag.read_text("utf-8").strip()
                ytflag.unlink()
                with YT.lock:
                    YT.ensure()
                    YT.page.call("Page.navigate", {"url": url})
            if SYS.alive() and time.time() - SYS.last_use > 300:
                SYS.stop()
            idle = time.time() - ACTIVITY["t"]
            if idle > 60 and not trimmed and not YT.subs:
                _apps_cache.update(t=0, data=None)
                trim_memory()
                trimmed = True
            elif idle < 60:
                trimmed = False
        except Exception:
            log.exception("housekeeping")


def trim_memory():
    """Devolve ao Windows a memoria que o servidor nao esta usando."""
    import gc
    gc.collect()
    if IS_WIN:
        try:
            k = ctypes.windll.kernel32
            ctypes.windll.psapi.EmptyWorkingSet(k.GetCurrentProcess())
        except Exception:
            pass


# --------------------------------------------------------------------------- HTTP
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}", "localhost", "127.0.0.1"}
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("text/javascript", ".js")


class Handler(BaseHTTPRequestHandler):
    server_version = "StreamingDeck/2.0"
    protocol_version = "HTTP/1.1"  # conexao reaproveitada (keep-alive)

    def setup(self):
        super().setup()
        try:  # sem Nagle: pacotes pequenos saem na hora
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    def log_message(self, fmt, *args):
        pass

    # helpers
    def _send(self, code, body, ctype="application/json; charset=utf-8", cache="no-store"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, cache="no-cache"):
        try:
            path = path.resolve()
        except Exception:
            return self._send(404, {"ok": False})
        if not path.is_file() or not (WEB_DIR in path.parents or ICON_DIR in path.parents):
            return self._send(404, {"ok": False, "error": "nao encontrado"})
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript") or ctype.endswith("json"):
            ctype += "; charset=utf-8"
        self._send(200, path.read_bytes(), ctype, cache)

    def _json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 8 * 1024 * 1024:
            raise ValueError("requisicao grande demais")
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def _host_ok(self):
        host = (self.headers.get("Host") or "").lower()
        name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
        if name in LOCAL_NAMES:
            return True
        if not wifi_cfg().get("enabled"):
            return False
        try:   # so endereco IP da rede local (protege contra DNS rebinding)
            a = ipaddress.ip_address(name.strip("[]"))
            return a.is_private and not a.is_loopback
        except ValueError:
            return False

    def _is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _origin_ok(self):
        """Bloqueia sites abertos no navegador do PC de mandarem comandos para o deck."""
        origin = self.headers.get("Origin")
        if not origin:
            return True
        return urlparse(origin).netloc.lower() == (self.headers.get("Host") or "").lower()

    def _cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return ""

    def _authed(self):
        if self._is_local():
            return True
        secret = wifi_cfg().get("secret", "")
        return bool(secret) and secrets.compare_digest(self._cookie("deck_key"), secret)

    def _redirect(self, location, cookie=None):
        self.send_response(302)
        self.send_header("Location", location)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _pair_page(self, error=""):
        html = (WEB_DIR / "pair.html").read_text("utf-8").replace("{{ERRO}}", error)
        self.send_response(200)
        body = html.encode("utf-8")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Deck-Pair", "1")
        self.end_headers()
        self.wfile.write(body)

    # WebSocket
    def _websocket(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()
        self.wfile.flush()
        self.close_connection = True
        client = WsClient(self.connection, self.client_address[0])
        _ws_clients.add(client)
        try:
            while True:
                op, data = ws_read_frame(self.rfile)
                if op is None or op == 0x8:
                    break
                if op == 0x9:  # ping -> pong
                    with client.lock:
                        self.connection.sendall(bytes([0x8A, len(data)]) + data)
                    continue
                if op != 0x1:
                    continue
                msg = json.loads(data.decode("utf-8"))
                self._ws_message(client, msg)
        except (ConnectionError, OSError, ValueError):
            pass
        finally:
            _ws_clients.discard(client)
            YT.subs.discard(client)

    def _ws_message(self, client, msg):
        t = msg.get("t")
        n = msg.get("n")
        if t in ("launch", "sys", "yt", "ytsub"):
            touch_activity()
        if t == "launch":
            btn = find_button(get_config(), msg.get("id"))
            if not btn:
                return client.send({"t": "done", "n": n, "ok": False, "err": "Atalho nao encontrado"})
            client.send({"t": "ack", "n": n})  # confirmacao imediata
            def done(ok, how, ms, err):
                try:
                    client.send({"t": "done", "n": n, "ok": ok, "how": how, "ms": ms, "err": err})
                except OSError:
                    pass
            launch_async(btn, done)
        elif t == "ping":
            client.send({"t": "pong", "n": n, "c": msg.get("c")})
        elif t == "hello":
            client.send({"t": "build", "b": app_build()})
            if SYS.state:
                client.send({"t": "sys", **SYS.state})
            if msg.get("v") != current_version():
                client.send_raw_json('{"t":"cfg","cfg":' + get_config_json() + '}')
            else:
                client.send({"t": "v", "v": current_version()})
        elif t == "get":
            client.send_raw_json('{"t":"cfg","cfg":' + get_config_json() + '}')
        elif t == "sys":
            st = SYS.action(msg.get("a", ""))
            if st is not None:
                broadcast({"t": "sys", **st})
        elif t == "ytsub":
            YT.subscribe(client, bool(msg.get("on")))
        elif t == "yt":
            def run():
                try:
                    YT.command(msg.get("a"), msg.get("v"))
                except Exception as e:
                    try:
                        client.send({"t": "yterr", "err": str(e)})
                    except Exception:
                        pass
            threading.Thread(target=run, daemon=True).start()
        elif t == "metric":
            log.info("METRICA %s", json.dumps(msg.get("data"), ensure_ascii=False))

    # routes
    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"ok": False})
        u = urlparse(self.path)
        p = unquote(u.path)
        q = parse_qs(u.query)
        local, authed = self._is_local(), self._authed()
        if p == "/" and not authed:
            if "k" in q:
                ok, err = pin_try(self.client_address[0], q["k"][0])
                if ok:
                    log.info("celular pareado: %s", self.client_address[0])
                    return self._redirect("/", "deck_key=%s; Path=/; Max-Age=315360000; HttpOnly; SameSite=Strict"
                                          % wifi_cfg().get("secret", ""))
                return self._pair_page(err)
            return self._pair_page()
        if p == "/" and "k" in q:
            return self._redirect("/")
        if p == "/ws" and "websocket" in (self.headers.get("Upgrade") or "").lower():
            if not authed or not self._origin_ok():
                return self._send(403, {"ok": False})
            return self._websocket()
        if p == "/":
            return self._file(WEB_DIR / "deck.html")
        if not local and (p.startswith("/editor") or p in ("/api/status", "/api/apps", "/api/wifi")):
            return self._send(403, {"ok": False, "error": "o editor so abre no proprio PC"})
        if not authed and (p.startswith("/api/") or p.startswith("/icons/")):
            return self._send(401, {"ok": False, "error": "celular nao pareado"})
        if p in ("/editor", "/editor/"):
            return self._file(WEB_DIR / "editor.html")
        if p == "/api/wifi":
            w = wifi_cfg()
            phones = sorted({c.ip for c in _ws_clients if c.ip not in ("127.0.0.1", "::1")})
            return self._send(200, {"enabled": bool(w.get("enabled")), "pin": w.get("pin", ""),
                                    "ips": lan_ips(), "port": PORT, "phones": phones})
        if p == "/api/ping":
            return self._send(200, {"ok": True})
        if p == "/api/version":
            return self._send(200, {"version": current_version()})
        if p == "/api/config":
            return self._send(200, get_config_json())
        if p == "/api/status":
            return self._send(200, {**watcher.status, "version": current_version()})
        if p == "/api/apps":
            return self._send(200, list_apps(refresh="refresh" in q))
        if p.startswith("/icons/"):
            # o nome do icone ja carrega a versao (?v=), entao pode ficar em cache por muito tempo
            return self._file(ICON_DIR / p[len("/icons/"):], cache="public, max-age=31536000, immutable")
        return self._file(WEB_DIR / p.lstrip("/"))

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"ok": False})
        p = urlparse(self.path).path
        if not self._origin_ok():
            return self._send(403, {"ok": False})
        if not self._authed():
            return self._send(401, {"ok": False, "error": "celular nao pareado"})
        if not self._is_local() and p not in ("/api/launch", "/api/bench"):
            return self._send(403, {"ok": False, "error": "so pelo editor no PC"})
        try:
            data = self._json()
            if p == "/api/wifi":
                cfg = load_config()
                if "enabled" in data:
                    cfg.setdefault("wifi", {})["enabled"] = bool(data["enabled"])
                if data.get("newPin"):
                    new_pairing(cfg)
                    for c in list(_ws_clients):      # derruba os celulares pareados com o PIN antigo
                        if c.ip not in ("127.0.0.1", "::1"):
                            try:
                                c.sock.close()
                            except Exception:
                                pass
                save_config(cfg)
                return self._send(200, {"ok": True, "pin": cfg["wifi"]["pin"],
                                        "restart": "enabled" in data})
            if p == "/api/launch":
                touch_activity()
                btn = find_button(get_config(), data.get("id"))
                if not btn:
                    return self._send(404, {"ok": False, "error": "Atalho nao encontrado"})
                t0 = time.perf_counter()
                how = launch(btn)
                ms = round((time.perf_counter() - t0) * 1000, 1)
                log.info("launch %s (%s) %sms", btn.get("name"), how, ms)
                return self._send(200, {"ok": True, "result": how, "ms": ms})
            if p == "/api/bench":
                log.info("BENCH %s", json.dumps(data, ensure_ascii=False))
                return self._send(200, {"ok": True})
            if p == "/api/config":
                if not isinstance(data.get("pages"), list) or not data["pages"]:
                    return self._send(400, {"ok": False, "error": "config invalida"})
                ver = save_config(data)
                if data.get("phone", {}).get("usb") and not watcher.is_alive():
                    try:
                        watcher.start()      # ligou o modo cabo no editor: comeca a vigiar o USB sem reiniciar
                    except RuntimeError:     # ja rodou antes (ex.: ADB faltando): precisa reiniciar o servidor
                        pass
                return self._send(200, {"ok": True, "version": ver})
            if p == "/api/make-icon":
                fn = make_icon(data.get("type", "path"), data.get("target", ""), bool(data.get("force")))
                return self._send(200, {"ok": bool(fn), "icon": fn})
            if p == "/api/upload-icon":
                m = re.match(r"data:image/(png|jpeg|jpg|webp|svg\+xml);base64,(.+)", data.get("dataUrl", ""), re.S)
                if not m:
                    return self._send(400, {"ok": False, "error": "imagem invalida"})
                ext = {"jpeg": "jpg", "svg+xml": "svg"}.get(m.group(1), m.group(1))
                fn = f"custom_{uuid.uuid4().hex[:10]}.{ext}"
                (ICON_DIR / fn).write_bytes(base64.b64decode(m.group(2)))
                return self._send(200, {"ok": True, "icon": fn})
            if p == "/api/browse":
                return self._send(200, {"ok": True, "path": browse("folder" if data.get("kind") == "folder" else "file")})
            return self._send(404, {"ok": False, "error": "rota desconhecida"})
        except Exception as e:
            log.exception("erro em %s", p)
            return self._send(500, {"ok": False, "error": str(e)})


def app_build():
    """Identificador da versao dos arquivos do app (muda quando algum arquivo do celular muda)."""
    h = hashlib.sha1()
    for f in ("deck.html", "deck.js", "glyphs.js", "tiles.css", "sw.js"):
        try:
            h.update(str((WEB_DIR / f).stat().st_mtime_ns).encode())
        except OSError:
            pass
    return h.hexdigest()[:10]


def boost_priority():
    if IS_WIN:
        try:  # ABOVE_NORMAL_PRIORITY_CLASS: responde antes de tarefas comuns do Windows
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x8000)
        except Exception:
            pass


def main():
    first_run = not CONFIG_FILE.exists()
    bind = "127.0.0.1"
    try:
        if CONFIG_FILE.exists() and (json.loads(CONFIG_FILE.read_text("utf-8")).get("wifi") or {"enabled": True}).get("enabled", True):
            bind = "0.0.0.0"
        elif not CONFIG_FILE.exists():
            bind = "0.0.0.0"
    except Exception:
        pass
    try:
        httpd = ThreadingHTTPServer((bind, PORT), Handler)
    except OSError:
        log.info("servidor ja esta rodando na porta %s", PORT)
        return
    httpd.daemon_threads = True
    if first_run:
        save_config(load_config(), bump=False)
        threading.Thread(target=seed_first_page, daemon=True).start()
    else:
        threading.Thread(target=heal_icons, daemon=True).start()
    boost_priority()
    try:
        migrate_v3()
        migrate_v4()
        migrate_v5()
    except Exception:
        log.exception("migracao v3")
    get_config()
    if get_config().get("phone", {}).get("usb", False):
        watcher.start()      # cabo USB: opcional
    else:
        watcher.status["message"] = "Modo Wi-Fi (cabo desativado)"
    threading.Thread(target=sys_poll, daemon=True).start()
    threading.Thread(target=housekeeping, daemon=True).start()
    log.info("STREAMING DECK rodando em %s:%s (Wi-Fi: %s)", bind, PORT, ", ".join(lan_ips()) or "sem rede")
    trim_memory()
    httpd.serve_forever()


if __name__ == "__main__":
    main()
