<script>
  import { LayoutDashboard, BarChart3 } from 'lucide-svelte';
  import { page } from '$app/stores';

  let currentPath = $derived($page.url.pathname);
</script>

<nav class="fixed bottom-0 left-0 right-0 z-40 lg:hidden bg-white dark:bg-dark-900 border-t border-slate-200 dark:border-white/5">
  <div class="flex h-16 items-center justify-around px-6">
    <a
      href="/"
      class="flex flex-col items-center gap-1 px-4 py-2 rounded-xl transition-all {currentPath === '/' ? 'text-amber-500 bg-amber-50 dark:bg-amber-500/10' : 'text-slate-500 dark:text-slate-400'}"
    >
      <LayoutDashboard size={22} strokeWidth={currentPath === '/' ? 2.5 : 2} />
      <span class="text-[10px]">Tableau de bord</span>
    </a>
    <a
      href="/data"
      class="flex flex-col items-center gap-1 px-4 py-2 rounded-xl transition-all {currentPath === '/data' ? 'text-amber-500 bg-amber-50 dark:bg-amber-500/10' : 'text-slate-500 dark:text-slate-400'}"
    >
      <BarChart3 size={22} strokeWidth={currentPath === '/data' ? 2.5 : 2} />
      <span class="text-[10px]">Historique</span>
    </a>
  </div>
</nav>
