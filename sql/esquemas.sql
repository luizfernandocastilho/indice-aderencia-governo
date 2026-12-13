-- Esquemas do IAG (idempotente). Espera a variável psql :senha_leitor.

CREATE SCHEMA IF NOT EXISTS bronze;
COMMENT ON SCHEMA bronze IS 'Dados brutos da Câmara, como baixados';
CREATE SCHEMA IF NOT EXISTS prata;
COMMENT ON SCHEMA prata IS 'Dados limpos e tipados: votações, orientações, votos e dimensões';
CREATE SCHEMA IF NOT EXISTS ouro;
COMMENT ON SCHEMA ouro IS 'Base deputado × votação, pesos, parâmetros e índices';

-- Papel somente leitura para o painel.
SELECT format('CREATE ROLE iag_leitor LOGIN PASSWORD %L', :'senha_leitor')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'iag_leitor') \gexec
SELECT format('ALTER ROLE iag_leitor PASSWORD %L', :'senha_leitor') \gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO iag_leitor', current_database()) \gexec
GRANT USAGE ON SCHEMA ouro, prata TO iag_leitor;
GRANT SELECT ON ALL TABLES IN SCHEMA ouro, prata TO iag_leitor;
ALTER DEFAULT PRIVILEGES IN SCHEMA ouro GRANT SELECT ON TABLES TO iag_leitor;
ALTER DEFAULT PRIVILEGES IN SCHEMA prata GRANT SELECT ON TABLES TO iag_leitor;
