# React rules

Read only when the project uses React; check its version in `package.json` first. Order is order of effect.

## 1. Waiting
- Requests that don't need each other start together (`Promise.all`), not one `await` after another.
- Start the request where the route is known, not in an effect three components down.
- Put a `<Suspense>` boundary around the slow part, so the rest of the page shows.
- Await only in the branch that uses the result.

## 2. Code sent
- Load heavy, rarely used parts (editor, chart, map) when they are needed.
- Import from the module, not from an index file that pulls in the whole library, unless the bundler is known to drop the rest.
- Analytics and chat load after the page works.

## 3. State
- Compute what can be computed during render. An effect that copies props into state is a bug waiting to happen.
- An effect is for something outside React. Work caused by a click goes in the click handler.
- Subscribe to the smallest thing: the boolean "is wide", not the window's width.
- Keep state next to its use; lift it only when a sibling needs it; what belongs in the URL lives in the URL.
- Don't define a component inside another: its state and focus reset at every render.
- List keys are the item's ID, never its index when the list can change.

## 4. Component structure
- A second boolean prop that changes what is drawn is a warning; a third is a redesign. `isEditing`, `isThread` and
  `isCompact` allow eight combinations, most of them never tested. Make one named component per real variant, from shared parts.
- For parts that work together, share context: `Composer.Frame`, `Composer.Input`, `Composer.Submit`. The caller arranges them.
- Only the provider knows how the state is kept. The parts see `state` and `actions`, so they work with another provider.
- Prefer `children` to `renderHeader`, `renderFooter` and the like.
- Don't build this for a component used once. Two real variants are the reason to start.

## 5. Rendering
- Lists over about 50 heavy rows: page them, virtualise them, or use `content-visibility: auto`.
- `memo`, `useMemo` and `useCallback` after a measurement, or for a dependency that must be stable. With the React Compiler on, mostly not at all.
- `{count && <X/>}` prints `0`. Compare: `count > 0`.
- Server-rendered pages: dates, random values and `window` differ between server and browser. Render them after mount.

## 6. React 19 and later only
- `ref` is an ordinary prop: new components don't need `forwardRef`.
- `use()` reads a context or a promise, also inside a condition.

## Sources
Restated from Vercel's React best practices and composition patterns (MIT) and the React documentation.
