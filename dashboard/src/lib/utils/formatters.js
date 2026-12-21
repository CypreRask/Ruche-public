// Helper pour formater les valeurs de capteurs
// Retourne "--" si la valeur est 0 ou invalide (capteur probablement déconnecté)

export function formatSensorValue(value, type) {
    // Si null, undefined ou NaN
    if (value === null || value === undefined || isNaN(value)) {
        return '--';
    }
    
    const num = parseFloat(value);
    
    // Pour température et humidité, 0 est suspect
    // On considère que 0 = capteur non initialisé
    if (type === 'temperature' || type === 'humidity') {
        if (num === 0) return '--';
        return num.toFixed(1);
    }
    
    // Pour le poids, 0 ou négatif peut être normal (tare non faite)
    if (type === 'weight') {
        return num.toFixed(1);
    }
    
    // Pour la luminosité, 0 = noir complet (possible de nuit)
    if (type === 'luminosity') {
        return Math.round(num);
    }
    
    // Défaut
    return num.toFixed(1);
}

// Helper pour les unités
export function getUnit(type) {
    const units = {
        temperature: '°C',
        humidity: '%',
        weight: 'kg',
        luminosity: 'Lux'
    };
    return units[type] || '';
}
