<script>
  import { Bell, Menu, Sun, Moon, Wifi, WifiOff, Trash2 } from 'lucide-svelte';
  import { hiveData, clearAlerts } from '$lib/stores/hive.svelte.js';
  
  // Verifier le theme initial
  let isDark = $state(false);
  
  // Synchroniser avec le DOM au montage
  $effect(() => {
    isDark = document.documentElement.classList.contains('dark');
  });
  
  function toggleTheme() {
    isDark = !isDark;
    document.documentElement.classList.toggle('dark');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
  }
</script>

<header class="sticky top-0 z-30 flex h-16 lg:h-20 items-center gap-4 border-b border-slate-200 dark:border-white/5 bg-white dark:bg-dark-900 backdrop-blur-xl px-4 lg:px-8 transition-colors">
  <button class="lg:hidden flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 dark:bg-white/5 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-white/10 transition-colors">
    <Menu size={20} />
  </button>
  
  <div class="flex-1 min-w-0">
    <h1 class="text-lg lg:text-xl font-bold text-slate-800 dark:text-slate-100">
      <span class="text-amber-500">Smart</span>Hive
    </h1>
  </div>
  
  <div class="flex items-center gap-2 lg:gap-3">
    <!-- Connection status -->
    <div class="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10">
      {#if hiveData.connectionStatus === 'connected'}
        <Wifi size={14} class="text-green-500" />
        <span class="text-xs font-medium text-slate-600 dark:text-slate-300">Connecté</span>
      {:else}
        <WifiOff size={14} class="text-red-500" />
        <span class="text-xs font-medium text-slate-600 dark:text-slate-300">Hors ligne</span>
      {/if}
    </div>
    
    <!-- Theme toggle -->
    <button 
      onclick={toggleTheme}
      class="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 dark:bg-white/5 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-white/10 hover:text-amber-500 dark:hover:text-amber-400 transition-all"
      aria-label="Changer theme"
    >
      {#if isDark}
        <Sun size={18} />
      {:else}
        <Moon size={18} />
      {/if}
    </button>
    
    <!-- Notifications avec clear -->
    <button 
      onclick={clearAlerts}
      class="relative flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 dark:bg-white/5 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-white/10 hover:text-amber-500 dark:hover:text-amber-400 transition-all"
      aria-label="Effacer alertes"
      title="Effacer alertes"
    >
      <Bell size={18} />
      {#if hiveData.alerts.length > 0}
        <span class="absolute -top-1 -right-1 w-5 h-5 flex items-center justify-center rounded-full bg-amber-500 text-white text-[10px] font-bold">
          {hiveData.alerts.length}
        </span>
      {/if}
    </button>
  </div>
</header>
