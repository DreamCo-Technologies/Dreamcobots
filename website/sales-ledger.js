(() => {
  const money = (minor, currency) => new Intl.NumberFormat(undefined, {
    style: "currency", currency: String(currency || "USD").trim().toUpperCase()
  }).format(Number(minor || 0) / 100);

  window.mountSalesLedger = (rootId) => {
    const root = document.getElementById(rootId);
    if (!root) return;
    root.replaceChildren();

    const section = document.createElement("section");
    section.className = "card card-lg";
    section.style.margin = "28px 0";
    const heading = document.createElement("h2");
    heading.textContent = "Sales activity";
    const intro = document.createElement("p");
    intro.textContent = "Owner-authenticated ledger. Pending payment links are estimates, not realized revenue. Settled totals require a verified provider webhook.";
    const form = document.createElement("form");
    form.style.display = "flex";
    form.style.gap = "10px";
    form.style.flexWrap = "wrap";
    const token = document.createElement("input");
    token.type = "password";
    token.autocomplete = "off";
    token.placeholder = "Owner billing token";
    token.setAttribute("aria-label", "Owner billing token");
    token.required = true;
    token.style.flex = "1 1 240px";
    token.style.minWidth = "0";
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.className = "btn btn-primary";
    submit.textContent = "Load sales";
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    const totals = document.createElement("div");
    totals.className = "grid-3";
    const list = document.createElement("div");
    list.style.display = "grid";
    list.style.gap = "10px";
    form.append(token, submit);
    section.append(heading, intro, form, status, totals, list);
    root.append(section);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      submit.disabled = true;
      status.textContent = "Loading verified sales records…";
      list.replaceChildren();
      totals.replaceChildren();
      try {
        const response = await fetch("/api/sales/ledger", {
          headers: { Authorization: `Bearer ${token.value}` }
        });
        if (!response.ok) throw new Error(response.status === 401 ? "Owner token was not accepted." : "Sales ledger is not available.");
        const payload = await response.json();
        const sales = Array.isArray(payload.sales) ? payload.sales : [];
        const settled = sales.filter((row) => row.payment_status === "settled");
        const pending = sales.filter((row) => ["pending", "not_created"].includes(row.payment_status));
        const sum = (rows) => rows.reduce((total, row) => total + Number(row.total_amount_minor || 0), 0);
        const byCurrency = (rows) => {
          const totals = new Map();
          for (const row of rows) {
            const currency = String(row.currency || "USD").trim().toUpperCase();
            totals.set(currency, (totals.get(currency) || 0) + Number(row.total_amount_minor || 0));
          }
          return [...totals.entries()].map(([currency, amount]) => money(amount, currency)).join(" · ") || "—";
        };
        const metrics = [
          ["Settled payments", byCurrency(settled)],
          ["Pending / unconfirmed", byCurrency(pending)],
          ["Recorded packets", String(sales.length)]
        ];
        for (const [label, value] of metrics) {
          const card = document.createElement("div");
          card.className = "card";
          const name = document.createElement("div");
          name.textContent = label;
          const number = document.createElement("strong");
          number.textContent = value;
          number.style.display = "block";
          number.style.fontSize = "1.35rem";
          card.append(name, number);
          totals.append(card);
        }
        if (!sales.length) {
          status.textContent = "No sales packets have been recorded yet.";
        } else {
          status.textContent = `Loaded ${sales.length} sales packet(s). Settled figures are based only on verified webhook evidence.`;
          for (const row of sales) {
            const card = document.createElement("article");
            card.className = "card";
            const title = document.createElement("strong");
            title.textContent = `${row.action_type} · ${money(row.total_amount_minor, row.currency)}`;
            const detail = document.createElement("p");
            detail.textContent = `${row.payment_status} · ${row.approval_status} · ${row.provider} · ${new Date(row.created_at).toLocaleString()}`;
            card.append(title, detail);
            if (row.payment_url && row.payment_status === "pending") {
              const link = document.createElement("a");
              link.href = row.payment_url;
              link.target = "_blank";
              link.rel = "noopener noreferrer";
              link.textContent = "Open payment link";
              card.append(link);
            }
            list.append(card);
          }
        }
      } catch (error) {
        status.textContent = error instanceof Error ? error.message : "Unable to load sales ledger.";
      } finally {
        submit.disabled = false;
      }
    });
  };
})();
