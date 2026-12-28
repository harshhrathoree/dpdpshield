# Phase 9: A calmer page that moves

Finished on 2026-12-29. The code below is shown as it was at the end of this phase, shortened in places.

## What we achieved

**Goal:** the same page, with fewer colours, and with movement that explains the idea without any reading.

- **An endless scene at the top.** Five made-up messages take turns: someone writes, a stamp hides the details, the AI answers, and the details return.
- **Three colours with one job each.** Indigo means "hidden", yellow marks what matters, and red means "leaked".
- **Small movements further down:** the marker draws itself, the dots of the exam fill in, and a message travels through the five steps.
- **A card with the GitHub account.** It appears after the results.
- 577 automated tests, all passing.

**What did not change:** the detector, the limits, and what we store. The page still misses names, addresses, emails and some bank accounts.

**What is not real:** the scene at the top. Its messages and answers are written in advance, and the page says so. The real shield is further down.

| Subtask | Result |
|---|---|
| 9.1 | The new look, the scene, and the card |
| 9.2 | Online |

## How the files work together

```
demo/page.html         the first picture of the scene, and the card (hidden at first)
demo/files/page.js     plays the scene, starts the small movements, shows the card
demo/files/page.css    the colours, and how each movement looks
tests/test_demo.py     checks the scene against the real shield
```

`demo/main.py` did not change. `share.png` and `icon.svg` have the new colours.

---

## `demo/files/page.js`: the scene

**The messages** are a list. Curly brackets mark the details:

```js
const SCENES = [
  { text: "kyc reject ho gaya, PAN {ABCPK1234F} sahi hai kya?", labels: ["PAN_1"],
    reply: "Photo saaf nahi thi. {PAN_1} wala card dobara bhejiye." },
  // four more
];
```

**The endless loop:**

```js
async function playForever() {
  get("stamp").classList.add("live");
  for (let i = 0; ; i = (i + 1) % SCENES.length) await playScene(SCENES[i]);
}
```

- The `for` has no condition between the two semicolons, so it never ends.
- `%` gives the remainder of a division. After scene 4 comes 5 % 5, which is 0, so it starts again.
- `await` waits until one scene is over. The page stays usable meanwhile.

**Waiting, with a pause button:**

```js
function wait(milliseconds) {
  return new Promise((resolve) => {
    let left = milliseconds;
    let before = performance.now();
    function tick(now) {
      if (playing) left -= Math.min(now - before, 100);
      before = now;
      if (left <= 0) resolve();
      else requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });
}
```

- `requestAnimationFrame` calls `tick` each time the browser draws a new picture.
- While `playing` is false, no time is taken away, so the scene stands still. Every step uses `wait`, so one button pauses them all.
- In a tab in the background the browser stops drawing, so the scene rests there too.

**Hindi letters:**

```js
for (const { segment } of new Intl.Segmenter().segment(text)) {
  parent.append(segment);
  await wait(segment === " " ? 55 : 32);
}
```

- One Hindi letter can be several characters, such as र and ि. `Intl.Segmenter` keeps them together, so no half letters appear while typing.

## `demo/files/page.js`: movements when you arrive

```js
const arrivals = new IntersectionObserver((entries) => {
  for (const { isIntersecting, target } of entries) {
    if (!isIntersecting) continue;
    target.classList.remove("waiting");
    arrivals.unobserve(target);
  }
}, { threshold: 0.25 });
```

- An **IntersectionObserver** tells us when a part of the page comes onto the screen. `0.25` means that a quarter of it is visible.
- The script adds the class `waiting`, and takes it away on arrival. Without the script, nothing waits and everything can be read.

## `demo/files/page.js`: the card

```js
function placeCard() {
  get("follow").classList.toggle("out", closed || !sawResults || inTheWay.size > 0);
}
```

- The card is out of sight if one of three things is true: it was closed, the visitor hasn't seen the results, or it would cover something.
- `inTheWay` holds the tool and the end of the page while they are on the screen.

## `demo/files/page.css`: the marker pen

```css
mark { background: linear-gradient(var(--marker), var(--marker)) 0 62% / 100% var(--pen) no-repeat; }
.waiting mark { background-size: 0 var(--pen); }
```

- The yellow is a background picture. Its width grows from 0 to 100%, which looks like a pen drawing a line.
- Most of the movement is inside `@media (prefers-reduced-motion: no-preference)`. Visitors who asked their device for less motion get a still page.

## `tests/test_demo.py`: is the scene honest?

```python
for text, labels, reply in scenes:
    labels = json.loads(f"[{labels}]")
    real = re.sub(r"{(.+?)}", r"\1", text)
    shown = re.sub(r"{.+?}", lambda _, left=iter(labels): f"[{next(left)}]", text)
    assert visitor.post("/demo/preview", json={"text": real}).json() == {"masked": shown}
```

- The test reads the scenes from `page.js` and sends each message to the real shield. The result must be what the scene shows.
- If someone writes a scene that the shield can't do, the test fails.

---

## Check yourself

1. Why does the scene not ask the real AI?
2. How does the loop go back to the first message?
3. Why does one button pause everything?
4. What does a visitor see if the script doesn't load?
5. How do we know that the scene doesn't promise too much?
6. Why does the card not appear at once?

## New terms

- **Motion graphics:** drawings that move to explain something.
- **Loop:** code that repeats. An endless loop has no last round.
- **Promise and `await`:** a promise is a result that comes later. `await` waits for it without freezing the page.
- **IntersectionObserver:** the browser's way to say "this part is now on the screen".
- **Reduced motion:** a setting on phones and computers for people who don't want movement.
- **Contrast:** how much lighter or darker the text is than its background. The common standard asks for 4.5 to 1.
