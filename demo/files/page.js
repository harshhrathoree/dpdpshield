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
