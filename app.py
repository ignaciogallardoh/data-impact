"""
app.py — Observatorio DataImpact: Aporte Previsional Solidario de Vejez (APS)
Solo INTERFAZ (Streamlit). La lógica vive en /src:
    src/api_client.py      -> requests.get a datos.gob.cl
    src/data_processor.py  -> limpieza con Pandas/NumPy + columnas calculadas
    src/visualizations.py  -> gráficos Plotly y Seaborn
"""

import pandas as pd
import streamlit as st

from src.api_client import DATASET_URL, PERIODOS, cargar_respaldo, obtener_periodo
from src.data_processor import calcular_metricas, procesar, resumen_regional, serie_mensual
from src.visualizations import (grafico_boxplot, grafico_evolucion, grafico_heatmap,
                                grafico_top_comunas)

st.set_page_config(page_title="DataImpact · APS Vejez", page_icon="📊", layout="wide")


# ------------------------------------------------------------------
# 1. CARGA DE DATOS (API -> limpieza). Se cachea 12 h para no saturar la API.
# ------------------------------------------------------------------
@st.cache_data(ttl=60 * 60 * 12, show_spinner="Consultando datos.gob.cl…")
def cargar_historico():
    frames, fallidos = [], []
    # Partimos por el mes más reciente: si ése falla, la API está caída
    # y no tiene sentido esperar 12 timeouts más.
    for periodo in sorted(PERIODOS, reverse=True):
        try:
            frames.append(procesar(obtener_periodo(periodo), periodo))
        except Exception:  # noqa: BLE001 — un mes caído no debe botar la app
            fallidos.append(periodo)
            if not frames:
                break
    if not frames:  # API completamente caída -> respaldo local
        frames.append(procesar(cargar_respaldo(), "2026-01"))
        return pd.concat(frames, ignore_index=True), "respaldo", fallidos
    return pd.concat(frames, ignore_index=True), "api", fallidos


df_hist, fuente, fallidos = cargar_historico()


def pesos(valor):
    """Formato chileno: $263.000"""
    signo = "-" if valor < 0 else ""
    return f"{signo}${abs(valor):,.0f}".replace(",", ".")


def num(valor):
    return f"{valor:,.0f}".replace(",", ".")


# ------------------------------------------------------------------
# 2. ENCABEZADO
# ------------------------------------------------------------------
st.title("📊 Observatorio DataImpact — Aporte Previsional Solidario de Vejez")
st.caption("¿Dónde están las personas mayores que dependen del APS y cómo cambia su "
           "cobertura? Datos oficiales del IPS publicados en datos.gob.cl.")
if fuente == "respaldo":
    st.warning("La API de datos.gob.cl no respondió. Se muestran datos de respaldo (enero 2026).")
elif fallidos:
    st.info(f"Meses no disponibles en la API en este momento: {', '.join(fallidos)}")

# ------------------------------------------------------------------
# 3. FILTROS (barra lateral) — afectan a TODAS las pestañas
# ------------------------------------------------------------------
st.sidebar.header("🔎 Filtros")
periodos_disp = sorted(df_hist["periodo"].dt.strftime("%Y-%m").unique())
periodo_sel = st.sidebar.selectbox("Mes", periodos_disp, index=len(periodos_disp) - 1)

regiones = sorted(df_hist["region"].unique())
regiones_sel = st.sidebar.multiselect("Región", regiones, default=regiones)

min_benef = st.sidebar.slider("Mínimo de beneficiarios por comuna", 1, 1000, 1,
                              help="Excluye comunas muy pequeñas, donde un solo caso "
                                   "mueve mucho el promedio.")
st.sidebar.caption(f"Fuente: [datos.gob.cl]({DATASET_URL}) · IPS")

if not regiones_sel:
    st.warning("Selecciona al menos una región en la barra lateral.")
    st.stop()

fecha_sel = pd.to_datetime(periodo_sel, format="%Y-%m")
mask_hist = df_hist["region"].isin(regiones_sel) & (df_hist["beneficiarios"] >= min_benef)
df_mes_nac = df_hist[df_hist["periodo"] == fecha_sel]          # país completo
df_filtrado = df_hist[mask_hist & (df_hist["periodo"] == fecha_sel)]
anteriores = sorted(p for p in df_hist["periodo"].unique() if p < fecha_sel)
df_anterior = (df_hist[mask_hist & (df_hist["periodo"] == anteriores[-1])]
               if anteriores else None)

if df_filtrado.empty:
    st.warning("No hay comunas que cumplan los filtros. Baja el mínimo de beneficiarios.")
    st.stop()

m = calcular_metricas(df_filtrado, df_anterior, df_mes_nac)

# ------------------------------------------------------------------
# 4. METODOLOGÍA (expander)
# ------------------------------------------------------------------
with st.expander("📘 Metodología: de dónde vienen los datos y qué se hizo con ellos"):
    st.markdown(f"""
**Fuente.** Conjunto *Aporte Previsional Solidario (APS)* del Instituto de Previsión
Social, publicado en [datos.gob.cl]({DATASET_URL}). Se consume en vivo la API CKAN
`datastore_search`, un recurso por mes (enero 2025 – enero 2026).

**Qué mide.** El APS de Vejez es un complemento estatal que se suma a pensiones bajas.
Cada fila es una comuna con el número de beneficiarios (hombres / mujeres) y el monto
pagado en el mes, en miles de pesos.

**Limpieza aplicada (src/data_processor.py).**
1. `json_normalize` para aplanar `result.records`.
2. Se unifican nombres de columna que cambian entre meses.
3. Se elimina la fila *Total* nacional (no es una comuna).
4. Texto con formato chileno → número (`1.836` → 1836; `502,938` → 502,938) con `pd.to_numeric`.
5. Valores `-` → 0; se descartan comunas sin beneficiarios (evita dividir por cero).
6. Periodo convertido a fecha con `pd.to_datetime`.

**Columnas calculadas.** monto en pesos, **monto promedio por beneficiario**,
**% de mujeres**, promedio por sexo e **índice vs. promedio nacional** (100 = país).

**Limitaciones.** Son registros administrativos agregados por comuna; no permiten
identificar personas. Comunas con muy pocos casos tienen promedios inestables
(usa el filtro de mínimo de beneficiarios).
""")

# ------------------------------------------------------------------
# 5. PESTAÑAS
# ------------------------------------------------------------------
tab1, tab2, tab3 = st.tabs(["📈 Resumen Ejecutivo", "🔬 Análisis Detallado", "🗂️ Datos Crudos"])

# ---------- TAB 1: RESUMEN ----------
with tab1:
    st.subheader(f"Resumen · {periodo_sel} · {len(df_filtrado)} comunas")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Beneficiarios", num(m["beneficiarios"]),
              delta=None if m["var_mes_pct"] is None else f"{m['var_mes_pct']:.2f}% vs mes anterior")
    c2.metric("Monto pagado en el mes", f"${m['monto_total'] / 1e6:,.1f} MM".replace(",", "X").replace(".", ",").replace("X", "."))
    c3.metric("Monto promedio por persona", pesos(m["monto_promedio"]),
              delta=f"{m['var_vs_nacional_pct']:+.2f}% vs promedio nacional")
    c4.metric("Mujeres beneficiarias", f"{m['pct_mujeres']:.1f}%")

    izq, der = st.columns([1.1, 1])
    with izq:
        st.plotly_chart(grafico_top_comunas(df_filtrado), width="stretch")
    with der:
        serie = serie_mensual(df_hist[mask_hist])
        if len(serie) < 2:
            st.info("La evolución mensual necesita al menos dos meses de datos de la API.")
        else:
            st.plotly_chart(grafico_evolucion(serie), width="stretch")
            primero, ultimo = serie.iloc[0], serie.iloc[-1]
            caida = (ultimo["beneficiarios"] / primero["beneficiarios"] - 1) * 100
            st.markdown(
                f"Entre **{primero['periodo']:%m-%Y}** y **{ultimo['periodo']:%m-%Y}** los "
                f"beneficiarios de la selección variaron **{caida:.1f}%** "
                f"({num(primero['beneficiarios'])} → {num(ultimo['beneficiarios'])}).")

# ---------- TAB 2: ANÁLISIS ----------
with tab2:
    st.subheader("Análisis detallado (reacciona a los filtros)")
    top_comuna = df_filtrado.loc[df_filtrado["beneficiarios"].idxmax()]
    reg = resumen_regional(df_filtrado)
    a1, a2, a3 = st.columns(3)
    a1.metric("Comuna con más beneficiarios", top_comuna["comuna"],
              delta=f"{num(top_comuna['beneficiarios'])} personas", delta_color="off")
    a2.metric("Región con más beneficiarios", reg.iloc[0]["region"],
              delta=f"{reg.iloc[0]['beneficiarios'] / m['beneficiarios'] * 100:.1f}% de la selección",
              delta_color="off")
    # Brecha ponderada por número de beneficiarios de cada sexo
    prom_m = ((df_filtrado["promedio_mujeres"] * df_filtrado["benef_mujeres"]).sum()
              / df_filtrado["benef_mujeres"].sum())
    prom_h = ((df_filtrado["promedio_hombres"] * df_filtrado["benef_hombres"]).sum()
              / df_filtrado["benef_hombres"].sum())
    brecha = prom_m - prom_h
    a3.metric("Brecha promedio mujer − hombre", pesos(brecha), delta_color="off",
              delta="diferencia mensual por beneficiario")

    g1, g2 = st.columns([1.3, 1])
    with g1:
        st.pyplot(grafico_boxplot(df_filtrado))
    with g2:
        st.pyplot(grafico_heatmap(df_filtrado))

    st.markdown("**Ranking regional de la selección**")
    st.dataframe(
        reg.rename(columns={"region": "Región", "beneficiarios": "Beneficiarios",
                            "mujeres": "Mujeres", "monto": "Monto ($)", "comunas": "Comunas",
                            "monto_promedio": "Monto promedio ($)", "pct_mujeres": "% mujeres"}),
        hide_index=True, width="stretch",
        column_config={"Monto ($)": st.column_config.NumberColumn(format="$%d"),
                       "Monto promedio ($)": st.column_config.NumberColumn(format="$%d"),
                       "% mujeres": st.column_config.NumberColumn(format="%.1f%%")})

# ---------- TAB 3: DATOS ----------
with tab3:
    st.subheader("Datos limpios de la selección")
    st.dataframe(df_filtrado, hide_index=True, width="stretch")
    st.download_button(
        "⬇️ Descargar CSV",
        data=df_filtrado.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"aps_vejez_{periodo_sel}.csv",
        mime="text/csv",
    )
    st.caption(f"{len(df_filtrado)} filas · {df_filtrado.shape[1]} columnas · fuente: "
               f"{'API datos.gob.cl' if fuente == 'api' else 'respaldo local'}")
