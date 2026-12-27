# Situations that are often missed

Each of these was found in a product built with this framework, most of them in more than one, by a reviewer or by the owner and not by the
tests. The criteria never mention them, so nobody writes the case. Go through the list once per feature and write the case, or why it does not apply,
in the table "Often missed" of `test-cases.md`.

| Situation | Write a case that | What it looked like |
|---|---|---|
| **Leaving in the middle** | reloads, closes, switches away or stops the program while something is being saved, played or finished | A finished game was lost by a reload within a second. An editor was left while saving failed, and the work was gone without a word |
| **Cancel and repeat** | cancels at each stage (waiting, running, saving), presses twice, holds the key down | Cancel during "Saving" still made the new version. A double click ended several turns |
| **Focus and keys** | does the whole task with the keyboard only, looks where the focus is after every action, and presses a shortcut while a control has the focus | The focus fell back to the page after each button. Space played the video instead of ticking the focused box. Delete removed another item than the focused one |
| **There and back** | drags or slides away and back in one movement, moves an existing thing rather than a new one, undoes after a reload | A clip dragged shorter and back had lost its captions. Dragging a selection drew a new one |
| **Small and narrow** | runs every task at the narrowest width and at 200% zoom, with the longest text, and finds every control and number there | Cancel was cut off on a phone. The price column was hidden, and the replacement was hidden from screen readers |
| **What the screen promises** | compares the forecast, preview, message or help text with what then happens | The forecast left out one kind of loss. A preview that was not applied was missing from the download. The README promised offline use that did not work |
| **A part that is not there** | takes away each dependency, download, device, folder or permission, at the start and halfway | A missing dependency or folder ended in a traceback. The first-time setup got stuck and could not be repeated |
| **Saved data from elsewhere** | loads a file that is older, cut short, edited by hand or written by a newer version | A damaged record left the whole menu blank. An honest save was refused and deleted |
| **More than expected** | passes the limits of the formats and services underneath, not only the ones in the criteria | More than 100 files at once failed. So did an export over the largest size of the picture format |
| **An assistant that acts** | asks for something vague, something wide ("remove it") and something with several steps, and checks what else changed | "Remove it" removed every clip. The second half of a request was applied to the wrong item after the first had renumbered them |

Colour as the only clue belongs with accessibility: say the same thing with a shape, a pattern or a word.
