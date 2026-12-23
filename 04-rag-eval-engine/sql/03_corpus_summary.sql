-- Resumo analítico do corpus por categoria primária.
SELECT
    d.primary_category,
    COUNT(DISTINCT d.arxiv_id)           AS n_documents,
    COUNT(c.chunk_id)                    AS n_chunks,
    ROUND(AVG(c.token_count), 1)         AS avg_tokens_per_chunk,
    ROUND(COUNT(c.chunk_id) * 1.0 / COUNT(DISTINCT d.arxiv_id), 2) AS chunks_per_doc,
    MIN(d.published)                     AS first_published,
    MAX(d.published)                     AS last_published
FROM documents d
JOIN chunks c USING (arxiv_id)
GROUP BY d.primary_category
ORDER BY n_documents DESC, d.primary_category
