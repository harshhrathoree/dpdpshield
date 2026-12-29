# Phase 8: A page that explains itself

Finished on 2026-12-29. The code below is shown as it was at the end of this phase, with its comments left out.

## What we achieved

**Goal:** a visitor understands the problem, the solution, the results and the law, before or after trying the demo.

- **A new page** at https://dpdpshield-gateway.vercel.app, with drawings, for phones, tablets and computers, and for dark mode.
- **The exam as a picture:** 375 dots, one for each value. The 13 that leaked are red.
- **The law, from official sources,** next to what DPDP Shield does.
- **GitHub:** a picture and links at the top of the README, a description, and a link to the demo.
- 576 automated tests, all passing.

**What did not change:** the detector, the limits, and what we store. The page still misses names, addresses, emails and some bank accounts.

| Subtask | Result |
|---|---|
| 8.1 | The new page |
| 8.2 | GitHub |
| 8.3 | Online |

## How the files work together

```
demo/main.py  -->  demo/page.html             the text and the drawings
              -->  demo/files/page.css        the look
                   demo/files/page.js         the behaviour
                   demo/files/anek-*.woff2    the font: Latin, and Hindi
                   demo/files/icon.svg        the small picture in the browser's tab
                   demo/files/share.png       the picture on LinkedIn, and in the README
```

---

## `demo/main.py`: what is new

```python
PAGE_FILES = {
    "page.css": "text/css",
    "page.js": "text/javascript",
    "icon.svg": "image/svg+xml",
    "share.png": "image/png",
    "anek-latin.woff2": "font/woff2",
    "anek-devanagari.woff2": "font/woff2",
}


@app.get("/")
def page():
    return FileResponse(FOLDER / "page.html", headers=PAGE_HEADERS)


@app.get("/files/{name}")
def page_file(name: str):
    if name not in PAGE_FILES:
        raise HTTPException(404)
    return FileResponse(FOLDER / "files" / name, media_type=PAGE_FILES[name], headers=PAGE_HEADERS)
```

- `PAGE_FILES` is an **allowlist**. A name that isn't on it gets 404, so nobody can ask for `../main.py` or `.env`.
- The value is the file's type. The browser needs it, because we tell it not to guess (`nosniff`).
- In the security header, `font-src 'self'` is new. It allows fonts from our own website only.

## `demo/page.html`: the drawings

**What it does:** the text, and the pictures as **SVG**. An SVG is a picture written as shapes. This is step 2, the small stamp:

```html
<svg viewBox="0 0 96 96" aria-hidden="true">
  <path class="wood" d="M48 6a15 15 0 0 1 11 26c-4 6-4 10-4 18H41c0-8 0-12-4-18A15 15 0 0 1 48 6z"/>
  <rect class="wood-dark" x="22" y="48" width="52" height="14" rx="3"/>
  <rect class="rubber" x="18" y="62" width="60" height="9" rx="2"/>
  <path class="ink-line" d="M16 84H80"/>
</svg>
```

- `viewBox` is the size of the drawing's own paper: 96 by 96. It stays sharp at any size.
- `rect` is a rectangle: where it starts, how wide, how high. `path` is a pen: `M` moves, `H` draws sideways, `a` and `c` draw curves.
- The colours come from `page.css`, through the class names.
- `aria-hidden` tells screen readers to skip the picture, because the text next to it says the same.

**The dots** are drawn the same way. Each value of the exam is one point, such as `M10 10h0`: "go to 10, 10 and draw a line of length 0". With a thick, round pen, that is a dot.

**The picture for LinkedIn** is named in the `og:image` line at the top of the file. Websites read that line when someone shares the link.

## `demo/files/page.css`

**What it does:** the look. The colours have names:

```css
:root {
  --ground: #ffffff;
  --soft: #ece7fa;
  --sheet: #ffffff;
  --text: #231553;
  --quiet: #5d5380;
  --line: #cfc6e8;
  --stamp: #4a2f9d;
  --on-stamp: #ffffff;
  --alarm: #c4281b;
  --sun: #f5b324;
  --sun-shade: #dd9612;
  --night: #231553;
  color-scheme: light dark;
}
```

- `--stamp` is a **CSS variable**. Dark mode only gives these names other values, and the whole page follows.

```css
@font-face { font-family: Anek; src: url(anek-devanagari.woff2) format("woff2"); font-weight: 100 800; font-display: swap; unicode-range: U+0900-097F, U+200C-200D, U+25CC; }
```

- `unicode-range` lists the Hindi letters. The browser loads this file only if one of them is on the page.
- `font-display: swap` shows the text in another font until ours has arrived.

```css
@media (prefers-reduced-motion: no-preference) {
  .press { animation: press 1.5s .5s cubic-bezier(.5, 0, .3, 1) both; }
  .late { animation: appear .1s 1.2s both; }
}
@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
@keyframes press { 0%, 100% { transform: none; } 45%, 58% { transform: translate(-190px, 92px) rotate(-6deg); } }
@keyframes appear { from { opacity: 0; } }
```

- The stamp comes down once. Visitors who switched off animations on their device see the finished picture.

## `demo/files/page.js`: what is new

```js
function fillExample() {
  get("text").value = EXAMPLES[nextExample];
  nextExample = (nextExample + 1) % EXAMPLES.length;
  textChanged();
}
```

- The box now starts with a made-up message, so one press shows how the shield works.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why do we host the font ourselves?
2. What happens if someone asks for `/files/../main.py`, and why?
3. Why show 13 red dots, and not only "96.5% hidden"?
4. Which rule of the DPDP Rules names masking? Does that make this project compliant?
5. When are the main duties due to start, and where did we check that?
6. What is an SVG, and why does it stay sharp?

## New terms

- **SVG:** a picture written as shapes, not as single points of colour.
- **CTA (call to action):** the button or link that says what to do next, such as "Try it with a made-up message".
- **Typography:** the choice of letters, their size, weight and spacing.
- **Variable font:** one font file that holds every weight, from thin to bold.
- **Allowlist:** a list of what is allowed. Everything else is refused.
- **Open Graph:** the lines in a page that tell LinkedIn and others which title and picture to show.
- **Repository topics:** keywords on GitHub that help people to find a project.
