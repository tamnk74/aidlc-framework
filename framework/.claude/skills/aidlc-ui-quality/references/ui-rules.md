# UI rules a script can't decide

Framework-neutral. `(s)` marks what `ui_check.py` already covers in part. The project's own rules win.

## Controls and names
- Use the native element first: `<button>` does something, `<a href>` goes somewhere, `<dialog>`, `<details>`, `<select>`.
  A custom widget must follow the keyboard and role pattern of the ARIA Authoring Practices, all of it. (s)
- The accessible name contains the visible text, so voice control works. Decorative icons are hidden from assistive technology.
- State is in the markup, not only in the class: `aria-expanded`, `aria-selected`, `aria-current`, `disabled`.
- One `h1`, no skipped levels, landmarks, and a way to skip to the main content.

## Focus
- Visible on every control, on every background, including inside dark bars and over images. (s)
- Opening a dialog moves focus in, keeps it in, and gives it back on close. Deleting an item moves focus to a neighbour.
- Sticky headers and toasts never cover the focused control.

## Forms
- A visible label; the placeholder is an example, never the label. The right `type`, `inputmode` and `autocomplete`. (s)
- Clicking the label works. A checkbox and its text are one target.
- Submit stays enabled until the request starts, then shows progress and cannot fire twice.
- An error says what is wrong and how to fix it, next to its field, tied with `aria-describedby`; focus goes to the first
  one. What was typed is never lost. Paste always works.
- Leaving with unsaved work warns, or the work is saved.

## Feedback and recovery
- Something visible within 100 ms of an action. Over a second, progress. Skeletons have the shape of what is coming.
- Results that appear without a page load are announced (`role="status"`, or `role="alert"` for errors).
- Destructive actions offer undo, or name the thing and the consequence in the confirmation.
- A failure offers the way on: retry, edit, go back. 0 results say how to get some.

## Content
- Try the longest real name, no name, 0, 1 and very many, and text a third longer for translation. Wrap or cut on purpose;
  in a flex row that needs `min-width: 0`.
- Dates, numbers and money through the platform's locale functions, not string building.
- Comparable numbers use tabular figures and line up right.
- The same action keeps one name from button to dialog to message: "Publish", then "Published".

## Navigation
- What a person would share or come back to is in the URL: filter, tab, page, open item.
- Back does what they expect. Links are links: open in a new tab works.

## Touch and layout
- Nothing depends on hover alone. A drag has a button that does the same.
- Targets at least 24 by 24 px, with room between them; 44 for the main actions on a phone.
- Media has its size reserved, so nothing jumps. Fixed bars respect safe areas. A scrolling panel doesn't scroll the page behind it.

## Motion
- Only on an action, or once. `transform` and `opacity`, named properties, no `transition: all`. (s)
- Can be interrupted. Respects reduced motion. Anything that moves for over five seconds can be paused. (s)

## Themes
- Every colour is a token. (s) `color-scheme` is set, so native controls and scrollbars follow.
- Check borders, focus and disabled controls in each theme: they fail before text does.

## Sources

Restated in our own words from the Vercel Web Interface Guidelines, AccessLint, `ui-ux-pro-max`, the Bencium skills and
WCAG 2.2. This file is a fixed copy on purpose: rules fetched at run time would let another repository change what an agent does here.
