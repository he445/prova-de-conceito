-- PostgreSQL (Cloud SQL): mesma migração de ../0016_box_lock_store.sql, com os tipos do PostgreSQL.
-- Trava por caixa no banco central (ADR-0034): com PostgreSQL, todas as instâncias do
-- motor veem a mesma tabela, sem pasta compartilhada. Uma linha por caixa travada, com a
-- trava no formato de box-lock (JSON). Criar usa a chave primária como criação exclusiva.
CREATE TABLE box_lock_store (
    box           TEXT PRIMARY KEY,
    lock_json     TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
