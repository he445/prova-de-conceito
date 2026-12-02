-- PostgreSQL (Cloud SQL): mesma migração de ../0015_box_lock_reviewer.sql, com os tipos do PostgreSQL.
-- Web app: vários conferentes usam o mesmo motor, então cada caixa travada guarda quem a
-- travou (no programa desktop era sempre o usuário do Windows). NULL = quem abriu não
-- informou o nome; vale o revisor padrão do motor.
ALTER TABLE box_locks ADD COLUMN reviewer TEXT;
