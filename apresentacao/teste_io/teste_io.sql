-- Teste: os blocos lidos fora do shared_buffers vêm da RAM (cache do SO) ou do disco?
-- Uso na jatoba2:  psql -d benchmark -f teste_io.sql > saida_io.txt 2>&1
-- Mesma configuração de sessão das medições (8 workers) e o baseline de pr_centro da PP1.

\timing on
SET max_parallel_workers_per_gather = 8;
SET enable_partitionwise_join = on;
SET track_io_timing = on;   -- exige superusuário; registra o tempo gasto esperando E/S

SHOW shared_buffers;
SHOW track_io_timing;

-- Tamanho das tabelas e índices envolvidos (para comparar com a RAM)
SELECT c.relname, pg_size_pretty(pg_total_relation_size(c.oid)) AS tamanho_total
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'regioes' AND c.relname IN ('pr_centro_line', 'pr_centro_polygon_mapa');

-- 3 aquecimentos, como nas medições
SELECT COUNT(*) FROM regioes.pr_centro_line a JOIN regioes.pr_centro_polygon_mapa b ON ST_Intersects(a.geom, b.geom);
SELECT COUNT(*) FROM regioes.pr_centro_line a JOIN regioes.pr_centro_polygon_mapa b ON ST_Intersects(a.geom, b.geom);
SELECT COUNT(*) FROM regioes.pr_centro_line a JOIN regioes.pr_centro_polygon_mapa b ON ST_Intersects(a.geom, b.geom);

-- Plano com tempo de E/S. Procurar na saída as linhas "Buffers:" e "I/O Timings:"
-- (no PostgreSQL 16: "I/O Timings: shared read=X ms"; se a linha não aparecer, o tempo de E/S foi zero).
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM regioes.pr_centro_line a JOIN regioes.pr_centro_polygon_mapa b ON ST_Intersects(a.geom, b.geom);
