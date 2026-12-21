export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:2000';
export const VISION_URL = import.meta.env.VITE_VISION_URL ?? 'http://localhost:2002';
export const WS_URL = API_URL.replace(/^http/, 'ws') + '/ws';
