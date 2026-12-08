import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_dados

DB = gerar_dados.CAMINHO_BANCO
TABELAS = ["clientes", "faturas", "chamados", "predicoes", "vw_atributos_cliente"]

st.set_page_config(page_title="Churn de Cartão", layout="wide")

if not DB.exists():
    gerar_dados.criar_banco()


def consultar(sql, params=()):
    with closing(sqlite3.connect(f"{DB.as_uri()}?mode=ro", uri=True)) as conn:
        return pd.read_sql(sql, conn, params=params)


@st.cache_data
def carregar_atributos():
    return consultar("SELECT * FROM vw_atributos_cliente")


def treinar(tamanho_teste, balancear):
    df = carregar_atributos()
    X = df.drop(columns=["id_cliente", "cancelou"])
    y = df["cancelou"]

    X_train, X_test, y_train, y_test, _, ids_test = train_test_split(
        X, y, df["id_cliente"], test_size=tamanho_teste, random_state=42, stratify=y
    )

    modelo = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced" if balancear else None, max_iter=1000),
    )
    modelo.fit(X_train, y_train)
    pred = modelo.predict(X_test)
    prob = modelo.predict_proba(X_test)[:, 1]

    with closing(sqlite3.connect(DB)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM predicoes")
        conn.executemany(
            "INSERT INTO predicoes VALUES (?,?,?)",
            [(int(i), float(p), int(r)) for i, p, r in zip(ids_test, prob, pred)],
        )
        conn.commit()

    return {
        "acuracia": accuracy_score(y_test, pred),
        "precisao": precision_score(y_test, pred, zero_division=0),
        "recall": recall_score(y_test, pred, zero_division=0),
        "y_test": y_test.to_numpy(),
        "pred": pred,
    }


st.title("Previsão de Cancelamento de Cartão")

aba_dados, aba_modelo, aba_prev = st.tabs(["Dados", "Modelo", "Previsões"])

with aba_dados:
    tabela = st.selectbox("Tabela", TABELAS, key="tabela")
    st.dataframe(consultar(f"SELECT * FROM {tabela} LIMIT 50"), width="stretch", hide_index=True)

with aba_modelo:
    col1, col2 = st.columns(2)
    tamanho_teste = col1.slider("Tamanho do teste (%)", 10, 50, 30, 5, key="teste") / 100
    balancear = col2.checkbox("Balancear classes", key="balancear")

    if st.button("Treinar", type="primary", key="treinar"):
        st.session_state["resultado"] = treinar(tamanho_teste, balancear)

    res = st.session_state.get("resultado")
    if res:
        m1, m2, m3 = st.columns(3)
        m1.metric("Acurácia", f"{res['acuracia']:.1%}")
        m2.metric("Precisão", f"{res['precisao']:.1%}")
        m3.metric("Recall", f"{res['recall']:.1%}")

        fig, ax = plt.subplots(figsize=(4.5, 3.8))
        ConfusionMatrixDisplay.from_predictions(
            res["y_test"], res["pred"], display_labels=["Ficou", "Cancelou"],
            cmap="Blues", ax=ax, colorbar=False,
        )
        ax.set_xlabel("Previsto")
        ax.set_ylabel("Real")
        st.pyplot(fig)

with aba_prev:
    total = int(consultar("SELECT COUNT(*) AS n FROM predicoes")["n"][0])
    if total == 0:
        st.info("Treine o modelo na aba Modelo.")
    else:
        st.write("**Clientes com maior risco**")
        st.dataframe(
            consultar(
                """SELECT p.id_cliente, c.nome,
       ROUND(p.prob_cancelamento * 100, 1) AS risco_pct,
       CASE p.previsao WHEN 1 THEN 'Cancelar' ELSE 'Ficar' END AS previsto,
       CASE c.cancelou WHEN 1 THEN 'Cancelou' ELSE 'Ficou' END AS resultado_real
FROM predicoes p
JOIN clientes c ON c.id_cliente = p.id_cliente
ORDER BY p.prob_cancelamento DESC
LIMIT 10"""
            ),
            width="stretch", hide_index=True,
        )

        st.write("**Cancelamento real por faixa de risco**")
        st.dataframe(
            consultar(
                """SELECT CASE WHEN p.prob_cancelamento >= 0.7 THEN '3. Alto (70% ou mais)'
            WHEN p.prob_cancelamento >= 0.3 THEN '2. Médio (30% a 70%)'
            ELSE '1. Baixo (menos de 30%)' END AS faixa_de_risco,
       COUNT(*) AS clientes,
       ROUND(100.0 * AVG(c.cancelou), 1) AS cancelaram_pct
FROM predicoes p
JOIN clientes c ON c.id_cliente = p.id_cliente
GROUP BY faixa_de_risco
ORDER BY faixa_de_risco DESC"""
            ),
            width="stretch", hide_index=True,
        )