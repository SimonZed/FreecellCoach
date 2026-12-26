/* =========================================================================
   FreeCell Coach — client application.
   No framework: native DOM, JSON calls to the Flask server, SVG card
   rendering. The server remains the source of truth for every move.
   At launch it resumes the saved game, or deals a new one. It also runs the
   settings (applied at once, saved on the server), the two resets, the
   questions asked before Restart and Abandon, the lessons and the statistics.
   The music is in music.js, the tutorial in tutorial.js and the size of the
   cards and panels in layout.js.
   ========================================================================= */
(() => {
  "use strict";

  const T = (key, fallback = "") => (window.FC_TEXTS && window.FC_TEXTS[key]) || fallback || key;
  const SUITS = ["C", "D", "H", "S"];
  const SUIT_SYMBOL = { C: "♣", D: "♦", H: "♥", S: "♠" };
  const SUIT_NAME = { C: "clubs", D: "diamonds", H: "hearts", S: "spades" };
  const RED = new Set(["D", "H"]);
  const LEVELS = [1, 2, 3, 4, 5];
  const LEVEL_NAMES = { 1: "Beginner", 2: "Intermediate", 3: "Skilled", 4: "Advanced", 5: "Expert" };
  const RESULT_LABELS = { won: "won", lost: "lost", abandoned: "abandoned" };
  const resultWord = (result) => RESULT_LABELS[result] || "—";
  const cardFormat = (code) => window.FC_CARD_FORMATS?.cards?.[code] || "svg";
  const cardSrc = (code) => `/static/cards/${encodeURIComponent(code)}.${cardFormat(code)}`;
  const PLAN_ICONS = {
    low_card: "A", empty_column: "▢", blocked: "!", king: "♔",
    supermove: "⇢", freecell: "▣", foundation: "♠",
  };

  // Name of each preference on the server, then in this file.
  const PREF_KEYS = {
    theme: "theme",
    animations: "animations",
    speed: "speed",
    auto_play: "autoPlay",
    no_net: "noNet",
    hint_level: "hintLevel",
    music: "music",
    tune: "tune",
  };

  const state = {
    game: null,
    pool: null,
    lessons: Array.isArray(window.FC_LESSONS) ? window.FC_LESSONS : [],
    prefs: { defaultLevel: 1 },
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
    modalClosed: null,
    demo: { active: false, steps: [], index: 0, state: null, timer: null, playing: false },
    newDealTab: "level",
    newDealLevel: 1,
    newDealCells: 4,
    stats: null,
  };

  const $ = (id) => document.getElementById(id);
  const refs = {};

  // ==================================================================
  // Initialization
  // ==================================================================
  document.addEventListener("DOMContentLoaded", init);

  async function init() {
    cacheRefs();
    applyTexts();
    usePrefs(window.FC_PREFS);
    applyPrefs();
    FCLayout.start();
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
    } catch (_) { /* the game remains usable without statistics */ }

    try {
      const { game } = await api("/api/game/current");
      if (game) {
        applyGame(game);
        if (game.moves) toast("Welcome back", "Your game continues where you left it.", "ok", 4000);
        return;
      }
    } catch (_) { /* no game to resume: start a new one */ }
    await startNewDeal({ source: "pool", level: state.prefs.defaultLevel });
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
    refs.sidebar = document.querySelector(".sidebar");
  }

  function applyTexts() {
    document.querySelectorAll("[data-i18n]").forEach((node) => {
      const key = node.getAttribute("data-i18n");
      const text = T(key);
      if (text && text !== key) node.textContent = text;
    });
  }

  /** Take the preferences kept by the server, the only place that lasts. */
  function usePrefs(saved) {
    for (const [name, key] of Object.entries(PREF_KEYS)) state.prefs[key] = saved[name];
  }

  function applyPrefs() {
    document.documentElement.dataset.theme = state.prefs.theme === "dark" ? "dark" : "light";
    document.documentElement.classList.toggle("no-animations", !state.prefs.animations);
    FCMusic.set(state.prefs.music ? state.prefs.tune : 0);
  }

  // ==================================================================
  // API and utilities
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
      const error = new Error(data?.error || `HTTP error ${response.status}`);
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
    if (!code) return "Card";
    const suit = code.slice(-1);
    const rank = code.slice(0, -1);
    const ranks = { A: "Ace", T: "10", J: "Jack", Q: "Queen", K: "King" };
    return `${ranks[rank] || rank} of ${SUIT_NAME[suit] || suit}`;
  }

  function miniCard(code) {
    if (!code) return "";
    const suit = code.slice(-1);
    const rank = code.slice(0, -1);
    const label = rank === "T" ? "10" : rank;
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
    refs.loadingText.textContent = text || "Loading…";
    refs.loadingOverlay.hidden = false;
  }
  function hideLoading() { if (refs.loadingOverlay) refs.loadingOverlay.hidden = true; }

  function toast(title, text = "", type = "info", timeout = 5200) {
    const node = document.createElement("div");
    node.className = `toast ${type}`;
    node.innerHTML = `<div><strong>${esc(title)}</strong>${text ? `<p>${esc(text)}</p>` : ""}</div><button class="toast-close" aria-label="Close">✕</button>`;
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
  // New deal
  // ==================================================================
  async function startNewDeal({ source = "pool", level = 1, number = null, seed = null, cells = 4 } = {}) {
    closeModal();
    stopDemo();
    clearSelection();
    stopCheckPolling();
    hideCheckBanner();
    setBusy(false);
    const loadingText = source === "ms"
      ? "Checking the Microsoft deal…"
      : source === "random"
        ? "Checking the random deal…"
        : "Preparing a verified deal…";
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
      hideLoading();
      if (data.auto_moves?.length) toast("Auto-play", autoMovesText(data.auto_moves), "ok", 3600);
      if (data.plan) renderPlan(data.plan);
      refreshPool();
      state.checkToken++;
      if (data.check?.status === "pending") pollCheck();
    } catch (error) {
      hideLoading();
      toast("Could not start the deal", error.message || T("error.network"), "danger", 8000);
      renderEmptyWelcome();
    }
  }

  function cardSymbol(code) {
    if (!code) return "?";
    const suit = code.slice(-1);
    const rank = code.slice(0, -1);
    const label = rank === "T" ? "10" : rank;
    return `${label}${SUIT_SYMBOL[suit] || suit}`;
  }

  function autoMovesText(moves) {
    if (!moves?.length) return "";
    const cards = moves.map((move) => cardSymbol(move.card)).join(", ");
    return `${cards} ${moves.length > 1 ? "move" : "moves"} to the foundations automatically.`;
  }

  function applyGame(data) {
    if (state.game?.game_id !== data.game_id) FCLayout.reset();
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
    if (data.message && !["Move played.", "New deal ready.", "Imported position ready.", "Game resumed."].includes(data.message)) {
      toast("Coach", data.message, "info", 3200);
    }
    if (data.check?.status === "pending") pollCheck();
  }

  function renderEmptyWelcome() {
    state.game = null;
    state.selected = null;
    state.hint = null;
    state.hintTarget = null;
    refs.dealLabel.textContent = "No deal";
    refs.dealLevel.textContent = "Lv. 1";
    refs.dealTitle.textContent = "Welcome";
    refs.dealSubtitle.textContent = "Choose a deal to start.";
    refs.board.innerHTML = "";
    refs.freecells.innerHTML = "";
    refs.foundations.innerHTML = "";
    refs.planList.innerHTML = `<p class="empty-note">Click "New deal" to start.</p>`;
    refs.planSummary.textContent = "";
    refs.analysisContent.innerHTML = `<p class="empty-note">No position loaded.</p>`;
    refs.journalList.innerHTML = `<li class="empty-note">No moves played.</li>`;
    refs.summaryPanel.hidden = true;
    stopTimer();
    updateControls();
  }

  // ==================================================================
  // Main rendering
  // ==================================================================
  function renderGameHeader() {
    if (!state.game) return;
    const deal = state.game.deal || {};
    const level = clamp(Number(deal.level) || 1, 1, 5);
    const difficulty = deal.difficulty || {};
    const cells = deal.freecells_count != null ? Number(deal.freecells_count) : 4;
    const variantSuffix = cells !== 4 ? ` · ${cells}-cell variant` : "";
    refs.dealLabel.textContent = (deal.label || T("ui.deal")) + variantSuffix;
    refs.dealLevel.textContent = `${T("ui.level_short")} ${level}`;
    refs.dealTitle.textContent = deal.label || T("ui.deal");
    refs.dealSubtitle.textContent = variantSuffix
      ? `${cells}-cell variant — ${difficulty.description || T(`level.desc.${level}`, "")}`
      : (difficulty.description || T(`level.desc.${level}`, ""));
    refs.levelNumber.textContent = String(level);
    refs.difficultyLabel.textContent = difficulty.label || T(`level.${level}`, LEVEL_NAMES[level]);
    refs.difficultyDots.innerHTML = LEVELS.map((n) => `<i class="${n <= level ? "on" : ""}"></i>`).join("");
    refs.difficultyMeta.textContent = difficulty.score != null ? `${Math.round(difficulty.score)} / 100` : "";
    refs.dealSolutionLength.textContent = deal.solution_length != null ? `${deal.solution_length} moves` : "—";
    refs.dealMinCells.textContent = deal.min_freecells != null ? `${deal.min_freecells}` : "—";
    refs.dealSource.textContent = (deal.source_label || (deal.source === "ms" ? "Microsoft" : deal.source === "random" ? "Random" : "Pool")) + (cells !== 4 ? ` · ${cells} cell${cells === 1 ? "" : "s"}` : "");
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
        label.textContent = "empty";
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
    FCLayout.columns();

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
      toast("Blocked card", "This card cannot be moved yet.", "info", 2600);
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
      toast("Blocked card", "No move is possible for this card.", "info", 2600);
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
    toast("Invalid destination", "The selected card cannot go onto this column.", "info", 2400);
  }

  function onFreecellClick(index) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    if (!state.selected) return;
    let move = selectedMoves().find((m) => m.dest === "freecell" && m.dest_index === index);
    // Empty cells are interchangeable: clicking another empty cell sends
    // the move to the first target cell offered by the server.
    if (!move && !state.game.state.freecells[index]) {
      move = selectedMoves().find((m) => m.dest === "freecell");
    }
    if (move) { sendMove(move); return; }
    toast("Cell unavailable", "This cell cannot receive the selected card.", "info", 2400);
  }

  function onFoundationClick(index) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    if (!state.selected) return;
    const move = selectedMoves().find((m) => m.dest === "foundation" && m.dest_index === index);
    if (move) { sendMove(move); return; }
    toast("Foundation refused", "The selected card is not the next card for this foundation.", "info", 2400);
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
      toast("Move refused", error.message || T("error.invalid_move"), "warning", 4200);
      renderBoard();
      updateControls();
    } finally {
      state.busy = false;
      updateControls();
    }
  }

  // ==================================================================
  // Plan, analysis, journal, summary
  // ==================================================================
  function renderPlan(plan) {
    if (!plan) {
      refs.planList.innerHTML = `<p class="empty-note">The plan will appear here at the start of the deal.</p>`;
      refs.planSummary.textContent = "";
      return;
    }
    refs.planSummary.textContent = plan.summary || "";
    if (!plan.points?.length) {
      refs.planList.innerHTML = `<p class="empty-note">No particular priority: keep it simple.</p>`;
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
      const label = rank === "T" ? "10" : rank;
      return `<span class="plan-card ${RED.has(suit) ? "red" : ""}">${esc(label)}${SUIT_SYMBOL[suit] || ""}</span>`;
    }
    return esc(PLAN_ICONS[point.kind] || "•");
  }

  function renderAnalysis(analysis) {
    if (!analysis && state.game?.analysis) analysis = state.game.analysis;
    if (!analysis) {
      refs.analysisContent.innerHTML = `<p class="empty-note">Run the analysis to read the position.</p>`;
      return;
    }
    const chips = [
      ["Supermove", `${analysis.supermove} cards`],
      ["Empty columns", String(analysis.empty_columns?.length || 0)],
      ["Free cells", String(analysis.freecells_available || 0)],
      ["Foundation", `${analysis.foundation_total || 0}/52`],
    ].map(([label, value]) => `<span class="analysis-chip">${esc(label)} <b>${esc(value)}</b></span>`).join("");

    const lows = (analysis.low_cards || []).filter((spot) => spot.location !== "foundation");
    const lowRows = lows.length
      ? lows
        .sort((a, b) => (b.depth || 0) - (a.depth || 0))
        .map((spot) => `
          <div class="analysis-row">
            ${miniCard(spot.card)}
            <span>${esc(spot.label)}</span>
            <span class="muted">${locationText(spot)} · ${spot.depth > 0 ? `${spot.depth} above` : "accessible"}</span>
          </div>`)
        .join("")
      : `<div class="analysis-empty">No low cards in play.</div>`;

    const columns = (analysis.columns || []).map((column) => {
      const pct = Math.round((column.length / 7) * 100);
      return `
        <div class="analysis-row">
          <span class="mini-card neutral">${column.column_number}</span>
          <div class="bar"><i style="width:${clamp(pct, 2, 100)}%"></i></div>
          <span class="muted">${column.length} cards · seq. ${column.sequence_length}</span>
        </div>`;
    }).join("");

    const kings = (analysis.misplaced_kings || []).length
      ? analysis.misplaced_kings.map((spot) => `
          <div class="analysis-row">
            ${miniCard(spot.card)}
            <span>${locationText(spot)}</span>
            <span class="muted">${spot.depth ? `${spot.depth} above` : "cell"}</span>
          </div>`).join("")
      : `<div class="analysis-empty">No buried kings.</div>`;

    const blockers = (analysis.blocking_cards || []).length
      ? analysis.blocking_cards.map((spot) => `
          <div class="analysis-row">
            ${miniCard(spot.card)}
            <span>high card</span>
            <span class="muted">${locationText(spot)}</span>
          </div>`).join("")
      : `<div class="analysis-empty">No blocking high card detected.</div>`;

    refs.analysisContent.innerHTML = `
      <div class="analysis-chips">${chips}</div>
      <div class="analysis-group"><h3>Low cards</h3><div class="analysis-list">${lowRows}</div></div>
      <div class="analysis-group"><h3>Columns</h3><div class="analysis-list">${columns}</div></div>
      <div class="analysis-group"><h3>Misplaced kings</h3><div class="analysis-list">${kings}</div></div>
      <div class="analysis-group"><h3>Blocking cards</h3><div class="analysis-list">${blockers}</div></div>
    `;
  }

  function locationText(spot) {
    if (spot.location === "column") return `Column ${Number(spot.column) + 1}`;
    if (spot.location === "freecell") return `Cell ${Number(spot.index) + 1}`;
    return "Foundation";
  }

  function renderJournal() {
    const entries = state.game?.journal || [];
    refs.journalCount.textContent = `${entries.length} move${entries.length > 1 ? "s" : ""}`;
    if (!entries.length) {
      refs.journalList.innerHTML = `<li class="empty-note">No moves played yet.</li>`;
      return;
    }
    refs.journalList.innerHTML = entries.map((entry) => {
      const labels = (entry.labels || []).map((label) => `<span class="label-chip">${esc(labelText(label))}</span>`).join("");
      return `
        <li class="journal-item ${entry.is_error ? "error" : ""}">
          <span class="journal-n">${entry.n}</span>
          <div class="journal-move">
            <strong>${esc(entry.move?.label || "Move")}</strong>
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
    if (!type) return "Error";
    return T(`mistake.${type}.title`, type);
  }

  function renderSummary() {
    const summary = state.game?.summary;
    refs.sidebar.classList.toggle("game-over", Boolean(summary));
    if (!summary) {
      refs.summaryPanel.hidden = true;
      return;
    }
    refs.summaryPanel.hidden = false;
    refs.summaryPanel.classList.toggle("lost", summary.result !== "won");
    const stats = summary.stats || {};
    const moments = summary.moments || {};
    const momentRows = [
      ["Best move", moments.best],
      ["Most costly move", moments.worst],
      ["Turning point", moments.turning],
    ].filter(([, moment]) => moment).map(([label, moment]) => `
      <div class="summary-moment"><b>${esc(label)}:</b> ${esc(moment.text || "")}</div>
    `).join("");
    refs.summaryContent.innerHTML = `
      <div class="summary-hero">
        <div class="summary-badge">${summary.result === "won" ? "✓" : "×"}</div>
        <div><h3>${esc(summary.result_label || "")}</h3><p>Level ${esc(stats.level || "—")} · ${esc(resultWord(summary.result))}</p></div>
      </div>
      <div class="summary-grid">
        <div class="summary-stat"><span>Moves</span><strong>${esc(stats.moves ?? "—")}</strong></div>
        <div class="summary-stat"><span>Time</span><strong>${esc(stats.time || "—")}</strong></div>
        <div class="summary-stat"><span>Hints</span><strong>${esc(stats.hints ?? "—")}</strong></div>
        <div class="summary-stat"><span>Errors</span><strong>${esc(stats.errors ?? "—")}</strong></div>
      </div>
      ${momentRows ? `<div class="summary-moments">${momentRows}</div>` : ""}
      ${summary.advice ? `<div class="summary-advice">${esc(summary.advice)}</div>` : ""}
      ${summary.suggested_level ? `<p class="empty-note">Suggested level for next time: <strong>${esc(summary.suggested_level)}</strong>.</p>` : ""}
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
      refs.hintOutput.innerHTML = `<p class="empty-note">Need a hint? The coach helps without playing for you.</p>`;
      return;
    }
    if (hint.available === false) {
      refs.hintOutput.innerHTML = `<strong>${esc(hint.principle || "Hint")}</strong><span>${esc(hint.text || "")}</span>`;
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
      action = `<button class="btn btn-tiny" data-action="play-hint" style="margin-top:7px">Play this move</button>`;
    }
    refs.hintOutput.innerHTML = `
      <strong>${esc(hint.principle || hint.explanation?.title || "Hint")}</strong>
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
    refs.poolTotal.textContent = `${total} deal${total > 1 ? "s" : ""} · target ${target}/level`;
    refs.poolBars.innerHTML = LEVELS.map((level) => {
      const count = Number(counts[String(level)] || 0);
      const height = clamp((count / target) * 100, count ? 8 : 2, 100);
      return `<div class="pool-bar" title="Level ${level}: ${count} deal(s)"><i style="height:${height}%"></i><span>${level}</span></div>`;
    }).join("");
  }

  // ==================================================================
  // Checks / alerts
  // ==================================================================
  function renderCheck(check) {
    if (!check) {
      setCheckMetric("—", "");
      setCoachCheck("", "Position not checked yet.");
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
      setCheckMetric("Analyzing…", "warn");
      setCoachCheck("warn", "Analyzing the position…");
      hideCheckBannerIfNotDanger();
    } else if (verdict === "solvable") {
      setCheckMetric("Winnable", "ok");
      setCoachCheck("ok", "Position verified: still winnable.");
      hideCheckBanner();
    } else if (verdict === "unsolvable_proven") {
      setCheckMetric("Unsolvable", "danger");
      setCoachCheck("danger", "Point of no return: the position is proven unsolvable.");
      showCheckBanner(check);
    } else if (verdict === "unknown_timeout") {
      // Uncertain analysis: discreet information, never a blocking banner.
      setCheckMetric("Uncertain", "warn");
      setCoachCheck("warn", "Uncertain analysis: the solver did not conclude in time.");
      hideCheckBanner();
    } else if (status === "skipped") {
      setCheckMetric("No net", "");
      setCoachCheck("", "No-net mode: analysis only at the end of the game.");
      hideCheckBanner();
    } else if (status === "finished") {
      const won = state.game?.finished === "won";
      setCheckMetric(won ? "Won" : "Finished", won ? "ok" : "");
      setCoachCheck(won ? "ok" : "", won ? "Game won." : "Game finished.");
      hideCheckBanner();
    } else {
      setCheckMetric("—", "");
      setCoachCheck("", "Position not checked yet.");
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
    refs.checkBannerTitle.textContent = alert.title || "Point of no return";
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
      } catch (_) { /* silent: analysis is a bonus */ }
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
  // Hints / solution
  // ==================================================================
  async function requestHint(level) {
    if (!state.game || state.game.finished || state.busy || state.demo.active) return;
    const effectiveLevel = level || state.prefs.hintLevel || "medium";
    refs.hintOutput.innerHTML = `<p class="empty-note">Looking for a hint…</p>`;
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
      refs.hintOutput.innerHTML = `<p class="empty-note">${esc(error.message || "Hint unavailable.")}</p>`;
      toast("Hint unavailable", error.message, "warning", 3500);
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
    else toast("Stale hint", "The position changed: ask for another hint.", "info", 3000);
  }

  async function startDemo() {
    if (!state.game || state.busy || state.demo.active) return;
    state.selected = null;
    state.hint = null;
    state.hintTarget = null;
    showLoading("Preparing the walkthrough…");
    try {
      const solution = await api(`/api/solution?game_id=${encodeURIComponent(state.game.game_id)}`);
      hideLoading();
      if (!solution.available || !solution.steps?.length) {
        toast("Solution unavailable", solution.text || "No solution found within the time limit.", "warning", 4500);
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
      toast("Walkthrough unavailable", error.message, "warning", 4000);
    }
  }

  function renderDemoStep() {
    if (!state.demo.active) return;
    const step = state.demo.steps[state.demo.index];
    if (!step) return;
    state.demo.state = step.state_after || null;
    refs.demoStep.textContent = `Move ${state.demo.index + 1} / ${state.demo.steps.length}`;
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
  // Game actions
  // ==================================================================
  async function undo() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/undo", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
    } catch (error) { toast("Cannot undo", error.message, "warning", 3200); }
  }

  async function redo() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/redo", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
    } catch (error) { toast("Cannot redo", error.message, "warning", 3200); }
  }

  /** A game that can still lose something: moves played, or moves to redo. */
  function gameStarted() {
    const game = state.game;
    return !game.finished && Boolean(game.moves || game.can_redo);
  }

  async function restart() {
    if (!state.game || state.busy) return;
    if (gameStarted() && !await askConfirm({
      title: "Restart this deal?",
      subtitle: "This cannot be undone.",
      sections: [
        ["Lost", "Your moves, the undo history, the journal, the hint and error counts and the playing time."],
        ["Kept", "The same deal, from its opening position."],
      ],
      action: "Restart",
    })) return;
    try {
      stopDemo();
      const data = await api("/api/restart", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
      toast("Deal restarted", "The move counter and timer start from zero.", "info", 2600);
    } catch (error) { toast("Cannot restart", error.message, "warning", 3200); }
  }

  async function lastSafe() {
    if (!state.game || state.busy) return;
    try {
      const data = await api("/api/last-safe", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
      hideCheckBanner();
      toast("Back to the last safe move", "You can continue from a winnable position.", "ok", 3500);
    } catch (error) { toast("Cannot go back", error.message, "warning", 3500); }
  }

  async function abandon() {
    if (!state.game) return;
    if (gameStarted() && !await askConfirm({
      title: "Abandon this game?",
      subtitle: "This cannot be undone.",
      sections: [
        ["What happens", "The game ends here and counts as abandoned in your statistics."],
        ["Kept", "The deal stays in the pool: it may be offered again another day."],
      ],
      action: "Abandon",
    })) return;
    try {
      const data = await api("/api/abandon", { method: "POST", body: { game_id: state.game.game_id } });
      applyGame(data);
      toast("Game abandoned", "The summary is available in the panel.", "info", 3000);
    } catch (error) { toast("Cannot abandon", error.message, "warning", 3200); }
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
      toast("Analysis refreshed", "", "ok", 1800);
    } catch (error) { toast("Analysis failed", error.message, "warning", 3000); }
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
  // Modals
  // ==================================================================
  function openModal({ title, subtitle = "", body = "", footer = "", wide = false, narrow = false, onMount = null, onClose = null }) {
    closeModal();
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    const modal = document.createElement("div");
    modal.className = `modal${wide ? " wide" : ""}${narrow ? " narrow" : ""}`;
    modal.innerHTML = `
      <div class="modal-head">
        <div><h2>${esc(title)}</h2>${subtitle ? `<p>${esc(subtitle)}</p>` : ""}</div>
        <button class="modal-close" aria-label="Close">✕</button>
      </div>
      <div class="modal-body">${body}</div>
      ${footer ? `<div class="modal-foot">${footer}</div>` : ""}
    `;
    backdrop.appendChild(modal);
    refs.modalRoot.appendChild(backdrop);
    state.modal = backdrop;
    state.modalClosed = onClose;
    document.body.classList.add("modal-open");
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal();
    });
    modal.querySelector(".modal-close").addEventListener("click", closeModal);
    if (onMount) onMount(modal);
    FCLayout.modal(modal);
    return modal;
  }

  function closeModal() {
    const closed = state.modalClosed;
    if (state.modal) state.modal.remove();
    state.modal = null;
    state.modalClosed = null;
    document.body.classList.remove("modal-open");
    if (closed) closed();
  }

  function openNewDealModal() {
    state.newDealTab = "level";
    state.newDealLevel = state.prefs.defaultLevel || 1;
    const poolCounts = state.pool?.counts || {};
    const body = `
      <div class="modal-tabs">
        <button class="modal-tab active" data-modal-tab="level">By level</button>
        <button class="modal-tab" data-modal-tab="ms">Microsoft no.</button>
        <button class="modal-tab" data-modal-tab="random">Random</button>
        <button class="modal-tab" data-modal-tab="import">Import</button>
      </div>
      <div class="modal-pane active" data-pane="level">
        <p class="modal-note">Every deal is verified by the solver before being offered. The pool fills up in the background.</p>
        <div class="level-grid">
          ${LEVELS.map((level) => `
            <div class="level-card ${level === state.newDealLevel ? "selected" : ""}" data-level="${level}">
              <strong>${level}</strong>
              <span>${esc(T(`level.${level}`, LEVEL_NAMES[level]))}</span>
              <em>${Number(poolCounts[String(level)] || 0)} available</em>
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
            <label for="ms-number">Microsoft deal number (1 to 1,000,000)</label>
            <input id="ms-number" type="number" min="1" max="1000000" value="2" inputmode="numeric">
          </div>
          <p class="modal-note">The deal is verified by the solver. Deal #11982, which is unsolvable, is refused.</p>
        </div>
      </div>
      <div class="modal-pane" data-pane="random">
        <div class="form-grid">
          <div class="field">
            <label for="random-seed">Seed (optional)</label>
            <input id="random-seed" type="text" inputmode="numeric" placeholder="Leave empty to draw a 64-bit seed">
          </div>
          <p class="modal-note">The seed is displayed and lets you replay exactly the same deal.</p>
        </div>
      </div>
      <div class="modal-pane" data-pane="import">
        <div class="form-grid">
          <div class="field">
            <label for="import-position">Position to import</label>
            <textarea id="import-position" placeholder='Paste a JSON state_text or a position_code…' aria-describedby="import-help"></textarea>
          </div>
          <p class="modal-note" id="import-help">The position must contain all 52 cards (board + foundations). Its solvability is checked by the solver before starting. If the solver does not conclude within the time limit, you can choose "Play anyway (uncertain solvability)"; a position proven unsolvable is still refused. Use "Copy position" in the Analysis tab to retrieve the current position.</p>
        </div>
      </div>
      <div class="form-grid">
        <div class="form-row">
          <div class="field">
            <label for="opt-cells">Free cells</label>
            <select id="opt-cells">
              <option value="4">4 — standard</option>
              <option value="3">3 — skilled</option>
              <option value="2">2 — hard</option>
              <option value="1">1 — expert</option>
              <option value="0">0 — challenge</option>
            </select>
          </div>
          <div class="field">
            <label>Difficulty</label>
            <p class="modal-note" style="margin:2px 0 0">The chosen deal must be solvable with this number of cells.</p>
          </div>
        </div>
        <label class="check-row"><input type="checkbox" id="opt-autoplay" ${state.prefs.autoPlay ? "checked" : ""}> <span>Safe auto-play</span></label>
        <label class="check-row"><input type="checkbox" id="opt-nonet" ${state.prefs.noNet ? "checked" : ""}> <span>No-net mode (no alerts during the game)</span></label>
      </div>
    `;
    const footer = `
      <button class="btn" data-modal-cancel>Cancel</button>
      <button class="btn btn-primary" id="new-deal-start">Play this deal</button>
    `;
    const modal = openModal({
      title: "New deal",
      subtitle: "Choose a difficulty, a Microsoft deal or a seed.",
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
          if (startButton) startButton.textContent = tab === "import" ? "Verify and play" : "Play this deal";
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
          syncPrefs();
          if (state.newDealTab === "import") {
            const text = root.querySelector("#import-position").value.trim();
            if (!text) {
              toast("Missing position", "Paste a state_text or a position_code.", "warning", 3200);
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
              toast("Invalid number", "Choose a number between 1 and 1,000,000.", "warning", 3200);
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
    if (startButton) startButton.textContent = tab === "import" ? "Verify and play" : "Play this deal";
  }

  async function startImportedGame(stateText, options = {}) {
    closeModal();
    stopDemo();
    clearSelection();
    stopCheckPolling();
    hideCheckBanner();
    setBusy(false);
    showLoading("Checking the imported position…");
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
      const uncertain = Boolean(data.deal?.uncertain_import);
      toast(
        uncertain ? "Imported position, uncertain solvability" : "Imported position",
        uncertain ? "You are playing without a verdict; the point-of-no-return alert stays disabled while the position is uncertain." : (data.deal?.label || "Game started after verification."),
        uncertain ? "warning" : "ok",
        5200,
      );
      return true;
    } catch (error) {
      hideLoading();
      toast("Import failed", error.message || T("error.invalid_state"), "danger", 8000);
      return false;
    }
  }

  function openUncertainImportDialog(stateText, options, data) {
    const modal = openModal({
      title: "Uncertain solvability",
      subtitle: "The solver did not conclude within the time limit.",
      body: `
        <p>${esc(data.message || "The solvability of this position could not be proven.")}</p>
        <p class="modal-note">You can play anyway. While the position remains in this status, the coach will not show the "point of no return" alert. A position proven unsolvable is still refused.</p>
      `,
      footer: `
        <button class="btn" data-modal-cancel>Cancel</button>
        <button class="btn btn-primary" id="import-anyway">Play anyway (uncertain solvability)</button>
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
        toast("Position copied", "Paste it in the Import tab to share it.", "ok", 3600);
      } catch (_) {
        const modal = openModal({
          title: "Game position",
          subtitle: "Copy this text to share or re-import it.",
          body: `<div class="field"><textarea id="copy-position-text" style="min-height:220px">${esc(text)}</textarea></div>`,
          footer: `<button class="btn" data-modal-cancel>Close</button>`,
          wide: true,
        });
        modal.querySelector("[data-modal-cancel]").addEventListener("click", closeModal);
        const area = modal.querySelector("#copy-position-text");
        area.focus();
        area.select();
      }
    } catch (error) {
      toast("Copy failed", error.message, "warning", 3500);
    }
  }

  async function openStats() {
    const modal = openModal({
      title: "Dashboard",
      subtitle: "Your games, your progress, the mistakes to work on.",
      body: `<div class="empty-state"><strong>Loading</strong>Fetching statistics…</div>`,
      footer: `<button class="btn" data-modal-cancel>Close</button>`,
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
        body.innerHTML = `<div class="empty-state"><strong>No games yet.</strong>Play a deal to fill your dashboard.</div>`;
        return;
      }
      body.innerHTML = `
        <div class="stats-grid">
          <div class="stat-card"><span>Games</span><strong>${stats.games}</strong><small>${stats.wins} ${stats.wins === 1 ? "win" : "wins"}</small></div>
          <div class="stat-card"><span>Win rate</span><strong>${Math.round((stats.win_rate || 0) * 100)} %</strong><small>over ${stats.games} ${stats.games === 1 ? "game" : "games"}</small></div>
          <div class="stat-card"><span>Average time</span><strong>${esc(formatTime(stats.avg_time || 0))}</strong><small>won games</small></div>
          <div class="stat-card"><span>Suggested level</span><strong>${stats.suggested_level}</strong><small>${esc(T(`level.${stats.suggested_level}`, ""))}</small></div>
        </div>
        <div class="stats-section">
          <h3>By level</h3>
          <div class="level-stats">
            ${byLevel.length ? byLevel.map((row) => `
              <div class="level-stat">
                <span>Lv. ${row.level} · ${esc(T(`level.${row.level}`, ""))}</span>
                <div class="bar"><i style="width:${Math.round((row.win_rate || 0) * 100)}%"></i></div>
                <span class="pct">${Math.round((row.win_rate || 0) * 100)} %</span>
              </div>`).join("") : `<div class="empty-state">No rated games yet.</div>`}
          </div>
        </div>
        <div class="stats-section">
          <h3>Most common errors</h3>
          <div class="error-list">
            ${errors.length ? errors.map((row) => `
              <div class="error-row"><span>${esc(errorTypeLabel(row.type))}</span><b>${row.count}</b></div>
            `).join("") : `<div class="empty-state">No errors recorded.</div>`}
          </div>
        </div>
        <div class="stats-section">
          <h3>Recent games</h3>
          <div class="error-list">
            ${(stats.recent || []).slice(0, 8).map((game) => `
              <div class="error-row">
                <span>${esc(game.result === "won" ? "Win" : game.result === "lost" ? "Loss" : "Abandoned")} · Lv. ${esc(game.level)}</span>
                <span>${esc(formatTime(game.time_seconds || 0))} · ${game.hints || 0} ${(game.hints || 0) === 1 ? "hint" : "hints"}</span>
              </div>`).join("")}
          </div>
        </div>
      `;
    } catch (error) {
      modal.querySelector(".modal-body").innerHTML = `<div class="empty-state"><strong>Statistics unavailable</strong>${esc(error.message)}</div>`;
    }
  }

  async function openLessons() {
    try {
      const data = await api("/api/lessons");
      if (Array.isArray(data.lessons)) state.lessons = data.lessons;
    } catch (_) { /* the embedded list remains available */ }
    renderLessonsModal();
  }

  function renderLessonsModal() {
    const lessons = state.lessons || [];
    const body = `
      <div class="lessons-list">
        ${lessons.map((lesson, index) => {
          const status = lesson.status || (lesson.unlocked ? "available" : "locked");
          const statusLabel = status === "completed" ? "Completed" : status === "available" ? "Available" : "Locked";
          return `
            <div class="lesson-row ${status}" data-lesson="${esc(lesson.id)}">
              <span class="lesson-index">${lesson.order || index + 1}</span>
              <div class="lesson-title"><strong>${esc(lesson.title)}</strong><span>${esc(lesson.summary || "")}</span></div>
              <span class="lesson-status">${statusLabel}</span>
            </div>`;
        }).join("")}
      </div>
      <p class="modal-note">Lessons unlock in order. Each passed quiz opens the next one.</p>
    `;
    const modal = openModal({
      title: "Learning path",
      subtitle: "Nine steps, from the rules to expert variants.",
      body,
      footer: `<button class="btn" data-modal-cancel>Close</button>`,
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
    const appLabel = (app.ms ? `Microsoft deal #${app.ms}` : `Level ${app.level || 1} deal`)
      + (app.cells != null && Number(app.cells) !== 4 ? ` · ${app.cells} cells` : "");
    const body = `
      <div class="lesson-content">
        ${(lesson.content || []).map((paragraph) => `<p>${esc(paragraph)}</p>`).join("")}
        ${positionHtml}
        <h3>Check your understanding</h3>
        <div class="quiz" id="lesson-quiz">${quizHtml}</div>
        <div class="lesson-application">
          <div><p><strong>${esc(appLabel)}</strong>${esc(app.note || "Practice the lesson on a complete deal.")}</p></div>
          <button class="btn btn-primary" data-application="1">Play</button>
        </div>
        <div id="lesson-result"></div>
      </div>
    `;
    const footer = `
      <button class="btn" data-modal-cancel>Back</button>
      <button class="btn btn-primary" id="lesson-submit">Submit my answers</button>
    `;
    const modal = openModal({
      title: lesson.title || "Lesson",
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
            toast("Incomplete answers", "Answer every question before submitting.", "warning", 3200);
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
              block.textContent = `${feedback.correct ? "Correct answer." : "Incorrect answer."} ${feedback.explanation || ""}`;
            });
            const resultZone = root.querySelector("#lesson-result");
            if (result.passed) {
              resultZone.innerHTML = `<div class="lesson-application"><p><strong>Lesson completed.</strong>The next one is unlocked.</p></div>`;
              toast("Lesson passed", "The next lesson is available.", "ok", 4200);
            } else {
              resultZone.innerHTML = `<p class="modal-note">Almost there: reread the explanations and try again.</p>`;
            }
          } catch (error) {
            toast("Submission failed", error.message, "warning", 3500);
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

  function openTutorial() {
    FCTutorial.open({ openModal, closeModal, cardSrc, cardLabel, esc });
  }

  // ==================================================================
  // Confirmations
  // ==================================================================
  /** Ask before something that cannot be undone. Resolves to true or false. */
  function askConfirm({ title, subtitle, sections, action }) {
    return new Promise((resolve) => {
      const modal = openModal({
        title,
        subtitle,
        narrow: true,
        body: sections.map(([heading, text]) => `
          <div class="confirm-section"><h3>${esc(heading)}</h3><p>${esc(text)}</p></div>`).join(""),
        footer: `
          <button class="btn" data-answer="no">Cancel</button>
          <button class="btn btn-danger" data-answer="yes">${esc(action)}</button>`,
        onClose: () => resolve(false),
      });
      modal.querySelector('[data-answer="no"]').addEventListener("click", closeModal);
      modal.querySelector('[data-answer="yes"]').addEventListener("click", () => {
        resolve(true);
        closeModal();
      });
      modal.querySelector('[data-answer="no"]').focus();
    });
  }

  // ==================================================================
  // Settings
  // ==================================================================
  function openSettings() {
    const prefs = state.prefs;
    const toggle = (id, title, note, checked) => `
      <div class="setting-row">
        <div><label for="${id}">${title}</label><small>${note}</small></div>
        <label class="switch"><input type="checkbox" id="${id}" ${checked ? "checked" : ""}><span></span></label>
      </div>`;
    const options = (values, current) => values.map(([value, label]) =>
      `<option value="${value}" ${value === current ? "selected" : ""}>${label}</option>`).join("");
    const modal = openModal({
      title: "Settings",
      subtitle: "Every change applies at once and is kept.",
      narrow: true,
      body: `
        <div class="settings-list">
          <div class="setting-row">
            <div><label for="pref-theme">Theme</label><small>Light or dark.</small></div>
            <select id="pref-theme">${options([["light", "Light"], ["dark", "Dark"]], prefs.theme)}</select>
          </div>
          <div class="setting-music">
            ${toggle("pref-music", "Background music", "A quiet tune that plays while you play.", prefs.music)}
            <div class="tune-list" role="group" aria-label="Tune">
              ${FCMusic.names.map((name, index) => `<button class="tune" data-tune="${index + 1}">${esc(name)}</button>`).join("")}
            </div>
          </div>
          ${toggle("pref-anim", "Animations", "Turn them off if you prefer instant rendering.", prefs.animations)}
          <div class="setting-row">
            <div><label for="pref-speed">Walkthrough speed</label><small id="speed-label">${prefs.speed}×</small></div>
            <input type="range" id="pref-speed" min="0.5" max="2.5" step="0.25" value="${prefs.speed}">
          </div>
          ${toggle("pref-autoplay", "Safe auto-play", "Aces, 2s and safe cards go up by themselves. Applies from the next deal.", prefs.autoPlay)}
          ${toggle("pref-nonet", "No-net mode", "No alerts during the game; summary at the end. Applies from the next deal.", prefs.noNet)}
          <div class="setting-row">
            <div><label for="pref-hint">Default hint</label><small>The board's "Hint" button.</small></div>
            <select id="pref-hint">${options([["light", "Light"], ["medium", "Medium"], ["full", "Full"]], prefs.hintLevel)}</select>
          </div>
        </div>`,
      footer: `
        <button class="btn" id="reset-preferences">Reset preferences…</button>
        <button class="btn" id="reset-progress">Reset all progress…</button>
        <button class="btn btn-primary foot-end" data-modal-cancel>Close</button>`,
    });
    const find = (selector) => modal.querySelector(selector);
    const change = (key, value) => {
      state.prefs[key] = value;
      applyPrefs();
      syncPrefs();
      showTunes();
    };
    const showTunes = () => modal.querySelectorAll(".tune").forEach((button) => {
      const active = Number(button.dataset.tune) === state.prefs.tune;
      button.classList.toggle("active", active);
      button.classList.toggle("silent", !state.prefs.music);
      button.setAttribute("aria-pressed", String(active));
    });
    showTunes();
    find("#pref-theme").addEventListener("change", (event) => change("theme", event.target.value));
    find("#pref-hint").addEventListener("change", (event) => change("hintLevel", event.target.value));
    find("#pref-anim").addEventListener("change", (event) => change("animations", event.target.checked));
    find("#pref-autoplay").addEventListener("change", (event) => change("autoPlay", event.target.checked));
    find("#pref-nonet").addEventListener("change", (event) => change("noNet", event.target.checked));
    find("#pref-music").addEventListener("change", (event) => change("music", event.target.checked));
    find("#pref-speed").addEventListener("input", (event) => {
      find("#speed-label").textContent = `${event.target.value}×`;
    });
    find("#pref-speed").addEventListener("change", (event) => change("speed", Number(event.target.value)));
    modal.querySelectorAll(".tune").forEach((button) => button.addEventListener("click", () => {
      // Choosing a tune is asking to hear it.
      state.prefs.music = true;
      find("#pref-music").checked = true;
      change("tune", Number(button.dataset.tune));
    }));
    find("#reset-preferences").addEventListener("click", resetPreferences);
    find("#reset-progress").addEventListener("click", resetProgress);
    find("[data-modal-cancel]").addEventListener("click", closeModal);
  }

  async function resetPreferences() {
    const confirmed = await askConfirm({
      title: "Reset preferences?",
      subtitle: "Your progress is not affected.",
      sections: [
        ["Back to defaults", "Theme, music, animations, walkthrough speed, safe auto-play, no-net mode and default hint."],
        ["Kept", "The deals you have won, the deal pool, all statistics, the lessons and the game in progress."],
      ],
      action: "Reset preferences",
    });
    if (confirmed) {
      try {
        usePrefs(await api("/api/settings/reset", { method: "POST" }));
        applyPrefs();
        toast("Preferences reset", "", "ok", 2600);
      } catch (error) { toast("Reset failed", error.message, "danger", 6000); }
    }
    openSettings();
  }

  async function resetProgress() {
    const confirmed = await askConfirm({
      title: "Reset all progress?",
      subtitle: "This cannot be undone.",
      sections: [
        ["Erased", "The list of deals you have won, all statistics and recent games, your progress in the lessons and the game in progress. The pool goes back to its starter deals and the solver fills it again."],
        ["Kept", "Your preferences: theme, music, animations, walkthrough speed, safe auto-play, no-net mode and default hint."],
      ],
      action: "Reset progress",
    });
    if (!confirmed) { openSettings(); return; }
    showLoading("Erasing your progress…");
    try {
      const data = await api("/api/progress/reset", { method: "POST" });
      state.lessons = data.lessons || [];
      state.stats = null;
      state.prefs.defaultLevel = 1;
      await startNewDeal({ source: "pool", level: 1 });
      toast("Progress reset", "Here is a fresh start.", "ok", 3500);
    } catch (error) {
      hideLoading();
      toast("Reset failed", error.message, "danger", 8000);
    }
  }

  async function syncPrefs() {
    const body = {};
    for (const [name, key] of Object.entries(PREF_KEYS)) body[name] = state.prefs[key];
    try {
      await api("/api/settings", { method: "POST", body });
    } catch (error) {
      toast("Preferences not saved", error.message, "warning", 4000);
    }
  }

  // ==================================================================
  // Events
  // ==================================================================
  function bindEvents() {
    document.addEventListener("click", (event) => {
      const actionButton = event.target.closest("[data-action]");
      if (actionButton) {
        const action = actionButton.dataset.action;
        if (action === "new-deal") { event.preventDefault(); openNewDealModal(); }
        else if (action === "stats") { event.preventDefault(); openStats(); }
        else if (action === "tutorial") { event.preventDefault(); openTutorial(); }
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
        // Handled by data-action, guard rail.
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

  // Expose for manual testing in the console.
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
