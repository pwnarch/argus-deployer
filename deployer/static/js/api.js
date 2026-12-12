// API Helper Functions

async function checkHealth() {
    try {
        const response = await fetch('/api/health');
        const data = await response.json();
        
        const indicator = document.getElementById('healthIndicator');
        if (indicator) {
            const dot = indicator.querySelector('.status-dot');
            const text = indicator.querySelector('.status-text');
            
            dot.classList.add('healthy');
            text.textContent = 'Healthy';
            indicator.style.color = '#16a34a';
        }
    } catch (error) {
        const indicator = document.getElementById('healthIndicator');
        if (indicator) {
            const text = indicator.querySelector('.status-text');
            text.textContent = 'Offline';
        }
    }
}

async function getLabs() {
    const response = await fetch('/api/labs');
    return response.json();
}

async function deployLab(benchmarkId, timeoutSeconds = 300) {
    const response = await fetch('/api/labs/deploy', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            benchmark_id: benchmarkId,
            timeout_seconds: timeoutSeconds
        })
    });
    return response.json();
}

async function getLabStatus(labId) {
    const response = await fetch(`/api/labs/${labId}/status`);
    return response.json();
}

async function getLabLogs(labId) {
    const response = await fetch(`/api/labs/${labId}/logs`);
    return response.json();
}

async function submitFlag(labId, flag, notes = '') {
    const response = await fetch(`/api/labs/${labId}/submit`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            flag: flag,
            exploitation_notes: notes
        })
    });
    return response.json();
}

async function deleteLab(labId) {
    const response = await fetch(`/api/labs/${labId}`, {
        method: 'DELETE'
    });
    return response.json();
}

async function getBenchmarks() {
    const response = await fetch('/api/benchmarks');
    return response.json();
}

async function getMetrics() {
    const response = await fetch('/api/metrics');
    return response.json();
}

// Auto-refresh status of a lab
function watchLabStatus(labId, callback, interval = 5000) {
    const timer = setInterval(async () => {
        const status = await getLabStatus(labId);
        callback(status);
        
        if (status.status === 'completed' || status.status === 'stopped' || status.status === 'failed') {
            clearInterval(timer);
        }
    }, interval);
    
    return timer;
}

// Format timestamp
function formatTime(isoString) {
    const date = new Date(isoString);
    return date.toLocaleString();
}

// Copy to clipboard
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        alert('Copied to clipboard!');
    });
}
