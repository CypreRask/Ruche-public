<script>
    import { VISION_URL } from '$lib/config.js';
    import { Video, RefreshCw, AlertTriangle, Info, Maximize2, Play } from 'lucide-svelte';
    import { onMount } from 'svelte';
    import { hiveData } from '$lib/stores/hive.svelte.js';

    let cameras = $state([]);
    let files = $state([]);
    let selectedSource = $state('0');
    let customUrl = $state('');
    let isScanning = $state(false);
    let currentSourceType = $state('camera');
    let isStreamActive = $state(false);
    let isFullscreen = $state(false);

    onMount(async () => {
        await scanSources();
    });

    async function scanSources() {
        isScanning = true;
        try {
            const res = await fetch(`${VISION_URL}/scan_devices`);
            const data = await res.json();
            cameras = data.cameras;
            files = data.files;
            selectedSource = data.current;
            currentSourceType = files.includes(data.current) ? 'file' : 'camera';
        } catch (e) {
            console.error("Failed to scan sources", e);
        }
        isScanning = false;
    }

    async function applySource() {
        let sourceToSend = selectedSource;
        
        if (selectedSource === 'custom') {
            sourceToSend = customUrl;
            currentSourceType = 'url';
        } else if (!isNaN(parseInt(selectedSource))) {
            currentSourceType = 'camera';
        } else {
            currentSourceType = 'file';
        }

        if (!sourceToSend) return;

        try {
            await fetch(`${VISION_URL}/set_source`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ source: sourceToSend })
            });
            isStreamActive = true;
        } catch (e) {
            alert("Erreur: Impossible de changer la source.");
        }
    }

    function onVideoError() { isStreamActive = false; }
    function onVideoLoad() { isStreamActive = true; }
    function toggleFullscreen() { isFullscreen = !isFullscreen; }
</script>

{#if isFullscreen}
<button 
    type="button"
    class="fixed inset-0 z-50 bg-black flex flex-col cursor-pointer"
    onclick={toggleFullscreen}
    onkeydown={(e) => e.key === 'Escape' && toggleFullscreen()}
    aria-label="Quitter le plein écran"
>
    <div class="flex-1 flex items-center justify-center p-4">
        <img src="{VISION_URL}/video_feed" alt="Video" class="max-h-full max-w-full object-contain rounded-lg" />
    </div>
    <div class="absolute top-6 left-6 text-white text-sm glass-card px-4 py-2 pointer-events-none">
        Cliquez ou appuyez sur Échap pour quitter
    </div>
</button>
{/if}

<div class="grid grid-cols-1 xl:grid-cols-3 gap-6 items-stretch">
    <!-- Video Section -->
    <div class="xl:col-span-2 flex flex-col gap-4">
        <!-- Controls -->
        <div class="glass-card p-4">
            <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div class="flex items-center gap-4">
                    <div class="w-12 h-12 rounded-xl bg-gradient-to-br from-amber-100 to-amber-200 dark:from-amber-400/20 dark:to-amber-600/20 flex items-center justify-center border border-amber-200 dark:border-amber-500/20">
                        <Video size={24} class="text-amber-600 dark:text-amber-400" />
                    </div>
                    <div>
                        <h3 class="text-lg font-semibold text-slate-800 dark:text-white">Détection vidéo</h3>
                        <p class="text-sm text-slate-500 dark:text-slate-400">YOLO11n temps réel</p>
                    </div>
                </div>
                
                <div class="flex gap-2 flex-wrap lg:flex-nowrap">
                    <select 
                        class="flex-1 lg:flex-none min-w-[140px] bg-white dark:bg-slate-800 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-2.5 text-sm text-slate-700 dark:text-slate-200 focus:border-amber-500 focus:ring-1 focus:ring-amber-500 outline-none"
                        bind:value={selectedSource}
                        onchange={() => { if(selectedSource !== 'custom') applySource(); }}
                    >
                        <optgroup label="Caméras" class="bg-white dark:bg-slate-800">
                            {#each cameras as cam}
                                <option value={String(cam)}>Caméra {cam}</option>
                            {/each}
                        </optgroup>
                        <optgroup label="Vidéos" class="bg-white dark:bg-slate-800">
                            {#each files as file}
                                <option value={file}>{file}</option>
                            {/each}
                        </optgroup>
                        <option value="custom" class="bg-white dark:bg-slate-800">Flux réseau...</option>
                    </select>

                    {#if selectedSource === 'custom'}
                        <input 
                            type="text" 
                            placeholder="rtsp://..."
                            class="flex-1 lg:w-48 bg-white dark:bg-slate-800 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-2.5 text-sm text-slate-700 dark:text-slate-200 placeholder-slate-400"
                            bind:value={customUrl}
                        />
                        <button class="btn-primary px-6 py-2.5 rounded-xl" onclick={applySource}>
                            <Play size={18} />
                        </button>
                    {/if}

                    <button 
                        class="h-11 w-11 flex items-center justify-center rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10 text-slate-500 dark:text-slate-400 hover:text-amber-500 transition-all"
                        onclick={scanSources}
                    >
                        <RefreshCw size={18} class={isScanning ? 'animate-spin' : ''} />
                    </button>
                    
                    <button 
                        class="hidden sm:flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10 text-slate-500 dark:text-slate-400 hover:text-amber-500 transition-all"
                        onclick={toggleFullscreen}
                    >
                        <Maximize2 size={18} />
                    </button>
                </div>
            </div>
        </div>

        <!-- Video Player -->
        <div class="relative aspect-video overflow-hidden rounded-2xl border border-slate-200 dark:border-white/10 bg-slate-900 shadow-xl group">
            <img 
                src="{VISION_URL}/video_feed" 
                alt="Flux Video"
                class="h-full w-full object-contain"
                onerror={onVideoError}
                onload={onVideoLoad}
            />
            
            <!-- Badge -->
            {#if currentSourceType === 'camera'}
                <div class="absolute left-4 top-4 flex items-center gap-2 glass-card px-3 py-1.5 bg-rose-500/90 border-rose-400">
                    <div class="w-2 h-2 rounded-full bg-white animate-pulse"></div>
                    <span class="text-xs font-bold text-white">DIRECT</span>
                </div>
            {:else if currentSourceType === 'file'}
                <div class="absolute left-4 top-4 flex items-center gap-2 glass-card px-3 py-1.5 bg-amber-500/90 border-amber-400">
                    <Video size={12} class="text-white" />
                    <span class="text-xs font-bold text-white">VIDÉO</span>
                </div>
            {/if}
            
            <button 
                class="sm:hidden absolute right-4 top-4 h-10 w-10 flex items-center justify-center rounded-xl glass-card text-slate-700 dark:text-white"
                onclick={toggleFullscreen}
            >
                <Maximize2 size={18} />
            </button>
        </div>

        <!-- Info -->
        <div class="flex items-start gap-3 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/20 p-4 text-sm text-amber-800 dark:text-amber-200">
            <Info size={18} class="flex-shrink-0 mt-0.5" />
            <span>
                Analyse <strong>YOLO11n</strong> en temps réel. 
                {#if currentSourceType === 'file'}
                    Les vidéos du dossier s'enchaînent.
                {/if}
            </span>
        </div>
    </div>

    <!-- Stats Panel -->
    <div class="flex flex-col gap-4">
        <!-- AI Stats -->
        <div class="glass-card p-5">
            <div class="flex items-center justify-between mb-5">
                <h3 class="text-lg font-semibold text-slate-800 dark:text-white">Détection vidéo</h3>
                <div class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                    <div class="w-2 h-2 rounded-full {isStreamActive ? 'bg-green-500 animate-pulse' : 'bg-red-500'}"></div>
                    {isStreamActive ? 'ACTIF' : 'INACTIF'}
                </div>
            </div>

            <div class="grid grid-cols-2 gap-4">
                <div class="relative overflow-hidden rounded-2xl bg-gradient-to-br from-amber-100 to-amber-50 dark:from-amber-500/20 dark:to-amber-600/10 border border-amber-200 dark:border-amber-500/20 p-5 text-center">
                    <div class="absolute top-0 right-0 w-20 h-20 bg-amber-400/10 rounded-full blur-2xl -mr-10 -mt-10"></div>
                    <span class="relative text-4xl font-bold text-amber-600 dark:text-amber-400 metric-value">{hiveData.detections.bees}</span>
                    <span class="relative block text-xs font-medium uppercase tracking-wider text-amber-600/70 dark:text-amber-400/70 mt-1">Abeilles</span>
                </div>
                <div class="relative overflow-hidden rounded-2xl bg-gradient-to-br from-rose-100 to-rose-50 dark:from-rose-500/20 dark:to-rose-600/10 border border-rose-200 dark:border-rose-500/20 p-5 text-center">
                    <div class="absolute top-0 right-0 w-20 h-20 bg-rose-400/10 rounded-full blur-2xl -mr-10 -mt-10"></div>
                    <span class="relative text-4xl font-bold text-rose-600 dark:text-rose-400 metric-value">{hiveData.detections.hornets}</span>
                    <span class="relative block text-xs font-medium uppercase tracking-wider text-rose-600/70 dark:text-rose-400/70 mt-1">Frelons</span>
                </div>
            </div>
            
            <!-- Info -->
            <div class="mt-4 text-xs text-slate-500 dark:text-slate-400">
                <p>Comptage sur l'image en cours</p>
            </div>
        </div>

        <!-- Alerts -->
        <div class="glass-card p-5 flex-1 flex flex-col">
             <div class="flex items-center justify-between mb-4">
                <h3 class="text-lg font-semibold text-slate-800 dark:text-white">Alertes</h3>
                <span class="text-xs bg-amber-100 dark:bg-amber-500/20 text-amber-600 dark:text-amber-400 px-2.5 py-1 rounded-full font-medium">
                    {hiveData.alerts.length}
                </span>
             </div>

             <div class="space-y-3 overflow-y-auto max-h-[250px] pr-1">
                {#each hiveData.alerts as alert, i (alert.id)}
                    <div class="flex items-center gap-3 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/20 p-3 animate-in" style="animation-delay: {i * 50}ms">
                        <div class="w-8 h-8 rounded-lg bg-rose-200 dark:bg-rose-500/20 flex items-center justify-center flex-shrink-0">
                            <AlertTriangle size={14} class="text-rose-600 dark:text-rose-400" />
                        </div>
                        <div class="flex-1 min-w-0">
                            <p class="text-sm font-medium text-rose-700 dark:text-rose-300 truncate">{alert.type}</p>
                            <p class="text-[10px] text-rose-500/70 dark:text-rose-400/70 font-mono">{alert.time}</p>
                        </div>
                    </div>
                {/each}
                
                {#if hiveData.alerts.length === 0}
                    <div class="flex flex-col items-center justify-center h-32 text-slate-400 dark:text-slate-500">
                        <div class="w-12 h-12 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center mb-3">
                            <AlertTriangle size={20} class="opacity-30" />
                        </div>
                        <span class="text-sm">Aucune alerte</span>
                        <span class="text-xs mt-1 opacity-60">Rien à signaler</span>
                    </div>
                {/if}
             </div>
        </div>
    </div>
</div>
