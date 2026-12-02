"""Um motor por pasta de dados: trava de arquivo ``instance.lock`` em ``data_dir``.

O banco é SQLite: dois motores na mesma pasta de dados (duas instâncias do Cloud Run
num volume compartilhado, por exemplo) corromperiam o estado. No modo ``server`` o
motor trava a pasta ao subir; a restauração de cópia (``qa backup restore``) usa a mesma
trava para saber que o motor está parado.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import TracebackType
from typing import IO

LOCK_FILE = "instance.lock"


def _try_lock(handle: IO[str]) -> bool:
    try:
        if sys.platform == "win32":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


class InstanceLock:
    """Trava exclusiva da pasta de dados enquanto o motor está no ar."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / LOCK_FILE
        self._handle: IO[str] | None = None

    def acquire(self) -> bool:
        """Tenta travar; falso se outro motor já usa esta pasta."""
        handle = self.path.open("a+", encoding="utf-8")
        if not _try_lock(handle):
            handle.close()
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        """Solta a trava (também acontece sozinho quando o processo termina)."""
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    def __enter__(self) -> InstanceLock:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.release()
