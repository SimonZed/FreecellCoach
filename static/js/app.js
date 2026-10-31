/* =========================================================================
   FreeCell Coach — application cliente.
   Aucun framework : DOM natif, appels JSON au serveur Flask, rendu des cartes
   SVG. Le serveur reste la source de vérité pour chaque coup.
   ========================================================================= */
(() => {
  "use strict";

  const T = (key, fallback = "") => (window.FC_TEXTS && window.FC_TEXTS[key]) || fallback || key;
  const SUITS = ["C", "D", "H", "S"];
  const SUIT_SYMBOL = { C: "♣", D: "♦", H: "♥", S: "♠" };
  const SUIT_NAME = { C: "trèfle", D: "carreau", H: "cœur", S: "pique" };
  const RED = new Set(["D", "H"]);
  const LEVELS = [1, 2, 3, 4, 5];
  const LEVEL_NAMES = { 1: "Débutant", 2: "Intermédiaire", 3: "Confirmé", 4: "Avancé", 5: "Expert" };
  const RESULT_LABELS = { won: "gagnée", lost: "perdue", abandoned: "abandonnée" };
  const resultWord = (result) => RESULT_LABELS[result] || "—";
  const cardFormat = (code) => window.FC_CARD_FORMATS?.cards?.[code] || "svg";
  const cardSrc = (code) => `/static/cards/${encodeURIComponent(code)}.${cardFormat(code)}`;
  const PLAN_ICONS = {
    low_card: "A", empty_column: "▢", blocked: "!", king: "♔",
    supermove: "⇢", freecell: "▣", foundation: "♠",
  };

  const DEFAULT_PREFS = {
    theme: "light",
    animations: true,
    speed: 1,
    autoPlay: Boolean(window.FC_BOOT?.auto_play),
    noNet: Boolean(window.FC_BOOT?.no_net),
    hintLevel: "medium",
    defaultLevel: 1,
  };

  const state = {
    game: null,
    pool: null,
    lessons: Array.isArray(window.FC_LESSONS) ? window.FC_LESSONS : [],
    prefs: { ...DEFAULT_PREFS },
    selected: null,
    hint: null,
    hintTarget: null,
    bannerDismissed: false,
    checkToken: 0,
    timerId: null,
    timerBase: 0,
    timerStart: 0,
    busy: false,
    dragHandled: false,
    animateCode: null,
    lastAlerts: [],
    lastAlertsSet: false,
    modal: null,
    demo: { active: false, steps: [], index: 0, state: null, timer: null, playing: false },
    newDealTab: "level",
    newDealLevel: 1,
    newDealCells: 4,
    stats: null,
  };

  const $ = (id) => document.getElementById(id);
  const refs = {};

  // ==================================================================
  // Initialisation
  // ==================================================================
  document.addEventListener("DOMContentLoaded", init);

  async function init() {
    cacheRefs();
    applyTexts();
    loadPrefs();
    applyPrefs();
    bindEvents();
    if (window.FC_BOOT?.pool_enabled) {
      setInterval(refreshPool, 20000);
    }
    await refreshPool();
    try {
      const stats = await api("/api/stats");
      state.stats = stats;
      state.prefs.defaultLevel = clamp(stats.suggested_level || 1, 1, 5);
      renderPoolBars();
    } catch (_) { /* le jeu reste utilisable sans statistiques */ }

    let last = null;
    try { last = JSON.parse(localStorage.getItem("fc_last_deal") || "null"); } catch (_) {}
    const params = last && last.source
      ? last
      : { source: "pool", level: state.prefs.defaultLevel || 1 };
    await startNewDeal(params);
  }

  function cacheRefs() {
    [
      "deal-label", "deal-level", "deal-title", "deal-subtitle", "level-orb", "level-number",
      "difficulty-row", "difficulty-label", "difficulty-dots", "difficulty-meta",
      "deal-solution-length", "deal-min-cells", "deal-source", "freecells", "foundations",
      "freecells-count", "foundations-count", "board", "board-panel", "metric-moves",
      "metric-time", "metric-hints", "metric-errors", "metric-check", "btn-undo", "btn-redo",
      "plan-list", "plan-summary", "hint-output", "analysis-content", "journal-list",
      "journal-count", "summary-panel", "summary-content", "pool-bars", "pool-total",
      "check-banner", "check-banner-icon", "check-banner-title", "check-banner-text",
      "btn-last-safe", "demo-bar", "demo-step", "demo-text", "demo-prev", "demo-play",
      "demo-next", "demo-close", "loading-overlay", "loading-text", "toast-stack",
      "modal-root", "last-move-block", "last-move-badge", "last-move-text", "last-move-labels",
      "coach-check", "check-dot", "check-text", "tab-coach", "tab-analysis", "tab-journal",
    ].forEach((id) => { refs[id.replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = $(id); });
  }

  function applyTexts() {
    document.querySelectorAll("[data-i18n]").forEach((node) => {
      const key = node.getAttribute("data-i18n");
      const text = T(key);
      if (text && text !== key) node.textContent = text;
    });
  }

  function loadPrefs() {
    try {
      const raw = localStorage.getItem("fc_prefs");
      if (raw) Object.assign(state.prefs, JSON.parse(raw));
    } catch (_) {}
    state.prefs.defaultLevel = clamp(Number(state.prefs.defaultLevel) || 1, 1, 5);
    state.prefs.speed = clamp(Number(state.prefs.speed) || 1, 0.5, 3);
  }

  function savePrefs() {
    try { localStorage.setItem("fc_prefs", JSON.stringify(state.prefs)); } catch (_) {}
  }

  function applyPrefs() {
    document.documentElement.dataset.theme = state.prefs.theme === "dark" ? "dark" : "light";
    document.documentElement.classList.toggle("no-animations", !state.prefs.animations);
  }

  // ==================================================================
  // API et utilitaires
  // ==================================================================
  async function api(path, options = {}) {
    const opts = { ...options };
    opts.headers = { ...(options.headers || {}) };
    if (opts.body && typeof opts.body !== "string") {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    const response = await fetch(path, opts);
    let data = null;
    try { data = await response.json(); } catch (_) {}
    if (!response.ok) {
      const error = new Error(data?.error || `Erreur HTTP ${response.status}`);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));

  function cardLabel(code) {
    if (!code) return "Carte";
    const suit = code.slice(-1);
    const rank = code.slice(0, -1);
    const ranks = { A: "As", T: "10", J: "Valet", Q: "Dame", K: "Roi" };
    return `${ranks[rank] || rank} de ${SUIT_NAME[suit] || suit}`;
  }

  function miniCard(code) {
    if (!code) return "";
    const suit = code.slice(-1);
    const rank = code.slice(0, -1);
    const label = rank === "T" ? "10" : (rank === "J" ? "V" : rank === "Q" ? "D" : rank === "K" ? "R" : rank);
    return `<span class="mini-card ${RED.has(suit) ? "red" : "black"}">${esc(label)}${SUIT_SYMBOL[suit] || ""}</span>`;
  }

  function formatTime(seconds) {
    const total = Math.max(0, Math.floor(seconds || 0));
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  }

  function setBusy(value, text) {
    state.busy = Boolean(value);
    document.body.classList.toggle("is-busy", state.busy);
    if (text) showLoading(text);
    else if (!value) hideLoading();
    updateControls();
  }

  function showLoading(text) {
    if (!refs.loadingOverlay) return;
    refs.loadingText.textContent = text || "Chargement…";
    refs.loadingOverlay.hidden = false;
  }
  function hideLoading() { if (refs.loadingOverlay) refs.loadingOverlay.hidden = true; }

  function toast(title, text = "", type = "info", timeout = 5200) {
    const node = document.createElement("div");
    node.className = `toast ${type}`;
    node.innerHTML = `<div><strong>${esc(title)}</strong>${text ? `<p>${esc(text)}</p>` : ""}</div><button class="toast-close" aria-label="Fermer">✕</button>`;
    node.querySelector(".toast-close").addEventListener("click", () => node.remove());
    refs.toastStack.appendChild(node);
    if (timeout > 0) setTimeout(() => node.remove(), timeout);
    while (refs.toastStack.children.length > 5) refs.toastStack.firstElementChild.remove();
  }

  async function refreshPool() {
    try {
      state.pool = await api("/api/pool");
      renderPoolBars();
    } catch (_) {}
  }

  // ==================================================================
  // Nouvelle donne
  // ==================================================================
  async function startNewDeal({ source = "pool", level = 1, number = null, seed = null, cells = 4 } = {}) {
    closeModal();
    stopDemo();
    clearSelection();
    stopCheckPolling();
    hideCheckBanner();
    setBusy(false);
    const loadingText = source === "ms"
      ? "Vérification de la donne Microsoft…"
      : source === "random"
        ? "Vérification de la donne aléatoire…"
        : "Préparation d'une donne vérifiée…";
    showLoading(loadingText);
    try {
      const params = new URLSearchParams({
        source,
        auto_play: state.prefs.autoPlay ? "1" : "0",
        no_net: state.prefs.noNet ? "1" : "0",
      });
      if (source === "pool") params.set("level", String(level));
      if (source === "ms" && number != null) params.set("number", String(number));
      if (source === "random" && seed != null && seed !== "") params.set("seed", String(seed));
      params.set("cells", String(clamp(Number(cells) || 4, 0, 4)));
      const data = await api(`/api/deal/new?${params.toString()}`);
      state.animateCode = null;
      applyGame(data);
      try { localStorage.setItem("fc_last_deal", JSON.stringify({
        source,
        level: data.deal?.level || level,
        cells: data.deal?.freecells_count ?? cells,
        ...(source === "ms" ? { number: data.deal?.number ?? number } : {}),
        ...(source === "random" ? { seed: data.deal?.seed ?? seed } : {}),
      })); } catch (_) {}
      hideLoading();
      if (data.auto_moves?.length) toast("Auto-play", autoMovesText(data.auto_moves), "ok", 3600);
      if (data.plan) renderPlan(data.plan);
      refreshPool();
      state.checkToken++;
      if (data.check?.status === "pending") pollCheck();
    } catch (error) {
      hideLoading();
      toast("Impossible de lancer la donne", error.message || T("error.network"), "danger", 8000);
      renderEmptyWelcome();
    }
  }

  function cardSymbol(code) {
    if (!code) return "?";
    const suit = code.slice(-1);
    const rank = code.slice(0, -1);
    const label = rank === "T" ? "10" : rank === "J" ? "V" : rank === "Q" ? "D" : rank === "K" ? "R" : rank;
    return `${label}${SUIT_SYMBOL[suit] || suit}`;
  }

  function autoMovesText(moves) {
    if (!moves?.length) return "";
    const cards = moves.map((move) => cardSymbol(move.card)).join(", ");
    return `${cards} ${moves.length > 1 ? "montent" : "monte"} en fondation automatiquement.`;
  }

  function applyGame(data) {
    state.game = data;
    state.selected = null;
    state.hint = null;
    state.hintTarget = null;
    state.bannerDismissed = false;
    state.busy = false;
    state.checkToken++;
    setBusy(false);
    renderGameHeader();
    renderBoard();
    renderMetrics();
    renderPlan(data.plan || null);
    renderAnalysis(data.analysis || data.plan?.analysis || null);
    renderJournal();
    renderSummary();
    hideCheckBanner();
    renderCheck(data.check || null);
    renderLastMove(data.last_move || null);
    renderHint();
    updateControls();
    startTimer(data.elapsed || 0);
    showAlerts(data.alerts || []);
    if (data.last_move) renderLastMove(data.last_move, data.alerts || []);
    if (data.finished === "won") {
      toast(T("ui.win"), T("ui.deal_won"), "ok", 8000);
    }
    if (data.message && !["Coup joué.", "Nouvelle donne prête.", "Position importée prête."].includes(data.message)) {
      toast("Coach", data.message, "info", 3200);
    }
    if (data.check?.status === "pending") pollCheck();
  }

  function renderEmptyWelcome() {
    state.game = null;
    state.selected = null;
    state.hint = null;
    state.hintTarget = null;
    refs.dealLabel.textContent = "Aucune donne";
    refs.dealLevel.textContent = "Niv. 1";
    refs.dealTitle.textContent = "Bienvenue";
    refs.dealSubtitle.textContent = "Choisissez une donne pour commencer.";
    refs.board.innerHTML = "";
    refs.freecells.innerHTML = "";
    refs.foundations.innerHTML = "";
    refs.planList.innerHTML = `<p class="empty-note">Cliquez sur « Nouvelle donne » pour commencer.</p>`;
    refs.planSummary.textContent = "";
    refs.analysisContent.innerHTML = `<p class="empty-note">Aucune position chargée.</p>`;
    refs.journalList.innerHTML = `<li class="empty-note">Aucun coup joué.</li>`;
    refs.summaryPanel.hidden = true;
    stopTimer();
    updateControls();
  }

  // ==================================================================
  // Rendu principal
  // ==================================================================
  function renderGameHeader() {
    if (!state.game) return;
    const deal = state.game.deal || {};
    const level = clamp(Number(deal.level) || 1, 1, 5);
    const difficulty = deal.difficulty || {};
    const cells = deal.freecells_count != null ? Number(deal.freecells_count) : 4;
    const variantSuffix = cells !== 4 ? ` · variante ${cells} cellule${cells > 1 ? "s" : ""}` : "";
    refs.dealLabel.textContent = (deal.label || T("ui.deal")) + variantSuffix;
    refs.dealLevel.textContent = `${T("ui.level_short")} ${level}`;
    refs.dealTitle.textContent = deal.label || T("ui.deal");
    refs.dealSubtitle.textContent = variantSuffix
      ? `Variante ${cells} cellule${cells > 1 ? "s" : ""} — ${difficulty.description || T(`level.desc.${level}`, "")}`
      : (difficulty.description || T(`level.desc.${level}`, ""));
    refs.levelNumber.textContent = String(level);
    refs.difficultyLabel.textContent = difficulty.label || T(`level.${level}`, LEVEL_NAMES[level]);
    refs.difficultyDots.innerHTML = LEVELS.map((n) => `<i class="${n <= level ? "on" : ""}"></i>`).join("");
    refs.difficultyMeta.textContent = difficulty.score != null ? `${Math.round(difficulty.score)} / 100` : "";
    refs.dealSolutionLength.textContent = deal.solution_length != null ? `${deal.solution_length} coups` : "—";
    refs.dealMinCells.textContent = deal.min_freecells != null ? `${deal.min_freecells}` : "—";
    refs.dealSource.textContent = (deal.source_label || (deal.source === "ms" ? "Microsoft" : deal.source === "random" ? "Aléatoire" : "Réservoir")) + (cells !== 4 ? ` · ${cells} cell.` : "");
  }

  function renderMetrics(snapshot = null) {
    if (!state.game) return;
    refs.metricMoves.textContent = String(state.game.moves || 0);
    refs.metricHints.textContent = String(state.game.hints || 0);
    refs.metricErrors.textContent = String(state.game.errors || 0);
    const view = snapshot || state.game.state;
    const cells = view?.freecells || [];
    refs.freecellsCount.textContent = `${cells.filter((x) => !x).length}/${cells.length}`;
    const total = (view?.foundations || []).reduce((a, b) => a + b, 0);
    refs.foundationsCount.textContent = `${total}/52`;
  }

  function renderBoard() {
    const game = state.game;
    if (!game) return;
    const boardState = state.demo.active ? state.demo.state : game.state;
    if (!boardState) return;
    const interactive = !state.demo.active && !game.finished && !state.busy;
    const legal = interactive ? (game.legal_moves || []) : [];
    const lastCode = state.animateCode;
    state.animateCode = null;

    refs.freecells.innerHTML = "";
    const cells = boardState.freecells || [];
    refs.freecells.style.gridTemplateColumns = `repeat(${Math.max(1, cells.length)}, var(--card-w))`;
    cells.forEach((code, index) => {
      const slot = document.createElement("div");
      slot.className = "slot" + (code ? " filled" : " empty");
      slot.dataset.cell = String(index);
      slot.addEventListener("click", (event) => {
        event.stopPropagation();
        onFreecellClick(index);
      });
      attachDropEvents(slot, "freecell", index);
      if (code) {
        const hasMove = legal.some((move) => move.source === "freecell" && move.source_index === index);
        const card = document.createElement("div");
        card.className = "slot-card" + (lastCode === code ? " just-moved" : "");
        card.dataset.location = "freecell";
        card.dataset.index = String(index);
        card.dataset.depth = "0";
        card.innerHTML = `<img src="${cardSrc(code)}" alt="${esc(cardLabel(code))}" draggable="false">`;
        card.draggable = interactive && hasMove;
        attachCardEvents(card, { location: "freecell", index, depth: 0, count: 1, code, hasMove });
        slot.appendChild(card);
      }
      refs.freecells.appendChild(slot);
    });

    refs.foundations.innerHTML = "";
    SUITS.forEach((suit, index) => {
      const count = Number(boardState.foundations?.[index] || 0);
      const top = boardState.foundation_top?.[index];
      const slot = document.createElement("div");
      slot.className = "slot foundation-slot" + (top ? " filled" : " empty");
      slot.dataset.foundation = String(index);
      slot.addEventListener("click", (event) => {
        event.stopPropagation();
        onFoundationClick(index);
      });
      attachDropEvents(slot, "foundation", index);
      if (top) {
        slot.innerHTML = `<img src="${cardSrc(top)}" alt="${esc(cardLabel(top))}" draggable="false">`;
        const badge = document.createElement("span");
        badge.className = "count-badge";
        badge.textContent = String(count);
        slot.appendChild(badge);
      } else {
        slot.innerHTML = `<span class="suit-ghost" aria-hidden="true">${SUIT_SYMBOL[suit]}</span>`;
      }
      refs.foundations.appendChild(slot);
    });

    refs.board.innerHTML = "";
    (boardState.columns || []).forEach((column, columnIndex) => {
      const columnEl = document.createElement("div");
      columnEl.className = "column" + (column.length ? "" : " empty-column");
      columnEl.dataset.column = String(columnIndex);
      columnEl.addEventListener("click", (event) => {
        if (event.target.closest(".card")) return;
        event.stopPropagation();
        onColumnClick(columnIndex);
      });
      attachDropEvents(columnEl, "column", columnIndex);
      if (!column.length) {
        const label = document.createElement("div");
        label.className = "column-empty-label";
        label.textContent = "vide";
        columnEl.appendChild(label);
      }
      column.forEach((code, depth) => {
        const count = column.length - depth;
        const hasMove = legal.some(
          (move) => move.source === "column" && move.source_index === columnIndex && move.count === count
        );
        const card = document.createElement("div");
        card.className = "card" + (lastCode === code ? " just-moved" : "") + (hasMove && interactive ? " selectable" : "");
        card.dataset.location = "column";
        card.dataset.index = String(columnIndex);
        card.dataset.depth = String(depth);
        card.style.setProperty("--i", String(depth));
        card.style.setProperty("--z", String(depth + 1));
        card.innerHTML = `<img src="${cardSrc(code)}" alt="${esc(cardLabel(code))}" draggable="false">`;
        card.draggable = interactive && hasMove;
        attachCardEvents(card, { location: "column", index: columnIndex, depth, count, code, hasMove });
        columnEl.appendChild(card);
      });
      refs.board.appendChild(columnEl);
    });

    applyHighlights();
    renderMetrics(boardState);
  }

  function attachCardEvents(card, info) {
    card.addEventListener("click", (event) => {
      event.stopPropagation();
      if (event.detail > 1) return;
      onCardClick(info, card);
    });
    card.addEventListener("dblclick", (event) => {
      event.stopPropagation();
      event.preventDefault();
      onCardDoubleClick(info);
    });
    card.addEventListener("dragstart", (event) => {
      if (!event.currentTarget.draggable || !info.hasMove) {
        event.preventDefault();
        return;
      }
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", info.code || "");
      state.dragHandled = false;
      state.selected = { ...info };
      state.hintTarget = null;
      applyHighlights();
      card.classList.add("drag-source");
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("drag-source");
      if (!state.dragHandled) {
        clearSelection();
      }
      state.dragHandled = false;
    });
  }

  function attachDropEvents(element, dest, destIndex) {
    element.addEventListener("dragover", (event) => {
      if (!state.selected || state.demo.active) return;
      if (!hasDestination(dest, destIndex)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
      element.classList.add("drop-target");
    });
    element.addEventListener("dragleave", () => {
      element.classList.remove("drop-target");
    });
    element.addEventListener("drop", (event) => {
      if (!state.selected || state.demo.active) return;
      if (!hasDestination(dest, destIndex)) return;
      event.preventDefault();
      event.stopPropagation();
      state.dragHandled = true;
      tryMoveTo(dest, destIndex);
    });
  }

  function hasDestination(dest, destIndex) {
    return selectedMoves().some((move) => move.dest === dest && Number(move.dest_index) === Number(destIndex));
  }

  function selectedMoves() {
    if (!state.selected || !state.game) return [];
    const selected = state.selected;
    return (state.game.legal_moves || []).filter(
      (move) => move.source === selected.location
        && move.source_index === selected.index
        && move.count === selected.count
    );
  }

  function applyHighlights() {
    document.querySelectorAll(".card.selected, .slot.selected-source, .slot.drop-target, .column.drop-target, .card.hint-source, .slot.hint-target, .column.hint-target").forEach((node) => {
      node.classList.remove("selected", "selected-source", "drop-target", "hint-source", "hint-target");
    });

    if (state.selected) {
      const selected = state.selected;
      if (selected.location === "column") {
        document.querySelectorAll(`.card[data-location="column"][data-index="${selected.index}"]`).forEach((card) => {
          if (Number(card.dataset.depth) >= selected.depth) card.classList.add("selected");
        });
      } else {
        const slotCard = document.querySelector(`.slot[data-cell="${selected.index}"] .slot-card`);
        if (slotCard) {
          slotCard.classList.add("selected");
          slotCard.parentElement.classList.add("selected-source");
        }
      }
      for (const move of selectedMoves()) {
        markDestination(move.dest, move.dest_index, "drop-target");
      }
    }

    if (state.hintTarget) {
      const target = state.hintTarget;
      if (target.source === "column") {
        const column = state.game.state.columns[target.source_index] || [];
        document.querySelectorAll(`.card[data-location="column"][data-index="${target.source_index}"]`).forEach((card) => {
          if (Number(card.dataset.depth) >= column.length - target.count) card.classList.add("hint-source");
        });
      } else {
        const slotCard = document.querySelector(`.slot[data-cell="${target.source_index}"] .slot-card`);
        if (slotCard) slotCard.classList.add("hint-source");
      }
      if (target.revealDest && target.dest) {
        markDestination(target.dest, target.dest_index, "hint-target");
      }
    }
  }

  function markDestination(dest, destIndex, className) {
    let node = null;
    if (dest === "column") node = document.querySelector(`.column[data-column="${destIndex}"]`);
    else if (dest === "freecell") node = document.querySelector(`.slot[data-cell="${destIndex}"]`);
    else if (dest === "foundation") node = document.querySelector(`.slot[data-foundation="${destIndex}"]`);
    if (node) node.classList.add(className);
  }

  // ==================================================================
  // Interactions
  // ==================================================================
  function onCardClick(info, element) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    if (state.selected) {
      const same = state.selected.location === info.location
        && state.selected.index === info.index
        && state.selected.depth === info.depth;
      if (same) {
        clearSelection();
        return;
      }
      if (info.location === "column") {
        const destination = selectedMoves().find(
          (move) => move.dest === "column" && move.dest_index === info.index
        );
        if (destination) {
          sendMove(destination);
          return;
        }
      }
    }
    if (!info.hasMove) {
      shakeCard(element);
      toast("Carte bloquée", "Cette carte ne peut pas encore être déplacée.", "info", 2600);
      return;
    }
    state.selected = { ...info };
    state.hintTarget = null;
    renderBoard();
  }

  function onCardDoubleClick(info) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    const moves = (state.game.legal_moves || []).filter(
      (move) => move.source === info.location && move.source_index === info.index && move.count === info.count
    );
    if (!moves.length) {
      toast("Carte bloquée", "Aucun déplacement n'est possible pour cette carte.", "info", 2600);
      return;
    }
    moves.sort((a, b) => moveRank(a) - moveRank(b));
    sendMove(moves[0]);
  }

  function moveRank(move) {
    if (move.dest === "foundation") return 0;
    if (move.dest === "column") {
      const destination = state.game?.state?.columns?.[move.dest_index] || [];
      return destination.length ? 1 : 2;
    }
    return 3;
  }

  function onColumnClick(index) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    if (!state.selected) return;
    const move = selectedMoves().find((m) => m.dest === "column" && m.dest_index === index);
    if (move) { sendMove(move); return; }
    toast("Destination invalide", "La carte sélectionnée ne peut pas aller sur cette colonne.", "info", 2400);
  }

  function onFreecellClick(index) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    if (!state.selected) return;
    let move = selectedMoves().find((m) => m.dest === "freecell" && m.dest_index === index);
    // Les cellules vides sont interchangeables : cliquer une autre cellule
    // vide envoie vers la première cellule cible proposée par le serveur.
    if (!move && !state.game.state.freecells[index]) {
      move = selectedMoves().find((m) => m.dest === "freecell");
    }
    if (move) { sendMove(move); return; }
    toast("Cellule indisponible", "Cette cellule ne peut pas recevoir la carte sélectionnée.", "info", 2400);
  }

  function onFoundationClick(index) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    if (!state.selected) return;
    const move = selectedMoves().find((m) => m.dest === "foundation" && m.dest_index === index);
    if (move) { sendMove(move); return; }
    toast("Fondation refusée", "La carte sélectionnée n'est pas la suivante de cette fondation.", "info", 2400);
  }

  function tryMoveTo(dest, destIndex) {
    const move = selectedMoves().find((m) => m.dest === dest && Number(m.dest_index) === Number(destIndex));
    if (move) sendMove(move);
    else clearSelection();
  }

  function clearSelection() {
    if (!state.selected) return;
    state.selected = null;
    if (state.game) renderBoard();
  }

  function shakeCard(element) {
    if (!element) return;
    element.classList.add("invalid");
    setTimeout(() => element.classList.remove("invalid"), 380);
  }

  async function sendMove(move) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    state.busy = true;
    state.dragHandled = true;
    state.animateCode = move.card || null;
    clearSelection();
    updateControls();
    try {
      const data = await api("/api/move", {
        method: "POST",
        body: {
          game_id: state.game.game_id,
          move: {
            source: move.source,
            source_index: move.source_index,
            dest: move.dest,
            dest_index: move.dest_index,
            count: move.count,
          },
        },
      });
      applyGame(data);
      if (data.auto_moves?.length) toast("Auto-play", autoMovesText(data.auto_moves), "ok", 3600);
      if (data.finished === "won" && data.summary) {
        setTimeout(() => renderSummary(), 100);
      }
    } catch (error) {
      state.busy = false;
      toast("Coup refusé", error.message || T("error.invalid_move"), "warning", 4200);
      renderBoard();
      updateControls();
    } finally {
      state.busy = false;
      updateControls();
    }
  }

  // ==================================================================
  // Plan, analyse, journal, résumé
  // ==================================================================
  function renderPlan(plan) {
    if (!plan) {
      refs.planList.innerHTML = `<p class="empty-note">Le plan apparaîtra ici au début de la donne.</p>`;
      refs.planSummary.textContent = "";
      return;
    }
    refs.planSummary.textContent = plan.summary || "";
    if (!plan.points?.length) {
      refs.planList.innerHTML = `<p class="empty-note">Aucune priorité particulière : jouez au plus simple.</p>`;
      return;
    }
    refs.planList.innerHTML = plan.points.map((point) => `
      <div class="plan-item plan-${esc(point.kind || "foundation")}">
        <span class="plan-icon" aria-hidden="true">${planIcon(point)}</span>
        <div>${esc(point.text)}</div>
      </div>
    `).join("");
  }

  function planIcon(point) {
    if (point.card) {
      const suit = point.card.slice(-1);
      const rank = point.card.slice(0, -1);
      const label = rank === "T" ? "10" : rank === "J" ? "V" : rank === "Q" ? "D" : rank === "K" ? "R" : rank;
      return `<span class="plan-card ${RED.has(suit) ? "red" : ""}">${esc(label)}${SUIT_SYMBOL[suit] || ""}</span>`;
    }
    return esc(PLAN_ICONS[point.kind] || "•");
  }

  function renderAnalysis(analysis) {
    if (!analysis && state.game?.analysis) analysis = state.game.analysis;
    if (!analysis) {
      refs.analysisContent.innerHTML = `<p class="empty-note">Lancez l'analyse pour lire la position.</p>`;
      return;
    }
    const chips = [
      ["Supermove", `${analysis.supermove} cartes`],
      ["Colonnes vides", String(analysis.empty_columns?.length || 0)],
      ["Cellules libres", String(analysis.freecells_available || 0)],
      ["Fondation", `${analysis.foundation_total || 0}/52`],
    ].map(([label, value]) => `<span class="analysis-chip">${esc(label)} <b>${esc(value)}</b></span>`).join("");

    const lows = (analysis.low_cards || []).filter((spot) => spot.location !== "foundation");
    const lowRows = lows.length
      ? lows
        .sort((a, b) => (b.depth || 0) - (a.depth || 0))
        .map((spot) => `
          <div class="analysis-row">
            ${miniCard(spot.card)}
            <span>${esc(spot.label)}</span>
            <span class="muted">${locationText(spot)} · ${spot.depth > 0 ? `${spot.depth} au-dessus` : "accessible"}</span>
          </div>`)
        .join("")
      : `<div class="analysis-empty">Aucune carte basse en jeu.</div>`;

    const columns = (analysis.columns || []).map((column) => {
      const pct = Math.round((column.length / 7) * 100);
      return `
        <div class="analysis-row">
          <span class="mini-card neutral">${column.column_number}</span>
          <div class="bar"><i style="width:${clamp(pct, 2, 100)}%"></i></div>
          <span class="muted">${column.length} cartes · séq. ${column.sequence_length}</span>
        </div>`;
    }).join("");

    const kings = (analysis.misplaced_kings || []).length
      ? analysis.misplaced_kings.map((spot) => `
          <div class="analysis-row">
            ${miniCard(spot.card)}
            <span>${locationText(spot)}</span>
            <span class="muted">${spot.depth ? `${spot.depth} au-dessus` : "cellule"}</span>
          </div>`).join("")
      : `<div class="analysis-empty">Aucun roi enterré.</div>`;

    const blockers = (analysis.blocking_cards || []).length
      ? analysis.blocking_cards.map((spot) => `
          <div class="analysis-row">
            ${miniCard(spot.card)}
            <span>carte haute</span>
            <span class="muted">${locationText(spot)}</span>
          </div>`).join("")
      : `<div class="analysis-empty">Aucune carte haute bloquante détectée.</div>`;

    refs.analysisContent.innerHTML = `
      <div class="analysis-chips">${chips}</div>
      <div class="analysis-group"><h3>Cartes basses</h3><div class="analysis-list">${lowRows}</div></div>
      <div class="analysis-group"><h3>Colonnes</h3><div class="analysis-list">${columns}</div></div>
      <div class="analysis-group"><h3>Rois mal placés</h3><div class="analysis-list">${kings}</div></div>
      <div class="analysis-group"><h3>Cartes bloquantes</h3><div class="analysis-list">${blockers}</div></div>
    `;
  }

  function locationText(spot) {
    if (spot.location === "column") return `Colonne ${Number(spot.column) + 1}`;
    if (spot.location === "freecell") return `Cellule ${Number(spot.index) + 1}`;
    return "Fondation";
  }

  function renderJournal() {
    const entries = state.game?.journal || [];
    refs.journalCount.textContent = `${entries.length} coup${entries.length > 1 ? "s" : ""}`;
    if (!entries.length) {
      refs.journalList.innerHTML = `<li class="empty-note">Aucun coup joué pour le moment.</li>`;
      return;
    }
    refs.journalList.innerHTML = entries.map((entry) => {
      const labels = (entry.labels || []).map((label) => `<span class="label-chip">${esc(labelText(label))}</span>`).join("");
      return `
        <li class="journal-item ${entry.is_error ? "error" : ""}">
          <span class="journal-n">${entry.n}</span>
          <div class="journal-move">
            <strong>${esc(entry.move?.label || "Coup")}</strong>
            <span>${esc(entry.text || "")}</span>
            <div class="journal-labels">${labels}</div>
          </div>
          ${entry.is_error ? `<span class="journal-error">${esc(errorTypeLabel(entry.error_type))}</span>` : ""}
        </li>`;
    }).join("");
    refs.journalList.scrollTop = refs.journalList.scrollHeight;
  }

  function labelText(label) {
    return T(`label.${label}`, label);
  }

  function errorTypeLabel(type) {
    if (!type) return "Erreur";
    return T(`mistake.${type}.title`, type);
  }

  function renderSummary() {
    const summary = state.game?.summary;
    if (!summary) {
      refs.summaryPanel.hidden = true;
      return;
    }
    refs.summaryPanel.hidden = false;
    refs.summaryPanel.classList.toggle("lost", summary.result !== "won");
    const stats = summary.stats || {};
    const moments = summary.moments || {};
    const momentRows = [
      ["Meilleur coup", moments.best],
      ["Coup le plus coûteux", moments.worst],
      ["Point de bascule", moments.turning],
    ].filter(([, moment]) => moment).map(([label, moment]) => `
      <div class="summary-moment"><b>${esc(label)} :</b> ${esc(moment.text || "")}</div>
    `).join("");
    refs.summaryContent.innerHTML = `
      <div class="summary-hero">
        <div class="summary-badge">${summary.result === "won" ? "✓" : "×"}</div>
        <div><h3>${esc(summary.result_label || "")}</h3><p>Niveau ${esc(stats.level || "—")} · ${esc(resultWord(summary.result))}</p></div>
      </div>
      <div class="summary-grid">
        <div class="summary-stat"><span>Coups</span><strong>${esc(stats.moves ?? "—")}</strong></div>
        <div class="summary-stat"><span>Temps</span><strong>${esc(stats.time || "—")}</strong></div>
        <div class="summary-stat"><span>Indices</span><strong>${esc(stats.hints ?? "—")}</strong></div>
        <div class="summary-stat"><span>Erreurs</span><strong>${esc(stats.errors ?? "—")}</strong></div>
      </div>
      ${momentRows ? `<div class="summary-moments">${momentRows}</div>` : ""}
      ${summary.advice ? `<div class="summary-advice">${esc(summary.advice)}</div>` : ""}
      ${summary.suggested_level ? `<p class="empty-note">Niveau suggéré pour la suite : <strong>${esc(summary.suggested_level)}</strong>.</p>` : ""}
    `;
  }

  function renderLastMove(explanation, alerts = null) {
    if (!explanation) {
      refs.lastMoveBlock.hidden = true;
      return;
    }
    refs.lastMoveBlock.hidden = false;
    refs.lastMoveBlock.classList.remove("error", "warning");
    const severe = (alerts || state.lastAlerts || []).some((alert) => alert.severity === "danger");
    const warn = (alerts || state.lastAlerts || []).some((alert) => alert.severity === "warning");
    if (severe) refs.lastMoveBlock.classList.add("error");
    else if (warn) refs.lastMoveBlock.classList.add("warning");
    refs.lastMoveBadge.textContent = explanation.title || "";
    refs.lastMoveText.textContent = explanation.text || "";
    refs.lastMoveLabels.innerHTML = (explanation.labels || []).map(
      (label) => `<span class="label-chip">${esc(labelText(label))}</span>`
    ).join("");
    if (alerts) state.lastAlerts = alerts;
  }

  function secondSentence(text) {
    const matches = (text || "").trim().match(/[^.!?]+[.!?]+/g);
    if (!matches || matches.length < 2) return "";
    return matches.slice(1).join(" ").trim();
  }

  function renderHint() {
    const hint = state.hint;
    if (!hint) {
      refs.hintOutput.innerHTML = `<p class="empty-note">Un indice ? Le coach vous aide sans jouer à votre place.</p>`;
      return;
    }
    if (hint.available === false) {
      refs.hintOutput.innerHTML = `<strong>${esc(hint.principle || "Indice")}</strong><span>${esc(hint.text || "")}</span>`;
      return;
    }
    if (hint.level === "light") {
      refs.hintOutput.innerHTML = `<span class="hint-zone">${esc(hint.text || "")}</span>`;
      return;
    }
    const labels = (hint.labels || []).map((label) => `<span class="label-chip">${esc(labelText(label))}</span>`).join("");
    const explanationText = (hint.explanation?.text || "").trim();
    const explanationRepeated = explanationText && explanationText === secondSentence(hint.text);
    const explanationHtml = explanationText && !explanationRepeated
      ? `<p class="hint-explain">${esc(explanationText)}</p>`
      : "";
    let action = "";
    if (hint.level === "full" && hint.move) {
      action = `<button class="btn btn-tiny" data-action="play-hint" style="margin-top:7px">Jouer ce coup</button>`;
    }
    refs.hintOutput.innerHTML = `
      <strong>${esc(hint.principle || hint.explanation?.title || "Indice")}</strong>
      <span>${esc(hint.text || "")}</span>
      ${explanationHtml}
      <div class="hint-labels">${labels}${action}</div>
    `;
  }

  function renderPoolBars() {
    const pool = state.pool;
    if (!pool) return;
    const counts = pool.counts || {};
    const target = Math.max(1, pool.target || 50);
    const total = Object.values(counts).reduce((a, b) => a + Number(b || 0), 0);
    refs.poolTotal.textContent = `${total} donne${total > 1 ? "s" : ""} · objectif ${target}/niv.`;
    refs.poolBars.innerHTML = LEVELS.map((level) => {
      const count = Number(counts[String(level)] || 0);
      const height = clamp((count / target) * 100, count ? 8 : 2, 100);
      return `<div class="pool-bar" title="Niveau ${level} : ${count} donne(s)"><i style="height:${height}%"></i><span>${level}</span></div>`;
    }).join("");
  }

  // ==================================================================
  // Vérification / alertes
  // ==================================================================
  function renderCheck(check) {
    if (!check) {
      setCheckMetric("—", "");
      setCoachCheck("", "Position non encore vérifiée.");
      return;
    }
    const status = check.status;
    const verdict = check.verdict || (
      status === "solved" ? "solvable"
        : status === "unsolvable" ? "unsolvable_proven"
          : (status === "timeout" || status === "limit" || status === "error") ? "unknown_timeout"
            : null
    );
    if (status === "pending") {
      setCheckMetric("Analyse…", "warn");
      setCoachCheck("warn", "Analyse de la position en cours…");
      hideCheckBannerIfNotDanger();
    } else if (verdict === "solvable") {
      setCheckMetric("Gagnable", "ok");
      setCoachCheck("ok", "Position vérifiée : encore gagnable.");
      hideCheckBanner();
    } else if (verdict === "unsolvable_proven") {
      setCheckMetric("Insoluble", "danger");
      setCoachCheck("danger", "Point de non-retour : la position est prouvée insoluble.");
      showCheckBanner(check);
    } else if (verdict === "unknown_timeout") {
      // Analyse incertaine : information discrète, jamais un bandeau bloquant.
      setCheckMetric("Incertain", "warn");
      setCoachCheck("warn", "Analyse incertaine : le solveur n'a pas conclu dans le délai.");
      hideCheckBanner();
    } else if (status === "skipped") {
      setCheckMetric("Sans filet", "");
      setCoachCheck("", "Mode sans filet : analyse seulement en fin de partie.");
      hideCheckBanner();
    } else if (status === "finished") {
      const won = state.game?.finished === "won";
      setCheckMetric(won ? "Gagnée" : "Terminée", won ? "ok" : "");
      setCoachCheck(won ? "ok" : "", won ? "Partie gagnée." : "Partie terminée.");
      hideCheckBanner();
    } else {
      setCheckMetric("—", "");
      setCoachCheck("", "Position non encore vérifiée.");
      hideCheckBannerIfNotDanger();
    }
  }

  function setCheckMetric(text, className) {
    if (!refs.metricCheck) return;
    refs.metricCheck.textContent = text;
    const parent = refs.metricCheck.parentElement;
    parent.classList.remove("ok", "warn", "danger");
    if (className) parent.classList.add(className);
  }

  function setCoachCheck(className, text) {
    if (!refs.checkDot) return;
    refs.checkDot.className = `check-dot ${className || ""}`.trim();
    refs.checkText.textContent = text;
  }

  function showCheckBanner(check) {
    if (!check) return;
    if (state.bannerDismissed) return;
    const alert = check.alert || {};
    refs.checkBanner.hidden = false;
    refs.checkBanner.classList.add("danger");
    refs.checkBannerIcon.textContent = "×";
    refs.checkBannerTitle.textContent = alert.title || "Point de non-retour";
    refs.checkBannerText.textContent = alert.text || check.message || "";
    refs.btnLastSafe.hidden = !check.last_safe_available;
  }

  function hideCheckBanner() {
    if (refs.checkBanner) refs.checkBanner.hidden = true;
  }
  function hideCheckBannerIfNotDanger() {
    if (!refs.checkBanner.classList.contains("danger")) hideCheckBanner();
  }

  function pollCheck() {
    if (!state.game?.game_id) return;
    const token = ++state.checkToken;
    const deadline = Date.now() + 12000;
    const tick = async () => {
      if (token !== state.checkToken) return;
      try {
        const check = await api(`/api/check?game_id=${encodeURIComponent(state.game.game_id)}`);
        if (token !== state.checkToken) return;
        if (state.game) state.game.check = check;
        renderCheck(check);
        if (check.status === "pending" && Date.now() < deadline) {
          setTimeout(tick, 420);
        }
      } catch (_) { /* silencieux : l'analyse est un bonus */ }
    };
    setTimeout(tick, 550);
  }

  function stopCheckPolling() {
    state.checkToken++;
  }

  function showAlerts(alerts) {
    state.lastAlerts = alerts || [];
    for (const alert of alerts || []) {
      if (alert.severity === "warning" || alert.severity === "danger") {
        toast(alert.title || "Attention", alert.text || "", alert.severity, 5200);
      }
    }
  }

  // ==================================================================
  // Indices / solution
  // ==================================================================
  async function requestHint(level) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    const effectiveLevel = level || state.prefs.hintLevel || "medium";
    refs.hintOutput.innerHTML = `<p class="empty-note">Recherche d'un indice…</p>`;
    try {
      const hint = await api("/api/hint", {
        method: "POST",
        body: { game_id: state.game.game_id, level: effectiveLevel },
      });
      state.hint = hint;
      if (hint.available === false) {
        state.hintTarget = null;
        renderHint();
        if (hint.alert) showAlerts([hint.alert]);
        return;
      }
      state.game.hints = hint.hints_used ?? (state.game.hints || 0) + 1;
      if (effectiveLevel === "full") state.game.full_hints = (state.game.full_hints || 0) + 1;
      state.hintTarget = hint.target
        ? { ...hint.target, revealDest: effectiveLevel === "full" }
        : null;
      renderHint();
      renderMetrics();
      renderBoard();
      if (hint.alert) showAlerts([hint.alert]);
    } catch (error) {
      refs.hintOutput.innerHTML = `<p class="empty-note">${esc(error.message || "Indice indisponible.")}</p>`;
      toast("Indice indisponible", error.message, "warning", 3500);
    }
  }

  function playHintedMove() {
    if (!state.hint?.move || !state.game) return;
    const move = state.hint.move;
    const legal = (state.game.legal_moves || []).find(
      (candidate) => candidate.source === move.source
        && candidate.source_index === move.source_index
        && candidate.dest === move.dest
        && candidate.dest_index === move.dest_index
        && candidate.count === move.count
    );
    if (legal) sendMove(legal);
    else toast("Indice périmé", "La position a changé : redemandez un indice.", "info", 3000);
  }

  async function startDemo() {
    if (!state.game || state.busy || state.demo.active) return;
    state.selected = null;
    state.hint = null;
    state.hintTarget = null;
    showLoading("Préparation de la démonstration…");
    try {
      const solution = await api(`/api/solution?game_id=${encodeURIComponent(state.game.game_id)}`);
      hideLoading();
      if (!solution.available || !solution.steps?.length) {
        toast("Solution indisponible", solution.text || "Aucune solution trouvée dans le délai.", "warning", 4500);
        return;
      }
      state.demo = {
        active: true,
        steps: solution.steps,
        index: 0,
        state: solution.steps[0].state_after || null,
        timer: null,
        playing: false,
      };
      refs.demoBar.hidden = false;
      refs.demoPlay.textContent = "▶";
      renderDemoStep();
    } catch (error) {
      hideLoading();
      toast("Démonstration impossible", error.message, "warning", 4000);
    }
  }

  function renderDemoStep() {
    if (!state.demo.active) return;
    const step = state.demo.steps[state.demo.index];
    if (!step) return;
    state.demo.state = step.state_after || null;
    refs.demoStep.textContent = `Coup ${state.demo.index + 1} / ${state.demo.steps.length}`;
    refs.demoText.textContent = step.text || "";
    renderBoard();
    renderLastMove({
      title: step.title,
      text: step.text,
      labels: step.labels,
    }, []);
    renderHint();
  }

  function demoNext(delta) {
    if (!state.demo.active) return;
    const next = state.demo.index + delta;
    if (next < 0 || next >= state.demo.steps.length) {
      if (next >= state.demo.steps.length) stopDemo();
      return;
    }
    state.demo.index = next;
    renderDemoStep();
  }

  function toggleDemoPlay() {
    if (!state.demo.active) return;
    if (state.demo.playing) {
      clearInterval(state.demo.timer);
      state.demo.timer = null;
      state.demo.playing = false;
      refs.demoPlay.textContent = "▶";
      return;
    }
    state.demo.playing = true;
    refs.demoPlay.textContent = "⏸";
    const interval = clamp(2600 / (state.prefs.speed || 1), 700, 5000);
    state.demo.timer = setInterval(() => {
      if (!state.demo.active) return;
      if (state.demo.index >= state.demo.steps.length - 1) {
        clearInterval(state.demo.timer);
        state.demo.timer = null;
        state.demo.playing = false;
        refs.demoPlay.textContent = "▶";
        return;
      }
      state.demo.index += 1;
      renderDemoStep();
    }, interval);
  }

  function stopDemo() {
    if (state.demo.timer) clearInterval(state.demo.timer);
    state.demo = { active: false, steps: [], index: 0, state: null, timer: null, playing: false };
    if (refs.demoBar) refs.demoBar.hidden = true;
    if (refs.demoPlay) refs.demoPlay.textContent = "▶";
    if (state.game) {
      renderBoard();
      renderLastMove(null);
    }
  }

  // ==================================================================
  // Actions de jeu
  // ==================================================================
  async function undo() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/undo", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
    } catch (error) { toast("Annulation impossible", error.message, "warning", 3200); }
  }

  async function redo() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/redo", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
    } catch (error) { toast("Rétablissement impossible", error.message, "warning", 3200); }
  }

  async function restart() {
    if (!state.game || state.busy) return;
    try {
      stopDemo();
      const data = await api("/api/restart", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
      toast("Donne recommencée", "Le compteur et le chronomètre repartent de zéro.", "info", 2600);
    } catch (error) { toast("Recommencer impossible", error.message, "warning", 3200); }
  }

  async function lastSafe() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/last-safe", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
      hideCheckBanner();
      toast("Retour au dernier coup sûr", "Vous pouvez repartir sur une position gagnable.", "ok", 3500);
    } catch (error) { toast("Retour impossible", error.message, "warning", 3500); }
  }

  async function abandon() {
    if (!state.game) return;
    try {
      const data = await api("/api/abandon", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
      toast("Partie abandonnée", "Retrouvez le bilan dans le panneau.", "info", 3000);
    } catch (error) { toast("Abandon impossible", error.message, "warning", 3200); }
  }

  async function refreshAnalysis() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/analyze", { method: "POST", body: { game_id: state.game.game_id } });
      state.game.analysis = data.analysis;
      state.game.legal_moves = data.legal_moves || state.game.legal_moves;
      state.game.plan = data.plan || state.game.plan;
      renderPlan(state.game.plan);
      renderAnalysis(state.game.analysis);
      renderBoard();
      toast("Analyse actualisée", "", "ok", 1800);
    } catch (error) { toast("Analyse impossible", error.message, "warning", 3000); }
  }

  function updateControls() {
    if (!refs.btnUndo) return;
    const game = state.game;
    const disabled = !game || state.busy || state.demo.active;
    refs.btnUndo.disabled = disabled || !game.can_undo;
    refs.btnRedo.disabled = disabled || !game.can_redo;
    document.querySelectorAll('[data-action="restart"], [data-action="solution"], [data-action="abandon"]').forEach((button) => {
      button.disabled = disabled || Boolean(game?.finished);
    });
    document.querySelectorAll("[data-hint]").forEach((button) => {
      button.disabled = disabled || !game || Boolean(game.finished);
    });
    document.querySelectorAll('[data-action="hint-medium"]').forEach((button) => {
      button.disabled = disabled || !game || Boolean(game.finished);
    });
    if (refs.boardPanel) refs.boardPanel.setAttribute("aria-busy", String(state.busy));
    document.body.classList.toggle("game-finished", Boolean(game?.finished));
  }

  function startTimer(base) {
    stopTimer();
    state.timerBase = Number(base) || 0;
    state.timerStart = performance.now();
    updateTimer();
    if (state.game?.finished) return;
    state.timerId = setInterval(updateTimer, 500);
  }

  function updateTimer() {
    if (!state.game) return;
    const elapsed = state.game.finished
      ? state.timerBase
      : state.timerBase + (performance.now() - state.timerStart) / 1000;
    refs.metricTime.textContent = formatTime(elapsed);
  }

  function stopTimer() {
    if (state.timerId) clearInterval(state.timerId);
    state.timerId = null;
  }

  // ==================================================================
  // Modales
  // ==================================================================
  function openModal({ title, subtitle = "", body = "", footer = "", wide = false, narrow = false, onMount = null }) {
    closeModal();
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    const modal = document.createElement("div");
    modal.className = `modal${wide ? " wide" : ""}${narrow ? " narrow" : ""}`;
    modal.innerHTML = `
      <div class="modal-head">
        <div><h2>${esc(title)}</h2>${subtitle ? `<p>${esc(subtitle)}</p>` : ""}</div>
        <button class="modal-close" aria-label="Fermer">✕</button>
      </div>
      <div class="modal-body">${body}</div>
      ${footer ? `<div class="modal-foot">${footer}</div>` : ""}
    `;
    backdrop.appendChild(modal);
    refs.modalRoot.appendChild(backdrop);
    state.modal = backdrop;
    document.body.classList.add("modal-open");
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal();
    });
    modal.querySelector(".modal-close").addEventListener("click", closeModal);
    if (onMount) onMount(modal);
    return modal;
  }

  function closeModal() {
    if (state.modal) state.modal.remove();
    state.modal = null;
    document.body.classList.remove("modal-open");
  }

  function openNewDealModal() {
    state.newDealTab = "level";
    state.newDealLevel = state.prefs.defaultLevel || 1;
    const poolCounts = state.pool?.counts || {};
    const body = `
      <div class="modal-tabs">
        <button class="modal-tab active" data-modal-tab="level">Par niveau</button>
        <button class="modal-tab" data-modal-tab="ms">N° Microsoft</button>
        <button class="modal-tab" data-modal-tab="random">Aléatoire</button>
        <button class="modal-tab" data-modal-tab="import">Importer</button>
      </div>
      <div class="modal-pane active" data-pane="level">
        <p class="modal-note">Chaque donne est vérifiée par le solveur avant d'être proposée. Le réservoir se remplit en arrière-plan.</p>
        <div class="level-grid">
          ${LEVELS.map((level) => `
            <div class="level-card ${level === state.newDealLevel ? "selected" : ""}" data-level="${level}">
              <strong>${level}</strong>
              <span>${esc(T(`level.${level}`, LEVEL_NAMES[level]))}</span>
              <em>${Number(poolCounts[String(level)] || 0)} dispo.</em>
              <div class="pool-mini"><i style="width:${clamp(Number(poolCounts[String(level)] || 0) / 50 * 100, 0, 100)}%"></i></div>
            </div>`).join("")}
        </div>
        <div class="form-grid">
          <p class="modal-note" id="level-description">${esc(T(`level.desc.${state.newDealLevel}`, ""))}</p>
        </div>
      </div>
      <div class="modal-pane" data-pane="ms">
        <div class="form-grid">
          <div class="field">
            <label for="ms-number">Numéro de donne Microsoft (1 à 1 000 000)</label>
            <input id="ms-number" type="number" min="1" max="1000000" value="2" inputmode="numeric">
          </div>
          <p class="modal-note">La donne est vérifiée par le solveur. La donne n° 11982, insoluble, est refusée.</p>
        </div>
      </div>
      <div class="modal-pane" data-pane="random">
        <div class="form-grid">
          <div class="field">
            <label for="random-seed">Graine (optionnelle)</label>
            <input id="random-seed" type="text" inputmode="numeric" placeholder="Laisser vide pour tirer une graine 64 bits">
          </div>
          <p class="modal-note">La graine est affichée et permet de rejouer exactement la même donne.</p>
        </div>
      </div>
      <div class="modal-pane" data-pane="import">
        <div class="form-grid">
          <div class="field">
            <label for="import-position">Position à importer</label>
            <textarea id="import-position" placeholder='Collez un state_text JSON ou un position_code…' aria-describedby="import-help"></textarea>
          </div>
          <p class="modal-note" id="import-help">La position doit contenir les 52 cartes (plateau + fondations). Sa solvabilité est vérifiée par le solveur avant le lancement. Si le solveur ne conclut pas dans le délai, vous pourrez choisir « Jouer quand même (solvabilité incertaine) » ; une position prouvée insoluble reste refusée. Utilisez « Copier la position » dans l'onglet Analyse pour récupérer la position courante.</p>
        </div>
      </div>
      <div class="form-grid">
        <div class="form-row">
          <div class="field">
            <label for="opt-cells">Cellules libres</label>
            <select id="opt-cells">
              <option value="4">4 — standard</option>
              <option value="3">3 — confirmé</option>
              <option value="2">2 — difficile</option>
              <option value="1">1 — expert</option>
              <option value="0">0 — défi</option>
            </select>
          </div>
          <div class="field">
            <label>Difficulté</label>
            <p class="modal-note" style="margin:2px 0 0">La donne choisie doit être soluble avec ce nombre de cellules.</p>
          </div>
        </div>
        <label class="check-row"><input type="checkbox" id="opt-autoplay" ${state.prefs.autoPlay ? "checked" : ""}> <span>Auto-play sécuritaire</span></label>
        <label class="check-row"><input type="checkbox" id="opt-nonet" ${state.prefs.noNet ? "checked" : ""}> <span>Mode sans filet (aucune alerte en cours de partie)</span></label>
      </div>
    `;
    const footer = `
      <button class="btn" data-modal-cancel>Annuler</button>
      <button class="btn btn-primary" id="new-deal-start">Jouer cette donne</button>
    `;
    const modal = openModal({
      title: "Nouvelle donne",
      subtitle: "Choisissez une difficulté, une donne Microsoft ou une graine.",
      body,
      footer,
      wide: true,
      onMount: (root) => {
        const activateTab = (tab) => {
          state.newDealTab = tab;
          root.querySelectorAll("[data-modal-tab]").forEach((button) => {
            button.classList.toggle("active", button.dataset.modalTab === tab);
          });
          root.querySelectorAll("[data-pane]").forEach((pane) => {
            pane.classList.toggle("active", pane.dataset.pane === tab);
          });
          const startButton = root.querySelector("#new-deal-start");
          if (startButton) startButton.textContent = tab === "import" ? "Vérifier et jouer" : "Jouer cette donne";
        };
        root.querySelectorAll("[data-modal-tab]").forEach((button) => {
          button.addEventListener("click", () => activateTab(button.dataset.modalTab));
        });
        root.querySelectorAll(".level-card").forEach((card) => {
          card.addEventListener("click", () => {
            state.newDealLevel = Number(card.dataset.level);
            root.querySelectorAll(".level-card").forEach((item) => item.classList.toggle("selected", item === card));
            const description = root.querySelector("#level-description");
            if (description) description.textContent = T(`level.desc.${state.newDealLevel}`, "");
          });
        });
        root.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
        const cellsSelect = root.querySelector("#opt-cells");
        cellsSelect.value = String(state.newDealCells || 4);
        cellsSelect.addEventListener("change", () => { state.newDealCells = Number(cellsSelect.value); });
        root.querySelector("#new-deal-start").addEventListener("click", () => {
          const autoPlay = root.querySelector("#opt-autoplay").checked;
          const noNet = root.querySelector("#opt-nonet").checked;
          state.prefs.autoPlay = autoPlay;
          state.prefs.noNet = noNet;
          state.newDealCells = Number(cellsSelect.value);
          savePrefs();
          syncPrefs();
          if (state.newDealTab === "import") {
            const text = root.querySelector("#import-position").value.trim();
            if (!text) {
              toast("Position manquante", "Collez un state_text ou un position_code.", "warning", 3200);
              return;
            }
            startImportedGame(text, { autoPlay, noNet });
            return;
          }
          if (state.newDealTab === "level") {
            startNewDeal({ source: "pool", level: state.newDealLevel, cells: state.newDealCells });
          } else if (state.newDealTab === "ms") {
            const number = Number(root.querySelector("#ms-number").value);
            if (!Number.isInteger(number) || number < 1 || number > 1000000) {
              toast("Numéro invalide", "Choisissez un numéro entre 1 et 1 000 000.", "warning", 3200);
              return;
            }
            startNewDeal({ source: "ms", number, cells: state.newDealCells });
          } else {
            const raw = root.querySelector("#random-seed").value.trim();
            startNewDeal({ source: "random", seed: raw === "" ? null : raw, cells: state.newDealCells });
          }
        });
      },
    });
    activateTabInModal(modal, "level");
  }

  function activateTabInModal(modal, tab) {
    modal.querySelectorAll("[data-modal-tab]").forEach((button) => {
      button.classList.toggle("active", button.dataset.modalTab === tab);
    });
    modal.querySelectorAll("[data-pane]").forEach((pane) => {
      pane.classList.toggle("active", pane.dataset.pane === tab);
    });
    const startButton = modal.querySelector("#new-deal-start");
    if (startButton) startButton.textContent = tab === "import" ? "Vérifier et jouer" : "Jouer cette donne";
  }

  async function startImportedGame(stateText, options = {}) {
    closeModal();
    stopDemo();
    clearSelection();
    stopCheckPolling();
    hideCheckBanner();
    setBusy(false);
    showLoading("Vérification de la position importée…");
    try {
      const data = await api("/api/game/import", {
        method: "POST",
        body: {
          state_text: stateText,
          auto_play: options.autoPlay ?? state.prefs.autoPlay,
          no_net: options.noNet ?? state.prefs.noNet,
          allow_uncertain: Boolean(options.allowUncertain),
        },
      });
      if (data.needs_confirmation) {
        hideLoading();
        openUncertainImportDialog(stateText, options, data);
        return false;
      }
      state.animateCode = null;
      applyGame(data);
      hideLoading();
      try { localStorage.removeItem("fc_last_deal"); } catch (_) {}
      const uncertain = Boolean(data.deal?.uncertain_import);
      toast(
        uncertain ? "Position importée, solvabilité incertaine" : "Position importée",
        uncertain ? "Vous jouez sans verdict ; l'alerte point de non-retour restera désactivée tant que la position est incertaine." : (data.deal?.label || "Partie lancée après vérification."),
        uncertain ? "warning" : "ok",
        5200,
      );
      return true;
    } catch (error) {
      hideLoading();
      toast("Import impossible", error.message || T("error.invalid_state"), "danger", 8000);
      return false;
    }
  }

  function openUncertainImportDialog(stateText, options, data) {
    const modal = openModal({
      title: "Solvabilité incertaine",
      subtitle: "Le solveur n'a pas conclu dans le délai.",
      body: `
        <p>${esc(data.message || "La solvabilité de cette position n'a pas pu être prouvée.")}</p>
        <p class="modal-note">Vous pouvez jouer quand même. Tant que la position reste dans ce statut, le coach n'affichera pas l'alerte « point de non-retour ». Une position prouvée insoluble reste refusée.</p>
      `,
      footer: `
        <button class="btn" data-modal-cancel>Annuler</button>
        <button class="btn btn-primary" id="import-anyway">Jouer quand même (solvabilité incertaine)</button>
      `,
      narrow: true,
    });
    modal.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
    modal.querySelector("#import-anyway").addEventListener("click", () => {
      closeModal();
      startImportedGame(stateText, { ...options, allowUncertain: true });
    });
  }

  async function copyPosition() {
    if (!state.game) return;
    try {
      const data = await api("/api/position/export", {
        method: "POST",
        body: { game_id: state.game.game_id },
      });
      const text = data.state_text;
      try {
        await navigator.clipboard.writeText(text);
        toast("Position copiée", "Collez-la dans l'onglet Importer pour la partager.", "ok", 3600);
      } catch (_) {
        const modal = openModal({
          title: "Position de la partie",
          subtitle: "Copiez ce texte pour la partager ou la réimporter.",
          body: `<div class="field"><textarea id="copy-position-text" style="min-height:220px">${esc(text)}</textarea></div>`,
          footer: `<button class="btn" data-modal-cancel>Fermer</button>`,
          wide: true,
        });
        modal.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
        const area = modal.querySelector("#copy-position-text");
        area.focus();
        area.select();
      }
    } catch (error) {
      toast("Copie impossible", error.message, "warning", 3500);
    }
  }

  async function openStats() {
    const modal = openModal({
      title: "Tableau de bord",
      subtitle: "Vos parties, vos progrès, les erreurs à retravailler.",
      body: `<div class="empty-state"><strong>Chargement</strong>Récupération des statistiques…</div>`,
      footer: `<button class="btn" data-modal-cancel>Fermer</button>`,
      wide: true,
    });
    modal.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
    try {
      state.stats = await api("/api/stats");
      const stats = state.stats;
      const byLevel = stats.by_level || [];
      const errors = stats.common_errors || [];
      const body = modal.querySelector(".modal-body");
      if (!stats.games) {
        body.innerHTML = `<div class="empty-state"><strong>Aucune partie pour le moment.</strong>Jouez une donne pour remplir votre tableau de bord.</div>`;
        return;
      }
      body.innerHTML = `
        <div class="stats-grid">
          <div class="stat-card"><span>Parties</span><strong>${stats.games}</strong><small>${stats.wins} victoires</small></div>
          <div class="stat-card"><span>Réussite</span><strong>${Math.round((stats.win_rate || 0) * 100)} %</strong><small>sur ${stats.games} parties</small></div>
          <div class="stat-card"><span>Temps moyen</span><strong>${esc(formatTime(stats.avg_time || 0))}</strong><small>parties gagnées</small></div>
          <div class="stat-card"><span>Niveau suggéré</span><strong>${stats.suggested_level}</strong><small>${esc(T(`level.${stats.suggested_level}`, ""))}</small></div>
        </div>
        <div class="stats-section">
          <h3>Par niveau</h3>
          <div class="level-stats">
            ${byLevel.length ? byLevel.map((row) => `
              <div class="level-stat">
                <span>Niv. ${row.level} · ${esc(T(`level.${row.level}`, ""))}</span>
                <div class="bar"><i style="width:${Math.round((row.win_rate || 0) * 100)}%"></i></div>
                <span class="pct">${Math.round((row.win_rate || 0) * 100)} %</span>
              </div>`).join("") : `<div class="empty-state">Pas encore de partie classée.</div>`}
          </div>
        </div>
        <div class="stats-section">
          <h3>Erreurs les plus fréquentes</h3>
          <div class="error-list">
            ${errors.length ? errors.map((row) => `
              <div class="error-row"><span>${esc(errorTypeLabel(row.type))}</span><b>${row.count}</b></div>
            `).join("") : `<div class="empty-state">Aucune erreur enregistrée.</div>`}
          </div>
        </div>
        <div class="stats-section">
          <h3>Dernières parties</h3>
          <div class="error-list">
            ${(stats.recent || []).slice(0, 8).map((game) => `
              <div class="error-row">
                <span>${esc(game.result === "won" ? "Victoire" : game.result === "lost" ? "Perdue" : "Abandonnée")} · Niv. ${esc(game.level)}</span>
                <span>${esc(formatTime(game.time_seconds || 0))} · ${game.hints || 0} indice(s)</span>
              </div>`).join("")}
          </div>
        </div>
      `;
    } catch (error) {
      modal.querySelector(".modal-body").innerHTML = `<div class="empty-state"><strong>Statistiques indisponibles</strong>${esc(error.message)}</div>`;
    }
  }

  async function openLessons() {
    try {
      const data = await api("/api/lessons");
      if (Array.isArray(data.lessons)) state.lessons = data.lessons;
    } catch (_) { /* la liste embarquée reste disponible */ }
    renderLessonsModal();
  }

  function renderLessonsModal() {
    const lessons = state.lessons || [];
    const body = `
      <div class="lessons-list">
        ${lessons.map((lesson, index) => {
          const status = lesson.status || (lesson.unlocked ? "available" : "locked");
          const statusLabel = status === "completed" ? "Terminée" : status === "available" ? "Disponible" : "Verrouillée";
          return `
            <div class="lesson-row ${status}" data-lesson="${esc(lesson.id)}">
              <span class="lesson-index">${lesson.order || index + 1}</span>
              <div class="lesson-title"><strong>${esc(lesson.title)}</strong><span>${esc(lesson.summary || "")}</span></div>
              <span class="lesson-status">${statusLabel}</span>
            </div>`;
        }).join("")}
      </div>
      <p class="modal-note">Les leçons se débloquent dans l'ordre. Chaque quiz réussi ouvre la suivante.</p>
    `;
    const modal = openModal({
      title: "Parcours d'apprentissage",
      subtitle: "Neuf étapes, des règles aux variantes expertes.",
      body,
      footer: `<button class="btn" data-modal-cancel>Fermer</button>`,
      wide: true,
      onMount: (root) => {
        root.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
        root.querySelectorAll(".lesson-row").forEach((row) => {
          if (row.classList.contains("locked")) return;
          row.addEventListener("click", () => {
            const lesson = lessons.find((item) => item.id === row.dataset.lesson);
            if (lesson) openLessonDetail(lesson);
          });
        });
      },
    });
    return modal;
  }

  function openLessonDetail(lesson) {
    const positionHtml = lesson.position ? renderMiniPosition(lesson.position) : "";
    const quizHtml = (lesson.quiz || []).map((question, qIndex) => `
      <div class="quiz-question" data-question="${qIndex}">
        <p>${qIndex + 1}. ${esc(question.question)}</p>
        <div class="quiz-options">
          ${(question.options || []).map((option, oIndex) => `
            <label class="quiz-option">
              <input type="radio" name="lesson-q-${qIndex}" value="${oIndex}">
              <span>${esc(option)}</span>
            </label>`).join("")}
        </div>
        <div class="quiz-feedback" data-feedback="${qIndex}"></div>
      </div>`).join("");
    const app = lesson.application || {};
    const appLabel = (app.ms ? `Donne Microsoft n° ${app.ms}` : `Donne de niveau ${app.level || 1}`)
      + (app.cells != null && Number(app.cells) !== 4 ? ` · ${app.cells} cellules` : "");
    const body = `
      <div class="lesson-content">
        ${(lesson.content || []).map((paragraph) => `<p>${esc(paragraph)}</p>`).join("")}
        ${positionHtml}
        <h3>Vérifiez votre compréhension</h3>
        <div class="quiz" id="lesson-quiz">${quizHtml}</div>
        <div class="lesson-application">
          <div><p><strong>${esc(appLabel)}</strong>${esc(app.note || "Mettez la leçon en pratique sur une donne complète.")}</p></div>
          <button class="btn btn-primary" data-application="1">Jouer</button>
        </div>
        <div id="lesson-result"></div>
      </div>
    `;
    const footer = `
      <button class="btn" data-modal-cancel>Retour</button>
      <button class="btn btn-primary" id="lesson-submit">Valider mes réponses</button>
    `;
    const modal = openModal({
      title: lesson.title || "Leçon",
      subtitle: lesson.summary || "",
      body,
      footer,
      wide: true,
      onMount: (root) => {
        root.querySelector("[data-modal-cancel]").addEventListener("click", () => {
          closeModal();
          renderLessonsModal();
        });
        root.querySelector("[data-application]").addEventListener("click", () => {
          closeModal();
          const cells = app.cells != null ? Number(app.cells) : 4;
          if (app.ms) startNewDeal({ source: "ms", number: Number(app.ms), cells });
          else startNewDeal({ source: "pool", level: Number(app.level) || 1, cells });
        });
        root.querySelector("#lesson-submit").addEventListener("click", async () => {
          const answers = [];
          let missing = false;
          (lesson.quiz || []).forEach((_, qIndex) => {
            const checked = root.querySelector(`input[name="lesson-q-${qIndex}"]:checked`);
            if (!checked) missing = true;
            answers.push(checked ? Number(checked.value) : -1);
          });
          if (missing) {
            toast("Réponses incomplètes", "Répondez à toutes les questions avant de valider.", "warning", 3200);
            return;
          }
          try {
            const result = await api(`/api/lessons/${encodeURIComponent(lesson.id)}/submit`, {
              method: "POST",
              body: { answers },
            });
            if (result.lessons) state.lessons = result.lessons;
            (result.results || []).forEach((feedback) => {
              const block = root.querySelector(`[data-feedback="${feedback.question}"]`);
              if (!block) return;
              block.className = `quiz-feedback ${feedback.correct ? "ok" : "bad"}`;
              block.textContent = `${feedback.correct ? "Bonne réponse." : "Réponse incorrecte."} ${feedback.explanation || ""}`;
            });
            const resultZone = root.querySelector("#lesson-result");
            if (result.passed) {
              resultZone.innerHTML = `<div class="lesson-application"><p><strong>Leçon terminée.</strong>La suivante est débloquée.</p></div>`;
              toast("Leçon réussie", "La leçon suivante est disponible.", "ok", 4200);
            } else {
              resultZone.innerHTML = `<p class="modal-note">Encore un effort : relisez les explications puis réessayez.</p>`;
            }
          } catch (error) {
            toast("Validation impossible", error.message, "warning", 3500);
          }
        });
      },
    });
    return modal;
  }

  function renderMiniPosition(position) {
    const columns = position.columns || [];
    const freecells = position.freecells || [];
    const foundations = position.foundations || [0, 0, 0, 0];
    return `
      <div class="lesson-position">
        <div class="lesson-position-top">
          <div class="mini-cells">
            ${freecells.map((code) => code
              ? `<div class="mini-slot filled"><img src="${cardSrc(code)}" alt="${esc(cardLabel(code))}"></div>`
              : `<div class="mini-slot"></div>`).join("")}
          </div>
          <div class="mini-foundations">
            ${SUITS.map((suit, index) => `<div class="mini-slot foundation">${SUIT_SYMBOL[suit]}${foundations[index] ? `<b>${esc(foundations[index])}</b>` : ""}</div>`).join("")}
          </div>
        </div>
        <div class="mini-board">
          ${columns.map((column) => `
            <div class="mini-column">
              ${(column || []).map((code) => `<img src="${cardSrc(code)}" alt="${esc(cardLabel(code))}">`).join("")}
            </div>`).join("")}
        </div>
        ${position.note ? `<p class="mini-note">${esc(position.note)}</p>` : ""}
      </div>`;
  }

  function openSettings() {
    const body = `
      <div class="settings-list">
        <div class="setting-row">
          <div><label for="pref-theme">Thème</label><small>Clair ou sombre.</small></div>
          <select id="pref-theme">
            <option value="light" ${state.prefs.theme !== "dark" ? "selected" : ""}>Clair</option>
            <option value="dark" ${state.prefs.theme === "dark" ? "selected" : ""}>Sombre</option>
          </select>
        </div>
        <div class="setting-row">
          <div><label for="pref-anim">Animations</label><small>Désactivez-les si vous préférez un rendu instantané.</small></div>
          <label class="switch"><input type="checkbox" id="pref-anim" ${state.prefs.animations ? "checked" : ""}><span></span></label>
        </div>
        <div class="setting-row">
          <div><label for="pref-speed">Vitesse de démonstration</label><small id="speed-label">${state.prefs.speed}×</small></div>
          <input type="range" id="pref-speed" min="0.5" max="2.5" step="0.25" value="${state.prefs.speed}">
        </div>
        <div class="setting-row">
          <div><label for="pref-autoplay">Auto-play sécuritaire</label><small>Les As, 2 et montées sûres partent automatiquement.</small></div>
          <label class="switch"><input type="checkbox" id="pref-autoplay" ${state.prefs.autoPlay ? "checked" : ""}><span></span></label>
        </div>
        <div class="setting-row">
          <div><label for="pref-nonet">Mode sans filet par défaut</label><small>Aucune alerte pendant la partie ; bilan à la fin.</small></div>
          <label class="switch"><input type="checkbox" id="pref-nonet" ${state.prefs.noNet ? "checked" : ""}><span></span></label>
        </div>
        <div class="setting-row">
          <div><label for="pref-hint">Indice par défaut</label><small>Le bouton « Indice » du plateau.</small></div>
          <select id="pref-hint">
            <option value="light" ${state.prefs.hintLevel === "light" ? "selected" : ""}>Léger</option>
            <option value="medium" ${state.prefs.hintLevel === "medium" ? "selected" : ""}>Moyen</option>
            <option value="full" ${state.prefs.hintLevel === "full" ? "selected" : ""}>Complet</option>
          </select>
        </div>
      </div>
      <p class="modal-note">Les préférences sont enregistrées sur cet appareil. Les thèmes et animations sont appliqués immédiatement.</p>
    `;
    const modal = openModal({
      title: "Réglages",
      subtitle: "Adaptez le coach à votre façon de jouer.",
      body,
      footer: `<button class="btn" data-modal-cancel>Annuler</button><button class="btn btn-primary" id="save-settings">Enregistrer</button>`,
      narrow: true,
      onMount: (root) => {
        root.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
        const speed = root.querySelector("#pref-speed");
        const speedLabel = root.querySelector("#speed-label");
        speed.addEventListener("input", () => { speedLabel.textContent = `${speed.value}×`; });
        root.querySelector("#save-settings").addEventListener("click", () => {
          state.prefs.theme = root.querySelector("#pref-theme").value;
          state.prefs.animations = root.querySelector("#pref-anim").checked;
          state.prefs.speed = Number(speed.value);
          state.prefs.autoPlay = root.querySelector("#pref-autoplay").checked;
          state.prefs.noNet = root.querySelector("#pref-nonet").checked;
          state.prefs.hintLevel = root.querySelector("#pref-hint").value;
          savePrefs();
          applyPrefs();
          syncPrefs();
          closeModal();
          toast("Réglages enregistrés", "", "ok", 2000);
        });
      },
    });
    return modal;
  }

  async function syncPrefs() {
    try {
      await api("/api/settings", {
        method: "POST",
        body: {
          theme: state.prefs.theme,
          animations: state.prefs.animations,
          speed: state.prefs.speed,
          auto_play: state.prefs.autoPlay,
          no_net: state.prefs.noNet,
          hint_level: state.prefs.hintLevel,
        },
      });
    } catch (_) { /* les préférences locales restent valables */ }
  }

  // ==================================================================
  // Événements
  // ==================================================================
  function bindEvents() {
    document.addEventListener("click", (event) => {
      const actionButton = event.target.closest("[data-action]");
      if (actionButton) {
        const action = actionButton.dataset.action;
        if (action === "new-deal") { event.preventDefault(); openNewDealModal(); }
        else if (action === "stats") { event.preventDefault(); openStats(); }
        else if (action === "lessons") { event.preventDefault(); openLessons(); }
        else if (action === "settings") { event.preventDefault(); openSettings(); }
        else if (action === "undo") { event.preventDefault(); undo(); }
        else if (action === "redo") { event.preventDefault(); redo(); }
        else if (action === "restart") { event.preventDefault(); restart(); }
        else if (action === "solution") { event.preventDefault(); startDemo(); }
        else if (action === "hint-medium") { event.preventDefault(); requestHint(state.prefs.hintLevel || "medium"); }
        else if (action === "last-safe") { event.preventDefault(); lastSafe(); }
        else if (action === "dismiss-check") { event.preventDefault(); state.bannerDismissed = true; hideCheckBanner(); }
        else if (action === "refresh-analysis") { event.preventDefault(); refreshAnalysis(); }
        else if (action === "copy-position") { event.preventDefault(); copyPosition(); }
        else if (action === "play-hint") { event.preventDefault(); playHintedMove(); }
        else if (action === "abandon") { event.preventDefault(); abandon(); }
        return;
      }
      const hintButton = event.target.closest("[data-hint]");
      if (hintButton) {
        event.preventDefault();
        requestHint(hintButton.dataset.hint);
        return;
      }
      const tab = event.target.closest("[data-tab]");
      if (tab) {
        event.preventDefault();
        switchTab(tab.dataset.tab);
        return;
      }
      if (event.target.closest("#btn-last-safe")) {
        // Géré par data-action, garde-fou.
        return;
      }
    });

    document.getElementById("board")?.addEventListener("click", (event) => {
      if (event.target.id === "board") {
        clearSelection();
      }
    });
    document.getElementById("demo-prev")?.addEventListener("click", () => demoNext(-1));
    document.getElementById("demo-next")?.addEventListener("click", () => demoNext(1));
    document.getElementById("demo-play")?.addEventListener("click", toggleDemoPlay);
    document.getElementById("demo-close")?.addEventListener("click", stopDemo);
    document.addEventListener("keydown", (event) => {
      const tag = (event.target?.tagName || "").toLowerCase();
      if (["input", "textarea", "select"].includes(tag) || event.target?.isContentEditable) {
        if (event.key === "Escape") closeModal();
        return;
      }
      if (event.key === "Escape") {
        if (state.modal) { closeModal(); return; }
        if (state.demo.active) { stopDemo(); return; }
        clearSelection();
        return;
      }
      if (event.key === "ArrowLeft" && state.demo.active) { event.preventDefault(); demoNext(-1); return; }
      if (event.key === "ArrowRight" && state.demo.active) { event.preventDefault(); demoNext(1); return; }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        if (event.shiftKey) redo(); else undo();
        return;
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "y") {
        event.preventDefault();
        redo();
        return;
      }
      if (state.modal) return;
      const key = event.key.toLowerCase();
      if (key === "h") { event.preventDefault(); requestHint(state.prefs.hintLevel || "medium"); }
      else if (key === "n") { event.preventDefault(); openNewDealModal(); }
    });
  }

  function switchTab(tabName) {
    document.querySelectorAll("[data-tab]").forEach((button) => {
      const active = button.dataset.tab === tabName;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", String(active));
    });
    ["coach", "analysis", "journal"].forEach((name) => {
      const pane = document.querySelector(`[data-tab-pane="${name}"], #tab-${name}`);
      if (pane) pane.classList.toggle("active", name === tabName);
    });
    if (tabName === "analysis" && state.game && !state.game.analysis) refreshAnalysis();
  }

  // Expose pour les tests manuels dans la console.
  window.FreeCellCoach = {
    state,
    startNewDeal,
    requestHint,
    undo,
    redo,
    restart,
    startDemo,
  };
})();
