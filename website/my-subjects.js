const STORAGE_NAMESPACE = "dreamco.my-subjects.v1";
const LIBRARY_SCHEMA = "dreamco.custom_subject_library.v1";
const MAX_CATEGORIES = 500;
const MAX_IMPORT_BYTES = 1_000_000;
const CATALOG_URLS = [
  "data/category-system-registry.json",
  "data/additional-taxonomy-system-registry.json",
  "data/task-taxonomy-system-registry.json",
];

export function normalizeCategory(input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("Each category must be an object.");
  const name = String(input.name ?? "").trim();
  const description = String(input.description ?? "").trim();
  if (name.length < 2 || name.length > 120) throw new Error("Category names must be 2–120 characters.");
  if (description.length < 10 || description.length > 2000) throw new Error("Write an explanation between 10 and 2,000 characters.");
  const lines = (value) => String(value ?? "").split(/\r?\n/).map((item) => item.trim()).filter(Boolean);
  const subcategories = Array.isArray(input.subcategories) ? input.subcategories.map(String).map((x) => x.trim()).filter(Boolean) : lines(input.subcategories);
  if (subcategories.length > 100 || subcategories.some((x) => x.length > 160)) throw new Error("Use no more than 100 subcategories, each 160 characters or fewer.");
  const slug = String(input.id ?? name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""));
  if (!/^[a-z0-9][a-z0-9-]{1,119}$/.test(slug)) throw new Error("Category ID must use lowercase letters, numbers, and hyphens.");
  const note = (key) => String(input[key] ?? "").trim().slice(0, 2000);
  return {
    id: slug,
    name,
    description,
    subcategories,
    human: note("human"),
    ai: note("ai"),
    robot: note("robot"),
    together: note("together"),
    updatedAt: String(input.updatedAt ?? new Date().toISOString()),
  };
}

export function validateLibrary(input) {
  if (!input || typeof input !== "object" || Array.isArray(input) || input.schema !== LIBRARY_SCHEMA || input.version !== 1 || !Array.isArray(input.categories)) {
    throw new Error("This is not a supported DreamCo custom subject library export.");
  }
  if (input.categories.length > MAX_CATEGORIES) throw new Error("A library can contain at most 500 custom subjects.");
  const categories = input.categories.map(normalizeCategory);
  const ids = categories.map((item) => item.id);
  if (new Set(ids).size !== ids.length) throw new Error("Category IDs must be unique.");
  return { schema: LIBRARY_SCHEMA, version: 1, categories };
}

export function buildLibraryExport(categories) {
  return validateLibrary({ schema: LIBRARY_SCHEMA, version: 1, categories });
}

function readSavedLibrary() {
  try {
    const raw = localStorage.getItem(STORAGE_NAMESPACE);
    if (!raw) return [];
    return validateLibrary(JSON.parse(raw)).categories;
  } catch (error) {
    setStatus("Saved custom library could not be read: " + error.message, true);
    return [];
  }
}

let customCategories = typeof localStorage === "undefined" ? [] : readSavedLibrary();
let catalogCategories = [];

function setStatus(message, isError = false) {
  const node = document.getElementById("subjects-status");
  if (!node) return;
  node.textContent = message;
  node.classList.toggle("error", isError);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function renderCatalog() {
  const query = document.getElementById("catalog-search").value.trim().toLowerCase();
  const rows = catalogCategories.filter((item) => [item.name, item.description, item.group, item.id].join(" ").toLowerCase().includes(query));
  document.getElementById("catalog-list").innerHTML = rows.slice(0, 1000).map((item) =>
    '<article class="subject-item"><h3>' + escapeHtml(item.name) + '</h3><div class="subject-meta">' + escapeHtml(item.group || "DreamCo catalog") + " · " + escapeHtml(item.id) + '</div><p>' + escapeHtml(item.description || "Open this subject in the canonical source catalog for its full definition.") + '</p></article>',
  ).join("") || '<p class="subjects-note">No matching categories found.</p>';
}

function renderCustom() {
  const root = document.getElementById("custom-list");
  root.replaceChildren();
  if (!customCategories.length) {
    const empty = document.createElement("p");
    empty.className = "subjects-note";
    empty.textContent = "You have not created any custom subjects yet.";
    root.append(empty);
    return;
  }
  for (const category of customCategories) {
    const card = document.createElement("article");
    card.className = "subject-item";
    const heading = document.createElement("h3");
    heading.textContent = category.name;
    const description = document.createElement("p");
    description.textContent = category.description;
    const meta = document.createElement("div");
    meta.className = "subject-meta";
    meta.textContent = category.subcategories.length + " subcategories · " + category.id;
    const chips = document.createElement("div");
    for (const item of category.subcategories) {
      const chip = document.createElement("span");
      chip.className = "subject-chip";
      chip.textContent = item;
      chips.append(chip);
    }
    const actions = document.createElement("div");
    actions.className = "subject-actions";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.textContent = "Edit";
    edit.addEventListener("click", () => populateForm(category));
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "Delete";
    remove.addEventListener("click", () => {
      if (!window.confirm("Delete this custom subject from this browser? Export a backup first if you need one.")) return;
      customCategories = customCategories.filter((item) => item.id !== category.id);
      persistAndRender();
    });
    actions.append(edit, remove);
    card.append(heading, meta, description, chips, actions);
    root.append(card);
  }
}

function persistAndRender() {
  try {
    localStorage.setItem(STORAGE_NAMESPACE, JSON.stringify(buildLibraryExport(customCategories)));
    renderCustom();
    setStatus("Saved " + customCategories.length + " custom subjects in this browser. Export a JSON backup to move them into another device or repository.");
  } catch (error) {
    setStatus("Could not save the custom library: " + error.message, true);
  }
}

function populateForm(category) {
  document.getElementById("subject-id").value = category.id;
  document.getElementById("subject-name").value = category.name;
  document.getElementById("subject-description").value = category.description;
  document.getElementById("subject-subcategories").value = category.subcategories.join("\n");
  document.getElementById("subject-human").value = category.human;
  document.getElementById("subject-ai").value = category.ai;
  document.getElementById("subject-robot").value = category.robot;
  document.getElementById("subject-together").value = category.together;
  document.getElementById("subject-name").focus();
}

function clearForm() {
  document.getElementById("subject-form").reset();
  document.getElementById("subject-id").value = "";
}

async function loadCatalog() {
  const responses = await Promise.all(CATALOG_URLS.map((url) => fetch(url, { cache: "no-store" })));
  const failed = responses.find((response) => !response.ok);
  if (failed) throw new Error("Category catalog request failed with HTTP " + failed.status + ".");
  const payloads = await Promise.all(responses.map((response) => response.json()));
  const rows = [];
  for (const payload of payloads) {
    for (const item of payload.systems || []) {
      rows.push({
        id: String(item.id ?? item.category_id ?? "unknown"),
        name: String(item.category ?? item.name ?? item.title ?? item.id ?? "Unnamed category"),
        description: String(item.mission ?? item.description ?? item.scope ?? ""),
        group: String(item.group ?? "DreamCo category"),
      });
    }
  }
  const unique = new Map(rows.map((item) => [item.id + "::" + item.name, item]));
  catalogCategories = [...unique.values()].sort((a, b) => a.name.localeCompare(b.name));
  renderCatalog();
  setStatus("Loaded " + catalogCategories.length.toLocaleString() + " existing DreamCo category records. Custom edits are saved separately from canonical source catalogs.");
}

function exportLibrary() {
  const data = JSON.stringify(buildLibraryExport(customCategories), null, 2);
  const blob = new Blob([data], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "dreamco-custom-subject-library.json";
  anchor.click();
  URL.revokeObjectURL(url);
}

async function importLibrary(file) {
  if (!file) return;
  if (file.size > MAX_IMPORT_BYTES) throw new Error("Import file exceeds the 1 MB safety limit.");
  const parsed = validateLibrary(JSON.parse(await file.text()));
  const merged = new Map(customCategories.map((item) => [item.id, item]));
  for (const item of parsed.categories) merged.set(item.id, item);
  if (merged.size > MAX_CATEGORIES) throw new Error("Import would exceed the 500-subject limit.");
  customCategories = [...merged.values()];
  persistAndRender();
}

function init() {
  const form = document.getElementById("subject-form");
  if (!form) return;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    try {
      const existingId = document.getElementById("subject-id").value;
      const name = document.getElementById("subject-name").value;
      const id = existingId || name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      const category = normalizeCategory({
        id,
        name,
        description: document.getElementById("subject-description").value,
        subcategories: document.getElementById("subject-subcategories").value,
        human: document.getElementById("subject-human").value,
        ai: document.getElementById("subject-ai").value,
        robot: document.getElementById("subject-robot").value,
        together: document.getElementById("subject-together").value,
      });
      const duplicate = customCategories.some((item) => item.id === category.id && item.id !== existingId);
      if (duplicate) throw new Error("A custom subject with that ID already exists.");
      if (!existingId && customCategories.length >= MAX_CATEGORIES) throw new Error("The custom library has reached its 500-subject limit.");
      customCategories = existingId
        ? customCategories.map((item) => item.id === existingId ? category : item)
        : [...customCategories, category];
      persistAndRender();
      clearForm();
    } catch (error) {
      setStatus(error.message, true);
    }
  });
  document.getElementById("reset-form").addEventListener("click", clearForm);
  document.getElementById("catalog-search").addEventListener("input", renderCatalog);
  document.getElementById("export-library").addEventListener("click", exportLibrary);
  document.getElementById("import-library").addEventListener("click", () => document.getElementById("import-file").click());
  document.getElementById("import-file").addEventListener("change", async (event) => {
    try {
      await importLibrary(event.target.files?.[0]);
    } catch (error) {
      setStatus("Import failed: " + error.message, true);
    } finally {
      event.target.value = "";
    }
  });
  renderCustom();
  loadCatalog().catch((error) => setStatus("The custom editor is available, but the existing catalog could not be loaded: " + error.message, true));
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
}

export { LIBRARY_SCHEMA, MAX_CATEGORIES, STORAGE_NAMESPACE };
