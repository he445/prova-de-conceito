"""Log sem conteúdo de documento (LGPD): na saída padrão (texto ou JSON) ou em arquivo.

O log grava contagens, tempos, identificadores e erros. Nunca imagem nem texto
lido de página; caminhos absolutos do servidor são mascarados. No Google Cloud
(Cloud Run ou Compute Engine), a saída em JSON vira entrada estruturada do Cloud
Logging, com a severidade de cada linha.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import re
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

LOG_FILE = "qa.log"
MAX_BYTES = 5 * 1024 * 1024
BACKUPS = 10
_SEGMENT = r"[^\\/:*?\"<>|\r\n]*[^\\/:*?\"<>|\s]"  # pasta: pode ter espaço, não no fim
_LAST = r"[^\\/:*?\"<>|\s]*"
_ABSOLUTE = re.compile(
    # Windows: C:\..., \\?\C:\..., \\servidor\pasta\... Pastas podem ter espaço; o último
    # trecho (arquivo) termina no primeiro espaço. Mascarar demais é seguro; de menos, não.
    rf"(?:\\\\\?\\(?:UNC\\)?|[A-Za-z]:\\|\\\\)(?:{_SEGMENT}\\)*{_LAST}"
    r"|(?<![\w.])/(?:home|Users|mnt|media|srv|root|tmp)/[^\s'\"<>|]+"  # /home/..., /Users/...
)


def mask_paths(text: str) -> str:
    """Troca caminhos absolutos por ``<caminho>``: nome de usuário e de pasta não vão ao log."""
    return _ABSOLUTE.sub("<caminho>", text)


class MaskingFormatter(logging.Formatter):
    """Formatter que mascara caminhos absolutos na mensagem e na pilha."""

    def format(self, record: logging.LogRecord) -> str:
        """Linha do log, já sem caminhos absolutos."""
        return mask_paths(super().format(record))


class CloudLoggingFormatter(logging.Formatter):
    """Uma linha JSON por registro, no formato que o Cloud Logging lê da saída padrão.

    ``severity`` e ``message`` são os campos especiais do agente de log do Google Cloud;
    a pilha vai junto da mensagem para o Error Reporting agrupar o erro.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Registro em JSON, já sem caminhos absolutos."""
        message = record.getMessage()
        if record.exc_info:
            message += "\n" + self.formatException(record.exc_info)
        entry = {
            "severity": record.levelname,
            "message": mask_paths(message),
            "logger": record.name,
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
        }
        return json.dumps(entry, ensure_ascii=False)


def setup_stdout_logging(level: str = "info", json_format: bool = False) -> None:
    """Liga o log na saída padrão (servidor e contêiner): texto ou JSON (Cloud Logging)."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        CloudLoggingFormatter()
        if json_format
        else MaskingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())


def setup_file_logging(folder: Path, level: str = "info") -> Path:
    """Liga o log em ``<folder>/qa.log``, com 10 arquivos de 5 MB.

    Returns:
        O caminho do arquivo de log.
    """
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / LOG_FILE
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8"
    )
    handler.setFormatter(MaskingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.handlers = [
        h for h in root.handlers if not isinstance(h, logging.handlers.RotatingFileHandler)
    ]
    root.addHandler(handler)
    root.setLevel(level.upper())
    return path


def write_crash(folder: Path, error: BaseException, version: str) -> Path:
    """Grava o arquivo de queda da abertura do programa e devolve o caminho."""
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(tz=UTC)
    path = folder / f"crash-{now:%Y%m%d-%H%M%S}.txt"
    stack = "".join(traceback.format_exception(error))
    path.write_text(f"QA {version} · {now.isoformat()}\n\n{mask_paths(stack)}", encoding="utf-8")
    return path
