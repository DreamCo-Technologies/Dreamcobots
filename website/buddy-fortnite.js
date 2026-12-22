(() => {
  "use strict";
  const STORAGE_KEY = "dreamco.buddy.fortnite.matches.v1";
  const $ = (id) => document.getElementById(id);
  const verseStarter = `using { /Fortnite.com/Devices }
using { /Verse.org/Simulation }
using { /UnrealEngine.com/Temporary/Diagnostics }

buddy_fortnite_device := class(creative_device):
    OnBegin<override>()<suspends>:void =
        Print("Buddy Fortnite test device is running.")
`;
  let pendingCoachPrompt = "";
  let pendingCreativePrompt = "";

  function readMatches() {
    try {
      const value = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(value) ? value.filter((item) =>
        item && typeof item.date === "string" &&
        typeof item.mode === "string" &&
        Number.isInteger(item.placement) && item.placement > 0 &&
        Number.isInteger(item.eliminations) && item.eliminations >= 0
      ) : [];
    } catch { return []; }
  }
  function writeMatches(matches) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(matches));
  }
  function setStatus(id, message) { $(id).textContent = message; }
  function safeText(value) { return String(value ?? "").replace(/[\r\n]+/g, " ").trim(); }
  function csvCell(value) { return '"' + String(value ?? "").replace(/"/g, '""') + '"'; }
  function download(name, content, type) {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = name; link.click();
    URL.revokeObjectURL(url);
  }
  async function copyText(value) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(value);
      return true;
    }
    const field = document.createElement("textarea");
    field.value = value; field.setAttribute("readonly", "");
    field.style.position = "fixed"; field.style.opacity = "0";
    document.body.appendChild(field); field.select();
    const ok = document.execCommand("copy"); field.remove();
    return ok;
  }
  function openBuddy(prompt) {
    const url = new URL("buddy.html", window.location.href);
    url.searchParams.set("prompt", prompt);
    window.open(url.href, "_blank", "noopener");
  }
  function renderMatches() {
    const matches = readMatches();
    $("stat-matches").textContent = String(matches.length);
    $("stat-wins").textContent = String(matches.filter((m) => m.placement === 1).length);
    $("stat-elims").textContent = String(matches.reduce((sum, m) => sum + m.eliminations, 0));
    $("stat-average").textContent = matches.length
      ? (matches.reduce((sum, m) => sum + m.placement, 0) / matches.length).toFixed(1)
      : "—";
    const body = $("match-rows");
    body.replaceChildren();
    if (!matches.length) {
      const row = body.insertRow(); const cell = row.insertCell();
      cell.colSpan = 6; cell.textContent = "No matches logged yet."; return;
    }
    matches.slice().reverse().forEach((match) => {
      const row = body.insertRow();
      [match.date, match.mode, match.placement, match.eliminations, match.island || "—", match.notes || "—"].forEach((value) => {
        row.insertCell().textContent = String(value);
      });
    });
  }

  $("coach-open").addEventListener("click", () => {
    const mode = $("coach-mode").value;
    const question = safeText($("coach-question").value);
    pendingCoachPrompt = `Act as my Fortnite coach. Mode: ${mode}. Help me improve using only the observations I provide. Do not claim live access to my match, screen, account, or telemetry. Ask focused follow-up questions if needed. My question: ${question || "Help me build a practice plan for this mode."}`;
    openBuddy(pendingCoachPrompt);
    setStatus("coach-status", "Buddy opened with your coaching prompt. Match data is not being read automatically.");
  });
  $("coach-copy").addEventListener("click", async () => {
    if (!pendingCoachPrompt) {
      pendingCoachPrompt = `Act as my Fortnite coach for ${$("coach-mode").value}. Ask me what happened in my match and help me improve without claiming live game access.`;
    }
    try { setStatus("coach-status", await copyText(pendingCoachPrompt) ? "Coaching prompt copied." : "Copy was blocked by this browser."); }
    catch { setStatus("coach-status", "Copy was blocked by this browser."); }
  });
  $("creative-prompt").addEventListener("click", () => {
    const idea = safeText($("island-name").value) || "Untitled Fortnite island";
    const loop = safeText($("island-loop").value) || "Propose a beginner-friendly gameplay loop.";
    pendingCreativePrompt = `Help me design a Fortnite Creative island. Working title: ${idea}. Gameplay loop: ${loop}. Return an island design brief, player loop, device list, playtest checklist, accessibility considerations, and Verse code only where supported by current Fortnite Verse APIs. Do not claim the code was compiled or published.`;
    openBuddy(pendingCreativePrompt);
    setStatus("creative-status", "Buddy opened with your island brief. The prompt does not publish or modify an island.");
  });
  $("verse-download").addEventListener("click", () => {
    download("buddy-fortnite-device.verse", verseStarter, "text/plain;charset=utf-8");
    setStatus("creative-status", "Downloaded a minimal Verse starter. Compile and test it in UEFN before use.");
  });
  $("match-date").value = new Date().toISOString().slice(0, 10);
  $("match-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const placement = Number($("match-placement").value);
    const eliminations = Number($("match-elims").value);
    if (!Number.isInteger(placement) || placement < 1 || placement > 100 ||
        !Number.isInteger(eliminations) || eliminations < 0 || eliminations > 100) {
      setStatus("match-status", "Enter a placement from 1–100 and eliminations from 0–100.");
      return;
    }
    const matches = readMatches();
    matches.push({
      date: $("match-date").value,
      mode: $("match-mode").value,
      placement,
      eliminations,
      island: safeText($("match-island").value),
      notes: safeText($("match-notes").value)
    });
    try {
      writeMatches(matches);
      $("match-form").reset();
      $("match-date").value = new Date().toISOString().slice(0, 10);
      $("match-elims").value = "0";
      renderMatches();
      setStatus("match-status", "Saved on this device only.");
    } catch {
      setStatus("match-status", "Could not save. Check browser storage availability.");
    }
  });
  $("export-csv").addEventListener("click", () => {
    const matches = readMatches();
    if (!matches.length) { setStatus("match-status", "There are no matches to export."); return; }
    const rows = [["date","mode","placement","eliminations","island","notes"], ...matches.map((m) =>
      [m.date,m.mode,m.placement,m.eliminations,m.island,m.notes])];
    download("buddy-fortnite-matches.csv", rows.map((r) => r.map(csvCell).join(",")).join("\r\n"), "text/csv;charset=utf-8");
    setStatus("match-status", "Exported the local match journal as CSV.");
  });
  $("clear-matches").addEventListener("click", () => {
    if (!window.confirm("Delete all match history saved in this browser? This cannot be undone.")) return;
    localStorage.removeItem(STORAGE_KEY); renderMatches();
    setStatus("match-status", "Local match history cleared.");
  });
  renderMatches();
})();