// Ready-made starting points, written by hand. They run with no model, and a connected model can change them.
(function (root) {
  const LOOK = `:root{color-scheme:light dark;--ink:#16202e;--soft:#5b6878;--card:#fff;--page:#eef2f7;--main:#2456e6;--line:#d5dde8}
@media(prefers-color-scheme:dark){:root{--ink:#eef3fb;--soft:#a9b6c8;--card:#182131;--page:#0e1420;--main:#7da2ff;--line:#2b3850}}
*{box-sizing:border-box}
body{margin:0;font:17px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--page)}
main{max-width:620px;margin:auto;padding:24px 16px 64px}
h1{font-size:1.8rem;line-height:1.2;margin:0 0 8px}
p{color:var(--soft);margin:0 0 16px}
form,.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin:0 0 16px}
label{display:block;font-weight:600;margin:0 0 12px}
input,textarea{display:block;width:100%;margin-top:4px;padding:12px;font:inherit;color:inherit;background:transparent;border:1px solid var(--line);border-radius:10px}
button,.button{display:inline-block;min-height:44px;padding:10px 18px;font:inherit;font-weight:600;border:0;border-radius:10px;background:var(--main);color:var(--page);text-decoration:none;cursor:pointer}
button.quiet{background:transparent;color:var(--main);padding:10px}
`;
  // Named here because it belongs to the generated app, not to a page of this site.
  const STYLE_FILE = "style.css";
  const page = (title, body) => `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${title}</title>
<link rel="stylesheet" href="${STYLE_FILE}">
</head>
<body>
<main>
${body}
</main>
<script src="app.js"></script>
</body>
</html>
`;

  root.DreamStarters = [
    {
      name: "To-do list",
      files: {
        "index.html": page("My to-do list", `<h1>My to-do list</h1>
<p id="left" role="status"></p>
<form id="add"><label>New task <input id="task" required maxlength="120" autocomplete="off"></label><button>Add</button></form>
<ul id="list"></ul>`),
        "style.css": LOOK + `ul{list-style:none;padding:0}
li{display:flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:4px 12px;margin:0 0 8px}
li label{flex:1;display:flex;gap:12px;align-items:center;font-weight:400;margin:0;min-height:44px;overflow-wrap:anywhere}
li input{width:22px;height:22px;margin:0}
li.done span{text-decoration:line-through;color:var(--soft)}
`,
        "app.js": `const list = document.getElementById("list");
let tasks = JSON.parse(localStorage.getItem("tasks") || "[]");

function show() {
  localStorage.setItem("tasks", JSON.stringify(tasks));
  const left = tasks.filter((task) => !task.done).length;
  document.getElementById("left").textContent = tasks.length ? left + " left to do" : "Nothing here yet. Add your first task.";
  list.replaceChildren(...tasks.map((task, index) => {
    const row = document.createElement("li");
    row.className = task.done ? "done" : "";
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = task.done;
    box.onchange = () => { task.done = box.checked; show(); };
    const text = document.createElement("span");
    text.textContent = task.text;
    label.append(box, text);
    const remove = document.createElement("button");
    remove.className = "quiet";
    remove.textContent = "Delete";
    remove.setAttribute("aria-label", "Delete " + task.text);
    remove.onclick = () => { tasks.splice(index, 1); show(); };
    row.append(label, remove);
    return row;
  }));
}

document.getElementById("add").onsubmit = (event) => {
  event.preventDefault();
  const input = document.getElementById("task");
  if (input.value.trim()) tasks.push({ text: input.value.trim(), done: false });
  input.value = "";
  show();
};
show();
`
      }
    },
    {
      name: "Price calculator",
      files: {
        "index.html": page("Price calculator", `<h1>Price calculator</h1>
<p>Work out what to charge for a job.</p>
<form id="job">
<label>Materials ($) <input id="materials" type="number" min="0" step="0.01" value="120"></label>
<label>Hours <input id="hours" type="number" min="0" step="0.25" value="4"></label>
<label>Hourly rate ($) <input id="rate" type="number" min="0" step="0.01" value="45"></label>
<label>Added profit (%) <input id="profit" type="number" min="0" step="1" value="20"></label>
</form>
<div class="card" role="status"><p>Charge</p><strong id="total"></strong><p id="how"></p></div>`),
        "style.css": LOOK + "#total{font-size:2.4rem;line-height:1.2}\n.card p{margin:0}\n",
        "app.js": `const names = ["materials", "hours", "rate", "profit"];
const field = (name) => document.getElementById(name);
const money = (value) => value.toLocaleString("en-US", { style: "currency", currency: "USD" });

function work() {
  const [materials, hours, rate, profit] = names.map((name) => Math.max(0, Number(field(name).value) || 0));
  const cost = materials + hours * rate;
  field("total").textContent = money(cost * (1 + profit / 100));
  field("how").textContent = money(cost) + " cost plus " + money(cost * profit / 100) + " profit";
  localStorage.setItem("job", JSON.stringify([materials, hours, rate, profit]));
}

JSON.parse(localStorage.getItem("job") || "[]").forEach((value, index) => { field(names[index]).value = value; });
field("job").oninput = work;
field("job").onsubmit = (event) => event.preventDefault();
work();
`
      }
    },
    {
      name: "Business website",
      files: {
        "index.html": page("Your Business", `<nav><a href="index.html">Home</a> <a href="contact.html">Contact</a></nav>
<h1>Your Business</h1>
<p>Say in one line what you do and who you do it for.</p>
<p><a class="button" href="contact.html">Ask for a quote</a></p>
<section class="card"><h2>First service</h2><p>What the customer gets, how long it takes and what it starts at.</p></section>
<section class="card"><h2>Second service</h2><p>What the customer gets, how long it takes and what it starts at.</p></section>`),
        "contact.html": page("Contact Your Business", `<nav><a href="index.html">Home</a> <a href="contact.html">Contact</a></nav>
<h1>Contact us</h1>
<p>Fill this in, then copy the message and send it to us by text or email.</p>
<form id="quote"><label>Your name <input id="name" required></label><label>What do you need? <textarea id="need" rows="4" required></textarea></label><button>Write my message</button></form>
<div class="card" id="result" role="status" hidden></div>`),
        "style.css": LOOK + "nav{display:flex;gap:16px;margin:0 0 24px}\nnav a{color:var(--main);min-height:44px;display:flex;align-items:center}\nh2{margin:0 0 4px;font-size:1.2rem}\n.card p{margin:0}\n#result{white-space:pre-wrap;overflow-wrap:anywhere}\n",
        "app.js": `const form = document.getElementById("quote");
if (form) form.onsubmit = (event) => {
  event.preventDefault();
  const result = document.getElementById("result");
  result.hidden = false;
  result.textContent = "Hi, this is " + document.getElementById("name").value.trim() + ". " + document.getElementById("need").value.trim();
  result.scrollIntoView({ behavior: "smooth" });
};
`
      }
    }
  ];
})(typeof globalThis !== "undefined" ? globalThis : this);
