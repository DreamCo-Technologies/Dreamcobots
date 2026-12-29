import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const read = (path) => readFileSync(path, "utf8");
function node(tag, value = "") {
  return { tag, value, hidden: true, children: [], textContent: "", style: {}, handlers: {},
    append(...children) { this.children.push(...children); }, replaceChildren() { this.children = []; },
    setAttribute() {}, addEventListener(name, handler) { this.handlers[name] = handler; } };
}
function quote() {
  const vals = { merchant: "merchant_demo", currency: "USD", sku: "SKU", description: "<b>work</b>", quantity: "2", "unit-price": "12500", tax: "2000", fee: "864", "fee-basis": "estimate" };
  const nodes = Object.fromEntries(Object.entries(vals).map(([key, value]) => ["buddy-sales-"+key, node("input", value)]));
  for (const key of ["open", "form", "preview", "preview-summary", "status"]) nodes["buddy-sales-"+key] = node("div");
  runInNewContext(read("website/buddy-sales.js"), { document: { getElementById: id => nodes[id] }, fetch() { throw Error("network forbidden"); }, window: { confirm() { throw Error("payment forbidden"); } } });
  return { nodes, submit: () => nodes["buddy-sales-preview"].handlers.click() };
}

test("public sales source contains neither billing credential fields nor payment action", () => {
  const html = read("website/buddy.html");
  const sales = html.slice(html.indexOf('id="buddy-sales-card"'), html.indexOf('id="buddy-pages-preview-notice"'));
  assert.doesNotMatch(sales, /type="password"|buddy-sales-token|buddy-sales-email|buddy-sales-approve|buddy-sales-payment-link/);
  assert.doesNotMatch(read("website/buddy-sales.js"), /fetch\(|Authorization|approve-and-send/);
});

test("local quote entry point calculates without external calls", () => {
  const { nodes, submit } = quote();
  nodes["buddy-sales-open"].handlers.click();
  assert.equal(nodes["buddy-sales-form"].hidden, false);
  submit();
  const text = nodes["buddy-sales-preview-summary"].textContent;
  assert.match(text, /270\.00/);
  assert.match(text, /<b>work<\/b>/);
  assert.match(text, /not saved or approved/);
  assert.match(nodes["buddy-sales-status"].textContent, /Nothing sent/);
});

test("bad or unsafe input clears prior estimate", () => {
  const { nodes, submit } = quote();
  submit();
  for (const value of ["", "-1", "1.5", "1e5", "9007199254740992"]) {
    nodes["buddy-sales-unit-price"].value = value;
    submit();
    assert.equal(nodes["buddy-sales-preview-summary"].textContent, "");
    assert.match(nodes["buddy-sales-status"].textContent, /valid whole/);
  }
});

test("both public ledger pages mount only a non-secret unavailable notice", () => {
  for (const path of ["website/payments.html", "website/revenue.html"]) {
    assert.match(read(path), /mountSalesLedger\?\.\("sales-ledger-panel"\)/);
    const root = node("div"), window = {};
    runInNewContext(read("website/sales-ledger.js"), { window, document: { getElementById: () => root, createElement: tag => node(tag) }, fetch() { throw Error("network forbidden"); } });
    window.mountSalesLedger("sales-ledger-panel");
    assert.deepEqual(root.children[0].children.map(child => child.tag), ["h2", "p"]);
    assert.match(root.children[0].children[1].textContent, /No settled or pending amounts have been retrieved/);
  }
});

test("static price pages show no purchase button while checkout is off", () => {
  for (const [page, count] of [["marketplace", 9], ["pricing", 2]]) {
    const html = readFileSync(new URL(`../website/${page}.html`, import.meta.url), "utf8");
    assert.doesNotMatch(html, /checkout\(|Add to Plan|Start Pro|Upgrade to Pro/);
    assert.equal(html.split("Not available to buy yet").length - 1, count, page);
  }
});
