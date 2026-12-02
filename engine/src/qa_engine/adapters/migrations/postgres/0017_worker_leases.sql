-- PostgreSQL (Cloud SQL): mesma migração de ../0017_worker_leases.sql, com os tipos do PostgreSQL.
-- Trabalho de fundo com várias instâncias (ADR-0034): cada lote e cada operação em lote
-- guardam qual processo do motor cuida deles e o último sinal de vida. Sem sinal há mais
-- de três minutos (a instância parou ou caiu), outra instância retoma a análise do lote
-- ou marca a operação como interrompida. station_id: a estação escolhida ao abrir o lote,
-- para retomar a análise com ela.
ALTER TABLE batches ADD COLUMN worker TEXT;
ALTER TABLE batches ADD COLUMN heartbeat_at TEXT;
ALTER TABLE batches ADD COLUMN station_id TEXT;
ALTER TABLE operations ADD COLUMN worker TEXT;
ALTER TABLE operations ADD COLUMN heartbeat_at TEXT;
CREATE INDEX batches_open ON batches(status, heartbeat_at);
