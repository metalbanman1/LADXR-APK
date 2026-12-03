# Extra controls (this fork)

Options in the randomizer's **User options** section. They don't change item placement, so
they can be combined with any seed.

| Option | What it does |
|---|---|
| Extra item buttons | X, Y, L1, R1, L2, R2 each use an item you bind on the pause screen |
| Quick dash/jump | Double tap a direction: run with the Pegasus Boots; while holding the shield, jump with Roc's Feather |
| Quick lift | Push against a heavy rock for a moment to lift it (needs the Power Bracelet, not equipped); A or B throws it |
| Quick restock | Using an empty item buys one: arrow 1 rupee, bomb 5, magic powder 5 |

Always on: Link's sprite shows the shield you own even when it isn't equipped.

## Extra item buttons

**Binding:** open the pause screen, move the cursor to an item and press the button you want
it on. A small label (X, Y, L1, R1, L2, R2) next to each item shows where it's bound. A and B work as in the normal game (the item swaps into the A/B box). Pressing the
ocarina's button again while the ocarina is highlighted selects the next song you know.

**Playing:** press the button to use its item; hold it for items you hold (shield, sword charge).
The HUD shows the items on **Y** (left box) and **X** (right box), labelled Y and X; the pause screen
keeps showing B and A.

**Which emulator:** the Game Boy only has 8 buttons, so the extra buttons need help from the emulator:

* **RetroArch with the "SameBoy (Extra Buttons)" core** (see `emulator-core/README.md`):
  X, Y, L1, R1, L2, R2 work directly. Keep them mapped to RetroPad X/Y/L/R/L2/R2.
* **Any other emulator:** hold **Select** and press **A, B, Left, Right, Up, Down** instead of
  **X, Y, L1, R1, L2, R2**. A Select tap on its own still opens the map, and on the pause screen
  a tap opens/closes the status panel.
  Tip: map a shoulder button to Select in your emulator.

Bindings are saved per save file, in a part of the cartridge save RAM the original game never
uses (RAM bank 1). They're kept immediately, without saving the game. A new file in the same slot
(different name) starts without bindings.

## How it works

`patches/controls.asm` replaces the game's joypad reading. To read the extra buttons it sends
the Super Game Boy "2 players" command, which the custom core also accepts in Game Boy Color
mode; the extra buttons then arrive as player 2. When an extra button is pressed, its item is
swapped into the A or B slot for as long as it's needed, and swapped back when A/B need their
own item or when you open the pause screen — so the inventory layout never changes.
