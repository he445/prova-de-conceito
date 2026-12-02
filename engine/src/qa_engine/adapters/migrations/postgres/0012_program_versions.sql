-- PostgreSQL (Cloud SQL): mesma migração de ../0012_program_versions.sql, com os tipos do PostgreSQL.
-- Versões do programa que abriram este banco (para saber de qual versão veio a atualização).
CREATE TABLE program_versions (
    version          TEXT PRIMARY KEY,
    first_opened_at  TEXT NOT NULL,
    last_opened_at   TEXT NOT NULL
);
