(() => {
  const byId = (id) => document.getElementById(id);
  const money = (minor, currency) => new Intl.NumberFormat(undefined, { style: "currency", currency }).format(minor / 100);
  const status = (message) => { byId("buddy-sales-status").textContent = message; };

  byId("buddy-sales-open")?.addEventListener("click", () => {
    const panel = byId("buddy-sales-form");
    panel.hidden = !panel.hidden;
  });

  byId("buddy-sales-preview")?.addEventListener("click", () => {
    byId("buddy-sales-preview-summary").textContent = "";
    const integer = (id) => {
      const value = byId(id).value;
      return /^\d+$/.test(value) ? Number(value) : NaN;
    };
    const quantity = integer("buddy-sales-quantity");
    const price = integer("buddy-sales-unit-price");
    const tax = integer("buddy-sales-tax");
    const fee = integer("buddy-sales-fee");
    const currency = byId("buddy-sales-currency").value;
    const sku = byId("buddy-sales-sku").value.trim();
    const description = byId("buddy-sales-description").value.trim();
    const feeBasis = byId("buddy-sales-fee-basis").value.trim();
    const merchant = byId("buddy-sales-merchant").value.trim();
    const subtotal = quantity * price;
    const total = subtotal + tax;
    if (![quantity, price, tax, fee, subtotal, total].every(Number.isSafeInteger) ||
        quantity < 1 || price < 0 || tax < 0 || fee < 0 || fee > total ||
        !["USD", "CAD", "EUR", "GBP"].includes(currency) ||
        !sku || !description || !feeBasis || !merchant) {
      status("Enter valid whole minor-unit amounts and complete the quote fields.");
      return;
    }
    byId("buddy-sales-preview-summary").textContent = [
      `Merchant: ${merchant}`,
      `Item: ${description} (SKU ${sku})`,
      `Quantity: ${quantity}`,
      `Subtotal: ${money(subtotal, currency)}`,
      `Tax: ${money(tax, currency)}`,
      `Estimated total: ${money(total, currency)}`,
      `Estimated processor fee: ${money(fee, currency)}`,
      `Fee basis: ${feeBasis}`,
      "Local estimate only; not saved or approved for payment."
    ].join("\n");
    status("Local estimate calculated. Nothing sent, recorded or charged.");
  });
})();
