"""GPU energy metering, so every run reports useful predictions per kWh.

Comparing models on accuracy alone hides their cost. Every result file therefore records how
much screening work was done per kilowatt-hour of GPU energy.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time


def _smi(index: int, fields: str) -> list[str] | None:
    """`nvidia-smi` query: ships with every driver, so metering works without the pynvml package."""
    exe = shutil.which("nvidia-smi")
    if exe is None:
        return None
    try:
        r = subprocess.run([exe, f"--id={index}", f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)  # fmt: skip
        return [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")] if r.returncode == 0 and r.stdout.strip() else None
    except Exception:
        return None


class GpuEnergyMeter:
    """Board-level energy of one GPU between enter and exit. It counts EVERYTHING running on that GPU
    (including the desktop), so publish figures only from runs that had the card to themselves.

    Three methods, best first, recorded as ``method``: the NVML energy counter, NVML power sampling,
    `nvidia-smi` power sampling (no Python package needed)."""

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
        self.method: str | None = None
        self._done = False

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
                self.method = "nvml-energy-counter"
            except Exception:
                self.method = "nvml-power-sampling"
                self._thread = threading.Thread(target=self._sample, daemon=True)
                self._thread.start()
        except Exception:
            self._nvml = None
            first = _smi(self.index, "name,power.draw")
            if first:
                self.gpu_name, self.method = first[0], "nvidia-smi-power-sampling"
                self._thread = threading.Thread(target=self._sample_smi, daemon=True)
                self._thread.start()
        return self

    def _sample_smi(self):
        while not self._stop.is_set():
            v = _smi(self.index, "power.draw")
            try:
                self._samples.append((time.perf_counter(), float(v[0])))
            except (TypeError, ValueError):
                pass
            self._stop.wait(self.interval)

    def _sample(self):
        while not self._stop.is_set():
            try:
                watts = self._nvml.nvmlDeviceGetPowerUsage(self._handle) / 1000.0
                self._samples.append((time.perf_counter(), watts))
            except Exception:
                pass
            time.sleep(self.interval)

    def __exit__(self, *exc):
        self._finish()
        return False

    def _finish(self) -> None:
        """Close the measurement once: on exit, or when the summary is read inside the `with` block.
        (Until v0.4.0 a summary read inside the block silently reported 0 s and no energy.)"""
        if self._done:
            return
        self._done = True
        self.seconds = time.perf_counter() - self._t0
        if self._nvml is None:
            if self._thread:
                self._stop.set()
                self._thread.join()
                self._samples.append((time.perf_counter(), self._samples[-1][1])) if self._samples else None
                self.kwh = self._integrate() if len(self._samples) > 1 else None
            return
        if self._start_mj is not None:
            end_mj = self._nvml.nvmlDeviceGetTotalEnergyConsumption(self._handle)
            self.kwh = (end_mj - self._start_mj) / 3.6e9
        else:
            self._stop.set()
            if self._thread:
                self._thread.join()
            self.kwh = self._integrate()
        try:
            self._nvml.nvmlShutdown()
        except Exception:
            pass

    def _integrate(self) -> float:
        return sum(w * (t2 - t1) for (t1, w), (t2, _) in zip(self._samples, self._samples[1:])) / 3.6e6

    def summary(self, n_items: int) -> dict:
        self._finish()
        out = {"gpu": self.gpu_name, "wall_seconds": round(self.seconds, 1), "gpu_kwh": self.kwh, "method": self.method, "items": n_items}
        if self.kwh:
            out["items_per_kwh"] = round(n_items / self.kwh, 1)
        return out
