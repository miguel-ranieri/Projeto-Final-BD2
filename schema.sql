CREATE TABLE clientes (
    id_cliente      INTEGER PRIMARY KEY,
    nome            TEXT    NOT NULL,
    idade           INTEGER NOT NULL CHECK (idade >= 18),
    renda_mensal    REAL    NOT NULL CHECK (renda_mensal > 0),
    limite_credito  REAL    NOT NULL CHECK (limite_credito > 0),
    data_cadastro   TEXT    NOT NULL,
    cancelou        INTEGER NOT NULL CHECK (cancelou IN (0, 1))
);

CREATE TABLE faturas (
    id_fatura       INTEGER PRIMARY KEY,
    id_cliente      INTEGER NOT NULL REFERENCES clientes (id_cliente),
    mes_referencia  TEXT    NOT NULL,
    valor           REAL    NOT NULL CHECK (valor >= 0),
    dias_atraso     INTEGER NOT NULL DEFAULT 0 CHECK (dias_atraso >= 0),
    UNIQUE (id_cliente, mes_referencia)
);

CREATE TABLE chamados (
    id_chamado  INTEGER PRIMARY KEY,
    id_cliente  INTEGER NOT NULL REFERENCES clientes (id_cliente),
    data        TEXT    NOT NULL,
    motivo      TEXT    NOT NULL CHECK (motivo IN ('Reclamação', 'Dúvida'))
);

CREATE TABLE predicoes (
    id_cliente         INTEGER PRIMARY KEY REFERENCES clientes (id_cliente),
    prob_cancelamento  REAL    NOT NULL CHECK (prob_cancelamento BETWEEN 0 AND 1),
    previsao           INTEGER NOT NULL CHECK (previsao IN (0, 1))
);

CREATE INDEX idx_faturas_cliente  ON faturas (id_cliente);
CREATE INDEX idx_chamados_cliente ON chamados (id_cliente);

CREATE VIEW vw_atributos_cliente AS
SELECT
    c.id_cliente,
    c.idade,
    c.renda_mensal,
    c.limite_credito,
    CAST((julianday('2026-12-01') - julianday(c.data_cadastro)) / 30 AS INTEGER) AS meses_relacionamento,
    COALESCE(f.faturas_atrasadas, 0) AS faturas_atrasadas,
    COALESCE(f.media_dias_atraso, 0) AS media_dias_atraso,
    COALESCE(f.valor_medio_fatura / c.limite_credito, 0) AS utilizacao_limite,
    COALESCE(ch.qtd_chamados, 0) AS qtd_chamados,
    COALESCE(ch.qtd_reclamacoes, 0) AS qtd_reclamacoes,
    c.cancelou
FROM clientes c
LEFT JOIN (
    SELECT id_cliente,
           SUM(CASE WHEN dias_atraso > 0 THEN 1 ELSE 0 END) AS faturas_atrasadas,
           AVG(dias_atraso) AS media_dias_atraso,
           AVG(valor) AS valor_medio_fatura
    FROM faturas
    GROUP BY id_cliente
) f ON f.id_cliente = c.id_cliente
LEFT JOIN (
    SELECT id_cliente,
           COUNT(*) AS qtd_chamados,
           SUM(CASE WHEN motivo = 'Reclamação' THEN 1 ELSE 0 END) AS qtd_reclamacoes
    FROM chamados
    GROUP BY id_cliente
) ch ON ch.id_cliente = c.id_cliente;
