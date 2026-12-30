(function () {
  "use strict";
  const SCHEMA = "dreamco.markdown_requirement_sidecars.v1";
  const ROOT = "data/markdown-requirement-sidecars/";
  const byId = id => document.getElementById(id);
  function validRow(row) {
    return row && /^md-[0-9a-f]{64}$/.test(row.document_id)
      && row.sidecar === "documents/" + row.document_id + ".json"
      && typeof row.path === "string" && typeof row.requirement_count === "number"
      && typeof row.audit_state === "string"
      && /^[0-9a-f]{64}$/.test(row.sidecar_sha256);
  }
  async function load() {
    const status = byId("requirement-sidecar-status");
    const input = byId("requirement-sidecar-search");
    const list = byId("requirement-sidecar-results");
    if (!status || !input || !list) return;
    try {
      const response = await fetch(ROOT + "index.json", { cache: "no-cache" });
      if (!response.ok) throw new Error("unavailable");
      const data = await response.json();
      if (data.schema !== SCHEMA || data.scope !== "public_safe_metadata_only"
          || !/^(?:[0-9a-f]{40}|[0-9a-f]{64})$/.test(data.source_commit)
          || !Array.isArray(data.documents) || !data.documents.every(validRow)
          || data.projected_document_count !== data.documents.length)
        throw new Error("invalid projection");
      function render() {
        const query = input.value.trim().toLowerCase();
        const matches = data.documents.filter(row => !query || row.path.toLowerCase().includes(query));
        list.replaceChildren();
        matches.slice(0, 100).forEach(row => {
          const li = document.createElement("li");
          const anchor = document.createElement("a");
          anchor.href = ROOT + row.sidecar;
          anchor.textContent = row.path;
          const state = document.createElement("span");
          state.textContent = " — " + row.requirement_count + " candidate(s), " + row.audit_state.replaceAll("_", " ");
          li.append(anchor, state);
          list.append(li);
        });
        status.textContent = data.projected_document_count + "/" + data.tracked_markdown_count
          + " public-safe source sidecars available; " + data.withheld_document_count
          + " retained locally; source commit " + data.source_commit
          + ". " + matches.length + " matching documents (showing at most 100). Candidate status is not execution proof.";
      }
      input.addEventListener("input", render);
      render();
    } catch (_) {
      status.textContent = "Machine-readable sidecars unavailable or invalid for this published build. No coverage or readiness inferred.";
      list.replaceChildren();
    }
  }
  void load();
})();
