<!--
  ILLUSTRATED_MANUAL.md - Complete illustrated user manual for FreeCell Coach (version 1.2.0).
  Intended audience: a complete beginner, both with computers and with FreeCell.
  Contents: installation and launch, reading the screen, game rules, first game step by step,
  using the coach (plan, hints, analysis, journal, point of no return), solution walkthrough,
  choosing deals, lessons, tutorial, summary, statistics, settings, music, resets, position import/export,
  training program, troubleshooting, glossary and keyboard shortcut cheat sheet.
  The images are in the "images" folder next to this file; they are real
  screenshots of the software. A PDF version of the same content is provided: FreeCell_Coach_Manual.pdf.
-->

# FreeCell Coach — Illustrated user manual

**Software version: 1.2.0 · English edition**

FreeCell Coach is a FreeCell game that teaches you to become a very good player. Every deal offered has been **verified winnable** by a solver program before it reaches the screen. A **coach** explains the strategy for each deal, gives you hints without playing for you, and warns you if you have just made the game impossible to win.

This manual starts from scratch. You need no prior knowledge of computers or FreeCell. Follow the chapters in order the first time; afterwards, use the table of contents to look up information.

---

## Table of contents

1. [Before you begin](#1-before-you-begin)
2. [Installing and launching the software](#2-installing-and-launching-the-software)
3. [Getting to know the screen](#3-getting-to-know-the-screen)
4. [Reading the cards](#4-reading-the-cards)
5. [FreeCell rules in 5 minutes](#5-freecell-rules-in-5-minutes)
6. [Your first game, step by step](#6-your-first-game-step-by-step)
7. [The coach: plan, hints and alerts](#7-the-coach-plan-hints-and-alerts)
8. [Viewing the solution (walkthrough)](#8-viewing-the-solution-walkthrough)
9. [Choosing a deal](#9-choosing-a-deal)
10. [Lessons](#10-lessons)
11. [End of game and summary](#11-end-of-game-and-summary)
12. [Statistics and progress](#12-statistics-and-progress)
13. [Settings](#13-settings)
14. [Copying and importing a position](#14-copying-and-importing-a-position)
15. [Training program to become an expert](#15-training-program-to-become-an-expert)
16. [Troubleshooting (frequently asked questions)](#16-troubleshooting-frequently-asked-questions)
17. [Glossary](#17-glossary)
18. [Quick reference](#18-quick-reference)
19. [Appendix: launching for developers](#19-appendix-launching-for-developers)

---

## 1. Before you begin

### What you need

- A computer running **Windows 10 or Windows 11**.
- A mouse (or a touchpad).
- No Internet connection is required to play.

### How to read this manual

- Words in **bold** refer to a button, tab or item you will see on screen. For example: click **New deal**.
- Keyboard keys are written like this: `Ctrl` + `Z` means "hold down the Ctrl key, press Z, then release both".
- The images are real screenshots of the software.
- A **💡 Tip** box gives a player's tip. A **⚠️ Warning** box points out a trap.

### Three words to know right away

| Word | Meaning |
|---|---|
| **Deal** | A game: the way the 52 cards were dealt at the start. |
| **Move** | A card movement (or a sequence of cards). |
| **Coach** | The part of the software that advises and explains. |

A complete glossary is in [chapter 17](#17-glossary).

---

## 2. Installing and launching the software

### 2.1 Installing (once only)

The software is delivered as a **folder** named `FreeCellCoach`. It does not install like a classic program: simply copy the folder.

1. Open **File Explorer** (the yellow folder icon in the taskbar, or press `Windows` + `E`).
2. Go to where the `FreeCellCoach` folder is located. If you built it yourself, it is in the project folder, under `dist\FreeCellCoach`.
3. Right-click the `FreeCellCoach` folder and choose **Copy**.
4. Go to your **Documents** folder (left column of File Explorer), right-click an empty area and choose **Paste**.

> ⚠️ **Warning:** copy **the entire folder**, never the `FreeCellCoach.exe` file alone. The program needs all the files that come with it (cards, lessons, solver). A `.exe` copied on its own will not start correctly.

### 2.2 Creating a desktop shortcut (recommended)

1. Open the `FreeCellCoach` folder you just copied.
2. Right-click **`FreeCellCoach.exe`** (the file with the game icon).
3. Choose **Show more options** (Windows 11 only), then **Send to** → **Desktop (create shortcut)**.

From now on, double-clicking the **FreeCellCoach** icon on your desktop launches the game.

### 2.3 First launch

1. Double-click **`FreeCellCoach.exe`** (or the desktop shortcut).
2. Windows may display a blue screen saying **"Windows protected your PC"**. This is normal for a home-made program that does not have a paid digital signature. Click **More info**, then **Run anyway**. This message usually appears only once.
3. Wait a few seconds: the **FreeCell Coach** window opens and a first deal is dealt automatically. Quiet music plays: to turn it off, see [chapter 13](#13-settings).
4. Never played FreeCell? Click **Tutorial** at the top of the screen (see below).

> 💡 **Tip:** on first launch, the software prepares its personal files. Startup may take a little longer than on later launches.

#### The tutorial in the software

The **Tutorial** button at the top of the screen opens a short illustrated guide in two parts:

- **How to play FreeCell**: the rules, one picture at a time, for someone who has never played;
- **How to use this program**: the buttons, the coach, the hints and the settings.

![The tutorial: the list of pages on the left, the page on the right](images/21_tutoriel.png)

Click **Next** to go to the next page, or click a title in the list on the left to go straight to it. Close the window with **✕** or `Esc`: your game has not moved.

### 2.4 If a message mentions "WebView2"

FreeCell Coach uses a Windows component called **Microsoft Edge WebView2** to display its window. It is already present on almost all Windows 10 and 11 computers. If it is missing:

1. A message appears with Microsoft's official download link.
2. Meanwhile, the game opens in your usual web browser, and a small control window lets you reopen the tab or quit the game.
3. Install WebView2 from the link provided, then restart FreeCell Coach: it will open in its own window.

### 2.5 Quitting the game

Simply close the window with the **✕** cross in the top right. Your progress (statistics, completed lessons, settings) is saved automatically.

**The game in progress is saved too**, after each move. The next time you open FreeCell Coach, you find it as you left it: same cards, same time, same counters, and **Undo** still works.

**Example:** you have played 12 moves and dinner is ready. Close the window. Tomorrow, open the program: the game continues at move 12.

> 💡 **Good to know:** if you double-click the program while it is already open, it does not open a second window: the existing window simply comes back to the foreground.

### 2.6 Where is your data saved?

Your games, statistics and settings are in a hidden Windows folder: `%APPDATA%\FreeCellCoach`. To open it:

1. Press `Windows` + `R` (a small "Run" window appears).
2. Type `%APPDATA%\FreeCellCoach` and press `Enter`.

There you will find, among other things, `freecell.db` (your data) and `freecell_coach.log` (the technical log, useful if there is a problem). You should normally never need to touch it. Chapter 16 explains when it is useful.

---

## 3. Getting to know the screen

Here is the main screen as it appears during a game.

![The main FreeCell Coach screen](images/01_ecran_principal.png)

| Area | What it is for |
|---|---|
| Deal name and level | Shows which deal you are playing (for example "Microsoft deal #1") and its difficulty level. |
| Main menu | **Statistics**, **Lessons**, **Tutorial**, **Settings** and **New deal**. |
| Free cells | Four temporary storage slots, one card per slot. The number shows how many are empty. |
| Foundations | The four destination piles, one per suit (♣ ♦ ♥ ♠). The goal is to move all 52 cards up there. The counter shows the cards already moved up. |
| The eight columns | The heart of the game. All the cards are visible from the start. |
| Counters | Number of moves, time, hints requested, flagged errors and **Check** status. |
| Game controls | **Undo**, **Redo**, **Hint**, **Restart**, **Solution**, **Abandon**, **New deal**. |
| Deal information | Name, level, difficulty (out of 100), length of the solution found, minimum number of cells required, origin of the deal. |
| Coach panel | Three tabs: **Coach** (game plan, hints), **Analysis** (detailed reading of the position) and **Journal** (history of your moves). |
| Player's memo | The three most important reflexes and the keyboard shortcuts. |

**The whole game always fits in the window.** Make the window bigger and the cards grow; make it smaller and everything shrinks. In a low window, the memo is reduced to one line and the coach panel to the essentials.

> 💡 **Tip:** for the largest cards, click the **square** in the top right corner of the window (Maximize).

At the bottom of the right-hand column, the **Verified deal pool** shows how many ready-to-play deals are available for each level (in a low window, only the total is shown):

![The verified deal pool, one bar per level](images/26_reservoir.png)

The software fills this pool by itself in the background, without you having to do anything. This is what makes it possible to start a new deal instantly.

---

## 4. Reading the cards

The cards are marked as follows:

| Mark | Card | Value |
|---|---|---|
| **A** | Ace | 1 (lowest) |
| **2** to **10** | Numbered cards | 2 to 10 |
| **J** | Jack | 11 |
| **Q** | Queen | 12 |
| **K** | King | 13 (highest) |

There are two **card colors**:

- **Red**: hearts ♥ and diamonds ♦.
- **Black**: spades ♠ and clubs ♣.

![The board: cards overlap in each column](images/02_cartes.png)

In a column, the cards overlap. You only see the **top corner** of covered cards (the rank and small suit symbol), and the whole card **at the bottom** of the column.

> ⚠️ **Warning, essential point:** in a column, **only the bottom card** (the one you see in full) is free and can be moved. The cards above it are blocked until you clear them.

**Example:** in the image above, in the first column, the free card is the **6 of spades** (at the bottom). The **2 of spades** is buried under 4 cards (the 4♣, the 3♠, the 6♦ and the 6♠).

---

## 5. FreeCell rules in 5 minutes

### 5.1 The goal

Move all **52 cards** to the **4 foundations**, one foundation per suit, in order: **Ace, 2, 3, 4… up to King**.

### 5.2 The four possible moves

A free card (at the bottom of a column, or in a cell) can go:

1. **Onto another column**, provided it lands on a card **one value higher** and **of the opposite color**.
   - *Example:* the **8 of hearts** (red) can be placed on the **9 of spades** or the **9 of clubs** (black). It cannot go on the 9 of diamonds (red) or the 10 of spades (not the value immediately above).
2. **Into an empty column**: any card can go there.
3. **Into an empty free cell**: any card, but only one per cell.
4. **Onto its foundation**, if it is the next card of its suit.
   - *Example:* if the ♥ foundation already contains the Ace and 2 of hearts, the **3 of hearts** can go up there.

### 5.3 Moving several cards at once ("supermove")

A sequence of cards that is already properly arranged (descending values and alternating colors, for example 9♠ – 8♥ – 7♣) can be moved **in a single gesture**. The number of cards you can move at once depends on the available empty slots:

> **Maximum number = (1 + number of empty cells) × 2 to the power of (number of empty columns)**

Don't panic: here is the ready-made table:

| Empty cells | 0 empty columns | 1 empty column | 2 empty columns |
|---|---|---|---|
| 0 | 1 card | 2 cards | 4 cards |
| 1 | 2 cards | 4 cards | 8 cards |
| 2 | 3 cards | 6 cards | 12 cards |
| 3 | 4 cards | 8 cards | 16 cards |
| 4 | 5 cards | 10 cards | 20 cards |

**Example:** you have 2 empty cells and 1 empty column. You can move a sequence of 6 cards in a single move.

**Special case:** if you move the sequence **to** an empty column, that column does not count. With 2 empty cells and only 1 empty column (the destination), you can move only 3 cards.

> 💡 **Tip:** an **empty column** is worth more than two cells, because it **doubles** your moving capacity. It is reflex no. 3 in the Player's memo: "Empty before you fill".

You never need to calculate: the **Analysis** tab shows your current capacity (see [section 7.7](#77-the-analysis-tab)).

### 5.4 Cards that go up by themselves (auto-play)

When the **Safe auto-play** option is active (this is the default setting), some cards go up to the foundations automatically:

- the **Aces** and **2s**, as soon as they are free;
- a higher card, **only** when it is safe: for example the 5♥ goes up automatically if the 4♠ and 4♣ are already on the foundations (no black 4 will need to be placed on it anymore).

A small message at the bottom right of the screen tells you which cards went up automatically.

---

## 6. Your first game, step by step

In this chapter, you will play your first moves on an easy deal. The demonstration images for the gestures come from deal No. 1: your screen will be a little different, but the gestures are the same.

### 6.1 Starting deal No. 2 (an easy deal)

1. Click **New deal** (gold button in the top right).
2. In the window that opens, click the **Microsoft no.** tab.
3. In the **Microsoft deal number** box, type `2` (this is the default value offered).
4. Leave **Free cells** on **4 — standard**.
5. Click **Play this deal**.

![The New deal window, Microsoft no. tab](images/14_nouvelle_donne_microsoft.png)

The cards are dealt. Deal No. 2 is level 1 (Beginner).

### 6.2 Reading the game plan before playing

Before touching a card, read the **Game plan** in the right-hand panel (**Coach** tab). It lists 3 to 6 priorities for this deal. For deal No. 2, it displays:

- "Low cards: 3 Aces, 4 2s · 0 empty column(s) · 4 free cell(s)." → the Ace of spades has already gone up to a foundation by itself (auto-play); 3 Aces and 4 twos remain to be freed.
- "Priority: free the 2♣ (column 6, 5 cards above it)." → the 2 of clubs is buried under 5 cards in column 6; you will need to clear them.
- "Priority: free the 2♦ (column 7, 4 cards above it)."
- "The K♣ is not at the bottom of column 3: keep an empty column for it." → a King can only go into a cell or an empty column; plan a place for it.
- "The remaining Aces are buried: clear the cards covering them."
- "Save your free cells: every card in a cell must come out sooner or later."

> 💡 **Tip:** the best players spend time **reading the deal** before the first move. Spot where the four Aces and four 2s are, and count the cards covering them.

### 6.3 Moving a card: three methods

**Method 1 — Click, then click (the simplest)**

1. Click once on the card to move. A frame appears around it.
2. The **possible destinations** light up.
3. Click the destination you want. The card moves there.

![Selecting a card: the chosen card and the allowed destinations](images/03_selection.png)

The selected card is highlighted, and the software highlights the places where it can go: free cells, a valid column, or its foundation.

To cancel a selection without playing, press `Esc` or click an empty area.

**Method 2 — Drag and drop**

Hold the left mouse button down on the card, move the mouse to the destination, then release. The allowed destinations light up while you drag.

To move a **sequence** of cards (supermove), click or drag the **top card** of the sequence: all the cards below it go with it.

**Method 3 — Double-click (automatic move)**

Double-click a card: the software plays it automatically to the best destination found. This is very handy for sending a card to its foundation.

> ⚠️ **Warning:** if you try a forbidden move, the card "shakes" briefly and stays where it is. Nothing is lost.

### 6.4 Undoing a mistake

- **Undo** (or `Ctrl` + `Z`): returns to the previous move. You can undo as many moves as you like, back to the start of the game.
- **Redo** (or `Ctrl` + `Y`): replays a move you have just undone.
- **Restart**: puts the deal back to its starting state. If you have already played, the software asks you to confirm, because this cannot be undone. Click **Restart** to confirm or **Cancel** to keep your game.

### 6.5 Watching the counters

![The counters below the board: moves, time, hints, errors and check](images/11_compteurs.png)

- **Moves**: number of moves you have played.
- **Time**: duration of the game.
- **Hints**: number of hints requested.
- **Errors**: number of moves the coach flagged as clumsy.
- **Check**: after each move, the software checks whether the game is still winnable. "Winnable" in green means all is well. The other values are explained in [section 7.4](#74-the-check-after-each-move).

---

## 7. The coach: plan, hints and alerts

### 7.1 The game plan

The **Game plan** (**Coach** tab) appears at the start of each deal and updates after each of your moves. Its first line summarizes the situation, for example: "Low cards: 4 Aces, 4 2s · 0 empty column(s) · 4 free cell(s)." Then come the priorities, each preceded by a small marker showing which card it concerns.

The plan **describes** the position; it does not force you to do anything. You remain free to play differently.

### 7.2 The last move explained

After each move, the **Last move** box explains what your move achieved.

![The Last move box, with its explanation and label](images/08_dernier_coup.png)

A **label** summarizes the role of the move. The possible labels are:

| Label | What the move does |
|---|---|
| Free a low card | Clears an Ace, a 2 or a low blocked card. |
| Empty a column | Creates an empty column (very valuable). |
| Build a sequence | Places a card on another to form a sequence. |
| Free a cell | Moves a card out of a cell. |
| Place a king | Places a King in an empty column, in the right spot. |
| Move to foundation | Sends a card to its foundation. |
| Preparation | Sets up the next move, with no immediate gain. |
| Supermove | Moves several cards at once. |
| Save a cell | Avoids using a cell. |
| Manual foundation move | Moves a card to a foundation when this was not automatic (see 5.4). |

### 7.3 Asking for a hint (three levels)

When you are stuck, ask for help in the **Ask for a hint** box. Always start with the lightest hint: you will learn more by finding the move yourself.

**Light hint** — the coach only shows you **where to look**, without giving the move or its principle:

![Light hint: "Look at column 5."](images/05_indice_leger.png)

**Medium hint** — the coach gives the **principle** of the move and the area:

![Medium hint: the principle and the column concerned](images/06_indice_moyen.png)

**Full hint** — the coach gives **the exact move**, with its explanation, and a **Play this move** button:

![Full hint: the exact move and the Play this move button](images/07_indice_complet.png)

On the board, the card concerned by the hint is highlighted:

![The card concerned by the hint is highlighted on the board](images/07b_indice_plateau.png)

- The **Hint** button below the board (or the `H` key) gives a **medium** hint by default. You can change this level in **Settings** (chapter 13).
- Each hint is counted in the **statistics**. Full hints are counted separately: they prevent automatic level increases (chapter 12).

### 7.4 The check after each move

After each of your moves, the software checks in the background whether a way to win still exists. The result is shown in the **Check** counter and at the bottom of the **Coach** tab:

![The check message at the bottom of the Coach tab](images/11b_verification.png)

| Displayed result | Meaning | What to do? |
|---|---|---|
| **Winnable** (green dot) | A solution still exists. | Keep going. |
| **Uncertain analysis** | The software did not have time to conclude (it searches for about 2 seconds). This is **not** proof that the game is lost. | Keep going, or ask for a hint. |
| **Unsolvable** (red) | The software has **proven** that no solution exists anymore. | Go back (see below). |

### 7.5 The point of no return

If your last move made the game **impossible to win**, a red banner appears below the board. It explains the situation and offers a **Back to the last safe move** button, which takes you automatically to the last position known to still be winnable.

For example, if you fill all four cells with high cards and no useful move remains, the **Check** counter shows **Unsolvable** and the banner appears. After you click **Back to the last safe move**, the position is **Winnable** again.

You can also close the banner with **✕** and keep playing to see what happens, but you will no longer be able to win this game without going back.

> 💡 **Tip:** at every point of no return, ask yourself **which move** blocked everything. Almost always, it is a cell filled too early with a high card (King, Queen, Jack). It is lesson No. 8 in the learning path.

### 7.6 The coach's other alerts

Some clumsy moves are flagged by a small message and counted in **Errors**. They are not serious mistakes, but habits to correct. A move identical to the one the coach recommends (full hint) is never counted as an error.

| Alert | Meaning |
|---|---|
| **Wasted move** | Your move exactly undoes the previous one: you have lost a move. |
| **Wasted cell** | The card could have gone to a column; you used a cell for nothing. |
| **Resource cost** | The move consumes a cell or a column without advancing the foundations. |
| **Risky foundation move** | You moved a card to a foundation when it could have served as support for another card. |
| **Point of no return** | See section 7.5. |

### 7.7 The Analysis tab

Click the **Analysis** tab for a detailed reading of the position:

![The Analysis tab: capacities, low cards, columns, misplaced kings and blocking cards](images/09_analyse.png)

- **Supermove**: number of cards you can move at once right now.
- **Empty columns**, **Free cells**, **Foundation** (cards moved up out of 52).
- **Low cards**: position of each Ace and 2 still in play, and number of cards above. "accessible" means it is free.
- **Columns**: number of cards per column (bar) and length of the sequence already arranged at the bottom ("seq."). A short column is often easy to empty.
- **Misplaced kings**: Kings that are not at the very top of a column. They will sooner or later have to go to an empty column.
- **Blocking cards**: high cards placed on low cards.
- The **Refresh** button recalculates the analysis. The **Copy position** button (**C**) is explained in [chapter 14](#14-copying-and-importing-a-position).

### 7.8 The Journal tab

The **Journal** tab lists all your moves, from first to last, with their explanation and label. Moves flagged by an alert are in red, with the name of the alert on the right.

![The Journal tab: the list of moves with their explanations](images/10_journal.png)

Reread the journal after a difficult game: it is the best way to understand where you lost resources.

---

## 8. Viewing the solution (walkthrough)

The **Solution** button shows, move by move, one way to win **from the current position**.

1. Click **Solution** (below the board).
2. Wait a second or two: a **Walkthrough** bar appears below the board.

![The walkthrough bar and its controls](images/12_demonstration.png)

| No. | Control | Purpose |
|---|---|---|
| **1** | **←** | Go back to the previous move in the walkthrough (or the left arrow key). |
| **2** | **▶ / ⏸** | Automatic playback / pause. |
| **3** | **→** | Next move (or the right arrow key). |
| **4** | **✕** | Leave the walkthrough (or the `Esc` key). |
| **5** | Text | Move number ("Move 4 of 101") and its explanation. |

> 💡 **Good to know:**
> - The walkthrough **does not touch** your game. When you leave it, you get your exact position back.
> - The solution shown is **one** valid solution, not necessarily the shortest. The program looks for a solution that is quick to find, not the most elegant one.
> - The automatic playback speed is set in **Settings**.

---

## 9. Choosing a deal

Click **New deal** (or press `N`). The window offers four tabs.

> ⚠️ **Warning:** starting a new deal while a game is in progress counts that game as **abandoned** in your statistics.

### 9.1 By level (recommended)

![By level tab: five levels, from Beginner to Expert](images/13_nouvelle_donne_niveau.png)

Click the card for the level you want, then **Play this deal**. Under each level, "avail." shows how many verified deals are ready.

| Level | Name | Description |
|---|---|---|
| 1 | Beginner | Low cards accessible, relaxed pace. |
| 2 | Intermediate | A few maneuvers needed to unblock the deal. |
| 3 | Skilled | Planning and careful use of free cells. |
| 4 | Advanced | Deep low cards, limited resources. |
| 5 | Expert | Scarce resources and heavy search effort. |

The level is calculated mainly from the **minimum number of cells** needed to win the deal (shown in the deal information under "Min. cells").

> 💡 **Good to know:** a deal you have **won** is no longer offered by level, so you always get something new. To play it again, type its number in **Microsoft no.** or its seed in **Random**.

### 9.2 Microsoft no.

The deals in Windows FreeCell are numbered from 1 to 1,000,000. Type a number to replay exactly the same deal as in the Windows game, or to share a deal with a friend ("try No. 617!").

**Example:** type `617` for an Expert-level deal.

Deal No. **11982** is famous because it is **impossible to win**: the software refuses it.

### 9.3 Random

![Random tab: the seed is optional](images/15_nouvelle_donne_aleatoire.png)

Leave the **Seed** box empty to get a completely new deal. The deal number (its "seed") is displayed at the top of the screen: note it down if you want to replay exactly the same deal later, by typing it into this box.

### 9.4 Import

Used to start a game from a **copied position** (see [chapter 14](#14-copying-and-importing-a-position)).

### 9.5 Common options

At the bottom of the window, whichever tab you are on:

- **Free cells**: play with **4 — standard**, **3 — skilled**, **2 — hard**, **1 — expert** or **0 — challenge**. The fewer cells, the harder it is. The software only chooses deals that are winnable with this number of cells. Deals with 0 or 1 cell are rare: if none is ready, the software tells you; try again a little later.
- **Safe auto-play**: checked by default (recommended). See [section 5.4](#54-cards-that-go-up-by-themselves-auto-play).
- **No-net mode**: no alerts and no checks during the game. You are alone with the deal; the summary appears at the end. Use it when you feel ready.

---

## 10. Lessons

Click **Lessons** at the top of the screen. The learning path has **nine lessons**, to be followed in order.

![The list of nine lessons; only the first is available at the start](images/17_lecons_liste.png)

| No. | Lesson |
|---|---|
| 1 | Rules and vocabulary |
| 2 | Foundations and auto-play |
| 3 | The economy of free cells |
| 4 | Empty columns and supermove |
| 5 | Freeing low cards |
| 6 | Planning before you play |
| 7 | Placing Kings |
| 8 | Recognizing the point of no return |
| 9 | Playing with 3, then 2, then 1 cell |

At the start, only lesson 1 is **Available**. The others are **Locked** and open one by one.

### Following a lesson

1. Click an available lesson.
2. Read the text and look at the small example position.

![A lesson: the text, the example position and the start of the quiz](images/18_lecon_detail.png)

3. Answer the **Check your understanding** quiz by clicking one answer per question.
4. Click **Submit my answers**. Each answer is marked and explained.

![Quiz passed: the answers are corrected and the next lesson is unlocked](images/19_lecon_quiz_reussi.png)

5. If all answers are correct, the lesson is **Completed** and the next one unlocks. Otherwise, reread the text and try again: you can start over as many times as needed.
6. Click **Play** (in the **Practice deal** box) to put the lesson into practice on a real deal chosen for it.

The **Back** button returns to the lesson list.

---

## 11. End of game and summary

### 11.1 Winning

When all 52 cards are on the foundations, the game is won and the **Game summary** appears in the right-hand column.

![A won game: all four foundations are complete (52/52)](images/23_victoire.png)

![The game summary](images/24_bilan.png)

The summary contains:

- the result and the level;
- the number of **moves**, the **time**, the **hints** and the **errors**;
- up to three **key moments**: the **best move**, the **most costly move** and the **turning point** (the moment when the game turned). Only the moments that exist in your game are shown;
- a **tip** for the next game;
- the **suggested level** for what comes next.

(The game in the image was played using only the full hint: hence the high number of hints, and zero errors, since a move recommended by the coach is never counted as an error.)

### 11.2 Abandoning

If you are stuck and do not want to continue, click **Abandon**. If you have already played, the software asks you to confirm: click **Abandon** again, or **Cancel** to keep playing. The game is recorded as abandoned and a summary is still shown. Then click **New deal**.

> 💡 **Tip:** before abandoning, try **Back to the last safe move** or **Restart**: replaying the same deal with what you have learned is an excellent exercise.

---

## 12. Statistics and progress

Click **Statistics** at the top of the screen.

![The statistics dashboard](images/25_statistiques.png)

You will find:

- **Games** played and number of wins;
- **Win rate**: percentage of games won;
- **Average time** of won games;
- **Suggested level**: the level the software recommends for you;
- **By level**: your win rate at each level;
- **Most common errors**: your bad habits, from most to least frequent. Focus on the first one in the list;
- **Recent games**: result, level, duration and hints.

### How the suggested level changes

- It **goes up one level** when you win **5 of the last 6 games without using a full hint**.
- It **goes down one level** after **3 abandons in a row**.

When the software starts, the deal offered matches this suggested level (or the same type of deal as last time). You are always free to choose another level.

---

## 13. Settings

Click **Settings** at the top of the screen.

![The Settings window](images/20_reglages.png)

| Setting | Effect |
|---|---|
| **Theme** | **Light** or **Dark**. |
| **Background music** | Turns the music on or off. Below it, click the name of a tune to hear it: there are five. |
| **Animations** | Turn them off if the computer is slow or if you prefer instant moves. |
| **Walkthrough speed** | From 0.5× (slow) to 2.5× (fast) for automatic playback of the solution. |
| **Safe auto-play** | Default value of the option for new deals. |
| **No-net mode** | Default value of the option for new deals. |
| **Default hint** | Hint level given by the **Hint** button and the `H` key: **Light**, **Medium** or **Full**. |

Every change **applies at once** and is kept the next time you open the program. There is nothing to save: click **Close** when you are done. **Safe auto-play** and **No-net mode** apply from the next deal.

**Example — turning off the music:** click **Settings**, click the switch to the right of **Background music**, then **Close**. To make the music quieter instead, use the volume of your computer (the small speaker at the bottom right of the screen).

### 13.1 The two reset buttons

At the bottom of the window, two buttons put things back to the beginning. Each one first shows what will be erased and what will be kept. **Nothing is erased until you confirm.**

| Button | Erased | Kept |
|---|---|---|
| **Reset preferences…** | Your settings: theme, music, animations, speed, auto-play, no-net mode, default hint. | Your games, statistics and lessons. |
| **Reset all progress…** | Your statistics, the list of deals you have won, your progress in the **nine lessons** and the game in progress. | Your settings. |

![The confirmation shown before erasing your progress](images/28_remise_a_zero.png)

> ⚠️ **Warning:** **Reset all progress** cannot be undone. Click **Cancel** if you are not sure.

### 13.2 The dark theme

Here is the same game in the **dark** theme, easier on the eyes in the evening:

![FreeCell Coach in the dark theme](images/27_theme_sombre.png)

---

## 14. Copying and importing a position

This function lets you save an exact position to replay it later, or send it to someone.

### 14.1 Copying the current position

1. Click the **Analysis** tab (right-hand panel).
2. Click **Copy position**.
3. The message "Position copied" confirms the copy. The position is now in the Windows **clipboard**, as text. (If automatic copying is not possible, a window shows the text already selected: press `Ctrl` + `C` to copy it.)
4. Open **Notepad** (type "Notepad" in Windows search), then press `Ctrl` + `V` to paste the text, and save the file (for example `position-difficile.txt`).

### 14.2 Replaying a copied position

![The Import tab of the New deal window](images/16_nouvelle_donne_importer.png)

1. Open your file in Notepad, select all the text (`Ctrl` + `A`) and copy it (`Ctrl` + `C`).
2. In FreeCell Coach, click **New deal**, then the **Import** tab.
3. Click in the **Position to import** box and paste the text (`Ctrl` + `V`).
4. Click **Verify and play**.

The software checks the position before starting it:

- the position must contain all **52 cards** (on the board and in the foundations);
- a position **proven impossible to win** is refused;
- if the software cannot conclude in time, it offers the **"Play anyway (uncertain solvability)"** button. In this case, the point of no return alert stays off until the position is decided.

---

## 15. Training program to become an expert

Here is a progressive method. Go at your own pace: move on to the next step when the goal is reached.

| Step | What to do | Goal to move on |
|---|---|---|
| **1. Discovery** | Lessons 1 and 2. Level 1 deals. Hints allowed, even full ones. | Win 3 level 1 games. |
| **2. Independence** | Lessons 3 and 4. Level 1 then 2. Use only **light** and **medium** hints from now on. | Win 5 out of 6 games without a full hint (the software will then move you up a level). |
| **3. Reading the deal** | Lessons 5 and 6. Level 2 then 3. Before each game, read the game plan and spot the Aces and 2s **before** the first move. | Fewer than 2 errors per game on average. |
| **4. Resource management** | Lessons 7 and 8. Level 3 then 4. Reread the **Journal** after each lost game. | No more points of no return over 5 games in a row. |
| **5. No-net play** | Lesson 9. Levels 4 and 5 in **no-net mode**. | Win level 5 deals without help. |
| **6. Expert** | Deals with **3**, then **2** cells. Ultimate challenge: 1 cell. | Win regularly with 2 cells. |

### The five habits of good players

1. **Read before you play.** Spot the Aces and 2s, and count the cards covering them.
2. **A cell is a loan, not storage.** Before putting a card in a cell, know how it will come out.
3. **Emptying a column is worth gold.** Aim for short columns early in the game.
4. **Beware of Kings.** A King can only go into a cell or an empty column. Keep an empty column for it.
5. **Do not rush to the foundations.** A card moved up too early may be missed as support for another. Let auto-play do the safe work.

---

## 16. Troubleshooting (frequently asked questions)

**The program does not start at all.**
- Check that you are launching `FreeCellCoach.exe` from the **complete** `FreeCellCoach` folder (see 2.1).
- If the blue screen "Windows protected your PC" appears, click **More info** then **Run anyway**.
- If your antivirus blocks the program, add the `FreeCellCoach` folder to its exceptions (this message appears because the program is not digitally signed).

**I double-click the program but no new window opens.**
This is normal if it is already open: the existing window comes back to the foreground. Look in the taskbar at the bottom of the screen.

**A message mentions WebView2.**
See [section 2.4](#24-if-a-message-mentions-webview2).

**"Could not start the deal."**
The verified deal pool for this level (or this cell variant) may be empty at the moment. Wait a minute, or choose another level. The software keeps preparing deals in the background as long as it is open.

**The check often shows "Uncertain analysis."**
This is not an error: the position is complex and the software did not have time to conclude. Keep going, ask for a hint, or go back to the last safe move.

**A card refuses to move.**
- Only the **bottom** card of a column is free.
- Onto a column, you need a value **immediately above** and an **opposite** color.
- For a sequence of cards, check the supermove capacity in the **Analysis** tab: you may not have enough free cells or empty columns.

**I want to start from scratch (erase my statistics).**
Click **Settings**, then **Reset all progress…**, read what will be erased, and click **Reset progress**. See [section 13.1](#131-the-two-reset-buttons).

**I hear no music.**
- Check that **Background music** is on in **Settings**.
- Check that the sound of your computer is not muted (small speaker at the bottom right of the screen).
- If the game opened in a web browser, click once anywhere in the page: browsers wait for a first click before playing sound.

**A deal I won is no longer offered.**
This is intended: won deals are not offered again by level. See [section 9.1](#91-by-level-recommended).

**What are the `freecell.db.bak-…` files in the data folder for?**
They are **automatic backups**, created before each software update that modifies the database. The three most recent are kept. If there is a problem after an update, rename the most recent backup to `freecell.db` (after closing the game).

**A message says the database was "created by a newer version."**
You are using an older version of the software than the one that created your data. Install the latest version of FreeCell Coach. Your data has not been modified.

**The game is slow on my computer.**
In **Settings**, turn off **Animations**.

**Is my data sent to the Internet?**
No. Everything stays on your computer. (Only one advanced option, AI narration, uses the Internet, and it is disabled by default.)

---

## 17. Glossary

| Term | Definition |
|---|---|
| **Ace** | The card with value 1, the first to go up to a foundation. |
| **Auto-play** | Automatic movement of cards to the foundations when it is safe. |
| **Low card** | Ace, 2 or 3: cards to free first. |
| **Blocking card** | A high card placed on a low card, which must be moved to clear the low card. |
| **Free cell** | Temporary storage slot for a single card (4 slots in the standard game). |
| **Coach** | The part of the software that analyzes, advises and explains. |
| **Column** | One of the eight card piles on the board. |
| **Empty column** | A column with no cards; it accepts any card. |
| **Color** | Red (♥ ♦) or black (♠ ♣). Also refers to the suit: hearts, diamonds, spades, clubs. |
| **Walkthrough** | Move-by-move playback of a solution, without touching your game. |
| **Deal** | A distribution of the 52 cards, that is, a game. |
| **Microsoft deal** | A numbered deal identical to the one in Windows FreeCell. |
| **Foundation** | Destination pile for one suit, from Ace to King. |
| **Seed** | Number that recreates an exact random deal. |
| **Hint** | Coach help: light (where to look), medium (the principle) or full (the exact move). |
| **No-net mode** | A game with no alerts or checks; the summary comes at the end. |
| **Point of no return** | The moment when the game became impossible to win, proven by the software. |
| **Last safe move** | The last position known to still be winnable. |
| **Pool** | Stock of already verified deals, ready to play. |
| **Sequence** | A run of cards with descending values and alternating colors (e.g. 9♠ 8♥ 7♣). |
| **Solver** | Program that searches for a solution; it verifies every deal before offering it to you. |
| **Supermove** | Moving a sequence of several cards in a single gesture. |

---

## 18. Quick reference

### Keyboard shortcuts

| Key(s) | Action |
|---|---|
| `Ctrl` + `Z` | Undo the last move |
| `Ctrl` + `Y` (or `Ctrl` + `Shift` + `Z`) | Redo the undone move |
| `H` | Ask for a hint (level chosen in Settings) |
| `N` | Open the New deal window |
| `Esc` | Close a window, leave the walkthrough or cancel a selection |
| `←` / `→` | Previous / next move during the walkthrough |

### Mouse

| Gesture | Action |
|---|---|
| Click a card, then click a destination | Move the card |
| Drag and drop | Move the card or the sequence |
| Double-click a card | Automatically play the best move for that card |
| Mouse wheel | Scroll a long list, such as the journal or the lessons |

### Where can a card go?

| Destination | Condition |
|---|---|
| Onto a column | Value immediately above **and** opposite color |
| Empty column | Always allowed |
| Empty free cell | Always allowed (one card per cell) |
| Foundation | Next card of the same suit (Ace, then 2, then 3…) |

---

## 19. Appendix: launching for developers

This appendix concerns only people who launch the software from its Python source code (project folder), not the `FreeCellCoach.exe` version.

In **PowerShell**, from the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python desktop.py
```

- `python desktop.py` opens the game window (same display as the executable). Data goes to `%APPDATA%\FreeCellCoach`.
- `python app.py` starts browser mode: then open <http://127.0.0.1:5000>. Data then stays in the project's `data\` folder. Stop the server with `Ctrl` + `C` in PowerShell.
- If port 5000 is busy: `$env:FREECELL_PORT=5050` then `python app.py`, and open <http://127.0.0.1:5050>.
- To build the executable: `.\build.ps1`. The result is in `dist\FreeCellCoach\`.

Technical details (architecture, solver, difficulty calculation, database migrations) are in the project's `README.md` file.
