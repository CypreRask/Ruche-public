import { WS_URL } from '$lib/config.js';

export const hiveData = $state({
    temperature: null,
    humidity: null,
    weight: null,
    luminosity: null,
    lastUpdate: new Date(),
    detections: {
        bees: 0,
        hornets: 0
    },
    alerts: [],
    connectionStatus: 'connecting'
});

// Pour eviter le spam d'alertes (debounce)
let lastAlertTime = 0;
const ALERT_COOLDOWN = 10000; // 10 secondes minimum entre alertes

export function updateHiveData(newData) {
    Object.assign(hiveData, newData);
    hiveData.lastUpdate = new Date();
}

export function addAlert(type) {
    const now = Date.now();
    
    // Debounce: pas d'alerte si moins de 10s depuis la derniere
    if (now - lastAlertTime < ALERT_COOLDOWN) {
        return;
    }
    
    lastAlertTime = now;
    
    const newAlert = {
        id: now,
        time: new Date().toLocaleTimeString(),
        type
    };
    
    // Garder max 5 alertes (les plus recentes)
    hiveData.alerts = [newAlert, ...hiveData.alerts].slice(0, 5);
}

export function clearAlerts() {
    hiveData.alerts = [];
}

export function setConnectionStatus(status) {
    hiveData.connectionStatus = status;
}

let ws;

export function initWebSocket() {
    if (ws) return;

    setConnectionStatus('connecting');
    ws = new WebSocket(WS_URL);

    ws.onopen = () => {
        console.log("WebSocket connected");
        setConnectionStatus('connected');
    };

    ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        const { type, data } = message;

        if (type === 'init' || type === 'sensor_update') {
            if (data.temperature !== undefined) hiveData.temperature = data.temperature;
            if (data.mass !== undefined) hiveData.weight = data.mass;
            if (data.humidity !== undefined) hiveData.humidity = data.humidity;
            if (data.luminosity !== undefined) hiveData.luminosity = data.luminosity;
            hiveData.lastUpdate = new Date();
        }

        if (type === 'init' || type === 'detection_update') {
            const oldHornets = hiveData.detections.hornets;
            if (data.bee_count !== undefined) hiveData.detections.bees = data.bee_count;
            if (data.hornet_count !== undefined) hiveData.detections.hornets = data.hornet_count;

            // Alerte uniquement si nouveau frelon ET pas en cooldown
            if (type === 'detection_update' && data.hornet_count > 0 && oldHornets < data.hornet_count) {
                addAlert('Frelon détecté');
            }
        }
    };

    ws.onclose = () => {
        console.log("WebSocket closed, retrying...");
        setConnectionStatus('disconnected');
        ws = null;
        setTimeout(initWebSocket, 5000);
    };

    ws.onerror = (err) => {
        console.error("WebSocket error:", err);
        setConnectionStatus('disconnected');
    };
}

export function getConnectionLabel(status) {
    switch (status) {
        case 'connected': return 'Connecté';
        case 'connecting': return 'Connexion...';
        case 'disconnected': return 'Déconnecté';
        default: return 'Inconnu';
    }
}

export function getConnectionColor(status) {
    switch (status) {
        case 'connected': return 'bg-green-500';
        case 'connecting': return 'bg-amber-500';
        case 'disconnected': return 'bg-red-500';
        default: return 'bg-slate-400';
    }
}
