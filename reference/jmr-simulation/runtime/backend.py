"""Pluggable runtime backends for the JMR GUI and parity tools."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# NEW: one live FAT32 disk for PYTHON, FPGA-SIM, and BOARD (seeded from storage/).
CARD_IMG = ROOT / "card.img"
STORAGE_DIR = ROOT / "storage"


def open_project_card(path: Path | None = None):
    """Mount project `card.img` (create/reseed from storage/ if missing).

    Returns (card, volume, path).  Same image the Verilator SPI model and the
    real µSD should carry — LOAD/SAVE/OPEN stay on one filesystem.
    """
    from functional_model.memory import Memory
    from hardware_model.fat32 import Fat32Volume
    from hardware_model.sd_spi import SdSpiCard
    from tools.make_sd_image import create_image

    img = Path(path) if path is not None else CARD_IMG
    if not img.is_file():
        create_image(img)

    def _try_mount(raw: Path):
        mem = Memory()
        card = SdSpiCard(mem, raw)
        card.init()
        volume = Fat32Volume(mem, card)
        volume.mount()
        return card, volume

    try:
        card, volume = _try_mount(img)
    except OSError:
        create_image(img)
        card, volume = _try_mount(img)
    return card, volume, img


class RuntimeBackend(ABC):
    """Common surface: type a line, read the screen, poll, trace path."""

    name: str = "ABSTRACT"

    @abstractmethod
    def type_line(self, text: str) -> None:
        ...

    @abstractmethod
    def screen_text(self) -> str:
        ...

    def poll(self) -> None:
        """Idle tick (keyboard typematic, etc.). Default: no-op."""

    @abstractmethod
    def trace_path(self) -> Path | None:
        ...

    @property
    def available(self) -> bool:
        return True

    def shutdown(self) -> None:
        pass

    def catalog(self) -> list[str] | None:
        """NEW: FAT32 root names on the live card, or None if not mounted."""
        return None

    def remount_card(self) -> None:
        """NEW: re-read card.img from disk (after the other runtime SAVEd)."""
        return None


class PythonBackend(RuntimeBackend):
    """Wraps an existing Machine (or Board.machine)."""

    name = "PYTHON"

    def __init__(self, machine) -> None:
        self.machine = machine

    def type_line(self, text: str) -> None:
        self.machine.type_line(text)

    def screen_text(self) -> str:
        return self.machine.screen_text()

    def poll(self) -> None:
        pass

    def trace_path(self) -> Path | None:
        trace = getattr(self.machine, "trace", None)
        return getattr(trace, "path", None) if trace is not None else None

    def catalog(self) -> list[str] | None:
        # NEW: same card.img catalog the monitor shows for every runtime
        try:
            return list(self.machine.storage.catalog())
        except Exception:
            return None

    def remount_card(self) -> None:
        # NEW: pull disk bytes after FPGA-SIM/BOARD flushed card.img
        path = getattr(self.machine, "sd_image_path", None)
        if path is None:
            return
        from functional_model.engines.storage_engine import Fat32Backend, StorageEngine
        from hardware_model.fat32 import Fat32Volume
        from hardware_model.sd_spi import SdSpiCard

        try:
            card = SdSpiCard(self.machine.memory, path)
            card.init()
            volume = Fat32Volume(self.machine.memory, card)
            volume.mount()
        except OSError:
            return
        self.machine.storage = StorageEngine(
            self.machine.memory, Fat32Backend(volume), stream_sectors=True
        )
        self.machine.sd_card = card  # type: ignore[attr-defined]
        self.machine.sd_volume = volume  # type: ignore[attr-defined]

    def shutdown(self) -> None:
        trace = getattr(self.machine, "trace", None)
        if trace is not None:
            try:
                trace.close()
            except Exception:
                pass
