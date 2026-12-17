(() => {
  "use strict";
  const REGISTRY_URL = "data/buddy-interface-ecosystem.json";
  const EXPECTED_SCHEMA = "dreamco.buddy_interface_ecosystem.v1";
  const $ = (id) => document.getElementById(id);
  const state = { features: [], selectedId: null, query: "", collection: "all", category: "all" };

  function node(tag, text, className) {
    const el = document.createElement(tag);
    if (text !== undefined && text !== null) el.textContent = String(text);
    if (className) el.className = className;
    return el;
  }

  function append(parent, tag, text, className) {
    const el = node(tag, text, className);
    parent.appendChild(el);
    return el;
  }

  function validateRegistry(data) {
    if (!data || data.schema !== EXPECTED_SCHEMA || !Array.isArray(data.features)) {
      throw new Error("The published interface registry has an unknown schema.");
    }
    if (data.counts?.total !== 50 || data.features.length !== 50) {
      throw new Error("The interface registry must contain exactly 50 entries.");
    }
    const ids = new Set();
    for (const item of data.features) {
      if (!item || typeof item.id !== "string" || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(item.id) || ids.has(item.id)) {
        throw new Error("The interface registry contains an invalid or duplicate ID.");
      }
      if (!item.name || !item.description || !item.capability_id || !Array.isArray(item.dependencies)) {
        throw new Error("An interface entry is missing required contract metadata.");
      }
      if (!["business_first", "revolutionary"].includes(item.collection)) {
        throw new Error("An interface entry has an unsupported collection.");
      }
      ids.add(item.id);
    }
    if (data.features.filter(x => x.collection === "business_first").length !== 25 ||
        data.features.filter(x => x.collection === "revolutionary").length !== 25) {
      throw new Error("The collection split is invalid; expected 25 modes in each collection.");
    }
    return data;
  }

  function filteredFeatures() {
    const query = state.query.trim().toLowerCase();
    return state.features.filter(item => {
      if (state.collection !== "all" && item.collection !== state.collection) return false;
      if (state.category !== "all" && item.category !== state.category) return false;
      if (!query) return true;
      const haystack = [item.name, item.description, item.category, item.capability_id, ...(item.dependencies || [])].join(" ").toLowerCase();
      return haystack.includes(query);
    });
  }

  function renderMetrics() {
    $("bis-total").textContent = String(state.features.length);
    $("bis-business").textContent = String(state.features.filter(x => x.collection === "business_first").length);
    $("bis-nextgen").textContent = String(state.features.filter(x => x.collection === "revolutionary").length);
  }

  function renderCategories() {
    const select = $("bis-category");
    const previous = state.category;
    const categories = [...new Set(state.features.map(x => x.category))].sort((a,b) => a.localeCompare(b));
    select.replaceChildren(new Option("All categories", "all"));
    categories.forEach(category => select.add(new Option(category, category)));
    select.value = categories.includes(previous) ? previous : "all";
    state.category = select.value;
  }

  function renderCards() {
    const grid = $("bis-grid");
    grid.replaceChildren();
    const rows = filteredFeatures();
    $("bis-count").textContent = rows.length + " of " + state.features.length + " interface modes";
    if (!rows.length) {
      append(grid, "p", "No modes match these filters. Try a broader search.", "bis-empty");
      return;
    }
    rows.forEach(item => {
      const card = node("article", undefined, "bis-card");
      const top = append(card, "div", undefined, "bis-card-top");
      append(top, "h3", item.name);
      append(top, "span", "Evidence: " + item.evidence_status.replaceAll("_", " "), "bis-pill pending");
      append(card, "p", item.description);
      append(card, "span", item.collection === "business_first" ? "Business-first · " + item.category : "Revolutionary · " + item.category, "bis-pill");
      const button = append(card, "button", state.selectedId === item.id ? "Selected" : "Inspect mode");
      button.type = "button";
      button.setAttribute("aria-pressed", state.selectedId === item.id ? "true" : "false");
      button.addEventListener("click", () => {
        state.selectedId = item.id;
        renderCards();
        renderDetail(item);
      });
      grid.appendChild(card);
    });
  }

  function renderDetail(item) {
    const detail = $("bis-detail");
    detail.replaceChildren();
    append(detail, "span", item.collection === "business_first" ? "BUSINESS-FIRST MODE" : "REVOLUTIONARY MODE", "bis-eyebrow");
    append(detail, "h2", item.name);
    append(detail, "p", item.description);
    append(detail, "span", "Lifecycle: " + item.lifecycle_status.replaceAll("_", " ") + " · evidence: " + item.evidence_status.replaceAll("_", " "), "bis-pill pending");
    append(detail, "h3", "Capability contract");
    append(detail, "p", "Capability ID: " + item.capability_id);
    append(detail, "p", "Lifecycle: " + item.lifecycle_status + " · Evidence: " + item.evidence_status);
    append(detail, "h3", "Required dependencies");
    const list = document.createElement("ul");
    item.dependencies.forEach(value => append(list, "li", value));
    detail.appendChild(list);
    append(detail, "h3", "Interaction expectation");
    append(detail, "p", item.interaction_contract);
    const safety = append(detail, "div", undefined, "bis-safety");
    append(safety, "strong", "Safety and authorization");
    append(safety, "p", item.safety);
    const form = append(detail, "form", undefined, "bis-brief");
    const objectiveLabel = append(form, "label", "What do you want Buddy to help accomplish?");
    objectiveLabel.htmlFor = "bis-objective";
    const objective = append(form, "textarea");
    objective.id = "bis-objective";
    objective.required = true;
    objective.maxLength = 4000;
    objective.placeholder = "Describe the outcome, relevant context, and constraints…";
    const button = append(form, "button", "Prepare task brief");
    button.type = "submit";
    const chatLink = append(detail, "a", "Open Buddy chat to review this brief");
    chatLink.href = "buddy.html";
    chatLink.className = "btn btn-outline";
    const output = append(detail, "pre", undefined, "bis-status");
    output.id = "bis-brief-output";
    output.setAttribute("aria-live", "polite");
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const value = objective.value.trim();
      if (!value) {
        output.textContent = "Enter an objective before preparing a task brief.";
        objective.focus();
        return;
      }
      const brief = {
        schema: "dreamco.buddy.interface_task_brief.v1",
        interface_id: item.id,
        interface_name: item.name,
        capability_id: item.capability_id,
        objective: value,
        required_dependencies: item.dependencies,
        requested_at: new Date().toISOString(),
        execution_status: "not_submitted",
        notice: "This browser created a local draft only. No provider, account, agent, or external action was invoked."
      };
      const serialized = JSON.stringify(brief, null, 2);
      output.textContent = serialized;
      try {
        if (navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(serialized);
          output.textContent += "\n\nCopied task brief. Paste it into Buddy chat for review; execution still requires available capabilities and authorization.";
        } else {
          output.textContent += "\n\nClipboard access is unavailable. Select and copy this draft manually.";
        }
      } catch {
        output.textContent += "\n\nClipboard permission was denied. Select and copy this draft manually.";
      }
    });
  }

  async function init() {
    const grid = $("bis-grid");
    try {
      const response = await fetch(REGISTRY_URL, { cache: "no-store", credentials: "same-origin" });
      if (!response.ok) throw new Error("Registry request failed with HTTP " + response.status + ".");
      const data = validateRegistry(await response.json());
      state.features = data.features.slice().sort((a,b) => a.name.localeCompare(b.name));
      renderMetrics();
      renderCategories();
      state.selectedId = state.features[0]?.id || null;
      $("bis-search").addEventListener("input", event => { state.query = event.target.value; renderCards(); });
      $("bis-collection").addEventListener("change", event => { state.collection = event.target.value; renderCards(); });
      $("bis-category").addEventListener("change", event => { state.category = event.target.value; renderCards(); });
      renderCards();
      if (state.selectedId) renderDetail(state.features.find(x => x.id === state.selectedId));
    } catch (error) {
      grid.replaceChildren();
      append(grid, "p", "The interface registry could not be loaded: " + error.message, "bis-empty");
      $("bis-count").textContent = "Registry unavailable";
      $("bis-detail").replaceChildren(node("h2", "Interface details unavailable"), node("p", "No interface capability is marked ready when the registry cannot be verified."));
    }
  }

  document.addEventListener("DOMContentLoaded", init, { once: true });
})();
