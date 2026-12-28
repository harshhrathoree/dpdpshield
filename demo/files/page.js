// Everything a visitor types, and everything the AI answers, is put on the page with
// textContent. That shows it as plain text, so it can never run as code.

const get = (id) => document.getElementById(id);

// All values are made up.
const EXAMPLES = [
  "bhai mera loan atka hai, aadhar 2345 6789 0124, PAN ABCPK1234F, paisa rahul92@okaxis pe bhejna",
  "Hi, my EMI was deducted twice. Account number 12345678901, IFSC SBIN0123456. Please call me on 98765 43210.",
  "मेरा रिफंड नहीं आया। मेरा फोन 98765 43210 है और खाता 12345678901 है।",
];
let nextExample = 0;

function fillExample() {
  get("text").value = EXAMPLES[nextExample];
  nextExample = (nextExample + 1) % EXAMPLES.length;
  textChanged();
}

function show(id, visible) {
  get(id).hidden = !visible;
}

function showProblem(text) {
  get("problem").textContent = text;
  show("problem", Boolean(text));
}

// Calls our server. Returns its answer, or shows what went wrong and returns null.
async function call(method, path, body) {
  showProblem("");
  try {
    const response = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body && JSON.stringify(body),
    });
    if (response.ok) return await response.json();
    if (response.status === 429) {
      const { detail } = await response.json();
      showProblem(`${detail}. You can still see what the AI would get.`);
    } else if (response.status === 502) {
      showProblem("The AI is busy or gave no answer. Try again in a minute.");
    } else {
      showProblem("Something went wrong on our side. Try again in a minute.");
    }
  } catch {
    showProblem("We could not reach the server. Check your connection and try again.");
  }
  return null;
}

// Runs a slow task once, with the button switched off and saying what happens.
async function withButton(button, busyText, task) {
  const text = button.textContent;
  button.disabled = true;
  button.textContent = busyText;
  await task();
  button.textContent = text;
  button.disabled = false;
}

// Shows a text, with each label such as [PAN_1] as a stamp. Returns how many there are.
function showWithLabels(element, text) {
  element.replaceChildren();
  element.classList.remove("empty");
  const parts = text.split(/(\[(?:AADHAAR|PAN|PHONE|UPI|ACCOUNT|IFSC)_\d+\])/);
  parts.forEach((part, i) => {
    // split() puts the labels at every second place.
    if (i % 2 === 0) {
      element.append(part);
    } else {
      const label = document.createElement("span");
      label.className = "label";
      label.textContent = part;
      element.append(label);
    }
  });
  return (parts.length - 1) / 2;
}

function textChanged() {
  get("count").textContent = get("text").value.length;
  // The preview no longer belongs to this text, so it must not be sent.
  get("masked").textContent = "Press “Hide the details”.";
  get("masked").classList.add("empty");
  get("found").textContent = "";
  get("agreed").checked = false;
  get("send").disabled = true;
  show("ask", false);
  show("answer", false);
}

async function showRecord() {
  const stored = await call("GET", "/demo/stored");
  if (!stored?.user_id) return;
  get("visitor").textContent = stored.user_id;
  const events = stored.consents
    .map((row) => [row.given_at, "You agreed", row.purpose, ""])
    .concat(
      stored.calls.map((row) => [
        row.created_at,
        row.status === "answered" ? "The AI answered" : "The AI gave no answer",
        row.purpose,
        Object.entries(row.pii_counts).map(([type, count]) => `${type}: ${count}`).join(", ") || "none",
      ]),
    );
  get("rows").replaceChildren(
    ...events.map(([time, ...cells]) => {
      const row = document.createElement("tr");
      for (const cell of [new Date(time).toLocaleTimeString(), ...cells]) {
        row.insertCell().textContent = cell;
      }
      return row;
    }),
  );
  show("record", true);
}

get("text").addEventListener("input", textChanged);

get("example").addEventListener("click", fillExample);

get("write").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = get("text").value;
  withButton(event.submitter ?? event.target.querySelector(".main"), "Looking…", async () => {
    const answer = await call("POST", "/demo/preview", { text });
    // The visitor may have typed on while we were waiting.
    if (!answer || get("text").value !== text) return;
    const hidden = showWithLabels(get("masked"), answer.masked);
    get("found").textContent = hidden
      ? `${hidden} ${hidden === 1 ? "detail" : "details"} hidden. Check that nothing personal is left.`
      : "We found nothing to hide. If there is something personal in it, we missed it: don’t send it.";
    show("ask", true);
  });
});

get("agreed").addEventListener("change", () => {
  get("send").disabled = !get("agreed").checked;
});

get("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = get("text").value;
  withButton(get("send"), "Waiting for the AI…", async () => {
    show("answer", false);
    show("receipt", false);
    const answer = await call("POST", "/demo/send", { text, agreed: get("agreed").checked });
    if (!answer) return;
    get("reply").textContent = answer.reply;
    show("answer", true);
    await showRecord();
  }).then(() => {
    get("send").disabled = !get("agreed").checked;
  });
});

get("erase").addEventListener("click", (event) => {
  withButton(event.target, "Erasing…", async () => {
    const receipt = await call("DELETE", "/demo/me");
    if (!receipt) return;
    const { consents, calls } = receipt.erased;
    get("receipt-text").textContent =
      `We deleted ${consents + calls} rows about you, on ${new Date(receipt.erased_at).toLocaleString()}.`;
    get("receipt-id").textContent = receipt.receipt_id;
    get("text").value = "";
    textChanged();
    show("record", false);
    show("receipt", true);
  });
});

// Start with a made-up message, so that one press shows how it works.
fillExample();
// Someone who was here earlier today must be able to see and erase their record. If that
// fails, a new visitor shouldn't start with an error message.
showRecord().then(() => showProblem(""));


// ---- The scene at the top. It never sends anything: these messages and answers are
// made up. A test checks that the real shield hides exactly the same details. ----
const SCENES = [
  { text: "bhai mera loan atka hai, aadhar {2345 6789 0124}, paisa {rahul92@okaxis} pe bhejna", labels: ["AADHAAR_1", "UPI_1"], reply: "Loan check ho raha hai. Paisa {UPI_1} pe aayega." },
  { text: "My EMI was cut twice. Account number {12345678901}, IFSC {SBIN0123456}", labels: ["ACCOUNT_1", "IFSC_1"], reply: "Sorry about that. The second EMI goes back to {ACCOUNT_1}." },
  { text: "मेरा रिफंड नहीं आया। मेरा फोन {98765 43210} है", labels: ["PHONE_1"], reply: "रिफंड की जाँच हो रही है। हम {PHONE_1} पर बताएँगे।" },
  { text: "kyc reject ho gaya, PAN {ABCPK1234F} sahi hai kya?", labels: ["PAN_1"], reply: "Photo saaf nahi thi. {PAN_1} wala card dobara bhejiye." },
  { text: "Please change my UPI to {rahul92@okaxis} and call me on {98765 43210}", labels: ["UPI_1", "PHONE_1"], reply: "Done. We will call {PHONE_1} to confirm." },
];

const lessMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
let playing = !lessMotion;

// Waits, but the time stands still while the scene is paused or the tab is in the background.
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

function showStep(number) {
  [...get("show-steps").children].forEach((step, i) => step.classList.toggle("on", i === number));
}

function newSpan(parent, className, text = "") {
  const span = document.createElement("span");
  span.className = className;
  span.textContent = text;
  parent.append(span);
  return span;
}

// Moves the stamp so that the middle of its rubber is at this place on the stage.
function moveStamp(x, y, turn = 0) {
  const stamp = get("stamp");
  const { width, height } = stamp.getBoundingClientRect();
  stamp.dataset.width ??= width;
  stamp.dataset.height ??= height;
  const left = x - stamp.dataset.width / 2;
  const top = y - stamp.dataset.height;
  stamp.style.transform = `translate(${left}px, ${top}px) rotate(${turn}deg)`;
}

function restStamp() {
  const stage = get("stage").getBoundingClientRect();
  const paper = get("paper");
  moveStamp(paper.offsetLeft + paper.offsetWidth - 28, stage.height + 14, 9);
}

async function type(parent, text) {
  // Hindi letters are built from several characters. This keeps them together.
  for (const { segment } of new Intl.Segmenter().segment(text)) {
    parent.append(segment);
    await wait(segment === " " ? 55 : 32);
  }
}

async function playScene({ text, labels, reply }) {
  const message = get("show-text");
  const answer = get("show-reply");
  const paper = get("paper");
  message.replaceChildren();
  answer.replaceChildren();
  answer.parentElement.classList.add("off");
  paper.classList.add("below");
  paper.classList.remove("away");
  paper.getBoundingClientRect(); // lets the browser notice the new place first
  paper.classList.remove("below");
  restStamp();

  showStep(0);
  await wait(450);
  const details = [];
  // split() puts everything in curly brackets at every second place.
  for (const [i, part] of text.split(/\{(.+?)\}/).entries()) {
    if (i % 2) details.push(newSpan(message, "detail"));
    await type(i % 2 ? details.at(-1) : message, part);
  }
  await wait(500);

  showStep(1);
  for (const [i, detail] of details.entries()) {
    const stage = get("stage").getBoundingClientRect();
    const place = detail.getBoundingClientRect();
    const x = place.left - stage.left + Math.min(place.width, 150) / 2;
    const y = place.bottom - stage.top;
    moveStamp(x, y - 46, -4);
    await wait(440);
    moveStamp(x, y);
    await wait(330);
    detail.textContent = labels[i];
    detail.classList.add("label");
    await wait(130);
    moveStamp(x, y - 60, 3);
    await wait(320);
  }
  restStamp();
  await wait(550);

  showStep(2);
  answer.parentElement.classList.remove("off");
  const returned = [];
  for (const [i, part] of reply.split(/\{(.+?)\}/).entries()) {
    if (i % 2) returned.push(newSpan(answer, "label", part));
    else await type(answer, part);
  }
  await wait(900);

  showStep(3);
  const values = [...text.matchAll(/\{(.+?)\}/g)].map((match) => match[1]);
  for (const label of returned) {
    const value = document.createElement("mark");
    value.textContent = values[labels.indexOf(label.textContent)];
    label.replaceWith(value);
  }
  await wait(3000);
  paper.classList.add("away");
  await wait(420);
}

async function playForever() {
  get("stamp").classList.add("live");
  for (let i = 0; ; i = (i + 1) % SCENES.length) await playScene(SCENES[i]);
}

function setPlaying(value) {
  playing = value;
  get("pause").textContent = playing ? "Pause" : "Play";
}

let started = false;
get("pause").addEventListener("click", () => {
  setPlaying(started ? !playing : true);
  if (!started) playForever();
  started = true;
});
setPlaying(playing);
if (playing) {
  started = true;
  document.fonts.ready.then(playForever);
}

// ---- Parts that move once, when the visitor gets there ----
function countUp(element) {
  const end = Number(element.textContent);
  const start = performance.now();
  requestAnimationFrame(function tick(now) {
    const part = Math.min((now - start) / 1300, 1);
    element.textContent = Math.round(end * (1 - (1 - part) ** 3));
    if (part < 1) requestAnimationFrame(tick);
  });
}

if (!lessMotion) {
  const arrivals = new IntersectionObserver(
    (entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        target.classList.remove("waiting");
        if (target.contains(get("score"))) countUp(get("score"));
        arrivals.unobserve(target);
      }
    },
    { threshold: 0.25 },
  );
  for (const part of document.querySelectorAll("h1, .intro, .split, blockquote, .dates, .data")) {
    part.classList.add("waiting");
    arrivals.observe(part);
  }
}

// ---- The card with my GitHub account ----
// It comes when the visitor has seen the results. It stays away from the tool, and from the
// end of the page, which has its own link. Once closed, it doesn't come back.
let closed = false;
let sawResults = false;
const inTheWay = new Set();

function placeCard() {
  get("follow").classList.toggle("out", closed || !sawResults || inTheWay.size > 0);
}

get("follow").classList.add("out");
show("follow", true);
const places = new IntersectionObserver((entries) => {
  for (const { isIntersecting, target } of entries) {
    if (isIntersecting) inTheWay.add(target);
    else inTheWay.delete(target);
  }
  placeCard();
});
places.observe(get("try"));
places.observe(document.querySelector(".last"));
new IntersectionObserver(([entry]) => {
  sawResults ||= entry.isIntersecting;
  placeCard();
}).observe(document.querySelector(".facts"));
get("follow-close").addEventListener("click", () => {
  closed = true;
  placeCard();
});
