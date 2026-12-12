"""GPU energy metering, so every run reports useful predictions per kWh.

Comparing models on accuracy alone hides their cost. Every result file therefore records how
much screening work was done per kilowatt-hour of GPU energy.
"""

from __future__ import annotations

import threading
import time


class GpuEnergyMeter:
    def __init__(self, index: int = 0, interval: float = 0.5):
        self.index = index
        self.interval = interval
        self.kwh: float | None = None
        self.seconds: float = 0.0
        self.gpu_name: str | None = None
        self._nvml = None
        self._samples: list[tuple[float, float]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._start_mj: int | None = None

    def __enter__(self):
        self._t0 = time.perf_counter()
        try:
            import pynvml

            pynvml.nvmlInit()
            self._nvml = pynvml
            self._handle = pynvml.nvmlDeviceGetHandleByIndex(self.index)
            name = pynvml.nvmlDeviceGetName(self._handle)
            self.gpu_name = name.decode() if isinstance(name, bytes) else name
            try:
                self._start_mj = pynvml.nvmlDeviceGetTotalEnergyConsumption(self._handle)
            except Exception:
                self._thread = threading.Thread(target=self._sample, daemon=True)
                self._thread.start()
        except Exception:
            self._nvml = None
        return self

    def _sample(self):
        while not self._stop.is_set():
            try:
                watts = self._nvml.nvmlDeviceGetPowerUsage(self._handle) / 1000.0
                self._samples.append((time.perf_counter(), watts))
            except Exception:
                pass
            time.sleep(self.interval)

    def __exit__(self, *exc):
        self.seconds = time.perf_counter() - self._t0
        if self._nvml is None:
            return False
        if self._start_mj is not None:
            end_mj = self._nvml.nvmlDeviceGetTotalEnergyConsumption(self._handle)
            self.kwh = (end_mj - self._start_mj) / 3.6e9
        else:
            self._stop.set()
            if self._thread:
                self._thread.join()
            joules = sum(
                w * (t2 - t1) for (t1, w), (t2, _) in zip(self._samples, self._samples[1:])
            )
            self.kwh = joules / 3.6e6
        try:
            self._nvml.nvmlShutdown()
        except Exception:
            pass
        return False

    def summary(self, n_items: int) -> dict:
        out = {"gpu": self.gpu_name, "wall_seconds": round(self.seconds, 1), "gpu_kwh": self.kwh, "items": n_items}
        if self.kwh:
            out["items_per_kwh"] = round(n_items / self.kwh, 1)
        return out
