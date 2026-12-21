<script>
    let { title, value, unit, icon: Icon, color = 'amber', isStale = false } = $props();

    const colorStyles = {
        amber: 'bg-amber-100 text-amber-700 ring-amber-200',
        blue: 'bg-blue-100 text-blue-700 ring-blue-200',
        rose: 'bg-rose-100 text-rose-700 ring-rose-200',
        green: 'bg-emerald-100 text-emerald-700 ring-emerald-200',
    };

    let colorClass = $derived(colorStyles[color] || colorStyles.amber);
    let displayValue = $derived(value);
</script>

<div class="glass-card p-5 lg:p-6 relative overflow-hidden group {isStale ? 'opacity-50' : ''}">
    {#if isStale}
        <div class="absolute top-4 right-4 text-[10px] text-slate-400">
            Offline
        </div>
    {/if}
    
    <div class="flex items-start justify-between relative">
        <div class="flex-1 min-w-0">
            <p class="text-[10px] lg:text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1">{title}</p>
            <div class="flex items-baseline gap-2">
                <span class="text-3xl lg:text-4xl font-bold text-slate-800 dark:text-white metric-value tracking-tight">
                    {displayValue}
                </span>
                <span class="text-sm font-medium text-slate-500 dark:text-slate-400">{unit}</span>
            </div>
        </div>
        
        <!-- Icon -->
        <div class="flex-shrink-0 w-12 h-12 rounded-2xl bg-gradient-to-br {colorClass} hidden sm:flex items-center justify-center border ring-1">
            {#if Icon}
                <Icon size={24} strokeWidth={1.5} />
            {/if}
        </div>
    </div>
</div>
