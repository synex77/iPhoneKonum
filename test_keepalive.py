"""Calistir: .venv\\Scripts\\python.exe test_keepalive.py"""
import asyncio

import keepalive


class Fake:
    calls = 0

    async def set(self, lat, lng):
        Fake.calls += 1
        if Fake.calls > 3:
            await asyncio.sleep(999)  # olu baglanti: cevap hic gelmez


async def main():
    died = []
    keepalive.install(Fake, die=died.append, interval=0.01, timeout=0.05)
    await Fake().set(41.0, 36.0)
    await asyncio.sleep(0.3)
    assert Fake.calls == 4, Fake.calls  # ilk gonderim + 2 basarili tekrar + takilan
    assert died == [1], died

    Fake.calls = -999
    died.clear()
    f = Fake()
    await f.set(1, 1)
    first = f._keepalive
    await f.set(2, 2)  # rota modu: eski tekrar iptal edilmeli
    await asyncio.sleep(0.02)
    assert first.cancelled() and not died
    f._keepalive.cancel()
    print("OK")


asyncio.run(main())
