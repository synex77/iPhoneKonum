"""iPhone Konum: haritaya tiklayarak iPhone'un GPS konumunu degistiren, uyelik sistemli masaustu uygulamasi.

Arka planda acik kaynak pymobiledevice3 komutlarini calistirir:
  - iOS 17 ve ustu: developer dvt simulate-location (userspace tunel, yonetici gerekmez)
  - iOS 17 alti:   developer simulate-location
Gelistirme: .venv\\Scripts\\python.exe app.py      Paket: build.bat -> dist\\iPhoneKonum\\iPhoneKonum.exe
"""

from __future__ import annotations

import sys

# Paketlenmis exe, pymobiledevice3 komutlarini kendisini "--pmd3" ile cagirarak calistirir.
if len(sys.argv) > 1 and sys.argv[1] == "--pmd3":
    from pymobiledevice3.__main__ import main as _pmd3_main

    import keepalive

    keepalive.install()
    sys.argv = ["pymobiledevice3"] + sys.argv[2:]
    for _stream in (sys.stdout, sys.stderr):  # Turkce harfler (g, s, i...) bozulmasin
        if _stream and hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        sys.exit(_pmd3_main())
    except SystemExit:
        raise
    except BaseException:  # pencere acan hata kutusu yerine ciktiya yaz
        import traceback

        traceback.print_exc()
        sys.exit(1)

import json
import urllib.parse
import urllib.request
import math
import mimetypes
import os
import socket
import subprocess
import threading
import time
import webbrowser
from collections import deque
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from users import AuthError, UserStore

FROZEN = getattr(sys, "frozen", False)
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # index.html, static/
DATA = Path(os.environ.get("APPDATA") or Path.home() / ".local" / "share") / "iPhoneKonum"
DATA.mkdir(parents=True, exist_ok=True)
CLI = [sys.executable, "--pmd3"] if FROZEN else [sys.executable, str(Path(__file__).resolve()), "--pmd3"]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
COOKIE = "ik_session"
PORT = 0  # main() icinde bos bir port secilir

LOG: deque[str] = deque(maxlen=400)
USERS = UserStore(DATA / "uyeler.db")


def log(msg: str) -> None:
    line = f"{time.strftime('%H:%M:%S')}  {msg}"
    LOG.append(line)
    try:  # kopma sonradan incelenebilsin; shortcut: dosya sinirsiz buyur, sorun olursa dondur
        with open(DATA / "gunluk.txt", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d')} {line}\n")
    except OSError:
        pass
    if sys.stdout:
        try:
            print(line, flush=True)
        except (OSError, ValueError):
            pass


def _env() -> dict:
    env = dict(os.environ)
    env.update(PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", NO_COLOR="1", TERM="dumb")
    return env


def run_once(args: list[str], timeout: int = 180) -> tuple[int, str]:
    """Run a pymobiledevice3 command to completion and return (exit code, output)."""
    log("> pymobiledevice3 " + " ".join(args))
    try:
        p = subprocess.run(
            CLI + args, capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, env=_env(), creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        log("  zaman asimi")
        return 124, "zaman asimi"
    out = (p.stdout or "") + (p.stderr or "")
    for ln in out.strip().splitlines()[-15:]:
        log("  " + ln)
    return p.returncode, out


PMD_HOME = Path.home() / ".pymobiledevice3"  # pymobiledevice3'un eslestirme kayitlari
WIFI_FILE = DATA / "wifi_cihazlar.json"


def wifi_devices() -> dict[str, dict]:
    """USB ile bir kez Wi-Fi icin eslestirilmis telefonlar: {udid: {udid, name, ios, remote_id}}."""
    try:
        return json.loads(WIFI_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def remote_ids() -> dict[str, float]:
    return {f.stem.split("remote_", 1)[1]: f.stat().st_mtime for f in PMD_HOME.glob("remote_*.plist")}


def device_args(dev: dict, tunnel: bool = True) -> list[str]:
    """Telefonu secen komut satiri secenekleri. Wi-Fi'de RemotePairing tuneli kullanilir."""
    if dev.get("conn") == "WiFi":
        rec = wifi_devices().get(dev.get("udid") or "", {})
        rid = rec.get("remote_id")
        return ["--remotepairing"] + (["--udid", rid] if rid and len(remote_ids()) > 1 else [])
    args = ["--udid", dev["udid"]] if dev.get("udid") else []
    return args + (["--userspace"] if tunnel else [])


def enable_wifi(dev: dict) -> tuple[bool, str]:
    """USB bagliyken bir kez: Wi-Fi eslestirme kaydi olusturur ve Wi-Fi baglantisina izin verir."""
    if dev.get("conn") == "WiFi" or not dev.get("udid"):
        return False, "Bunun icin telefon USB kablosuyla bagli olmali."
    before = remote_ids()
    code, out = run_once(["lockdown", "remotepairing", "--pair", "--udid", dev["udid"]], timeout=120)
    if code != 0:
        return False, "Wi-Fi eslestirmesi yapilamadi. Telefonun kilidi acik mi? Gunluge bak."
    run_once(["lockdown", "wifi-connections", "on", "--udid", dev["udid"]], timeout=60)
    after = remote_ids()
    new = set(after) - set(before)
    rid = (new.pop() if len(new) == 1 else max(after, key=after.get)) if after else None
    devs = wifi_devices()
    devs[dev["udid"]] = {"udid": dev["udid"], "name": dev.get("name"), "ios": dev.get("ios"), "remote_id": rid}
    WIFI_FILE.write_text(json.dumps(devs, ensure_ascii=False, indent=1), encoding="utf-8")
    return True, ("Wi-Fi hazir! Artik kabloyu cikarabilirsin: telefon ve bilgisayar ayni Wi-Fi'deyken "
                  "listede 📶 Wi-Fi olarak gorunur.")


def version_tuple(v: str | None) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in (v or "").split("."))
    except ValueError:
        return ()


class Spoofer:
    """Owns the one long-running location process (iOS 17+ needs the session kept open)."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.lock = threading.Lock()
        self.state = {"mode": "kapali", "lat": None, "lng": None}
        self.last: tuple[dict, float, float] | None = None  # kalici mod icin son sabit konum
        self.reconnects = 0
        threading.Thread(target=self._watchdog, daemon=True).start()

    @staticmethod
    def is_new(dev: dict) -> bool:
        v = version_tuple(dev.get("ios"))
        return not v or v >= (17,)

    @classmethod
    def device_args(cls, dev: dict) -> list[str]:
        return device_args(dev, tunnel=cls.is_new(dev))

    def _watchdog(self) -> None:
        """Kalici mod: baglanti (USB ya da Wi-Fi) koparsa ayni konumu otomatik yeniden gonderir."""
        while True:
            time.sleep(8)
            last, proc = self.last, self.proc
            if not last or self.state["mode"] != "sabit" or not self.is_new(last[0]):
                continue
            if proc is not None and proc.poll() is None:
                continue
            self.reconnects += 1
            dev = last[0]
            wifi = wifi_devices().get(dev.get("udid") or "")
            if dev.get("conn") != "WiFi" and wifi and self.reconnects > 1:
                log("USB kablosu cikmis gorunuyor, Wi-Fi uzerinden deneniyor.")
                dev = {**wifi, "conn": "WiFi"}
            log(f"Baglanti koptu, ayni konum yeniden gonderiliyor (deneme {self.reconnects})...")
            ok, _ = self.set(dev, last[1], last[2], keep_trying=True)
            if ok:
                log("Yeniden baglanildi, konum korunuyor.")
                self.reconnects = 0
            else:
                time.sleep(min(60, 5 * self.reconnects))

    @classmethod
    def base(cls, dev: dict) -> list[str]:
        return ["developer", "dvt", "simulate-location"] if cls.is_new(dev) else ["developer", "simulate-location"]

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def _start_long(self, args: list[str]) -> subprocess.Popen:
        log("> pymobiledevice3 " + " ".join(args))
        proc = subprocess.Popen(
            CLI + args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=_env(), creationflags=NO_WINDOW,
        )
        ready = threading.Event()

        def pump() -> None:
            buf = ""
            while True:
                ch = proc.stdout.read(1)  # type: ignore[union-attr]
                if not ch:
                    break
                buf += ch
                if "Press ENTER" in buf or "Press Ctrl+C" in buf:  # konum gonderildi, bekliyor (Windows / Linux)
                    ready.set()
                if ch == "\n":
                    if buf.strip():
                        log("  " + buf.rstrip())
                    buf = ""
            log(f"  (islem bitti, kod {proc.wait()})")
            ready.set()

        threading.Thread(target=pump, daemon=True).start()
        proc.ready = ready  # type: ignore[attr-defined]
        self.proc = proc
        return proc

    def set(self, dev: dict, lat: float, lng: float, keep_trying: bool = False) -> tuple[bool, str]:
        with self.lock:
            self.stop()
            if not keep_trying:
                self.last = None
            args = self.base(dev) + ["set"] + self.device_args(dev) + ["--", f"{lat:.6f}", f"{lng:.6f}"]
            if self.is_new(dev):
                proc = self._start_long(args)
                ready = proc.ready.wait(90)  # type: ignore[attr-defined]
                if not ready or proc.poll() not in (None, 0):
                    self.stop()  # takilan baglanti "basarili" sayilmasin
                    hint = "Ayni Wi-Fi'de mi?" if dev.get("conn") == "WiFi" else "Telefon bagli ve kilidi acik mi?"
                    return False, f"Konum ayarlanamadi. {hint} Gunluge bak."
            else:
                code, _ = run_once(args)
                if code != 0:
                    return False, "Konum ayarlanamadi, gunluge bak."
            self.state = {"mode": "sabit", "lat": lat, "lng": lng}
            self.last = (dev, lat, lng)
            return True, ("Konum ayarlandi ve kalici modda: baglanti koparsa otomatik yeniden gonderilir. "
                          "Haritalar eski konumu gosteriyorsa uygulamayi kapatip yeniden ac.")

    def play(self, dev: dict, points: list[dict], kmh: float) -> tuple[bool, str]:
        if len(points) < 2:
            return False, "Rota icin en az 2 nokta gerekli."
        gpx = DATA / f"son_rota_{dev.get('udid') or 'x'}.gpx"  # telefon basina ayri dosya
        n, seconds = write_gpx(gpx, points, kmh)
        with self.lock:
            self.stop()
            self.last = None
            args = self.base(dev) + ["play"] + self.device_args(dev) + [str(gpx)]
            if not self.is_new(dev):
                args.append("0")  # timing jitter argumani (eski iOS komutunda zorunlu)
            self._start_long(args)
            last = points[-1]
            self.state = {"mode": "rota", "lat": last["lat"], "lng": last["lng"]}
        return True, f"Rota basladi: {n} nokta, yaklasik {seconds // 60} dk {seconds % 60} sn."

    def clear(self, dev: dict) -> tuple[bool, str]:
        with self.lock:
            self.stop()
            self.last = None
            code, _ = run_once(self.base(dev) + ["clear"] + self.device_args(dev))
            self.state = {"mode": "kapali", "lat": None, "lng": None}
            return code == 0, "Gercek konuma donuldu." if code == 0 else "Temizleme basarisiz, gunluge bak."


def haversine_m(a: dict, b: dict) -> float:
    r = 6371000.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lng"] - a["lng"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def write_gpx(path: Path, points: list[dict], kmh: float) -> tuple[int, int]:
    """Interpolate the route to one point per second at the given speed."""
    speed = max(kmh, 0.5) / 3.6
    t = datetime.now(timezone.utc)
    out = [(points[0]["lat"], points[0]["lng"], t)]
    for a, b in zip(points, points[1:]):
        steps = max(1, int(haversine_m(a, b) / speed))
        for i in range(1, steps + 1):
            f = i / steps
            t += timedelta(seconds=1)
            out.append((a["lat"] + (b["lat"] - a["lat"]) * f, a["lng"] + (b["lng"] - a["lng"]) * f, t))
    pts = "\n".join(
        f'<trkpt lat="{la:.7f}" lon="{lo:.7f}"><time>{tt.strftime("%Y-%m-%dT%H:%M:%SZ")}</time></trkpt>'
        for la, lo, tt in out
    )
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="iPhoneKonum">'
        f"<trk><trkseg>\n{pts}\n</trkseg></trk></gpx>\n",
        encoding="utf-8",
    )
    return len(out), len(out) - 1


def list_devices() -> list[dict]:
    _, out = run_once(["usbmux", "list"], timeout=30)
    start = out.find("[")
    try:
        raw = json.loads(out[start:]) if start >= 0 else []
    except json.JSONDecodeError:
        raw = []
    # Her telefon tek satir: usb = su an kabloyla bagli mi, wifi_ready = Wi-Fi icin eslestirilmis mi.
    # Hangi yolun kullanilacagini kullanici arayuzden secer (conn: "USB" ya da "WiFi").
    wifi = wifi_devices()
    devs: dict[str, dict] = {}
    for d in raw:
        udid = d.get("UniqueDeviceID") or d.get("Identifier")
        if d.get("ConnectionType") != "USB" and udid in devs:
            continue
        devs[udid] = {"udid": udid, "name": (d.get("DeviceName") or d.get("ProductType") or "iPhone").strip(),
                      "ios": d.get("ProductVersion"), "usb": d.get("ConnectionType") == "USB",
                      "wifi_ready": udid in wifi}
    for udid, rec in wifi.items():
        devs.setdefault(udid, {"udid": udid, "name": rec.get("name") or "iPhone", "ios": rec.get("ios"),
                               "usb": False, "wifi_ready": True})
    for d in devs.values():
        d["conn"] = "USB" if d["usb"] else "WiFi"
    return list(devs.values())


def prepare(dev: dict) -> tuple[bool, str]:
    """Developer Mode kontrolu + gelistirici disk imajini yukleme."""
    udid = device_args(dev, tunnel=False)
    code, out = run_once(["amfi", "developer-mode-status"] + udid, timeout=60)
    if code == 0 and "false" in out.lower():
        run_once(["amfi", "reveal-developer-mode"] + udid, timeout=60)
        return False, ("Gelistirici Modu kapali. iPhone'da Ayarlar > Gizlilik ve Guvenlik > "
                       "Gelistirici Modu'nu ac, telefon yeniden baslayinca tekrar Hazirla'ya bas.")
    code, _ = run_once(["mounter", "auto-mount"] + udid, timeout=600)
    if code != 0:
        return False, "Disk imaji yuklenemedi (telefon kilitli olabilir ya da internet yok). Gunluge bak."
    return True, "Telefon hazir. Haritadan bir nokta secip Isinlan'a bas."


SPOOFS: dict[str, Spoofer] = {}  # her telefonun kendi konum oturumu (coklu telefon)
SPOOFS_LOCK = threading.Lock()


def spoofer(dev: dict) -> Spoofer:
    udid = dev.get("udid") or ""
    with SPOOFS_LOCK:
        if udid not in SPOOFS:
            SPOOFS[udid] = Spoofer()
        return SPOOFS[udid]


def set_many(devs: list[dict], lat: float, lng: float) -> tuple[bool, str]:
    """Ayni konumu birden cok telefona ayni anda gonderir (her biri 90 sn'ye kadar bekleyebilir)."""
    results: dict[str, tuple[bool, str]] = {}
    threads = [threading.Thread(target=lambda d=d: results.__setitem__(d.get("udid") or "", spoofer(d).set(d, lat, lng)))
               for d in devs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    bad = [d.get("name") or d.get("udid") for d in devs if not results[d.get("udid") or ""][0]]
    if not bad:
        return True, f"{len(results)} telefon isinlandi, hepsi kalici modda."
    return len(bad) < len(results), f"{len(results) - len(bad)}/{len(results)} telefon isinlandi. Olmayan: {', '.join(bad)}. Gunluge bak."


def any_active() -> bool:
    return any(s.last is not None or (s.proc is not None and s.proc.poll() is None) for s in list(SPOOFS.values()))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):  # sessiz HTTP gunlugu
        pass

    # --- yanit yardimcilari ------------------------------------------------
    def _send(self, code: int, body: bytes, ctype: str, cookie: str | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200, cookie: str | None = None) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", cookie)

    def _token(self) -> str | None:
        c = SimpleCookie(self.headers.get("Cookie") or "")
        return c[COOKIE].value if COOKIE in c else None

    def _user(self) -> dict | None:
        return USERS.user_for(self._token())

    @staticmethod
    def _cookie(token: str, max_age: int) -> str:
        return f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}"

    # --- GET ---------------------------------------------------------------
    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, (RES / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path.startswith("/static/"):
            f = (RES / path.lstrip("/")).resolve()
            if (RES / "static").resolve() in f.parents and f.is_file():
                ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                return self._send(200, f.read_bytes(), ctype)
            return self.send_error(404)

        user = self._user()
        if path == "/api/show":  # ikinci kez acilinca arkadaki pencereyi one getirir
            if WINDOW:
                WINDOW.show()
            return self._json({"app": "iPhoneKonum"})
        if path == "/api/me":
            return self._json({"user": user})
        if not user:
            return self._json({"ok": False, "msg": "Giris yapman gerekiyor."}, 401)
        if path == "/api/devices":
            return self._json({"devices": list_devices()})
        if path == "/api/state":
            udid = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("udid", [""])[0]
            SPOOF = spoofer({"udid": udid})
            running = SPOOF.proc is not None and SPOOF.proc.poll() is None
            return self._json({**SPOOF.state, "running": running, "persistent": SPOOF.last is not None,
                               "reconnecting": SPOOF.last is not None and not running,
                               "conn": (SPOOF.last[0].get("conn") if SPOOF.last else None),
                               "active": sum(s.last is not None for s in list(SPOOFS.values())),
                               "log": list(LOG)[-120:], "user": user})
        if path == "/api/favorites":
            return self._json({"favorites": USERS.favorites(user)})
        if path == "/api/admin/users":
            if not user["is_admin"]:
                return self._json({"ok": False, "msg": "Yalnizca yonetici."}, 403)
            return self._json({"users": USERS.list_users(), "codes": USERS.list_codes()})
        self.send_error(404)

    # --- POST --------------------------------------------------------------
    def do_POST(self):
        # Yalnizca bu uygulamanin kendi sayfasindan gelen istekler (baska sitelerin tetiklemesini engeller).
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            return self._json({"ok": False, "msg": "izin yok"}, 403)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self._json({"ok": False, "msg": "gecersiz istek"}, 400)

        path = self.path
        try:
            if path == "/api/register":
                user, token = USERS.register(data.get("name"), data.get("email"), data.get("password"))
                return self._json({"ok": True, "user": user}, cookie=self._cookie(token, 30 * 86400))
            if path == "/api/login":
                user, token = USERS.login(data.get("email"), data.get("password"))
                return self._json({"ok": True, "user": user}, cookie=self._cookie(token, 30 * 86400))
            if path == "/api/logout":
                USERS.logout(self._token())
                return self._json({"ok": True}, cookie=self._cookie("", 0))

            user = self._user()
            if not user:
                return self._json({"ok": False, "msg": "Giris yapman gerekiyor."}, 401)
            dev = data.get("device") or {}

            if path == "/api/set":
                USERS.use_teleport(user)
                devs = data.get("devices") or [dev]
                ok, msg = set_many(devs, float(data["lat"]), float(data["lng"])) if len(devs) > 1 \
                    else spoofer(devs[0]).set(devs[0], float(data["lat"]), float(data["lng"]))
            elif path == "/api/play":
                if user["plan"] != "pro":
                    raise AuthError("Rota modu Pro uyelere ozel.")
                ok, msg = spoofer(dev).play(dev, data.get("points") or [], float(data.get("kmh") or 5))
            elif path == "/api/clear":
                ok, msg = spoofer(dev).clear(dev)
            elif path == "/api/prepare":
                ok, msg = prepare(dev)
            elif path == "/api/wifi":
                ok, msg = enable_wifi(dev)
            elif path == "/api/redeem":
                USERS.redeem(user, data.get("code"))
                ok, msg = True, "Pro uyelik acildi. Hos geldin!"
            elif path == "/api/favorites/add":
                USERS.add_favorite(user, data.get("name"), float(data["lat"]), float(data["lng"]))
                ok, msg = True, "Favorilere eklendi."
            elif path == "/api/favorites/delete":
                USERS.delete_favorite(user, int(data["id"]))
                ok, msg = True, "Silindi."
            elif path.startswith("/api/admin/"):
                if not user["is_admin"]:
                    return self._json({"ok": False, "msg": "Yalnizca yonetici."}, 403)
                if path == "/api/admin/code":
                    return self._json({"ok": True, "code": USERS.create_code(), "msg": "Kod olusturuldu."})
                if path == "/api/admin/plan":
                    USERS.set_plan(int(data["id"]), data.get("plan"))
                    ok, msg = True, "Plan guncellendi."
                elif path == "/api/admin/delete":
                    USERS.delete_user(user, int(data["id"]))
                    ok, msg = True, "Kullanici silindi."
                else:
                    return self.send_error(404)
            else:
                return self.send_error(404)
        except AuthError as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001
            log(f"hata: {e!r}")
            ok, msg = False, f"Hata: {e}"
        self._json({"ok": ok, "msg": msg, "user": self._user()})


def free_port(preferred: int = 8765) -> int:
    for port in (preferred, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("bos port bulunamadi")


WINDOW = None  # pywebview penceresi


def show_running(port: int) -> bool:
    """Uygulama zaten aciksa penceresini one getirir; ikinci kopya acilmaz."""
    import urllib.request

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/show", timeout=3) as r:
            return json.load(r).get("app") == "iPhoneKonum"
    except (OSError, ValueError):
        return False


def main() -> None:
    global PORT, WINDOW
    if show_running(int(os.environ.get("IPHONE_KONUM_PORT", "8765"))):
        return
    PORT = free_port(int(os.environ.get("IPHONE_KONUM_PORT", "8765")))
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    log(f"iPhone Konum calisiyor: {url}")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        if "--browser" in sys.argv or "--no-window" in sys.argv:
            raise ImportError
        import webview

        win = WINDOW = webview.create_window("iPhone Konum", url, width=1320, height=840, min_size=(1000, 640))

        def on_closing():
            if not any_active():
                return True
            # Konum aktifken kapatma = arka plana al; tamamen kapatmak icin once "Gercek konuma don".
            log("Pencere gizlendi, konum arka planda korunuyor. Geri getirmek icin uygulamayi yeniden ac.")
            threading.Thread(target=win.hide, daemon=True).start()  # kapanis olayi bitince gizle
            return False

        win.events.closing += on_closing
        # pywebview varsayilani gizli mod: her kapanista cerezi (oturumu) siler
        webview.start(private_mode=False, storage_path=str(DATA / "webview"))
    except ImportError:
        if "--no-window" not in sys.argv:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    finally:
        for s in list(SPOOFS.values()):
            s.stop()
        srv.shutdown()


if __name__ == "__main__":
    main()
