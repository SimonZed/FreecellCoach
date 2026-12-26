/*
 * Tutorial of FreeCell Coach.
 *
 * What this file does, exactly: it holds the text and the pictures of the
 * tutorial, and shows them in a window. Part 1 explains how to play FreeCell
 * to someone who has never played; part 2 explains every button of the
 * program. The window keeps the last page read until the program is closed.
 *
 * The pictures are not image files: they are drawn with the cards and the
 * colors of the game, so they always match it, in the light and dark themes.
 *
 * FCTutorial.open(tools) opens it; "tools" are the functions of app.js it
 * needs (openModal, closeModal, cardSrc, cardLabel, esc).
 */
(() => {
  "use strict";

  let tools = null;
  const place = { part: 0, page: 0 };

  // ------------------------------------------------------------ Text blocks
  const text = (value) => `<p>${value}</p>`;
  const item = (title, value, tone = "") => `<p><strong class="tuto-term ${tone}">${title}</strong> ${value}</p>`;
  const number = (n, value) => `<div class="tuto-number"><b>${n}</b><p>${value}</p></div>`;
  const example = (value) => `<div class="tuto-example"><strong>Example.</strong> ${value}</div>`;
  const buttons = (...labels) => `<div class="tuto-buttons">${labels.map((label) => `<span class="tuto-button">${label}</span>`).join("")}</div>`;
  const keys = (rows) => `<div class="tuto-keys">${rows.map(([key, use]) => `<span><kbd>${key}</kbd> ${use}</span>`).join("")}</div>`;

  // --------------------------------------------------------------- Pictures
  const card = (code, mark = "") => `<img class="${mark}" src="${tools.cardSrc(code)}" alt="${tools.esc(tools.cardLabel(code))}">`;
  /** Cards on top of each other; "*" before a card draws a gold line around it. */
  const pile = (codes, note = "", tone = "") => `
    <div class="tuto-pile">
      <div class="tuto-cards">${codes.length
        ? codes.map((code) => (code[0] === "*" ? card(code.slice(1), "marked") : card(code))).join("")
        : `<i class="tuto-slot"></i>`}</div>
      ${note ? `<span class="tuto-note ${tone}">${note}</span>` : ""}
    </div>`;
  const slot = (symbol = "", note = "") => `
    <div class="tuto-pile"><div class="tuto-cards"><i class="tuto-slot">${symbol}</i></div>${note ? `<span class="tuto-note">${note}</span>` : ""}</div>`;
  const arrow = `<span class="tuto-arrow" aria-hidden="true">→</span>`;
  const gap = `<span class="tuto-gap"></span>`;
  const picture = (...parts) => `<div class="tuto-picture">${parts.join("")}</div>`;
  const badge = (n) => `<b class="tuto-badge">${n}</b>`;

  const boardPicture = () => `
    <div class="tuto-picture tuto-board">
      <div class="tuto-row">
        <div class="tuto-zone">${badge(1)}${slot()}${slot()}${slot()}${slot()}</div>
        <div class="tuto-zone">${badge(2)}${slot("♣")}${slot("♦")}${slot("♥")}${slot("♠")}</div>
      </div>
      <div class="tuto-row tuto-columns">${badge(3)}
        ${[["JD", "KD", "2S", "4C"], ["2D", "KC", "KS", "5C"], ["9H", "9S", "9D", "TS"], ["JC", "5S", "QD", "QH"],
          ["5D", "AD", "JS"], ["7H", "QC", "AS"], ["7C", "KH", "AH"], ["5H", "3H", "3C"]].map((codes) => pile(codes)).join("")}
      </div>
    </div>`;

  const windowPicture = () => `
    <div class="tuto-window">
      <div class="tuto-win-bar">${badge(1)}<span class="tuto-win-name">♠ FreeCell Coach</span><i>Tutorial</i><i>Statistics</i><i>Lessons</i><i>Settings</i><i class="gold">New deal</i></div>
      <div class="tuto-win-main">
        <div class="tuto-win-board">${badge(2)}<div class="tuto-win-cards">${"<u></u>".repeat(8)}</div>
          <div class="tuto-win-foot">${badge(3)}<i>Undo</i><i>Redo</i><i>Hint</i><i>Restart</i><i>Solution</i><i>Abandon</i></div></div>
        <div class="tuto-win-side"><div>${badge(4)}Deal</div><div class="tall">${badge(5)}Coach · Analysis · Journal</div></div>
      </div>
    </div>`;

  // ------------------------------------------------------------------ Pages
  const parts = () => [
    {
      title: "1. How to play FreeCell",
      pages: [
        ["The goal of the game", [
          text("FreeCell is a card game for one person. You win when all 52 cards are sorted into four piles, one pile for each suit, from the Ace up to the King."),
          picture(pile(["KC"]), pile(["KD"]), pile(["KH"]), pile(["KS"])),
          text("There are four suits. Hearts ♥ and diamonds ♦ are red. Spades ♠ and clubs ♣ are black."),
          text("In each suit, the cards go in this order: A (Ace, the lowest), 2, 3, 4, 5, 6, 7, 8, 9, 10, J (Jack), Q (Queen), K (King, the highest)."),
          text("All the cards are visible from the start. Nothing is hidden and nothing depends on luck: you win by thinking ahead."),
        ]],
        ["The board", [
          boardPicture(),
          number(1, "The four free cells, at the top left. Each one can hold a single card for a while. They start empty."),
          number(2, "The four foundations, at the top right. These are the piles to complete, one for each suit. They start empty."),
          number(3, "The eight columns. All the cards start here. You can only take the last card of a column, the one that nothing covers."),
          example("In the first column of the picture, you can take the 4♣. The 2♠ is under it, so it has to wait."),
        ]],
        ["Moving a card", [
          text("You can put a card on the last card of another column when both of these are true: it is of the other color, and it is exactly one lower."),
          picture(pile(["*6H"], "to move"), arrow, pile(["7S"], "yes", "good"), pile(["7C"], "yes", "good"), pile(["7D"], "no", "bad")),
          example("The 6♥ is red. It can go on the 7♠ or on the 7♣, because they are black and one higher. It cannot go on the 7♦, which is also red."),
          text("In the columns, cards therefore go down and the colors alternate: red, black, red, black."),
        ]],
        ["The free cells", [
          text("A free cell is a parking place. Any card that you can take may wait there, whatever its color or its number."),
          picture(pile(["KD", "2S", "*QC"], "the Q♣ is in the way"), arrow, pile(["QC"], "a free cell"), gap, pile(["KD", "2S"], "the 2♠ is free")),
          example("You need the 2♠, but the Q♣ covers it. Put the Q♣ in a free cell: you can now take the 2♠."),
          text("A card leaves its cell in the same way as it leaves a column: it goes on a card of the other color that is one higher, on its foundation, or to an empty column."),
          item("Careful:", "there are only four cells. When all four are full, you have almost no way to move. Fill one only when you know how to empty it again.", "bad"),
        ]],
        ["Moving several cards", [
          text("Cards that already follow each other, going down with alternating colors, can move together. The first card of the group must fit where it lands."),
          picture(pile(["*8S", "*7D", "*6C"], "three cards"), arrow, pile(["9H"], "before"), gap, pile(["9H", "8S", "7D", "6C"], "after")),
          example("The 8♠, 7♦ and 6♣ follow each other. The 8♠ can go on the 9♥, so all three move at once."),
          text("How many cards can move together depends on the room you have left:"),
          `<table class="tuto-table">
            <tr><th>Empty free cells</th><th>No empty column</th><th>One empty column</th></tr>
            <tr><td>4</td><td>5 cards</td><td>10 cards</td></tr>
            <tr><td>3</td><td>4 cards</td><td>8 cards</td></tr>
            <tr><td>2</td><td>3 cards</td><td>6 cards</td></tr>
            <tr><td>1</td><td>2 cards</td><td>4 cards</td></tr>
            <tr><td>0</td><td>1 card</td><td>2 cards</td></tr>
          </table>`,
          text("The empty column where you put the group does not count. If it is the only one, read the column “No empty column”."),
        ]],
        ["Empty columns", [
          text("When a column has no cards left, you can put any card there, or a group of cards that follow each other."),
          picture(pile(["*9D", "*8C"], "any card fits"), arrow, slot("", "empty column"), gap, pile(["9D", "8C"], "after")),
          example("The 9♦ and the 8♣ can go to the empty column, even though they are not Kings."),
          text("An empty column is the most precious thing in the game: with it, you can move twice as many cards at once. Do not fill it without a good reason."),
          text("A King is a good choice for an empty column, because no card can ever go under it."),
        ]],
        ["The foundations", [
          text("Each foundation holds one suit. It starts with the Ace, then takes the 2, the 3, and so on up to the King."),
          picture(pile(["2H"], "foundation"), gap, pile(["*3H"], "yes", "good"), pile(["4H"], "not yet", "bad"), pile(["3D"], "other suit", "bad")),
          example("The hearts foundation shows the 2♥. The next card it takes is the 3♥, and no other."),
          text("The card can come from the end of a column or from a free cell."),
          item("Careful:", "a card on a foundation stays there. The only way to bring it back is the Undo button.", "bad"),
        ]],
        ["First advice", [
          number(1, "Before you play, find the Aces and the 2s. Start with the columns where few cards cover them."),
          number(2, "Look for a place in a column before you use a free cell."),
          number(3, "Try to empty a column early, and keep it empty as long as you can."),
          number(4, "Do not hurry to send high cards to the foundations. You may still need them in the columns."),
          example("If you send the 6♥ up too early, a 5♠ that needed a red 6 may have nowhere to go."),
          text("Every deal offered by this program can be won. If you are stuck, go back a few moves and try another way."),
        ]],
      ],
    },
    {
      title: "2. How to use this program",
      pages: [
        ["The window", [
          windowPicture(),
          number(1, "The top bar: the name and level of your deal, then the buttons Tutorial, Statistics, Lessons, Settings and New deal."),
          number(2, "The board, where you play."),
          number(3, "Under the cards: your moves, your playing time, the hints you used, your errors and the Check. Next to them are the game buttons, with a second New deal button."),
          number(4, "The Deal panel: how hard the deal is, how many moves its known solution has, how few free cells it can be won with, and where it comes from."),
          number(5, "The coach panel, with three tabs: Coach, Analysis and Journal."),
          text("At the bottom are a short memo and the number of deals ready to play. The game always fits in the window: make the window bigger to get bigger cards."),
        ]],
        ["Moving cards with the mouse", [
          text("Use the left button of the mouse. There are three ways to move a card. Use the one you like best."),
          item("Click, then click.", "Press and release the button on the card: a gold line appears around it, and the places where it can go light up. Then click one of them."),
          picture(pile(["*6H"], "1. click"), arrow, pile(["7S"], "2. click")),
          example("To put the 6♥ on the 7♠, click the 6♥, then click the 7♠."),
          item("Drag.", "Press the button on the card and hold it down. Move the mouse to the new place, then release the button."),
          item("Double-click.", "Click twice quickly on a card. It goes to its foundation if it can. If not, it goes to a column, or else to a free cell."),
          text("To move several cards, click or drag the first one of the group: the ones on top of it follow."),
          text("Some cards go up to the foundations by themselves, such as the Aces and the 2s. This is Safe auto-play. You can turn it off in Settings."),
        ]],
        ["Going back: Undo, Restart, Abandon", [
          text("Do not be afraid to try: moves can be taken back. These buttons are under the cards."),
          buttons("↶ Undo", "↷ Redo", "↺ Restart", "⚑ Abandon"),
          item("Undo", "takes back your last move. Click again to take back the one before, as far as the start of the deal."),
          item("Redo", "plays again the move you just took back. It works until you play something else."),
          item("Restart", "puts the same deal back to its beginning. The program asks you first, because your moves and your playing time are lost."),
          item("Abandon", "ends the game. It counts as abandoned in your statistics, and a summary of your game appears on the right. The program asks you first."),
          example("You put the 6♥ on the 7♠, then see that the 7♣ was a better place. Click Undo: the 6♥ goes back. Now move it to the 7♣."),
          keys([["Ctrl + Z", "undo"], ["Ctrl + Y", "redo"]]),
        ]],
        ["Starting a new deal", [
          text("Click New deal, or press the N key. A box opens with four choices at the top. Make your choice, then click Play this deal."),
          buttons("By level", "Microsoft no.", "Random", "Import"),
          item("By level.", "Click a level, from 1 (Beginner) to 5 (Expert)."),
          item("Microsoft no.", "Type a number from 1 to 1,000,000. The same number always gives the same cards, as in the FreeCell of Windows."),
          item("Random.", "The program draws any deal. Leave the box empty, or type a number to get the same deal again later."),
          item("Import.", "Paste a position that you copied from the Analysis tab, to play it again from there."),
          text("Below, <b>Free cells</b> lets you play with fewer than four cells, which is harder. <b>No-net mode</b> turns off the warnings until the end of the game."),
          example("To play the deal that a friend calls number 164, click Microsoft no., type 164, then click Play this deal."),
          text("The program checks that a deal can be won before giving it to you. If it finds no way to win, it tells you."),
          item("Careful:", "starting another deal ends the current game, which then counts as abandoned.", "bad"),
        ]],
        ["The coach: plan and hints", [
          text("The Coach tab, on the right, helps you without playing for you."),
          item("Game plan", "lists what matters now: the low cards to free first, and the dangers."),
          item("Last move", "explains what your last move did, good or bad."),
          item("Ask for a hint", "gives you as much help as you want:"),
          buttons("Light hint", "Medium hint", "Full hint"),
          item("Light:", "only where to look."),
          item("Medium:", "the idea behind the move."),
          item("Full:", "the exact move to play."),
          example("A light hint may say “Look at column 3”. Column 1 is the first one on the left, and column 8 the last one on the right."),
          text("The Hint button under the cards, or the H key, gives the hint chosen in Settings. The number of hints you used is shown under the cards."),
        ]],
        ["Check: can I still win?", [
          text("After each move, the program looks for a way to win from where you are. The answer is in the Check box, under the cards."),
          item("Winnable:", "there is still at least one way to win. Keep going.", "good"),
          item("Unsolvable:", "it is certain that you cannot win any more from here.", "bad"),
          item("Uncertain:", "the program did not find an answer in time. You may still be able to win.", "doubt"),
          item("Analyzing…", "the program is still looking. You can keep playing."),
          text("When the game can no longer be won, a warning appears above the cards with this button:"),
          buttons("Back to the last safe move"),
          text("It takes you straight back to the last position from which you could still win."),
          example("You fill the last free cell and the warning appears. Click Back to the last safe move, then look for another move."),
        ]],
        ["Watching the solution", [
          buttons("▶ Solution"),
          text("The Solution button shows a way to win from where you are now, one move at a time, with an explanation. Your own game does not change."),
          number(1, "Click → for the next move and ← for the previous one. The arrow keys of the keyboard do the same."),
          number(2, "Click ▶ to let the moves play by themselves. Settings has a speed for this."),
          number(3, "Click ✕ to come back to your game, exactly as you left it."),
          example("You are stuck. Click Solution, watch the first three moves, close it, then play them yourself."),
        ]],
        ["Analysis and Journal", [
          text("These are the two other tabs of the coach panel."),
          item("Analysis", "describes the position in detail: the low cards that are buried, the groups of cards, and the room you have left. Refresh works it out again."),
          item("Copy position", "copies the cards as they are now. You can paste that text in New deal, Import, or send it to someone."),
          item("Journal", "lists all your moves, with a comment. The moves that made things harder are marked."),
          example("After a hard game, open Journal and look for the first marked move: this is often where the trouble began."),
        ]],
        ["The lessons", [
          text("Click Lessons in the top bar. Nine short lessons teach you how to play better, from the rules to the hardest ways to play."),
          number(1, "Click an available lesson and read it."),
          number(2, "Answer the questions, then click Submit my answers. When all the answers are right, the next lesson opens."),
          number(3, "Click Play in the lesson to practice on a real deal."),
          example("Lesson 3 is about the free cells. It opens when you have passed lesson 2."),
          item("Careful:", "Play starts another deal, so your current game ends.", "bad"),
        ]],
        ["Closing and coming back", [
          text("You can close the window at any time, with the X in its top right corner. There is nothing to save: the program does it for you after each move."),
          example("You stop after 30 moves. Tomorrow, the same game is on the board, with your 30 moves. You can still use Undo, and the time spent away does not count."),
          text("If your last game was won or abandoned, a new deal is ready when you open the program."),
          text("The program keeps a reserve of deals ready to play. A deal leaves the reserve only when you win it. If you abandon it, it may be offered again another day."),
          text("To play again a Microsoft deal that you have won, note its number, then use New deal, Microsoft no."),
        ]],
        ["Settings and Statistics", [
          text("These two buttons are in the top bar."),
          item("Statistics", "shows how many games you played and won, your average time for a win, your results for each level, your most common errors and your latest games."),
          item("Settings", "lets you change how the program looks and plays. Every change is kept:"),
          number(1, "Theme: light or dark colors."),
          number(2, "Background music: click the switch to stop it or to hear it again. Click one of the five names to hear that tune."),
          number(3, "Animations: the small movements of the cards."),
          number(4, "Walkthrough speed: how fast the solution plays by itself."),
          number(5, "Safe auto-play: lets cards that you no longer need go up by themselves."),
          number(6, "No-net mode: no warnings during the game, only a summary at the end."),
          number(7, "Default hint: what the Hint button gives you."),
          example("The music bothers you? Open Settings and click the switch next to Background music. It will still be off next time."),
          item("Reset preferences", "puts these choices back as they were at first. Your results are kept."),
          item("Reset all progress", "erases your statistics, the deals you have won, your lessons and your current game, for good. The program asks you first.", "bad"),
          text("To close any box, click its ✕, click outside it, or press the Esc key. The clock keeps running while a box is open, this one included."),
        ]],
      ],
    },
  ];

  // ----------------------------------------------------------------- Window
  function open(given) {
    tools = given;
    const content = parts();
    const modal = tools.openModal({
      title: "Tutorial",
      subtitle: "Read it in order with Next, or click a title. If a page is long, turn the wheel of the mouse.",
      wide: true,
      body: `
        <div class="tuto-parts" role="tablist"></div>
        <div class="tuto-layout">
          <nav class="tuto-list" aria-label="Pages"></nav>
          <article class="tuto-page" tabindex="0"></article>
        </div>`,
      footer: `
        <span class="tuto-count"></span>
        <button class="btn" data-go="back">Previous</button>
        <button class="btn btn-primary" data-go="next"></button>`,
    });
    modal.classList.add("tutorial");
    const find = (selector) => modal.querySelector(selector);

    function step(delta) {
      const page = place.page + delta;
      if (page >= 0 && page < content[place.part].pages.length) return { part: place.part, page };
      const part = place.part + delta;
      if (!content[part]) return null;
      return { part, page: delta > 0 ? 0 : content[part].pages.length - 1 };
    }

    function go(target) {
      if (!target) { tools.closeModal(); return; }
      Object.assign(place, target);
      show();
    }

    function show() {
      const { pages } = content[place.part];
      const [title, blocks] = pages[place.page];
      find(".tuto-parts").innerHTML = content.map((part, index) =>
        `<button role="tab" aria-selected="${index === place.part}" data-part="${index}">${part.title}</button>`).join("");
      find(".tuto-list").innerHTML = pages.map(([name], index) =>
        `<button ${index === place.page ? 'aria-current="page"' : ""} data-page="${index}">${name}</button>`).join("");
      find(".tuto-page").innerHTML = `<h3>${title}</h3>${blocks.join("")}`;
      find(".tuto-page").scrollTop = 0;
      find(".tuto-list [aria-current]").scrollIntoView({ block: "nearest" });
      find(".tuto-count").textContent = `Page ${place.page + 1} of ${pages.length}`;
      find('[data-go="back"]').hidden = !step(-1);
      const next = step(1);
      find('[data-go="next"]').textContent = !next ? "Close" : next.part === place.part ? "Next" : "Go to part 2";
    }

    modal.addEventListener("click", (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.part) go({ part: Number(button.dataset.part), page: 0 });
      else if (button.dataset.page) go({ part: place.part, page: Number(button.dataset.page) });
      else if (button.dataset.go === "next") go(step(1));
      else if (button.dataset.go === "back") go(step(-1));
    });
    show();
  }

  window.FCTutorial = { open };
})();
