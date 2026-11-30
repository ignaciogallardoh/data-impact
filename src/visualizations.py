"""
visualizations.py
-----------------
Capa de GRÁFICOS. Cada función recibe un DataFrame (ya filtrado en app.py)
y devuelve una figura. Así los gráficos reaccionan a los filtros.
  - Plotly  -> gráficos interactivos (pestaña Resumen)
  - Seaborn -> gráficos estadísticos (pestaña Análisis Detallado)
"""

import matplotlib

matplotlib.use("Agg")  # backend sin pantalla (necesario en Streamlit Cloud)
import matplotlib.pyplot as plt
import plotly.express as px
import seaborn as sns

AZUL = "#1f5fa8"
sns.set_theme(style="whitegrid")


# ---------------------------- PLOTLY ----------------------------
def grafico_top_comunas(df, n=15):
    """Barras horizontales: comunas con más beneficiarios (interactivo)."""
    top = df.nlargest(n, "beneficiarios").sort_values("beneficiarios")
    fig = px.bar(
        top, x="beneficiarios", y="comuna", orientation="h",
        color="monto_promedio", color_continuous_scale="Blues",
        hover_data={"region": True, "pct_mujeres": ":.1f", "monto_promedio": ":,.0f"},
        labels={"beneficiarios": "Beneficiarios", "comuna": "",
                "monto_promedio": "Monto promedio ($)", "pct_mujeres": "% mujeres"},
        title=f"Top {n} comunas con más beneficiarios APS Vejez",
    )
    fig.update_layout(height=520, margin=dict(l=10, r=10, t=60, b=10))
    return fig


def grafico_evolucion(serie):
    """Línea: evolución mensual de beneficiarios (interactivo)."""
    fig = px.line(
        serie, x="periodo", y="beneficiarios", markers=True,
        labels={"periodo": "Mes", "beneficiarios": "Beneficiarios"},
        title="Evolución mensual de beneficiarios (selección actual)",
    )
    fig.update_traces(line_color=AZUL)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=60, b=10))
    return fig


# ---------------------------- SEABORN ----------------------------
def grafico_boxplot(df):
    """Boxplot: distribución del monto promedio por comuna, agrupado por región."""
    orden = (df.groupby("region")["monto_promedio"].median()
             .sort_values(ascending=False).index)
    alto = max(4, 0.45 * len(orden) + 1.5)
    fig, ax = plt.subplots(figsize=(9, alto))
    sns.boxplot(data=df, y="region", x="monto_promedio", order=orden,
                color="#9ecae1", fliersize=3, ax=ax)
    ax.axvline(df["monto_total_pesos"].sum() / df["beneficiarios"].sum(),
               color="#d62728", ls="--", lw=1.2, label="Promedio de la selección")
    ax.set_xlabel("Monto promedio mensual por beneficiario ($)")
    ax.set_ylabel("")
    ax.set_title("Distribución del monto promedio por comuna, según región")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: f"${v:,.0f}".replace(",", ".")))
    ax.legend(loc="lower right")
    fig.tight_layout()
    return fig


def grafico_heatmap(df):
    """Heatmap: correlación entre las variables numéricas de la selección."""
    cols = {"beneficiarios": "Beneficiarios", "pct_mujeres": "% mujeres",
            "monto_promedio": "Monto prom.", "promedio_hombres": "Prom. hombres",
            "promedio_mujeres": "Prom. mujeres"}
    corr = df[list(cols)].rename(columns=cols).corr()
    fig, ax = plt.subplots(figsize=(6.5, 5))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1,
                square=True, cbar_kws={"shrink": .8}, ax=ax)
    ax.set_title("Correlación entre indicadores comunales")
    fig.tight_layout()
    return fig
