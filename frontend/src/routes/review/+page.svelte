<script>
    import {
        ScanSearch,
        RefreshCw,
        Upload,
        Download,
        CheckCircle2,
        XCircle,
        Bot,
        ShieldAlert,
        SkipForward,
        PencilRuler,
        Sparkles,
        Bug,
        Workflow,
        Image as ImageIcon
    } from 'lucide-svelte';
    import { BACKEND_URL } from '$lib/config.js';
    import ReviewFrameStage from '$lib/components/review/ReviewFrameStage.svelte';

    const errorPresets = ['reflection', 'night_noise', 'wood_texture', 'shadow', 'occlusion', 'tiny_object', 'bad_bbox'];
    const defaultExportDir = 'C:\\Projets\\Ruche\\SmartHive\\smarthive-portfolio\\review_exports\\dataset_latest';

    let sessions = $state([]);
    let summary = $state({ queue_size: 0, reviewed: 0, auto_accepted: 0, total: 0, outcomes: {}, top_error_tags: [] });
    let queue = $state([]);
    let selectedEventId = $state('');
    let statusFilter = $state('pending');
    let sessionFilter = $state('');
    let customSessionPath = $state('');
    let exportDir = $state(defaultExportDir);
    let manualLabel = $state('');
    let manualBbox = $state([]);
    let notes = $state('');
    let errorTag = $state('');
    let bboxEditMode = $state(false);
    let loading = $state(false);
    let importing = $state(false);
    let exporting = $state(false);
    let decisionBusy = $state(false);
    let feedback = $state('');

    let selectedEvent = $derived(queue.find((event) => event.id === selectedEventId) ?? null);

    $effect(() => {
        Promise.all([loadSessions(), refreshReviewData()]).catch((error) => {
            feedback = `Chargement impossible: ${error.message}`;
        });
    });

    $effect(() => {
        window.addEventListener('keydown', handleKeydown);
        return () => window.removeEventListener('keydown', handleKeydown);
    });

    function reviewProgress() {
        if (!summary.total) return 0;
        return Math.round((summary.reviewed / summary.total) * 100);
    }

    async function fetchJson(url, options = {}) {
        const response = await fetch(url, options);
        if (!response.ok) {
            const detail = await response.text();
            throw new Error(detail || `HTTP ${response.status}`);
        }
        return response.json();
    }

    async function loadSessions() {
        sessions = await fetchJson(`${BACKEND_URL}/api/review/sessions`);
    }

    async function loadSummary() {
        summary = await fetchJson(`${BACKEND_URL}/api/review/summary`);
    }

    async function loadQueue() {
        const params = new URLSearchParams({
            status: statusFilter,
            limit: '48'
        });
        if (sessionFilter) params.set('session_name', sessionFilter);
        queue = await fetchJson(`${BACKEND_URL}/api/review/events?${params.toString()}`);

        if (queue.length === 0) {
            selectedEventId = '';
            resetDraft();
            return;
        }

        const stillVisible = queue.some((event) => event.id === selectedEventId);
        if (!stillVisible) {
            applySelection(queue[0].id);
        } else {
            hydrateDraft(selectedEvent);
        }
    }

    async function refreshReviewData() {
        loading = true;
        feedback = '';
        try {
            await Promise.all([loadSummary(), loadQueue()]);
        } finally {
            loading = false;
        }
    }

    function applySelection(eventId) {
        selectedEventId = eventId;
        hydrateDraft(queue.find((event) => event.id === eventId) ?? null);
    }

    function hydrateDraft(event) {
        if (!event) {
            resetDraft();
            return;
        }
        manualLabel = event.final_label || event.pred_label || '';
        manualBbox = event.final_bbox_xywhn?.length === 4 ? event.final_bbox_xywhn : event.bbox_xywhn || [];
        notes = event.review_notes || '';
        errorTag = event.error_tag || '';
        bboxEditMode = false;
    }

    function resetDraft() {
        manualLabel = '';
        manualBbox = [];
        notes = '';
        errorTag = '';
        bboxEditMode = false;
    }

    async function importSession(path) {
        importing = true;
        feedback = '';
        try {
            await fetchJson(`${BACKEND_URL}/api/review/import-session`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_path: path })
            });
            await Promise.all([loadSessions(), refreshReviewData()]);
            feedback = 'Session importee dans la review queue.';
        } catch (error) {
            feedback = `Import impossible: ${error.message}`;
        } finally {
            importing = false;
        }
    }

    async function exportDataset() {
        exporting = true;
        feedback = '';
        try {
            const result = await fetchJson(`${BACKEND_URL}/api/review/export`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ output_dir: exportDir })
            });
            feedback = `Dataset exporte vers ${result.output_dir}`;
        } catch (error) {
            feedback = `Export impossible: ${error.message}`;
        } finally {
            exporting = false;
        }
    }

    async function submitDecision(outcome, overrides = {}) {
        if (!selectedEvent || decisionBusy) return;

        const currentIndex = queue.findIndex((event) => event.id === selectedEvent.id);
        decisionBusy = true;
        feedback = '';

        try {
            await fetchJson(`${BACKEND_URL}/api/review/events/${encodeURIComponent(selectedEvent.id)}/decision`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    outcome,
                    final_label: overrides.final_label ?? manualLabel,
                    final_bbox_xywhn: overrides.final_bbox_xywhn ?? manualBbox,
                    notes,
                    error_tag: errorTag,
                    reviewer: 'mathis'
                })
            });
            await Promise.all([loadSummary(), loadQueue()]);
            const nextEvent = queue[currentIndex] ?? queue[Math.max(0, currentIndex - 1)] ?? null;
            if (nextEvent) {
                applySelection(nextEvent.id);
            }
        } catch (error) {
            feedback = `Decision impossible: ${error.message}`;
        } finally {
            decisionBusy = false;
        }
    }

    function handleKeydown(event) {
        const target = event.target;
        if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
        if (!selectedEvent) return;

        const key = event.key.toLowerCase();
        if (key === 'y') submitDecision('accept_yolo');
        if (key === 'q' && selectedEvent.qwen_label) submitDecision('accept_qwen');
        if (key === 'n') submitDecision('false_positive');
        if (key === 'a') submitDecision('relabel', { final_label: 'abeille' });
        if (key === 'f') submitDecision('relabel', { final_label: 'frelon' });
        if (key === 'u') submitDecision('uncertain');
        if (key === 'b') bboxEditMode = !bboxEditMode;
        if (key === 's') submitDecision('skip');
    }

    function assetUrl(event, kind) {
        if (!event) return '';
        return `${BACKEND_URL}/api/review/events/${encodeURIComponent(event.id)}/asset/${kind}?t=${encodeURIComponent(event.updated_at || '')}`;
    }

    function setTag(tag) {
        errorTag = errorTag === tag ? '' : tag;
    }

    function badgeClass(label) {
        if (label === 'frelon') return 'bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300';
        if (label === 'abeille') return 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300';
        if (label === 'uncertain') return 'bg-slate-200 text-slate-700 dark:bg-white/10 dark:text-slate-200';
        return 'bg-slate-200 text-slate-700 dark:bg-white/10 dark:text-slate-200';
    }

    function outcomeTone(status) {
        if (status === 'pending') return 'text-rose-500';
        if (status === 'auto_accepted') return 'text-cyan-500';
        if (status === 'reviewed') return 'text-emerald-500';
        return 'text-slate-500';
    }
</script>

<div class="mx-auto flex max-w-[1600px] flex-col gap-6">
    <section class="relative overflow-hidden rounded-[32px] border border-slate-200 bg-gradient-to-br from-slate-950 via-slate-900 to-slate-800 p-6 text-white shadow-[0_32px_120px_-44px_rgba(15,23,42,0.85)] dark:border-white/10 lg:p-8">
        <div class="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(251,191,36,0.28),transparent_38%),radial-gradient(circle_at_bottom_right,rgba(45,212,191,0.18),transparent_26%)]"></div>
        <div class="relative grid gap-6 xl:grid-cols-[1.5fr,1fr]">
            <div class="space-y-4">
                <div class="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.24em] text-amber-200">
                    <Workflow size={14} />
                    Review Cockpit
                </div>
                <div class="space-y-2">
                    <h2 class="text-3xl font-semibold tracking-tight lg:text-5xl">Boucle locale de review et d'active learning</h2>
                    <p class="max-w-3xl text-sm text-slate-300 lg:text-base">
                        YOLO propose, Qwen critique, tu corriges en une touche, puis le systeme exporte un dataset propre pour le prochain fine-tuning.
                    </p>
                </div>
                <div class="grid gap-3 sm:grid-cols-3">
                    <div class="rounded-3xl border border-white/10 bg-white/5 p-4">
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-400">Queue</p>
                        <p class="mt-2 text-3xl font-semibold">{summary.queue_size || 0}</p>
                    </div>
                    <div class="rounded-3xl border border-white/10 bg-white/5 p-4">
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-400">Reviewed</p>
                        <p class="mt-2 text-3xl font-semibold">{summary.reviewed || 0}</p>
                    </div>
                    <div class="rounded-3xl border border-white/10 bg-white/5 p-4">
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-400">Progress</p>
                        <p class="mt-2 text-3xl font-semibold">{reviewProgress()}%</p>
                    </div>
                </div>
            </div>

            <div class="rounded-[28px] border border-white/10 bg-white/6 p-5 backdrop-blur">
                <div class="mb-4 flex items-center justify-between">
                    <div>
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-400">Sessions pipeline</p>
                        <h3 class="mt-2 text-xl font-semibold">Import rapide</h3>
                    </div>
                    <button
                        class="inline-flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/5 text-slate-200 transition hover:border-amber-300/50 hover:text-amber-200"
                        onclick={() => Promise.all([loadSessions(), refreshReviewData()])}
                    >
                        <RefreshCw size={18} class={loading ? 'animate-spin' : ''} />
                    </button>
                </div>
                <div class="space-y-3">
                    {#each sessions.slice(0, 4) as session}
                        <button
                            class="w-full rounded-3xl border border-white/10 bg-black/20 p-4 text-left transition hover:border-amber-300/40 hover:bg-white/8"
                            onclick={() => importSession(session.path)}
                            disabled={importing}
                        >
                            <div class="flex items-center justify-between gap-3">
                                <div>
                                    <p class="text-sm font-semibold text-white">{session.name}</p>
                                    <p class="mt-1 text-xs text-slate-400">{session.pipeline_records ?? 0} records • {session.imported_total ?? 0} deja en base</p>
                                </div>
                                <span class="rounded-full border border-amber-300/30 bg-amber-400/10 px-3 py-1 text-[11px] uppercase tracking-[0.18em] text-amber-200">
                                    <Upload size={14} class="mr-1 inline" />
                                    Import
                                </span>
                            </div>
                        </button>
                    {/each}
                </div>

                <div class="mt-4 space-y-2">
                    <input
                        bind:value={customSessionPath}
                        class="w-full rounded-2xl border border-white/10 bg-black/25 px-4 py-3 text-sm text-white placeholder:text-slate-500"
                        placeholder="Chemin manuel vers une session ou review.csv"
                    />
                    <button class="btn-primary w-full rounded-2xl py-3" onclick={() => importSession(customSessionPath)} disabled={importing || !customSessionPath}>
                        {importing ? 'Import en cours...' : 'Importer ce chemin'}
                    </button>
                </div>
            </div>
        </div>
    </section>

    <section class="grid gap-6 xl:grid-cols-[1.45fr,0.9fr]">
        <div class="space-y-6">
            <div class="glass-card overflow-hidden p-4 lg:p-6">
                <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-500 dark:text-slate-400">Focus item</p>
                        <h3 class="mt-2 text-2xl font-semibold text-slate-900 dark:text-white">
                            {selectedEvent ? selectedEvent.id.split(':').at(-1) : 'Aucun item'}
                        </h3>
                    </div>
                    <div class="flex flex-wrap gap-2">
                        <select bind:value={statusFilter} onchange={refreshReviewData} class="rounded-2xl border border-slate-200 bg-white px-4 py-2 text-sm text-slate-700 dark:border-white/10 dark:bg-slate-900 dark:text-slate-200">
                            <option value="pending">Focus queue</option>
                            <option value="reviewed">Reviewed</option>
                            <option value="auto_accepted">Auto accepted</option>
                            <option value="all">All</option>
                        </select>
                        <select bind:value={sessionFilter} onchange={refreshReviewData} class="rounded-2xl border border-slate-200 bg-white px-4 py-2 text-sm text-slate-700 dark:border-white/10 dark:bg-slate-900 dark:text-slate-200">
                            <option value="">Toutes les sessions</option>
                            {#each sessions as session}
                                <option value={session.name}>{session.name}</option>
                            {/each}
                        </select>
                    </div>
                </div>

                {#if selectedEvent}
                    <div class="grid gap-5 2xl:grid-cols-[1.1fr,1fr]">
                        <div class="space-y-4">
                            <div class="overflow-hidden rounded-[28px] border border-slate-200 bg-slate-950 p-3 shadow-[0_24px_80px_-40px_rgba(15,23,42,0.7)] dark:border-white/10">
                                <div class="mb-3 flex items-center justify-between">
                                    <p class="text-[11px] uppercase tracking-[0.24em] text-slate-400">Crop spotlight</p>
                                    <span class="rounded-full px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] {badgeClass(selectedEvent.pred_label)}">
                                        {selectedEvent.pred_label || 'none'} • {selectedEvent.pred_confidence}
                                    </span>
                                </div>
                                <img src={assetUrl(selectedEvent, 'crop')} alt="crop" class="aspect-square w-full rounded-[22px] object-contain bg-black/80" />
                            </div>

                            <ReviewFrameStage
                                title="Frame context"
                                imageUrl={assetUrl(selectedEvent, 'frame')}
                                originalBox={selectedEvent.bbox_xywhn || []}
                                manualBox={manualBbox}
                                editable={bboxEditMode}
                                onBoxChange={(nextBox) => manualBbox = nextBox}
                            />
                        </div>
                        <div class="space-y-4">
                            <div class="rounded-[28px] border border-slate-200 bg-slate-50 p-5 dark:border-white/10 dark:bg-slate-900/70">
                                <div class="flex items-center justify-between gap-3">
                                    <div>
                                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-500 dark:text-slate-400">Inference panel</p>
                                        <h4 class="mt-2 text-lg font-semibold text-slate-900 dark:text-white">Triangulation locale</h4>
                                    </div>
                                    <span class="text-xs font-semibold uppercase tracking-[0.18em] {outcomeTone(selectedEvent.review_status)}">
                                        {selectedEvent.review_status}
                                    </span>
                                </div>

                                <div class="mt-5 grid gap-3 sm:grid-cols-2">
                                    <div class="rounded-3xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-black/20">
                                        <p class="text-[11px] uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400">YOLO</p>
                                        <div class="mt-3 flex items-center justify-between">
                                            <span class="rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-[0.16em] {badgeClass(selectedEvent.pred_label)}">{selectedEvent.pred_label}</span>
                                            <span class="font-mono text-sm text-slate-600 dark:text-slate-300">{selectedEvent.pred_confidence}</span>
                                        </div>
                                    </div>

                                    <div class="rounded-3xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-black/20">
                                        <p class="text-[11px] uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400">Qwen</p>
                                        <div class="mt-3 flex items-center justify-between">
                                            <span class="rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-[0.16em] {badgeClass(selectedEvent.qwen_label || 'uncertain')}">{selectedEvent.qwen_label || 'n/a'}</span>
                                            <span class="font-mono text-sm text-slate-600 dark:text-slate-300">{selectedEvent.qwen_confidence || '-'}</span>
                                        </div>
                                    </div>
                                </div>

                                <div class="mt-4 rounded-3xl border border-dashed border-slate-300 bg-white/70 p-4 dark:border-white/10 dark:bg-white/5">
                                    <div class="flex items-start gap-3">
                                        <Bot size={18} class="mt-0.5 text-cyan-500" />
                                        <div>
                                            <p class="text-[11px] uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400">Qwen rationale</p>
                                            <p class="mt-2 text-sm text-slate-700 dark:text-slate-200">{selectedEvent.qwen_reason || 'Pas de commentaire fourni pour ce crop.'}</p>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <div class="rounded-[28px] border border-slate-200 bg-white p-5 dark:border-white/10 dark:bg-slate-950/70">
                                <div class="mb-4 flex items-center justify-between">
                                    <div>
                                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-500 dark:text-slate-400">Decision</p>
                                        <h4 class="mt-2 text-lg font-semibold text-slate-900 dark:text-white">Validation rapide</h4>
                                    </div>
                                    <button
                                        class="inline-flex items-center gap-2 rounded-2xl border border-slate-200 px-3 py-2 text-xs font-semibold uppercase tracking-[0.18em] text-slate-600 transition hover:border-amber-400 hover:text-amber-600 dark:border-white/10 dark:text-slate-300 dark:hover:border-amber-400 dark:hover:text-amber-300"
                                        onclick={() => bboxEditMode = !bboxEditMode}
                                    >
                                        <PencilRuler size={14} />
                                        {bboxEditMode ? 'Lock box' : 'Edit box'}
                                    </button>
                                </div>

                                <div class="grid gap-3 sm:grid-cols-2">
                                    <button class="btn-primary flex items-center justify-center gap-2 rounded-2xl py-3" onclick={() => submitDecision('accept_yolo')} disabled={decisionBusy}>
                                        <CheckCircle2 size={18} />
                                        Accept YOLO
                                    </button>
                                    <button class="flex items-center justify-center gap-2 rounded-2xl border border-cyan-300 bg-cyan-50 py-3 text-sm font-semibold text-cyan-700 transition hover:bg-cyan-100 dark:border-cyan-400/30 dark:bg-cyan-400/10 dark:text-cyan-200 dark:hover:bg-cyan-400/15" onclick={() => submitDecision('accept_qwen')} disabled={decisionBusy || !selectedEvent.qwen_label}>
                                        <Sparkles size={18} />
                                        Accept Qwen
                                    </button>
                                    <button class="flex items-center justify-center gap-2 rounded-2xl border border-slate-200 bg-white py-3 text-sm font-semibold text-slate-700 transition hover:border-amber-400 hover:text-amber-700 dark:border-white/10 dark:bg-white/5 dark:text-slate-200 dark:hover:border-amber-400" onclick={() => submitDecision('relabel', { final_label: 'abeille' })} disabled={decisionBusy}>
                                        <Bug size={18} />
                                        Set abeille
                                    </button>
                                    <button class="flex items-center justify-center gap-2 rounded-2xl border border-slate-200 bg-white py-3 text-sm font-semibold text-slate-700 transition hover:border-rose-400 hover:text-rose-700 dark:border-white/10 dark:bg-white/5 dark:text-slate-200 dark:hover:border-rose-400" onclick={() => submitDecision('relabel', { final_label: 'frelon' })} disabled={decisionBusy}>
                                        <ShieldAlert size={18} />
                                        Set frelon
                                    </button>
                                    <button class="flex items-center justify-center gap-2 rounded-2xl border border-rose-300 bg-rose-50 py-3 text-sm font-semibold text-rose-700 transition hover:bg-rose-100 dark:border-rose-400/30 dark:bg-rose-500/10 dark:text-rose-200" onclick={() => submitDecision('false_positive')} disabled={decisionBusy}>
                                        <XCircle size={18} />
                                        False positive
                                    </button>
                                    <button class="flex items-center justify-center gap-2 rounded-2xl border border-slate-300 bg-slate-100 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-200 dark:border-white/10 dark:bg-white/5 dark:text-slate-200 dark:hover:bg-white/10" onclick={() => submitDecision('uncertain')} disabled={decisionBusy}>
                                        <SkipForward size={18} />
                                        Uncertain
                                    </button>
                                </div>

                                <div class="mt-4 grid gap-3">
                                    <label for="review-final-label" class="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500 dark:text-slate-400">Final label</label>
                                    <div class="flex gap-2">
                                        <input id="review-final-label" bind:value={manualLabel} class="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 dark:border-white/10 dark:bg-white/5 dark:text-slate-200" placeholder="abeille / frelon" />
                                        <button class="rounded-2xl border border-amber-300 bg-amber-50 px-4 text-sm font-semibold text-amber-700 dark:border-amber-400/30 dark:bg-amber-500/10 dark:text-amber-200" onclick={() => submitDecision(bboxEditMode ? 'bbox_fixed' : 'relabel')} disabled={decisionBusy || !manualLabel}>
                                            Save
                                        </button>
                                    </div>

                                    <p class="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500 dark:text-slate-400">Error taxonomy</p>
                                    <div class="flex flex-wrap gap-2">
                                        {#each errorPresets as tag}
                                            <button
                                                class="rounded-full border px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.14em] transition {errorTag === tag ? 'border-amber-400 bg-amber-100 text-amber-800 dark:border-amber-400 dark:bg-amber-500/10 dark:text-amber-200' : 'border-slate-200 bg-slate-100 text-slate-600 dark:border-white/10 dark:bg-white/5 dark:text-slate-300'}"
                                                onclick={() => setTag(tag)}
                                            >
                                                {tag}
                                            </button>
                                        {/each}
                                    </div>

                                    <textarea bind:value={notes} rows="3" class="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 dark:border-white/10 dark:bg-white/5 dark:text-slate-200" placeholder="Notes rapides sur l'erreur, le contexte ou la correction."></textarea>
                                </div>
                            </div>
                        </div>
                    </div>
                {:else}
                    <div class="flex min-h-[420px] flex-col items-center justify-center gap-4 rounded-[28px] border border-dashed border-slate-300 bg-slate-50 p-8 text-center dark:border-white/10 dark:bg-white/5">
                        <ScanSearch size={44} class="text-slate-400" />
                        <div>
                            <h3 class="text-2xl font-semibold text-slate-800 dark:text-white">Queue vide</h3>
                            <p class="mt-2 max-w-xl text-sm text-slate-500 dark:text-slate-400">
                                Importe une session pipeline pour remplir le cockpit, ou attends les prochains events live.
                            </p>
                        </div>
                    </div>
                {/if}
            </div>
        </div>
        <div class="space-y-6">
            <div class="glass-card p-5">
                <div class="flex items-center gap-3">
                    <div class="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-amber-200 to-amber-100 text-amber-700 dark:from-amber-500/20 dark:to-amber-400/10 dark:text-amber-300">
                        <Download size={22} />
                    </div>
                    <div>
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-500 dark:text-slate-400">Export</p>
                        <h3 class="mt-2 text-lg font-semibold text-slate-900 dark:text-white">Dataset YOLO revu</h3>
                    </div>
                </div>
                <div class="mt-4 space-y-3">
                    <input bind:value={exportDir} class="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 dark:border-white/10 dark:bg-white/5 dark:text-slate-200" />
                    <button class="btn-primary w-full rounded-2xl py-3" onclick={exportDataset} disabled={exporting}>
                        {exporting ? 'Export en cours...' : 'Exporter les frames revues'}
                    </button>
                </div>
            </div>

            <div class="glass-card p-5">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-500 dark:text-slate-400">Keyboard</p>
                        <h3 class="mt-2 text-lg font-semibold text-slate-900 dark:text-white">Raccourcis</h3>
                    </div>
                    <ImageIcon size={18} class="text-slate-400" />
                </div>
                <div class="mt-4 grid gap-2">
                    {#each [['Y','accept YOLO'], ['Q','accept Qwen'], ['A','set abeille'], ['F','set frelon'], ['N','false positive'], ['U','uncertain'], ['B','edit bbox'], ['S','skip']] as shortcut}
                        <div class="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 dark:border-white/10 dark:bg-white/5">
                            <span class="text-sm text-slate-700 dark:text-slate-200">{shortcut[1]}</span>
                            <kbd class="rounded-xl border border-slate-300 bg-white px-3 py-1 text-xs font-bold uppercase tracking-[0.2em] text-slate-600 dark:border-white/10 dark:bg-slate-950 dark:text-slate-300">{shortcut[0]}</kbd>
                        </div>
                    {/each}
                </div>
            </div>

            <div class="glass-card p-5">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-[11px] uppercase tracking-[0.24em] text-slate-500 dark:text-slate-400">Queue</p>
                        <h3 class="mt-2 text-lg font-semibold text-slate-900 dark:text-white">Priorites</h3>
                    </div>
                    <span class="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-600 dark:border-white/10 dark:bg-white/5 dark:text-slate-300">
                        {queue.length} items
                    </span>
                </div>

                <div class="mt-4 space-y-3">
                    {#each queue.slice(0, 12) as event}
                        <button
                            class="flex w-full items-center gap-3 rounded-[24px] border p-3 text-left transition {selectedEventId === event.id ? 'border-amber-400 bg-amber-50 dark:border-amber-400 dark:bg-amber-500/10' : 'border-slate-200 bg-white hover:border-slate-300 dark:border-white/10 dark:bg-white/5 dark:hover:border-white/20'}"
                            onclick={() => applySelection(event.id)}
                        >
                            <img src={assetUrl(event, 'crop')} alt={event.id} class="h-16 w-16 rounded-2xl bg-black/80 object-cover" />
                            <div class="min-w-0 flex-1">
                                <div class="flex items-center gap-2">
                                    <span class="rounded-full px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.16em] {badgeClass(event.pred_label)}">{event.pred_label}</span>
                                    <span class="font-mono text-xs text-slate-500 dark:text-slate-400">{event.pred_confidence}</span>
                                </div>
                                <p class="mt-2 truncate text-sm font-medium text-slate-800 dark:text-slate-100">{event.id.split(':').at(-1)}</p>
                                <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">{event.source_name}</p>
                            </div>
                        </button>
                    {/each}
                </div>
            </div>
        </div>
    </section>

    {#if feedback}
        <div class="rounded-3xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm text-amber-800 dark:border-amber-400/20 dark:bg-amber-500/10 dark:text-amber-200">
            {feedback}
        </div>
    {/if}
</div>
