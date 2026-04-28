document.addEventListener('DOMContentLoaded', () => {
    // 1. Initialize Map
    const map = L.map('map', { zoomControl: false }).setView([23.5204, 87.3119], 7);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap contributors'
    }).addTo(map);
    L.control.zoom({ position: 'bottomright' }).addTo(map);

    // Global state
    let analysisData = null;
    let activeLayer = null;

    const CITY_CENTERS = {
        'durgapur': [23.5204, 87.3119],
        'kharagpur': [22.3302, 87.3237],
        'kolkata': [22.5726, 88.3639],
        'siliguri': [26.7271, 88.3953]
    };

    // Add Markers for all cities
    Object.keys(CITY_CENTERS).forEach(city => {
        L.marker(CITY_CENTERS[city])
            .addTo(map)
            .bindPopup(`<b>${city.toUpperCase()}</b><br>Study Area Target`);
    });

    document.getElementById('city-selector').addEventListener('change', (e) => {
        const coords = CITY_CENTERS[e.target.value] || CITY_CENTERS['durgapur'];
        map.flyTo(coords, 12);
    });

    // 2. Initialize Charts
    const chartConfig = (label, color) => ({
        type: 'line',
        data: { labels: [], datasets: [{ label, data: [], borderColor: color, tension: 0.4, fill: true, backgroundColor: color + '22' }] },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }, x: { grid: { display: false }, ticks: { color: '#94a3b8' } } }
        }
    });

    const lulcChart = new Chart(document.getElementById('lulcChart').getContext('2d'), {
        type: 'bar',
        data: { labels: [], datasets: [] },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { labels: { color: '#94a3b8', boxWidth: 10 } } },
            scales: { y: { stacked: true, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }, x: { stacked: true, grid: { display: false }, ticks: { color: '#94a3b8' } } }
        }
    });

    const esvChart = new Chart(document.getElementById('esvChart').getContext('2d'), chartConfig('ESV (M USD)', '#818cf8'));
    
    const predictionChart = new Chart(document.getElementById('predictionChart').getContext('2d'), {
        type: 'line',
        data: { labels: [], datasets: [{ label: 'Projected ESV', data: [], borderColor: '#ef4444', tension: 0.4, fill: true, backgroundColor: '#ef444422' }] },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { 
                y: { beginAtZero: false, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }, 
                x: { grid: { display: false }, ticks: { color: '#94a3b8' } } 
            }
        }
    });

    // 3. Layer Toggling Logic
    const updateMapLayer = () => {
        const layerType = document.getElementById('map-layer').value;
        
        if (activeLayer) map.removeLayer(activeLayer);
        
        let url = '';
        let attribution = 'Esri';

        if (layerType === 'lulc') {
            // Updated to the most reliable Esri Land Cover endpoint
            url = 'https://tiles.arcgis.com/tiles/P3ePLMYs2DAs0hkU/arcgis/rest/services/Esri_Land_Cover_2020_10m/MapServer/tile/{z}/{y}/{x}';
        } else {
            url = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';
        }

        activeLayer = L.tileLayer(url, {
            opacity: 0.8,
            attribution: attribution,
            zIndex: 1000
        }).addTo(map);
    };

    // Initialize with a default layer
    updateMapLayer();

    document.getElementById('map-layer').addEventListener('change', updateMapLayer);
    document.getElementById('map-year-selector').addEventListener('change', updateMapLayer);

    // 4. Run Analysis
    document.getElementById('run-analysis').addEventListener('click', async () => {
        const city = document.getElementById('city-selector').value;
        const btn = document.getElementById('run-analysis');
        btn.textContent = 'Processing Data...';
        btn.disabled = true;

        try {
            const response = await fetch('/api/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ city: city, years: [2001, 2011, 2021, 2024] })
            });
            const result = await response.json();
            
            if (result.status === 'success') {
                analysisData = result.data;
                const labels = result.data.map(d => d.year);

                // Update LULC Bar Chart
                const classes = ['Vegetation', 'Built-up', 'Water', 'Agricultural'];
                const colors = ['#10b981', '#ef4444', '#38bdf8', '#fbbf24'];
                lulcChart.data.labels = labels;
                lulcChart.data.datasets = classes.map((cls, i) => ({
                    label: cls,
                    data: result.data.map(d => (d.stats.find(s => s.class === cls) || {area: 0}).area),
                    backgroundColor: colors[i]
                }));
                lulcChart.update();

                // Update ESV Line Chart
                esvChart.data.labels = labels;
                esvChart.data.datasets[0].data = result.data.map(d => d.total_esv / 1e6);
                esvChart.update();

                // Update Map
                updateMapLayer();
                
                // Update Key Insights
                const latest = result.data[result.data.length - 1];
                document.getElementById('val-esv').textContent = `$${(latest.total_esv / 1e6).toFixed(1)}M`;
            }
        } catch (e) { console.error(e); }
        finally { btn.textContent = 'Run Analysis'; btn.disabled = false; }
    });

    // 5. Prediction
    document.getElementById('run-prediction').addEventListener('click', async () => {
        const city = document.getElementById('city-selector').value;
        const btn = document.getElementById('run-prediction');
        btn.textContent = 'Running CA-Markov...';
        btn.disabled = true;

        try {
            const response = await fetch('/api/predict', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ city: city })
            });
            const result = await response.json();
            
            if (result.status === 'success') {
                const predData = result.predictions;
                const latestEsv = esvChart.data.datasets[0].data.slice(-1)[0] || 0;

                predictionChart.data.labels = ['2024', '2031', '2041'];
                predictionChart.data.datasets[0].data = [latestEsv, ...predData.map(p => p.esv / 1e6)];
                predictionChart.update();
                
                alert(`Future projections for ${city.toUpperCase()} generated successfully.`);
            }
        } catch (e) { console.error(e); alert('Analysis must be run first.'); }
        finally { btn.textContent = 'Predict 2031 & 2041'; btn.disabled = false; }
    });
    // 6. Helper to trigger initial load
    const runInitialAnalysis = async () => {
        await document.getElementById('run-analysis').click();
        setTimeout(() => {
            document.getElementById('run-prediction').click();
        }, 1500);
    };

    // Auto-run on start
    setTimeout(runInitialAnalysis, 800);
});
