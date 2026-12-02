"""Conexão SQL portátil: SQLite (arquivo local) ou PostgreSQL (Cloud SQL).

O repositório escreve SQL puro com marcador ``?`` (ADR-0005). Esta camada esconde o
que muda entre os dois bancos (ADR-0034):

- o marcador de parâmetro (``?`` no SQLite, ``%s`` no PostgreSQL via pg8000);
- o tipo da linha (``sqlite3.Row`` ou :class:`Row`, ambas com acesso por índice e por
  nome e ``dict(linha)``);
- a execução de um arquivo de migração com vários comandos;
- reconexão quando o Cloud SQL derruba a conexão (manutenção, troca de primário).

As duas conexões ficam em modo de confirmação automática: o repositório abre e fecha
as transações com ``BEGIN``/``COMMIT`` explícitos.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import parse_qs, unquote, urlsplit

log = logging.getLogger("qa_engine.sql")

SQLITE = "sqlite"
POSTGRES = "postgresql"


class Cursor(Protocol):
    """O que o repositório usa de um cursor."""

    @property
    def rowcount(self) -> int:
        """Linhas afetadas pelo último comando."""
        ...

    def __iter__(self) -> Iterator[Any]:
        """As linhas que faltam."""
        ...

    def fetchone(self) -> Any:
        """Próxima linha ou ``None``."""
        ...

    def fetchall(self) -> list[Any]:
        """As linhas que faltam."""
        ...


class Database(Protocol):
    """Conexão única, compartilhada pelas threads da API sob o lock do repositório."""

    dialect: str

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Cursor:
        """Executa um comando com marcador ``?``."""
        ...

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        """Executa o mesmo comando para cada linha."""
        ...

    def run_script(self, script: str) -> None:
        """Executa um arquivo de migração inteiro numa transação."""
        ...

    def close(self) -> None:
        """Fecha a conexão."""
        ...


class Row(tuple[Any, ...]):
    """Linha do PostgreSQL usada como ``sqlite3.Row``: ``r[0]``, ``r["id"]``, ``dict(r)``."""

    _names: tuple[str, ...]

    def __new__(cls, values: Sequence[Any], names: tuple[str, ...]) -> Row:
        """Linha com os valores e os nomes das colunas."""
        row = super().__new__(cls, (_plain(v) for v in values))
        row._names = names
        return row

    def keys(self) -> tuple[str, ...]:
        """Nomes das colunas, na ordem da consulta."""
        return self._names

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, str):
            return tuple.__getitem__(self, self._names.index(key))
        return tuple.__getitem__(self, key)


def _plain(value: Any) -> Any:
    """``NUMERIC`` do PostgreSQL chega como ``Decimal``; o resto do motor espera número."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def statements(script: str) -> list[str]:
    """Comandos de um arquivo de migração (sem comentários de linha; ``;`` no fim de linha).

    As migrações são SQL simples (sem funções nem blocos), então separar por ``;`` no fim
    da linha basta e mantém os arquivos legíveis por qualquer linguagem.
    """
    out: list[str] = []
    current: list[str] = []
    for raw in script.splitlines():
        line = raw.split("--", 1)[0].rstrip()
        if not line.strip():
            continue
        current.append(line)
        if line.endswith(";"):
            out.append("\n".join(current).rstrip(";").strip())
            current = []
    if current:
        out.append("\n".join(current).strip())
    return [s for s in out if s]


class SqliteDatabase:
    """SQLite num arquivo, em WAL (um processo do motor por arquivo)."""

    dialect = SQLITE

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Cursor:
        """Executa um comando com marcador ``?``."""
        return self._conn.execute(sql, tuple(params))

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        """Executa o mesmo comando para cada linha."""
        self._conn.executemany(sql, rows)

    def run_script(self, script: str) -> None:
        """Executa um arquivo de migração inteiro numa transação."""
        self._conn.executescript("BEGIN;" + script + "\nCOMMIT;")

    def close(self) -> None:
        """Fecha a conexão."""
        self._conn.close()


@dataclass(frozen=True, slots=True)
class PostgresTarget:
    """Para onde conectar, lido de ``postgresql://usuário[:senha]@host[:porta]/banco``.

    ``?host=/cloudsql/PROJETO:REGIÃO:INSTÂNCIA`` usa o soquete Unix que o Cloud Run
    monta para a conexão nativa com o Cloud SQL. ``sslmode=require`` liga TLS na
    conexão por TCP.
    """

    user: str
    database: str
    password: str | None = None
    host: str | None = "localhost"
    port: int = 5432
    unix_socket: str | None = None
    ssl: bool = False

    @classmethod
    def parse(cls, url: str, password: str | None = None) -> PostgresTarget:
        """Lê a URL; a senha separada (Secret Manager) vale sobre a da URL.

        Raises:
            ValueError: URL que não é ``postgresql://`` ou sem usuário ou banco.
        """
        parts = urlsplit(url)
        if parts.scheme not in {"postgresql", "postgres"}:
            raise ValueError("a URL do banco precisa começar com postgresql://")
        query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
        user = unquote(parts.username or query.get("user", ""))
        database = unquote(parts.path.lstrip("/")) or query.get("dbname", "")
        if not user or not database:
            raise ValueError("a URL do banco precisa de usuário e nome do banco")
        socket_dir = query.get("host")
        unix_socket = None
        if socket_dir and socket_dir.startswith("/"):
            port = parts.port or 5432
            unix_socket = f"{socket_dir.rstrip('/')}/.s.PGSQL.{port}"
        return cls(
            user=user,
            database=database,
            password=password or (unquote(parts.password) if parts.password else None),
            host=None if unix_socket else (parts.hostname or "localhost"),
            port=parts.port or 5432,
            unix_socket=unix_socket,
            ssl=query.get("sslmode", "disable") in {"require", "verify-ca", "verify-full"},
        )

    def safe_url(self) -> str:
        """Para o log e a tela: sem a senha."""
        where = self.unix_socket or f"{self.host}:{self.port}"
        return f"postgresql://{self.user}@{where}/{self.database}"


_PLACEHOLDER = re.compile(r"\?")
_RECONNECTABLE = ("network error", "connection", "server closed", "broken pipe", "timed out")


def to_format_style(sql: str) -> str:
    """``?`` → ``%s`` (e ``%`` literal → ``%%``), o estilo de parâmetro do pg8000."""
    return _PLACEHOLDER.sub("%s", sql.replace("%", "%%"))


class _PgCursor:
    """Cursor já lido, com as linhas no formato :class:`Row`."""

    def __init__(self, rows: list[Row], rowcount: int) -> None:
        self._rows: Iterator[Row] = iter(rows)
        self._all = rows
        self.rowcount = rowcount

    def fetchone(self) -> Row | None:
        return next(self._rows, None)

    def fetchall(self) -> list[Row]:
        return list(self._rows)

    def __iter__(self) -> Iterator[Row]:
        return iter(self._rows)


class PostgresDatabase:
    """PostgreSQL (Cloud SQL) com pg8000, sem dependência nativa.

    Uma conexão, como no SQLite: o motor serializa o acesso com o lock do repositório e
    cada instância do Cloud Run tem a sua. Conexão perdida fora de transação é refeita
    uma vez, de forma transparente.
    """

    dialect = POSTGRES

    def __init__(self, target: PostgresTarget, timeout: float = 30.0) -> None:
        self.target = target
        self.timeout = timeout
        self._in_tx = False
        self._conn: Any = None
        self._connect()

    def _connect(self) -> None:
        import pg8000.dbapi

        kwargs: dict[str, Any] = {
            "user": self.target.user,
            "database": self.target.database,
            "password": self.target.password,
            "timeout": self.timeout,
            "application_name": "qa-digitalizacao",
        }
        if self.target.unix_socket:
            kwargs["unix_sock"] = self.target.unix_socket
        else:
            kwargs["host"] = self.target.host
            kwargs["port"] = self.target.port
            if self.target.ssl:
                import ssl

                kwargs["ssl_context"] = ssl.create_default_context()
        self._conn = pg8000.dbapi.connect(**kwargs)
        self._conn.autocommit = True

    def _run(self, sql: str, params: Sequence[Any], many: bool = False) -> Any:
        cursor = self._conn.cursor()
        if many:
            cursor.executemany(sql, params)
        else:
            cursor.execute(sql, tuple(params))
        return cursor

    def _with_retry(self, sql: str, params: Sequence[Any], many: bool = False) -> Any:
        command = sql.strip().split(None, 1)[0].upper() if sql.strip() else ""
        if command == "BEGIN":
            self._in_tx = True
        try:
            cursor = self._run(sql, params, many)
        except Exception as exc:
            reconnect = (
                not self._in_tx
                and command != "COMMIT"
                and any(word in str(exc).lower() for word in _RECONNECTABLE)
            )
            if not reconnect:
                if command in {"COMMIT", "ROLLBACK"}:
                    self._in_tx = False
                raise
            log.warning("conexão com o banco perdida; reconectando")
            self._connect()
            cursor = self._run(sql, params, many)
        if command in {"COMMIT", "ROLLBACK"}:
            self._in_tx = False
        return cursor

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Cursor:
        """Executa um comando com marcador ``?``."""
        cursor = self._with_retry(to_format_style(sql), params)
        rows: list[Row] = []
        if cursor.description:
            names = tuple(d[0] for d in cursor.description)
            rows = [Row(values, names) for values in cursor.fetchall()]
        return _PgCursor(rows, cursor.rowcount)

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        """Executa o mesmo comando para cada linha."""
        batch = [tuple(r) for r in rows]
        if batch:
            self._with_retry(to_format_style(sql), batch, many=True)

    def run_script(self, script: str) -> None:
        """Executa um arquivo de migração inteiro numa transação."""
        self.execute("BEGIN")
        try:
            for statement in statements(script):
                self._run(to_format_style(statement), ())
        except BaseException:
            self.execute("ROLLBACK")
            raise
        self.execute("COMMIT")

    def close(self) -> None:
        """Fecha a conexão."""
        try:
            self._conn.close()
        except Exception:
            log.debug("conexão com o banco já estava fechada")
