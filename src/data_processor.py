"""
data_processor.py
-----------------
Capa de LIMPIEZA y TRANSFORMACIÓN (Pandas + NumPy).

Problemas reales que trae el JSON de la API y cómo se resuelven:
  1. Todos los números vienen como TEXTO con formato chileno:
     "1.836" = 1836 (punto de miles) y "502,938" = 502.938 (coma decimal).
  2. Algunos meses traen "-" en vez de 0 (ej. julio 2025).
  3. Los nombres de columna cambian según el mes
     ("Monto Hombre" vs "Monto m$ Hombre", "No" vs "Total No").
  4. La última fila es un "Total" nacional que no es una comuna.
  5. Hay comunas con 0 beneficiarios (dividir por 0 daría infinito).
"""

import numpy as np
import pandas as pd
from pandas import json_normalize

# Nombres oficiales de las 16 regiones (el JSON solo trae el código)
REGIONES = {
    1: "Tarapacá", 2: "Antofagasta", 3: "Atacama", 4: "Coquimbo",
    5: "Valparaíso", 6: "O'Higgins", 7: "Maule", 8: "Biobío",
    9: "La Araucanía", 10: "Los Lagos", 11: "Aysén", 12: "Magallanes",
    13: "Metropolitana", 14: "Los Ríos", 15: "Arica y Parinacota", 16: "Ñuble",
}

# Estandarizamos los nombres que cambian entre meses
RENOMBRAR = {
    "Region": "region_cod",
    "Codigo": "codigo_comuna",
    "Comuna": "comuna",
    "No Hombre": "benef_hombres",
    "No Mujer": "benef_mujeres",
    "Monto Hombre": "monto_hombres_mil",
    "Monto m$ Hombre": "monto_hombres_mil",
    "Monto Mujer": "monto_mujeres_mil",
    "Monto m$ Mujer": "monto_mujeres_mil",
    "No": "beneficiarios",
    "Total No": "beneficiarios",
    "Monto": "monto_total_mil",
    "Total Mto. m$": "monto_total_mil",
}

COLUMNAS_NUMERICAS = [
    "benef_hombres", "monto_hombres_mil", "benef_mujeres",
    "monto_mujeres_mil", "beneficiarios", "monto_total_mil",
]


def texto_a_numero(serie):
    """'1.157.318' -> 1157318.0 ; '502,938' -> 502.938 ; '-' -> NaN"""
    limpio = (
        serie.astype(str)
        .str.strip()
        .str.replace(".", "", regex=False)   # quitamos punto de miles
        .str.replace(",", ".", regex=False)  # coma decimal -> punto
        .replace({"-": np.nan, "": np.nan, "nan": np.nan})
    )
    return pd.to_numeric(limpio, errors="coerce")


def procesar(data_json, periodo="2026-01"):
    """Recibe el JSON crudo de la API y devuelve un DataFrame limpio por comuna."""
    # 1) Aplanamos por si hay anidamiento
    df = json_normalize(data_json["result"]["records"])

    # 2) Columnas estándar y fuera la columna técnica _id
    df = df.rename(columns=RENOMBRAR).drop(columns=["_id"], errors="ignore")

    # 3) Fila "Total": no tiene código de comuna -> la eliminamos
    df["codigo_comuna"] = df["codigo_comuna"].replace("", np.nan)
    df = df.dropna(subset=["codigo_comuna", "comuna"])

    # 4) Texto -> número
    for col in COLUMNAS_NUMERICAS:
        df[col] = texto_a_numero(df[col])
    df["region_cod"] = pd.to_numeric(df["region_cod"], errors="coerce").astype("Int64")

    # 5) Nulos: "-" significa "sin beneficiarios" -> 0. Luego descartamos
    #    filas que sigan sin región o sin total (datos inservibles).
    df[COLUMNAS_NUMERICAS] = df[COLUMNAS_NUMERICAS].fillna(0)
    df = df.dropna(subset=["region_cod"])

    # 6) Comunas sin beneficiarios no aportan al análisis y romperían los promedios
    df = df[df["beneficiarios"] > 0].copy()

    # 7) Fecha del periodo (texto -> datetime)
    df["periodo"] = pd.to_datetime(periodo, format="%Y-%m")

    # 8) Columnas descriptivas
    df["region"] = df["region_cod"].map(REGIONES)
    df["comuna"] = df["comuna"].str.title()

    # 9) COLUMNAS CALCULADAS
    df["monto_total_pesos"] = df["monto_total_mil"] * 1000
    df["monto_promedio"] = df["monto_total_pesos"] / df["beneficiarios"]
    df["pct_mujeres"] = df["benef_mujeres"] / df["beneficiarios"] * 100
    # Promedio por sexo; np.where evita dividir por 0
    df["promedio_hombres"] = np.where(
        df["benef_hombres"] > 0,
        df["monto_hombres_mil"] * 1000 / df["benef_hombres"].replace(0, np.nan), np.nan)
    df["promedio_mujeres"] = np.where(
        df["benef_mujeres"] > 0,
        df["monto_mujeres_mil"] * 1000 / df["benef_mujeres"].replace(0, np.nan), np.nan)
    # Índice: 100 = promedio nacional del mes; >100 la comuna recibe más que el país
    promedio_nacional = df["monto_total_pesos"].sum() / df["beneficiarios"].sum()
    df["indice_vs_nacional"] = df["monto_promedio"] / promedio_nacional * 100

    df[["benef_hombres", "benef_mujeres", "beneficiarios"]] = (
        df[["benef_hombres", "benef_mujeres", "beneficiarios"]].astype(int))

    columnas = [
        "periodo", "region_cod", "region", "codigo_comuna", "comuna",
        "benef_hombres", "benef_mujeres", "beneficiarios", "pct_mujeres",
        "monto_total_pesos", "monto_promedio", "promedio_hombres",
        "promedio_mujeres", "indice_vs_nacional",
    ]
    return df[columnas].reset_index(drop=True)


def serie_mensual(df_historico):
    """Agrupa el histórico por mes: total de beneficiarios y monto promedio."""
    serie = (
        df_historico.groupby("periodo", as_index=False)
        .agg(beneficiarios=("beneficiarios", "sum"), monto=("monto_total_pesos", "sum"))
    )
    serie["monto_promedio"] = serie["monto"] / serie["beneficiarios"]
    serie["var_mensual_pct"] = serie["beneficiarios"].pct_change() * 100
    return serie


def resumen_regional(df):
    """Tabla por región para el ranking y el informe."""
    reg = (
        df.groupby("region", as_index=False)
        .agg(beneficiarios=("beneficiarios", "sum"),
             mujeres=("benef_mujeres", "sum"),
             monto=("monto_total_pesos", "sum"),
             comunas=("comuna", "count"))
    )
    reg["monto_promedio"] = reg["monto"] / reg["beneficiarios"]
    reg["pct_mujeres"] = reg["mujeres"] / reg["beneficiarios"] * 100
    return reg.sort_values("beneficiarios", ascending=False)


def calcular_metricas(df_actual, df_anterior=None, df_nacional=None):
    """
    Métricas de impacto (no solo sumas):
      - beneficiarios y su variación % vs el mes anterior
      - monto mensual total
      - monto promedio y su variación % respecto al promedio nacional
      - % de mujeres beneficiarias
    """
    benef = int(df_actual["beneficiarios"].sum())
    monto = float(df_actual["monto_total_pesos"].sum())
    promedio = monto / benef if benef else 0.0
    pct_mujeres = df_actual["benef_mujeres"].sum() / benef * 100 if benef else 0.0

    var_mes = None
    if df_anterior is not None and len(df_anterior):
        # Comparamos SOLO las mismas comunas para que la variación sea justa
        comunes = df_anterior[df_anterior["codigo_comuna"].isin(df_actual["codigo_comuna"])]
        base = comunes["beneficiarios"].sum()
        var_mes = (benef / base - 1) * 100 if base else None

    var_vs_nacional = None
    if df_nacional is not None and len(df_nacional):
        prom_nac = df_nacional["monto_total_pesos"].sum() / df_nacional["beneficiarios"].sum()
        var_vs_nacional = (promedio / prom_nac - 1) * 100

    return {
        "beneficiarios": benef,
        "monto_total": monto,
        "monto_promedio": promedio,
        "pct_mujeres": pct_mujeres,
        "var_mes_pct": var_mes,
        "var_vs_nacional_pct": var_vs_nacional,
    }
