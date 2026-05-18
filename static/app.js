let trendChart = null;
let countryChart = null;

function getFilters() {
  const country = document.getElementById('countryFilter').value;
  const fuelType = document.getElementById('fuelTypeFilter').value;
  const dateFrom = document.getElementById('dateFrom').value;
  const dateTo = document.getElementById('dateTo').value;

  const params = new URLSearchParams();
  if (country) params.append('country', country);
  if (fuelType) params.append('fuel_type', fuelType);
  if (dateFrom) params.append('date_from', dateFrom);
  if (dateTo) params.append('date_to', dateTo);

  return params.toString();
}

function getCountryStatsFilters() {
  const fuelType = document.getElementById('fuelTypeFilter').value;
  const dateFrom = document.getElementById('dateFrom').value;
  const dateTo = document.getElementById('dateTo').value;

  const params = new URLSearchParams();
  if (fuelType) params.append('fuel_type', fuelType);
  if (dateFrom) params.append('date_from', dateFrom);
  if (dateTo) params.append('date_to', dateTo);

  return params.toString();
}

async function loadRealSource() {
  const response = await fetch('/api/load-real-source', {
    method: 'POST'
  });

  const data = await response.json();

  if (!response.ok) {
    alert(data.error || 'Ошибка загрузки OpenVan API');
    return;
  }

  alert(data.message || `Загружено: ${data.inserted}`);

  await loadCountries();
  await applyFilters();
  await loadEtlRuns();
}

async function deleteAllData() {
  const confirmed = confirm('Удалить вообще все данные из базы?');
  if (!confirmed) return;

  const response = await fetch('/api/delete/all', {
    method: 'POST'
  });

  const data = await response.json();
  alert(`Удалено записей: ${data.deleted_prices}`);

  await loadCountries();
  await applyFilters();
  await loadEtlRuns();
}

async function uploadCsv() {
  const fileInput = document.getElementById('csvFile');
  const file = fileInput.files[0];

  if (!file) {
    alert('Выберите CSV-файл');
    return;
  }

  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch('/api/upload-csv', {
    method: 'POST',
    body: formData
  });

  const data = await response.json();

  if (!response.ok) {
    alert(data.error || 'Ошибка загрузки файла');
    return;
  }

  let message = `Загружено: ${data.inserted}\nПропущено: ${data.skipped}\nОшибок: ${data.errors_count}`;

  if (data.errors && data.errors.length > 0) {
    message += `\nПервая ошибка: строка ${data.errors[0].row} - ${data.errors[0].error}`;
  }

  alert(message);

  fileInput.value = '';

  await loadCountries();
  await applyFilters();
  await loadEtlRuns();
}

async function loadCountries() {
  const response = await fetch('/api/countries');
  const countries = await response.json();

  const select = document.getElementById('countryFilter');
  const currentValue = select.value;

  select.innerHTML = '<option value="">Все страны</option>';

  countries.forEach(country => {
    const option = document.createElement('option');
    option.value = country;
    option.textContent = country;
    select.appendChild(option);
  });

  select.value = currentValue;
}

async function loadPrices() {
  const query = getFilters();
  const response = await fetch(`/api/prices?${query}`);
  const data = await response.json();

  const tbody = document.getElementById('prices-body');
  tbody.innerHTML = '';

  data.forEach(item => {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td>${new Date(item.timestamp).toLocaleString()}</td>
      <td>${item.metadata.country}</td>
      <td>${item.metadata.fuel_type}</td>
      <td>${item.price} RUB</td>
      <td>${item.currency}</td>
      <td>${item.metadata.source}</td>
    `;
    tbody.appendChild(row);
  });
}

async function loadStats() {
  const query = getFilters();
  const response = await fetch(`/api/stats/summary?${query}`);
  const data = await response.json();

  const stats = document.getElementById('stats');
  stats.innerHTML = `
    <div class="stat-box">Всего записей: ${data.total_records}</div>
    <div class="stat-box">Стран: ${data.countries_count}</div>
    <div class="stat-box">Типов топлива: ${data.fuel_types_count}</div>
    <div class="stat-box">Мин. цена: ${data.min_price ?? '-'}</div>
    <div class="stat-box">Макс. цена: ${data.max_price ?? '-'}</div>
    <div class="stat-box">Средняя цена: ${data.avg_price ?? '-'}</div>
  `;
}

async function loadTrendChart() {
  const query = getFilters();
  const response = await fetch(`/api/stats/trends?${query}`);
  const data = await response.json();

  const labels = data.map(item => new Date(item.timestamp).toLocaleDateString());
  const prices = data.map(item => item.price);

  const ctx = document.getElementById('trendChart').getContext('2d');

  if (trendChart) {
    trendChart.destroy();
  }

  trendChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: 'Цена топлива (RUB)',
        data: prices,
        borderColor: '#007bff',
        backgroundColor: 'rgba(0, 123, 255, 0.2)',
        fill: true,
        tension: 0.2
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          display: true
        }
      },
      scales: {
        y: {
          beginAtZero: false
        }
      }
    }
  });
}

async function loadCountryStats() {
  const query = getCountryStatsFilters();
  const response = await fetch(`/api/stats/by-country?${query}`);
  const data = await response.json();

  const tbody = document.getElementById('country-stats-body');
  tbody.innerHTML = '';

  data.forEach(item => {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td>${item.country}</td>
      <td>${item.avg_price}</td>
      <td>${item.min_price}</td>
      <td>${item.max_price}</td>
      <td>${item.records_count}</td>
    `;
    tbody.appendChild(row);
  });

  const labels = data.map(item => item.country);
  const values = data.map(item => item.avg_price);

  const ctx = document.getElementById('countryChart').getContext('2d');

  if (countryChart) {
    countryChart.destroy();
  }

  countryChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{
        label: 'Средняя цена (RUB)',
        data: values,
        backgroundColor: 'rgba(40, 167, 69, 0.6)',
        borderColor: 'rgba(40, 167, 69, 1)',
        borderWidth: 1
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          display: true
        }
      },
      scales: {
        y: {
          beginAtZero: false
        }
      }
    }
  });
}

async function loadEtlRuns() {
  const response = await fetch('/api/etl/runs');
  const data = await response.json();

  const tbody = document.getElementById('etl-runs-body');
  tbody.innerHTML = '';

  data.forEach(item => {
    const row = document.createElement('tr');

    const actionButton = item.batch_id
      ? `<button onclick="deleteBatch('${item.batch_id}')">Удалить загрузку</button>`
      : `<span>-</span>`;

    row.innerHTML = `
      <td>${item.source ?? '-'}</td>
      <td>${item.filename ?? '-'}</td>
      <td>${item.inserted ?? '-'}</td>
      <td>${item.skipped ?? '-'}</td>
      <td>${item.errors_count ?? '-'}</td>
      <td>${item.run_at ? new Date(item.run_at).toLocaleString() : '-'}</td>
      <td>${actionButton}</td>
    `;
    tbody.appendChild(row);
  });
}

async function deleteBatch(batchId) {
  const confirmed = confirm('Удалить данные именно этой загрузки?');
  if (!confirmed) return;

  const response = await fetch('/api/delete/batch', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ batch_id: batchId })
  });

  const data = await response.json();

  if (!response.ok) {
    alert(data.error || 'Ошибка удаления batch');
    return;
  }

  alert(`Удалено записей: ${data.deleted_prices}`);

  await loadCountries();
  await applyFilters();
  await loadEtlRuns();
}

async function applyFilters() {
  await loadPrices();
  await loadStats();
  await loadTrendChart();
  await loadCountryStats();
}

window.onload = async () => {
  await loadCountries();
  await applyFilters();
  await loadEtlRuns();
};