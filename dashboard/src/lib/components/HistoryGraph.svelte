<script>
    import { API_URL } from '$lib/config.js';
    import { onMount, tick } from 'svelte';
    import Chart from 'chart.js/auto';
    import { BarChart3 } from 'lucide-svelte';

    let canvas = $state(null);
    let chart = $state(null);
    let hasData = $state(false);
    let isLoading = $state(true);

    onMount(async () => {
        // Attendre que le DOM soit prêt
        await tick();
        
        if (!canvas) {
            console.error("Canvas non disponible");
            isLoading = false;
            return;
        }

        try {
            const res = await fetch(`${API_URL}/api/history`);
            const history = await res.json();
            
            isLoading = false;
            
            if (history.length === 0) {
                hasData = false;
                return;
            }
            
            hasData = true;
            const data = history.slice(-50);

            const ctx = canvas.getContext('2d');
            if (!ctx) {
                console.error("Contexte 2D non disponible");
                return;
            }
            
            // Détruire l'ancien chart s'il existe
            if (chart) {
                chart.destroy();
            }

            chart = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: data.map(d => new Date(d.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })),
                    datasets: [
                        {
                            label: 'Température (°C)',
                            data: data.map(d => d.temperature),
                            borderColor: '#F43F5E',
                            backgroundColor: 'rgba(244, 63, 94, 0.1)',
                            tension: 0.4,
                            pointRadius: 0,
                            pointHoverRadius: 4,
                            borderWidth: 2,
                            fill: true
                        },
                        {
                            label: 'Poids (kg)',
                            data: data.map(d => d.mass),
                            borderColor: '#F59E0B',
                            backgroundColor: 'rgba(245, 158, 11, 0.1)',
                            tension: 0.4,
                            pointRadius: 0,
                            pointHoverRadius: 4,
                            borderWidth: 2,
                            fill: true
                        },
                        {
                            label: 'Abeilles',
                            data: data.map(d => d.bee_count),
                            borderColor: '#10B981',
                            backgroundColor: 'rgba(16, 185, 129, 0.1)',
                            tension: 0.4,
                            fill: true,
                            pointRadius: 0,
                            pointHoverRadius: 4,
                            borderWidth: 2,
                            yAxisID: 'y1'
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: { mode: 'index', intersect: false },
                    plugins: {
                        legend: {
                            position: 'top',
                            align: 'end',
                            labels: {
                                usePointStyle: true,
                                boxWidth: 8,
                                font: { family: 'Inter', size: 11, weight: '500' },
                                padding: 20
                            }
                        },
                        tooltip: {
                            backgroundColor: 'rgba(15, 23, 42, 0.95)',
                            titleColor: '#F8FAFC',
                            bodyColor: '#CBD5E1',
                            borderColor: 'rgba(245, 158, 11, 0.3)',
                            borderWidth: 1,
                            padding: 12,
                            displayColors: true,
                            usePointStyle: true,
                            cornerRadius: 8
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            ticks: { font: { family: 'Inter', size: 10 }, maxTicksLimit: 6 }
                        },
                        y: {
                            beginAtZero: true,
                            grid: { color: 'rgba(148, 163, 184, 0.1)' },
                            ticks: { font: { family: 'Inter', size: 10 } }
                        },
                        y1: {
                            position: 'right',
                            display: false,
                            grid: { display: false }
                        }
                    }
                }
            });
        } catch (e) {
            console.error("Failed to load history chart", e);
            isLoading = false;
            hasData = false;
        }
        
        return () => {
            if (chart) {
                chart.destroy();
            }
        };
    });
</script>

<div class="glass-card overflow-hidden">
    <div class="p-5 border-b border-slate-200 dark:border-white/5">
        <div class="flex items-center gap-4">
            <div class="w-12 h-12 rounded-xl bg-gradient-to-br from-blue-100 to-blue-50 dark:from-blue-400/20 dark:to-blue-600/10 flex items-center justify-center border border-blue-200 dark:border-blue-500/20">
                <BarChart3 size={24} class="text-blue-600 dark:text-blue-400" />
            </div>
            <div>
                <h3 class="text-lg font-semibold text-slate-800 dark:text-white">Historique des donnees</h3>
                <p class="text-sm text-slate-500 dark:text-slate-400">Evolution sur les 50 dernieres mesures</p>
            </div>
        </div>
    </div>
    
    <div class="p-5">
        <div class="h-64 lg:h-80 w-full">
            {#if isLoading}
                <div class="h-full flex items-center justify-center">
                    <div class="animate-spin w-8 h-8 border-2 border-amber-500 border-t-transparent rounded-full"></div>
                </div>
            {:else if hasData}
                <canvas bind:this={canvas}></canvas>
            {:else}
                <div class="h-full flex flex-col items-center justify-center text-slate-400 dark:text-slate-500">
                    <div class="w-16 h-16 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center mb-4">
                        <BarChart3 size={32} class="opacity-30" />
                    </div>
                    <span class="text-sm">Aucune donnée historique</span>
                    <span class="text-xs mt-2 opacity-60">Les donnees apparaitront apres le premier enregistrement</span>
                </div>
            {/if}
        </div>
    </div>
</div>
