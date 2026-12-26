/* =========================================================================
   FreeCell Coach — keeps the whole game visible in the window.
   The page never scrolls. When the window or the content changes, this file:
     1. scales the whole page, down in a small window and up on a large screen;
     2. gives the cards the largest size that fits the board, and tightens the
        cards of a column that would otherwise be too long;
     3. makes the coach panel more compact, then wider if the board has room to
        spare, then smaller, until it fits.
   A window opened over the game (settings, tutorial…) is scaled the same way
   when it is a little too tall. Only long lists scroll inside their own panel:
   the move journal, the lessons and the like.

   FCLayout.start()    call once, when the page is ready
   FCLayout.reset()    a new game is shown: give the coach panel its full size
   FCLayout.columns()  the cards on the board have changed
   FCLayout.modal(el)  a window has just been opened
   ========================================================================= */
window.FCLayout = (() => {
  "use strict";

  // Page scale: 1 between these two window sizes, in CSS pixels.
  const SMALL = { width: 1000, height: 640 };
  const LARGE = { width: 1720, height: 1060 };
  const MAX_SCALE = 1.8;
  // Below this height, the player's memo is reduced to one line.
  const SHORT_PAGE = 860;

  const CARD_RATIO = 1.5;
  const CARD_MIN = 24;
  const CARD_MAX = 150;
  // Cards that must fit in a column at the normal spacing.
  const USUAL_COLUMN = 12;
  // Visible part of a covered card, as a share of its height.
  const STACK_MIN = 0.185;
  const STACK_MAX = 0.25;

  const DENSITY_MAX = 3;
  // Width of the coach panel, as a share of the page.
  const SHARE_MIN = 0.25;
  const SHARE_MAX = 0.4;
  const SIDEBAR_SCALE_MIN = 0.4;
  const MODAL_SCALE_MIN = 0.6;

  let shell, layout, panel, board, tableTop, footer, sidebar;
  let density = 0;
  let sidebarScale = 1;
  let share = SHARE_MIN;
  let viewKey = "";
  let frame = 0;
  let cardHeight = 0;
  let boardWidth = 0;
  let boardHeight = 0;
  let stack = 0;

  const px = (value) => parseFloat(value) || 0;
  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

  function fitPage() {
    const width = window.innerWidth;
    const height = window.innerHeight;
    const shrink = Math.min(1, width / SMALL.width, height / SMALL.height);
    const grow = clamp(Math.min(width / LARGE.width, height / LARGE.height), 1, MAX_SCALE);
    const scale = shrink < 1 ? shrink : grow;
    shell.style.zoom = String(scale);
    shell.classList.toggle("short-page", height / scale < SHORT_PAGE);
  }

  function fitBoard() {
    const box = getComputedStyle(panel);
    const gap = px(getComputedStyle(board).columnGap);
    const width = panel.clientWidth - px(box.paddingLeft) - px(box.paddingRight);
    const fixed = px(box.paddingTop) + px(box.paddingBottom)
      + tableTop.querySelector(".zone-head").offsetHeight + px(getComputedStyle(tableTop.querySelector(".zone-head")).marginBottom)
      + px(getComputedStyle(tableTop).marginBottom)
      + footer.offsetHeight + px(getComputedStyle(footer).marginTop);
    const height = panel.clientHeight - fixed - 4;

    const byHeight = height / (2 + (USUAL_COLUMN - 1) * STACK_MIN) / CARD_RATIO;
    const byWidth = (width - 7 * gap) / 8 - 2;
    const cardWidth = Math.floor(clamp(Math.min(byHeight, byWidth), CARD_MIN, CARD_MAX));
    cardHeight = cardWidth * CARD_RATIO;
    boardWidth = 8 * (cardWidth + 2) + 7 * gap + px(box.paddingLeft) + px(box.paddingRight);
    boardHeight = height - cardHeight;
    stack = clamp((boardHeight - cardHeight) / (USUAL_COLUMN - 1), STACK_MIN * cardHeight, STACK_MAX * cardHeight);
    panel.style.setProperty("--card-w", `${cardWidth}px`);
    columns();
  }

  function columns() {
    if (!cardHeight) return;
    board.querySelectorAll(".column").forEach((column) => {
      const covered = column.querySelectorAll(".card").length - 1;
      const room = covered > 0 ? (boardHeight - cardHeight) / covered : stack;
      column.style.setProperty("--stack-offset", `${Math.min(stack, room).toFixed(2)}px`);
    });
  }

  function overflows() {
    return sidebar.scrollHeight > sidebar.clientHeight + 1;
  }

  /** The panel only gets smaller during a game, so that it does not jump at
      each move. It starts again from its full size when the view changes. */
  function fitSidebar() {
    const tab = sidebar.querySelector(".tab.active");
    const key = [window.innerWidth, window.innerHeight, tab && tab.dataset.tab,
      sidebar.classList.contains("game-over")].join();
    if (key !== viewKey) {
      viewKey = key;
      density = 0;
      sidebarScale = 1;
      share = SHARE_MIN;
    }
    const apply = () => {
      layout.style.setProperty("--side", `${(share * 100).toFixed(0)}%`);
      sidebar.dataset.density = String(density);
      sidebar.style.zoom = String(sidebarScale);
    };
    apply();
    while (overflows() && density < DENSITY_MAX) { density += 1; apply(); }
    while (overflows() && share < SHARE_MAX && panel.offsetWidth - 0.01 * layout.clientWidth > boardWidth + 4) {
      share += 0.01;
      apply();
    }
    while (overflows() && sidebarScale > SIDEBAR_SCALE_MIN) {
      sidebarScale = Math.round((sidebarScale - 0.02) * 100) / 100;
      apply();
    }
  }

  function modal(element) {
    if (!element || !element.isConnected) return;
    const body = element.querySelector(".modal-body");
    let scale = 1;
    element.style.zoom = "1";
    if (!element.classList.contains("narrow")) return;
    while (body.scrollHeight > body.clientHeight + 1 && scale > MODAL_SCALE_MIN) {
      scale = Math.round((scale - 0.03) * 100) / 100;
      element.style.zoom = String(scale);
    }
  }

  function fit() {
    frame = 0;
    fitPage();
    fitBoard();
    fitSidebar();
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(fit);
  }

  function reset() {
    viewKey = "";
    schedule();
  }

  function start() {
    shell = document.querySelector(".app-shell");
    layout = document.querySelector(".layout");
    panel = document.getElementById("board-panel");
    board = document.getElementById("board");
    tableTop = panel.querySelector(".table-top");
    footer = panel.querySelector(".board-footer");
    sidebar = document.querySelector(".sidebar");
    fit();
    window.addEventListener("resize", () => {
      schedule();
      modal(document.querySelector(".modal"));
    });
    // A banner, the walkthrough bar or a second line of buttons takes room.
    const sizes = new ResizeObserver(schedule);
    sizes.observe(panel);
    sizes.observe(footer);
    new MutationObserver((changes) => {
      if (changes.some((change) => change.target !== sidebar)) schedule();
    }).observe(sidebar, {
      subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["class", "hidden"],
    });
  }

  return { start, reset, columns, modal };
})();
