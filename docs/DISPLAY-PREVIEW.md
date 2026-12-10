# Nudge display preview

Open `Run-Nudge-Display-Preview.cmd` from the Nudge folder on Windows to compare write intervals and play the test patterns. The preview saves its settings in a separate file.

## What changed

| Change | How it works |
| --- | --- |
| **Send the latest row** | The writer chooses what to send after its pause. A new value or label can replace earlier content while it waits. |
| **Send feedback first** | New bank titles and live values jump ahead of ordinary rows. After two urgent writes, a waiting normal row gets a turn. |
| **Let the panel set the pace** | The regular app sends the next row as soon as the panel accepts the last one, about one row every 16 ms per panel. Each panel has its own writer. The preview also offers the 1.2.13 pause of 75 ms and a 25 ms pause for comparison. |
| **Send just the changed characters** | The three code patterns use this in the regular app. The preview has a separate test. Each update occupies one USB transfer slot. |

## 1. Watch the Mf playthrough

1. Exit regular Nudge and Tangent Hub if they are running. Open **Run-Nudge-Display-Preview.cmd** and choose **1**. The first test only needs the Mf.
2. Frame both Mf screens with your phone if you want slow-motion footage. Type **START** to begin when ready.
3. The console announces **Panel pace**, then **75 ms**, **50 ms** and **25 ms**. At each speed the left display cycles through **A, B, C**, then both screens do the same. Each pass should show all the rows in order. Watch for rows that stay behind after the next pattern settles, corrupted characters or a panel disconnect.
4. The console prints elapsed time between the first and last completed USB writes. Video is the way to tell how much of that gain is visible. The playthrough blanks both test displays on a normal finish. Use **Ctrl+C** to cut a run short. Reopening regular Nudge restores the usual labels.

## 2. Try Nudge in Resolve

1. Start with **3** for priority feedback at the standard panel pace. Bring a test project to the front.
2. On **Color**, switch between Primary A and B and turn the Mf Offset ring while the labels update. Watch the right screen for the latest value and check that the new bank labels settle. If you have Local scripting enabled, switch to **Edit** and try the Mf jog ring as well.
3. Exit the preview console with **Ctrl+C**. Choose **4** to compare the 1.2.13 pause of 75 ms. Repeat the same motions and compare.

## Optional changed-character check

Choose **2** separately. The two **KEEP** labels should stay visible while the middle character changes from A to B to C to D. If that works consistently, try **6** in Resolve. Write down the fastest rate with clean whole rows and whether **KEEP** ever changed. If a speed looks unreliable, continue the live comparison at the previous clean speed.

The packaged display preview and the playback logic were checked in software. On Windows, USB write timing at panel pace was measured on physical Mf, Kb and Bt modules. Whether the rows render cleanly at that pace still needs a visual check. To choose a regular screensaver, see [Display settings](SETTINGS.md#displays).

## Screensaver playthrough

Exit regular Nudge and Tangent Hub, then choose **7** and type **START**. The three patterns play across **Bt → Mf left → Mf right → Tk → Kb** in about 23 seconds.

- **Signal sweep** sends a pair of lights across the desk.
- **Split pulse** sends two lights outward from the centre, then brings them back together.
- **Shutters** opens a dark slit in a bright strip on each screen before passing it on.

The test writes at panel pace. Watch whether the handoffs feel natural, especially between the two Mf screens and across the larger gaps. In Nudge, choose a pattern tile under **Settings → Displays** to use these patterns, the code patterns, the six 1.3.0 patterns or Travelling Square. **Tide (text)** is the default for new settings on Windows 1.3.0.

## Slow snail

Choose **8** and type **START**. The snail stretches its body, advances its shell, then catches up with its tail. Each step changes at most one row across the entire set, with 400 ms between steps. It leaves each screen one row at a time and takes longer to cross the bigger gaps. The crawl takes about 35 seconds.

## ASCII art playthrough

Choose **9** and type **START** to play these three scenes. They use three rows of ordinary text characters with a 300 ms frame target. The test pauses as needed for both Mf screens to finish each frame.

- **Kite** sails right with short gusts behind it.
- **Night train** crosses the desk with a flicker of smoke.
- **Moon and tide** drifts back left as the water and stars shift.

The scenes can straddle two screens. The gaps hide the part of the drawing that would be between the physical displays. The run takes about half a minute.

## Slow scenes and abstract motion

Choose **A** for **Little crab** and **Rowboat**. The crab opens and closes its claws as it moves right. The boat drifts back with shifting ripples.

Choose **B** for three slower abstract patterns. **Elastic bar** reaches forward and contracts. **Ripples** expands in pairs of dots from the center of each screen. **Counterweights** brings two bars together on alternating beats.

Both use one row per screen and change at most one row across the entire set every 320 ms. Type **START** to begin the chosen playthrough.

## Code patterns

Choose **C**, then type **START** for the three code patterns. Each beat aims for 120 ms. The test writes at panel pace.

- **Code rain** starts with all five screens filled with random characters. Drops travel down individual columns, leaving new text behind. More drops start at irregular times and positions. During the rain, each module changes at most one character per beat. The two Mf screens take alternating beats because they share one USB writer.
- **Cipher rail** holds the brackets still and changes one character at a time between them.
- **Glyph relay** takes a short stream back across the panels behind one inverted character.

To compare shorter character writes, run **C** again and type **PARTIAL**. The scenes and pacing are the same. Watch the characters around the drops or the stationary brackets in Cipher rail. Compare both runs by eye, since a shorter write still uses a USB transfer slot.
