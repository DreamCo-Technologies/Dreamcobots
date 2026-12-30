(() => {
  window.mountSalesLedger = (rootId) => {
    const root = document.getElementById(rootId);
    if (!root) return;
    root.replaceChildren();
    const section = document.createElement("section");
    section.className = "card card-lg";
    section.style.margin = "28px 0";
    const heading = document.createElement("h2");
    heading.textContent = "Sales activity";
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    status.textContent = "Private sales ledger unavailable on this interface. Use an independently verified, authenticated owner backend. Never enter an owner service token on a public page. No settled or pending amounts have been retrieved.";
    section.append(heading, status);
    root.append(section);
  };
})();
