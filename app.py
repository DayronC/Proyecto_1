"""
app.py
Aplicación Flask principal:
- Sirve la página principal
- Recibe uploads CSV
- Procesa CSV con pandas
- Genera gráficos con Matplotlib (PNG en memoria) y construye JSON utilizable por Chart.js
"""

import os
import uuid
import io
import base64
from datetime import datetime
from werkzeug.utils import secure_filename

from flask import Flask, render_template, request, jsonify, send_from_directory, abort

import pandas as pd
import numpy as np
import matplotlib
# Evita usar backend interactivo (útil en servidores).
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Configuración básica
UPLOAD_FOLDER = "uploads"  # carpeta temporal para subir archivos
ALLOWED_EXTENSIONS = {'csv'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB como ejemplo

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH
# Crear carpeta uploads si no existe
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    """Verifica extensión permitida."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def _limit_points(labels, values, max_points=50):
    """
    Limita la cantidad de puntos para gráficos cuando el CSV tiene muchas filas.
    Toma los primeros max_points elementos.
    """
    if len(labels) > max_points:
        labels = labels[:max_points]
        values = values[:max_points]
    return labels, values


def _fig_to_base64(plt_figure):
    """
    Convierte la figura de matplotlib a una imagen PNG codificada en base64 para enviarla al frontend.
    Se devuelve una cadena con prefijo data:image/png;base64,...
    """
    buf = io.BytesIO()
    plt_figure.savefig(buf, format='png', bbox_inches='tight')
    buf.seek(0)
    b64 = base64.b64encode(buf.read()).decode('utf-8')
    buf.close()
    plt.close(plt_figure)
    return f"data:image/png;base64,{b64}"


def process_csv_for_charts(filepath):
    """
    Lee el CSV y devuelve:
    - imágenes PNG (base64) generadas con Matplotlib (bar y line)
    - datos serializables para Chart.js
    Estrategia:
      - si hay columna categórica + columna numérica -> barras por categoría
      - si sólo hay columnas numéricas -> barras/lineas por índice y muestras
      - selecciona hasta 50 puntos para evitar gráficas ilegibles
    """
    # Leer CSV (intenta inferir separador)
    try:
        df = pd.read_csv(filepath)
    except Exception as e:
        # Intento adicional con separador punto y coma
        try:
            df = pd.read_csv(filepath, sep=';')
        except Exception as e2:
            raise ValueError(f"Error al leer CSV: {e}; {e2}")

    if df.empty:
        raise ValueError("El CSV está vacío.")

    # Normalizar columnas (convertir nombres a strings)
    df.columns = [str(c) for c in df.columns]

    # Encontrar columnas numéricas
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    non_numeric_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()

    # Datos para Chart.js
    chartjs_data = {}

    # --- Preparación para gráfico de barras ---
    bar_labels = []
    bar_values = []
    bar_title = ""

    if non_numeric_cols and numeric_cols:
        # Caso ideal: categoría + valor numérico -> agrupar
        cat_col = non_numeric_cols[0]
        num_col = numeric_cols[0]
        grouped = df.groupby(cat_col)[num_col].sum().reset_index()
        bar_labels = grouped[cat_col].astype(str).tolist()
        bar_values = grouped[num_col].fillna(0).astype(float).tolist()
        bar_title = f"{num_col} por {cat_col}"
    elif numeric_cols:
        # Sólo numéricos: usar índice como labels y primera columna numérica como valores
        num_col = numeric_cols[0]
        bar_labels = df.index.astype(str).tolist()
        bar_values = df[num_col].fillna(0).astype(float).tolist()
        bar_title = f"{num_col} (por fila index)"
    else:
        # Intentar convertir la segunda columna a numérica
        if len(df.columns) >= 2:
            try:
                coerced = pd.to_numeric(df[df.columns[1]], errors='coerce')
                bar_labels = df[df.columns[0]].astype(str).tolist()
                bar_values = coerced.fillna(0).astype(float).tolist()
                bar_title = f"{df.columns[1]} (coercido) por {df.columns[0]}"
            except:
                raise ValueError("CSV sin columnas numéricas detectables.")
        else:
            raise ValueError("CSV sin columnas numéricas detectables.")

    # Limitar cantidad de puntos para visualización
    bar_labels, bar_values = _limit_points(bar_labels, bar_values, max_points=50)

    # Crear figura Matplotlib (barra)
    fig_bar = plt.figure(figsize=(10, 5))
    try:
        plt.bar(range(len(bar_values)), bar_values, edgecolor='black', linewidth=0.6)
        plt.xticks(range(len(bar_labels)), bar_labels, rotation=45, ha='right', fontsize=8)
        plt.title(bar_title)
        plt.tight_layout()
    except Exception as e:
        plt.close(fig_bar)
        raise

    bar_png = _fig_to_base64(fig_bar)

    # --- Preparación para gráfico de líneas ---
    # Para línea, si hay al menos 1 columna numérica (ideal: otra numérica), usar la primera numérica
    line_labels = []
    line_values = []
    line_title = ""

    # Si hay al menos 2 columnas numéricas, plotea la segunda como linea para variar
    if len(numeric_cols) >= 2:
        line_col = numeric_cols[1]
        line_labels = df.index.astype(str).tolist()
        line_values = df[line_col].fillna(0).astype(float).tolist()
        line_title = f"{line_col} (línea por index)"
    elif numeric_cols:
        # Reusar la misma columna (útil en CSV simples)
        line_col = numeric_cols[0]
        line_labels = df.index.astype(str).tolist()
        line_values = df[line_col].fillna(0).astype(float).tolist()
        line_title = f"{line_col} (línea por index)"
    else:
        # fallback: intentar coerción similar a arriba
        if len(df.columns) >= 2:
            coerced = pd.to_numeric(df[df.columns[1]], errors='coerce')
            line_labels = df[df.columns[0]].astype(str).tolist()
            line_values = coerced.fillna(0).astype(float).tolist()
            line_title = f"{df.columns[1]} (coercido) por {df.columns[0]}"
        else:
            raise ValueError("CSV sin columnas numéricas detectables para línea.")

    line_labels, line_values = _limit_points(line_labels, line_values, max_points=50)

    fig_line = plt.figure(figsize=(10, 4))
    plt.plot(range(len(line_values)), line_values, marker='o', linewidth=1)
    plt.xticks(range(len(line_labels)), line_labels, rotation=45, ha='right', fontsize=8)
    plt.title(line_title)
    plt.tight_layout()
    line_png = _fig_to_base64(fig_line)

    # Construir objetos JSON amigables para Chart.js
    chartjs_data['bar'] = {
        'labels': bar_labels,
        'values': bar_values,
        'title': bar_title
    }
    chartjs_data['line'] = {
        'labels': line_labels,
        'values': line_values,
        'title': line_title
    }

    return {
        'charts': {
            'bar_png': bar_png,
            'line_png': line_png
        },
        'chartjs_data': chartjs_data
    }


@app.route('/')
def index():
    """Página principal con el formulario de carga y espacio para gráficos."""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """
    Ruta que recibe el CSV vía POST (FormData).
    Devuelve JSON con:
      - charts: imágenes PNG codificadas en base64
      - chartjs_data: arrays para Chart.js
    """
    if 'file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No se encontró el archivo en la petición.'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'Nombre de archivo vacío.'}), 400

    if file and allowed_file(file.filename):
        # Nombre seguro y único
        filename = secure_filename(file.filename)
        unique_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex}_{filename}"
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(save_path)

        try:
            result = process_csv_for_charts(save_path)
        except Exception as e:
            # Elimina el archivo temporal y responde con error útil
            try:
                os.remove(save_path)
            except:
                pass
            return jsonify({'status': 'error', 'message': f'Error procesando CSV: {str(e)}'}), 400

        # Opcional: eliminar archivo temporal después de procesar
        try:
            os.remove(save_path)
        except:
            pass

        return jsonify({'status': 'success', 'charts': result['charts'], 'chartjs_data': result['chartjs_data']}), 200
    else:
        return jsonify({'status': 'error', 'message': 'Archivo no permitido. Use .csv'}), 400


@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({'status': 'error', 'message': 'El archivo es demasiado grande.'}), 413


# Ruta para descargar un CSV de ejemplo (opcional)
@app.route('/sample.csv')
def sample_csv():
    sample = "categoria,valor,valor2\nA,10,5\nB,15,8\nC,7,6\nD,20,12\nE,3,1\n"
    return app.response_class(sample, mimetype='text/csv',
                              headers={'Content-Disposition': 'attachment;filename=sample.csv'})


if __name__ == '__main__':
    # Ejecutar en modo desarrollo. Para producción usa Gunicorn/uwsgi.
    app.run(debug=True, host='0.0.0.0', port=5000)
