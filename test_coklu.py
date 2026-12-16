"""Coklu telefon isinlama mantiginin oz-kontrolu (gercek telefon gerekmez)."""
import os, sys, tempfile, time

os.environ["APPDATA"] = tempfile.mkdtemp()  # gercek kullanici verisine dokunma
import app

calls = []
def fake_set(self, dev, lat, lng, keep_trying=False):
    time.sleep(0.3)
    calls.append(dev["udid"])
    ok = dev["udid"] != "bozuk"
    if ok:
        self.last = (dev, lat, lng)
    return ok, "x"
app.Spoofer.set = fake_set

t = time.time()
ok, msg = app.set_many([{"udid": "a", "name": "A"}, {"udid": "b", "name": "B"}], 41.0, 29.0)
assert ok and sorted(calls) == ["a", "b"] and time.time() - t < 0.55, (ok, msg)  # ayni anda gider
assert app.spoofer({"udid": "a"}) is not app.spoofer({"udid": "b"})  # ayri oturumlar
ok, msg = app.set_many([{"udid": "a", "name": "A"}, {"udid": "bozuk", "name": "Bozuk"}], 1, 2)
assert ok and "1/2" in msg and "Bozuk" in msg, msg
assert app.any_active()
print("OK")
