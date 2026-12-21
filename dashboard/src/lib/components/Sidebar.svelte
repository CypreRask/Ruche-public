<script>
  import { LayoutDashboard, BarChart3, Hexagon } from 'lucide-svelte';
  import { page } from '$app/stores';
  import { hiveData, getConnectionLabel, getConnectionColor } from '$lib/stores/hive.svelte.js';

  let currentPath = $derived($page.url.pathname);
</script>

<aside class="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col bg-slate-100 dark:bg-dark-800/95 backdrop-blur-xl border-r border-slate-200 dark:border-white/5 lg:flex transition-colors">
  <!-- Logo -->
  <div class="flex h-20 items-center gap-4 px-6 border-b border-slate-200 dark:border-white/5">
    <div class="relative">
      <div class="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-amber-400 to-amber-600 shadow-lg dark:shadow-neon">
        <Hexagon size={28} fill="currentColor" class="text-white" />
      </div>
    </div>
    <div>
      <span class="text-xl font-bold text-amber-500">Smart</span><span class="text-xl font-bold text-slate-800 dark:text-white">Hive</span>
      <p class="text-xs text-slate-500 dark:text-slate-400">Ruche connectée</p>
    </div>
  </div>
  
  <!-- Navigation -->
  <nav class="flex-1 flex flex-col gap-2 p-4">
    <div class="mb-4 px-4 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-500">
      Menu
    </div>
    
    <a
      href="/"
      class="nav-item flex items-center gap-4 rounded-xl px-4 py-3.5 text-sm font-medium transition-all duration-200 {currentPath === '/' ? 'bg-amber-100 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-white/5 hover:text-slate-800 dark:hover:text-slate-200'}"
    >
      <LayoutDashboard size={20} strokeWidth={currentPath === '/' ? 2.5 : 2} />
      Tableau de bord
      {#if currentPath === '/'}
        <div class="ml-auto w-1.5 h-1.5 rounded-full bg-amber-500 dark:bg-amber-400 shadow-neon"></div>
      {/if}
    </a>
    
    <a
      href="/data"
      class="nav-item flex items-center gap-4 rounded-xl px-4 py-3.5 text-sm font-medium transition-all duration-200 {currentPath === '/data' ? 'bg-amber-100 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-white/5 hover:text-slate-800 dark:hover:text-slate-200'}"
    >
      <BarChart3 size={20} strokeWidth={currentPath === '/data' ? 2.5 : 2} />
      Historique
      {#if currentPath === '/data'}
        <div class="ml-auto w-1.5 h-1.5 rounded-full bg-amber-500 dark:bg-amber-400 shadow-neon"></div>
      {/if}
    </a>
  </nav>
  
  <!-- Footer -->
  <div class="border-t border-slate-200 dark:border-white/5 p-4">
    <div class="glass-card p-4 bg-white dark:bg-dark-800">
      <div class="flex items-center gap-3">
        <div class="h-10 w-10 rounded-full bg-gradient-to-br from-amber-100 to-amber-50 dark:from-amber-400/20 dark:to-amber-600/20 flex items-center justify-center border border-amber-200 dark:border-amber-500/20">
          <span class="text-lg">🐝</span>
        </div>
        <div>
          <div class="text-sm font-medium text-slate-800 dark:text-slate-200">SmartHive</div>
          <div class="text-xs text-slate-500 flex items-center gap-1.5">
            <span class="w-1.5 h-1.5 rounded-full {getConnectionColor(hiveData.connectionStatus)}"></span>
            {getConnectionLabel(hiveData.connectionStatus)}
          </div>
        </div>
      </div>
    </div>
  </div>
</aside>
