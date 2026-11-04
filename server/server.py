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
                if b and b.get("type") != "url" and (not b.get("icon") or not (ICON_DIR / b["icon"]).exists()):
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
            self.status["message"] = "ADB nao encontrado. Rode o INSTALAR.bat."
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
        try:
            while True:
                hdr = p.stdout.read(4)
                if len(hdr) < 4:
                    break
                n = int(hdr, 16)
                payload = p.stdout.read(n).decode("utf-8", "replace") if n else ""
                self.update(payload)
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
            flag = ROOT / "tools" / "bench.flag"
            if flag.exists():
                try:
                    flag.unlink()
                except OSError:
                    pass
                for c in list(_ws_clients):
                    try:
                        c.send({"t": "bench"})
                    except Exception:
                        pass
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
    def __init__(self, sock):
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
        return (self.headers.get("Host") or "").lower() in ALLOWED_HOSTS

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
        client = WsClient(self.connection)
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

    def _ws_message(self, client, msg):
        t = msg.get("t")
        n = msg.get("n")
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
            if msg.get("v") != current_version():
                client.send_raw_json('{"t":"cfg","cfg":' + get_config_json() + '}')
            else:
                client.send({"t": "v", "v": current_version()})
        elif t == "get":
            client.send_raw_json('{"t":"cfg","cfg":' + get_config_json() + '}')
        elif t == "metric":
            log.info("METRICA %s", json.dumps(msg.get("data"), ensure_ascii=False))

    # routes
    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"ok": False})
        u = urlparse(self.path)
        p = unquote(u.path)
        q = parse_qs(u.query)
        if p == "/ws" and "websocket" in (self.headers.get("Upgrade") or "").lower():
            return self._websocket()
        if p == "/":
            return self._file(WEB_DIR / "deck.html")
        if p in ("/editor", "/editor/"):
            return self._file(WEB_DIR / "editor.html")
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
        try:
            data = self._json()
            if p == "/api/launch":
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
                return self._send(200, {"ok": True, "version": save_config(data)})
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


def boost_priority():
    if IS_WIN:
        try:  # ABOVE_NORMAL_PRIORITY_CLASS: responde antes de tarefas comuns do Windows
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x8000)
        except Exception:
            pass


def main():
    first_run = not CONFIG_FILE.exists()
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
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
    get_config()
    watcher.start()
    log.info("STREAMING DECK rodando em http://localhost:%s", PORT)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
