# 📊 DataImpact — Observatorio del Aporte Previsional Solidario de Vejez

App en **Streamlit** que consume en vivo la API pública de **datos.gob.cl** (Instituto de
Previsión Social) y muestra, por comuna y región, cuántas personas mayores reciben el
**Aporte Previsional Solidario de Vejez (APS)**, cuánto reciben y cómo cambia la cobertura
mes a mes (enero 2025 – enero 2026).

> Solemne 3 · Taller de Programación II · Universidad San Sebastián

**App en la nube:** https://dataimpact-aps-vejez.streamlit.app

## ¿A quién ayuda?
- **Municipios / oficinas de adulto mayor:** saber cuántos vecinos dependen del APS y priorizar operativos.
- **Seremi de Desarrollo Social e IPS:** detectar comunas donde la cobertura cae más rápido.
- **Ciudadanía y prensa:** comparar su comuna con el promedio nacional.

## Estructura
```
data_impact/
├── app.py                  # Solo la interfaz (Streamlit): filtros, pestañas, métricas
├── requirements.txt
├── README.md
├── .gitignore
├── .streamlit/config.toml  # Tema visual
├── data/
│   └── respaldo_aps_vejez_2026-01.csv   # Solo se usa si la API no responde
└── src/
    ├── __init__.py
    ├── api_client.py       # requests.get a la API CKAN de datos.gob.cl
    ├── data_processor.py   # Limpieza Pandas/NumPy + columnas calculadas
    └── visualizations.py   # Gráficos Plotly (interactivos) y Seaborn (estadísticos)
```

## API utilizada
- Dataset: https://datos.gob.cl/dataset/159d52dd-17e5-4d3d-8f18-b229c198797b
- Endpoint: `https://datos.gob.cl/api/3/action/datastore_search?resource_id=<id>&limit=1000`
- Un `resource_id` por mes (ver `PERIODOS` en `src/api_client.py`).

## Limpieza (src/data_processor.py)
1. `json_normalize(data["result"]["records"])` para aplanar el JSON.
2. Unificación de nombres de columna (cambian entre meses: `Monto Hombre` / `Monto m$ Hombre`).
3. Eliminación de la fila `Total` nacional.
4. Texto con formato chileno → número con `pd.to_numeric` (`1.836` → 1836, `502,938` → 502.938).
5. `-` → 0 y eliminación de comunas sin beneficiarios.
6. Periodo → fecha con `pd.to_datetime`.
7. Columnas calculadas: `monto_promedio`, `pct_mujeres`, `promedio_hombres`, `promedio_mujeres`, `indice_vs_nacional`.

## Correr en local
```bash
python -m venv venv
venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Desplegar en Streamlit Community Cloud
1. Subir esta carpeta a un repositorio **público** de GitHub (este: https://github.com/ignaciogallardoh/data-impact).
2. Entrar a https://share.streamlit.io → **New app** → repositorio, rama `main`, archivo `app.py`.
3. **Deploy**. App publicada en https://dataimpact-aps-vejez.streamlit.app

## Equipo
Ignacio Gallardo · Yeser Maluquish · Alonso Álvarez · Nicolás Rodríguez
