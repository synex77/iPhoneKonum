"""Konum oturumunu canli tutar: son konumu araliklarla yeniden gonderir, cevap gelmezse sureci kapatir.

Komut tek sefer gonderip bekledigi icin olu baglantida surec acik kaliyor, app.py'deki bekci kopmayi goremiyordu.
"""
import asyncio
import os

from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation


def install(cls=LocationSimulation, die=os._exit, interval: float = 10, timeout: float = 15) -> None:
    send = cls.set

    async def repeat(self, lat, lng):
        try:
            while True:
                await asyncio.sleep(interval)
                await asyncio.wait_for(send(self, lat, lng), timeout)
        except Exception as e:  # noqa: BLE001
            print(f"Konum oturumu yanit vermiyor: {e!r}", flush=True)
            die(1)  # os._exit: olu baglantiyi kapatmaya calisirken takilmasin

    async def set_and_keep(self, lat, lng):
        old = getattr(self, "_keepalive", None)
        if old:
            old.cancel()
        await send(self, lat, lng)
        self._keepalive = asyncio.create_task(repeat(self, lat, lng))

    cls.set = set_and_keep
