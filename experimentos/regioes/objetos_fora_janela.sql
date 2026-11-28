-- Quantos dos maiores objetos de cada região saem da janela usada no recorte (criar_regioes.sql).
-- Os maiores são os mesmos retirados em explicar_replicacao.py: maior lado do MBR, linhas e polígonos
-- juntos, polígonos já sem os limites administrativos (tabelas _mapa).
-- Só leitura. Uso: psql benchmark -f experimentos/regioes/objetos_fora_janela.sql

WITH janelas(regiao, janela) AS (VALUES
    ('es_sul',          ST_MakeEnvelope(-4578000, -2352000, -4530000, -2304000, 3857)),
    ('ms_campo_grande', ST_MakeEnvelope(-6090000, -2400000, -5850000, -2160000, 3857)),
    ('pr_centro',       ST_MakeEnvelope(-5904000, -3072000, -5520000, -2688000, 3857)),
    ('pr_curitiba',     ST_MakeEnvelope(-5568000, -3048000, -5376000, -2856000, 3857))
),
objetos AS (
              SELECT 'es_sul' AS regiao, geom FROM regioes.es_sul_line
    UNION ALL SELECT 'es_sul', geom FROM regioes.es_sul_polygon_mapa
    UNION ALL SELECT 'ms_campo_grande', geom FROM regioes.ms_campo_grande_line
    UNION ALL SELECT 'ms_campo_grande', geom FROM regioes.ms_campo_grande_polygon_mapa
    UNION ALL SELECT 'pr_centro', geom FROM regioes.pr_centro_line
    UNION ALL SELECT 'pr_centro', geom FROM regioes.pr_centro_polygon_mapa
    UNION ALL SELECT 'pr_curitiba', geom FROM regioes.pr_curitiba_line
    UNION ALL SELECT 'pr_curitiba', geom FROM regioes.pr_curitiba_polygon_mapa
),
medidos AS (
    SELECT o.regiao,
           greatest(ST_XMax(o.geom) - ST_XMin(o.geom), ST_YMax(o.geom) - ST_YMin(o.geom)) AS extensao,
           NOT ST_CoveredBy(o.geom, j.janela) AS sai,
           o.geom,
           row_number() OVER (PARTITION BY o.regiao
                              ORDER BY greatest(ST_XMax(o.geom) - ST_XMin(o.geom), ST_YMax(o.geom) - ST_YMin(o.geom)) DESC) AS posicao,
           count(*) OVER (PARTITION BY o.regiao) AS total
    FROM objetos o JOIN janelas j USING (regiao)
)
SELECT m.regiao,
       max(m.total) AS objetos,
       count(*) FILTER (WHERE m.sai) AS saem_da_janela,
       round(100.0 * count(*) FILTER (WHERE m.sai) / max(m.total), 2) AS pct_saem,
       -- 0,1% maiores
       count(*) FILTER (WHERE m.posicao <= greatest(1, round(m.total * 0.001))) AS maiores_01pct,
       count(*) FILTER (WHERE m.posicao <= greatest(1, round(m.total * 0.001)) AND m.sai) AS maiores_01pct_saem,
       -- 1% maiores
       count(*) FILTER (WHERE m.posicao <= greatest(1, round(m.total * 0.01))) AS maiores_1pct,
       count(*) FILTER (WHERE m.posicao <= greatest(1, round(m.total * 0.01)) AND m.sai) AS maiores_1pct_saem,
       -- tamanho da janela e da área ocupada pelos dados, em km (SRID 3857)
       round(((ST_XMax(j.janela) - ST_XMin(j.janela)) / 1000)::numeric) AS lado_janela_km,
       round((greatest(ST_XMax(ST_Extent(m.geom)) - ST_XMin(ST_Extent(m.geom)),
                       ST_YMax(ST_Extent(m.geom)) - ST_YMin(ST_Extent(m.geom))) / 1000)::numeric) AS lado_dados_km,
       round((max(m.extensao) / 1000)::numeric) AS maior_objeto_km
FROM medidos m JOIN janelas j USING (regiao)
GROUP BY m.regiao, j.janela
ORDER BY 1;
