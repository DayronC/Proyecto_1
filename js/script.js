/**
 * static/js/script.js
 * Lógica de frontend:
 * - Envía el CSV al backend usando fetch (FormData)
 * - Recibe JSON con imágenes (base64) y datos para Chart.js
 * - Renderiza las imágenes y crea gráficos interactivos con Chart.js
 */

document.addEventListener('DOMContentLoaded', function () {
  const form = document.getElementById('upload-form');
  const fileInput = document.getElementById('file-input');
  const statusDiv = document.getElementById('status');
  const resultsSection = document.getElementById('results');

  // Canvas Chart.js
  const chartBarCtx = document.getElementById('chartBar').getContext('2d');
  const chartLineCtx = document.getElementById('chartLine').getContext('2d');

  let chartBar = null;
  let chartLine = null;

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    statusDiv.textContent = '';

    const file = fileInput.files[0];
    if (!file) {
      statusDiv.textContent = 'Por favor selecciona un archivo CSV antes de subir.';
      return;
    }

    // Validación simple del tipo
    if (file.name.split('.').pop().toLowerCase() !== 'csv') {
      statusDiv.textContent = 'El archivo debe tener extensión .csv';
      return;
    }

    const formData = new FormData();
    formData.append('file', file);

    // Mostrar estado
    statusDiv.textContent = 'Subiendo y procesando...';
    document.getElementById('btn-upload').disabled = true;

    fetch('/upload', {
      method: 'POST',
      body: formData
    })
    .then(async (resp) => {
      const data = await resp.json();
      if (!resp.ok || data.status !== 'success') {
        throw new Error(data.message || 'Error en el servidor al procesar.');
      }
      return data;
    })
    .then((data) => {
      statusDiv.textContent = 'Procesado con éxito.';
      resultsSection.hidden = false;



      // Datos para Chart.js
      const barData = data.chartjs_data.bar;
      const lineData = data.chartjs_data.line;

      // Destruir gráficos previos si existen
      if (chartBar) chartBar.destroy();
      if (chartLine) chartLine.destroy();

      // Crear gráfico de barras interactivo
      chartBar = new Chart(chartBarCtx, {
        type: 'bar',
        data: {
          labels: barData.labels,
          datasets: [{
            label: barData.title || 'Barras',
            data: barData.values,
            borderWidth: 1
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { ticks: { autoSkip: true, maxRotation: 45, minRotation: 0 } },
            y: { beginAtZero: true }
          },
          plugins: {
            legend: { display: false },
            tooltip: { mode: 'index' }
          }
        }
      });

      // Crear gráfico de línea interactivo
      chartLine = new Chart(chartLineCtx, {
        type: 'line',
        data: {
          labels: lineData.labels,
          datasets: [{
            label: lineData.title || 'Línea',
            data: lineData.values,
            tension: 0.2,
            fill: false,
            pointRadius: 3,
            borderWidth: 2
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { ticks: { autoSkip: true, maxRotation: 45, minRotation: 0 } },
            y: { beginAtZero: true }
          },
          plugins: {
            legend: { display: false },
            tooltip: { mode: 'index' }
          }
        }
      });

    })
    .catch((err) => {
      console.error(err);
      statusDiv.textContent = `Error: ${err.message}`;
    })
    .finally(() => {
      document.getElementById('btn-upload').disabled = false;
    });
  });

  // Permitir click en la tarjeta file-drop para abrir explorador
  const fileDrop = document.getElementById('file-drop');
  fileDrop.addEventListener('click', () => fileInput.click());
});
