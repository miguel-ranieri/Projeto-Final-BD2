import sqlite3
from pathlib import Path
from datetime import date, timedelta
import numpy as np

PASTA = Path(__file__).resolve().parent
CAMINHO_BANCO = PASTA / "banco_cartao.db"
CAMINHO_SCHEMA = PASTA / "schema.sql"

DATA_REF = date(2026, 12, 1)
MESES = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
NOMES = [
    "Ana", "Bruno", "Carla", "Daniel", "Eduarda", "Felipe", "Gabriela", "Henrique",
    "Isabela", "João", "Karina", "Lucas", "Mariana", "Pedro", "Rafaela", "Tatiana",
]
SOBRENOMES = [
    "Silva", "Souza", "Oliveira", "Santos", "Pereira", "Lima", "Costa",
    "Ribeiro", "Almeida", "Carvalho", "Rocha", "Martins", "Gomes",
]


def sigmoide(x):
    return 1 / (1 + np.exp(-x))


def criar_banco(n_clientes=1500, seed=42):
    rng = np.random.default_rng(seed)
    clientes = []
    faturas = []
    chamados = []
    id_fatura = 1
    id_chamado = 1

    for id_cliente in range(1, n_clientes + 1):
        risco = rng.normal(0, 1)

        renda = round(float(np.clip(rng.lognormal(8.4, 0.5), 1500, 30000)), 2)
        limite = max(500.0, float(round(renda * 1.5, -2)))
        idade = int(np.clip(rng.normal(41, 12), 18, 80))
        cadastro = DATA_REF - timedelta(days=30 * int(rng.integers(7, 121)))
        nome = f"{rng.choice(NOMES)} {rng.choice(SOBRENOMES)}"

        for mes in MESES:
            uso = float(np.clip(rng.normal(0.45 - 0.12 * risco, 0.12), 0.02, 1.0))
            atrasou = rng.random() < sigmoide(-1.8 + 1.7 * risco)
            dias = int(rng.integers(1, 31)) if atrasou else 0
            faturas.append((id_fatura, id_cliente, mes, round(limite * uso, 2), dias))
            id_fatura += 1

        qtd = rng.poisson(0.5 + 1.3 * max(risco, 0))
        for _ in range(qtd):
            reclamou = rng.random() < sigmoide(-0.6 + 1.6 * risco)
            data_chamado = DATA_REF - timedelta(days=int(rng.integers(1, 181)))
            motivo = "Reclamação" if reclamou else "Dúvida"
            chamados.append((id_chamado, id_cliente, data_chamado.isoformat(), motivo))
            id_chamado += 1

        prob = sigmoide(-1.9 + 1.9 * risco + rng.normal(0, 0.4))
        cancelou = int(rng.random() < prob)
        clientes.append((id_cliente, nome, idade, renda, limite, cadastro.isoformat(), cancelou))

    if CAMINHO_BANCO.exists():
        CAMINHO_BANCO.unlink()

    conn = sqlite3.connect(CAMINHO_BANCO)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(CAMINHO_SCHEMA.read_text(encoding="utf-8"))
        conn.executemany("INSERT INTO clientes VALUES (?,?,?,?,?,?,?)", clientes)
        conn.executemany("INSERT INTO faturas VALUES (?,?,?,?,?)", faturas)
        conn.executemany("INSERT INTO chamados VALUES (?,?,?,?)", chamados)
        conn.commit()
    finally:
        conn.close()

    cancelados = sum(c[-1] for c in clientes)
    return cancelados / len(clientes)


if __name__ == "__main__":
    taxa = criar_banco()
    print(f"Banco criado em: {CAMINHO_BANCO}")
    print(f"Taxa de cancelamento: {taxa:.1%}")
