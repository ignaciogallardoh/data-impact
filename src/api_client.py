"""
api_client.py
-------------
Capa de ACCESO A DATOS. Su única responsabilidad es conversar con la API
pública de datos.gob.cl (plataforma CKAN) y devolver el JSON crudo.
Aquí vive el requests.get; no se limpia ni se grafica nada.

Dataset: "Aporte Previsional Solidario (APS)" — Instituto de Previsión Social (IPS).
Cada mes es un "recurso" distinto con su propio resource_id.
"""

import json
from pathlib import Path

import pandas as pd
import requests

# Endpoint DataStore de CKAN (devuelve {"result": {"records": [...]}})
BASE_URL = "https://datos.gob.cl/api/3/action/datastore_search"

# Página del dataset (para citar la fuente en la app y en el informe)
DATASET_URL = "https://datos.gob.cl/dataset/159d52dd-17e5-4d3d-8f18-b229c198797b"

# Un resource_id por mes publicado (APS Vejez, por comuna)
PERIODOS = {
    "2025-01": "0aa8fb24-3924-4291-bd4b-c33dcf91aa7a",
    "2025-02": "098bb5c0-26db-463d-827a-e418bb4e5881",
    "2025-03": "7681b246-75e9-4845-b119-3f06f0f248c5",
    "2025-04": "5fe43b17-42ba-4ac1-b967-7da5e4e57bc6",
    "2025-05": "c7cdc93e-dd4a-484e-a3f1-a21fd0078295",
    "2025-06": "6bd7efb3-9962-498d-afe2-9951f384e11f",
    "2025-07": "9798f7af-7808-4c41-9206-e34edd96f060",
    "2025-08": "03ae3c0b-616b-4efa-8206-8344675cbb3d",
    "2025-09": "a352d23a-bc64-419e-9a84-3b4bb08aa99e",
    "2025-10": "f65c7a89-24c8-4de7-95c1-97941a98ce6e",
    "2025-11": "5d572da7-97d3-439d-b064-77a6acde1365",
    "2025-12": "63e30f42-356b-4bd7-9092-13bba6eed284",
    "2026-01": "ba1f304c-3547-4627-8e40-1481d88d3749",
}

# Respaldo local (solo se usa si la API no responde)
RESPALDO = Path(__file__).resolve().parent.parent / "data" / "respaldo_aps_vejez_2026-01.csv"


def construir_url(resource_id, limite=1000):
    """Arma la URL del DataStore. limit=1000 alcanza para las 346 comunas + fila Total."""
    return f"{BASE_URL}?resource_id={resource_id}&limit={limite}"


def obtener_datos(url):
    """Hace el GET a la API y devuelve el JSON como diccionario de Python."""
    response = requests.get(url, timeout=30)
    response.raise_for_status()  # si la API responde 4xx/5xx, lanzamos error
    return json.loads(response.text)


def obtener_periodo(periodo):
    """Descarga un mes específico (ej. '2026-01') desde la API."""
    resource_id = PERIODOS[periodo]
    data = obtener_datos(construir_url(resource_id))
    if not data.get("success"):
        raise ValueError(f"La API respondió success=False para {periodo}")
    return data


def cargar_respaldo():
    """
    Lee el CSV de respaldo y lo envuelve con la MISMA forma que el JSON de la API,
    así data_processor.procesar() funciona igual en ambos casos.
    """
    df = pd.read_csv(RESPALDO, sep=";", dtype=str, keep_default_na=False)
    return {"success": True, "result": {"records": df.to_dict(orient="records")}}
