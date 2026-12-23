-- Carrega DataFrames registrados em memória (docs_df, chunks_df) nas tabelas.
INSERT INTO documents
SELECT arxiv_id, title, authors, published, primary_category, summary, n_chars
FROM docs_df;

INSERT INTO chunks
SELECT chunk_id, arxiv_id, chunk_index, text, char_start, char_end, token_count
FROM chunks_df;
