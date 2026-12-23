-- Esquema do índice: documentos (papers arXiv) e chunks (trechos com offsets).
CREATE OR REPLACE TABLE documents (
    arxiv_id         VARCHAR PRIMARY KEY,
    title            VARCHAR NOT NULL,
    authors          VARCHAR,
    published        VARCHAR,
    primary_category VARCHAR,
    summary          VARCHAR NOT NULL,
    n_chars          INTEGER
);

CREATE OR REPLACE TABLE chunks (
    chunk_id    VARCHAR PRIMARY KEY,
    arxiv_id    VARCHAR NOT NULL,
    chunk_index INTEGER NOT NULL,
    text        VARCHAR NOT NULL,
    char_start  INTEGER NOT NULL,
    char_end    INTEGER NOT NULL,
    token_count INTEGER NOT NULL
);
