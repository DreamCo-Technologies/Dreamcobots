const CATALOG_URL = "data/dreamco-institute-academic-catalog.json";
const PROGRAMS_URL = "data/dreamco-institute-programs.json";
const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
let catalog;

function renderColleges() {
  $("#college-count").textContent = catalog.colleges.length;
  $("#division-count").textContent = catalog.division_crosswalk.domain_division_count;
  $("#college-grid").innerHTML = catalog.colleges.map((college) => {
    const count = catalog.division_crosswalk.academic_assignments.filter((row) => row.academic_college_id === college.id).length;
    return `<article class="college-card"><span class="college-code">${esc(college.code)} · ACADEMIC COLLEGE</span><h3>${esc(college.name)}</h3><p>${esc(college.mission)}</p><p class="dean">${esc(college.dean)}</p><p class="division-count">${count} domain academic homes · ${college.courses.length} catalog courses</p></article>`;
  }).join("");
  $("#college-filter").innerHTML = '<option value="all">All colleges</option>' + catalog.colleges.map((college) => `<option value="${esc(college.id)}">${esc(college.name)}</option>`).join("");
}

function renderCourses() {
  const collegeId = $("#college-filter").value;
  const query = $("#course-search").value.trim().toLowerCase();
  const courses = catalog.colleges.flatMap((college) => college.courses.map((course) => ({...course, college})))
    .filter((course) => (collegeId === "all" || course.college.id === collegeId))
    .filter((course) => `${course.code} ${course.title} ${course.college.name}`.toLowerCase().includes(query));
  $("#course-list").innerHTML = courses.length ? courses.map((course) => `<article class="course-card"><div class="course-meta"><span>${esc(course.code)}</span><span>${course.credits} CREDITS · LEVEL ${course.level}</span></div><h3>${esc(course.title)}</h3><p>${esc(course.college.name)}</p><p><strong>Laboratory practicum:</strong> ${esc(course.practicum)}</p><ul>${course.outcomes.map((outcome) => `<li>${esc(outcome)}</li>`).join("")}</ul></article>`).join("") : "<p>No courses match that search.</p>";
}

function renderTranscript(transcript) {
  if (!transcript || transcript.schema !== "dreamco.institute.transcript.v1") throw new Error("This file is not a DreamCo Institute transcript.");
  const summary = transcript.summary || {};
  const rows = Array.isArray(transcript.academic_record) ? transcript.academic_record : [];
  $("#transcript-view").innerHTML = `<div class="transcript-head"><div><h3>${esc(transcript.institution)}</h3><p>${esc(transcript.candidate_id)} · ${esc(transcript.college?.name)}</p></div><div class="status-line">${summary.graduated ? "INTERNAL CREDENTIAL CONFERRED" : "ACADEMIC RECORD IN PROGRESS"}</div></div><div class="transcript-stats"><div class="transcript-stat"><strong>${esc(summary.credits_earned ?? 0)} / ${esc(summary.credits_required ?? 0)}</strong><span>Credits earned</span></div><div class="transcript-stat"><strong>${esc(summary.cumulative_gpa ?? "—")}</strong><span>Cumulative GPA</span></div><div class="transcript-stat"><strong>${esc(summary.academic_standing ?? "—")}</strong><span>Academic standing</span></div><div class="transcript-stat"><strong>${transcript.capstone?.passed ? "Passed" : "Pending"}</strong><span>Thesis defense</span></div></div><table class="transcript-table"><thead><tr><th>Course</th><th>Credits</th><th>Grade</th><th>Practicum</th><th>Holdout</th></tr></thead><tbody>${rows.map((row) => `<tr><td>${esc(row.course_code)} · ${esc(row.course_title)}</td><td>${esc(row.credits_earned)}/${esc(row.credits_attempted)}</td><td>${esc(row.letter_grade)}</td><td>${row.practicum_passed ? "Passed" : "Not passed"}</td><td>${row.independent_holdout_passed ? "Passed" : "Not passed"}</td></tr>`).join("")}</tbody></table><p class="credential-note">Registrar checksum: ${esc(transcript.registrar_seal_sha256 || "not supplied")}. This portal displays the checksum but does not cryptographically authenticate the issuer. ${esc(transcript.accreditation_disclaimer || "")}</p>`;
}

const PROGRESS_KEY = "dreamco.institute.progress.v1";
let programData;

function readProgress() {
  try {
    const saved = JSON.parse(localStorage.getItem(PROGRESS_KEY));
    return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
  } catch {
    return {};
  }
}

function saveProgress(progress) {
  try {
    localStorage.setItem(PROGRESS_KEY, JSON.stringify(progress));
    return true;
  } catch {
    return false;
  }
}

// A person's progress and an agent's progress in the same program are kept apart.
const progressId = () => `${$("#learner-type").value}:${$("#program-select").value}`;
const finishedStages = () => {
  const stages = readProgress()[progressId()];
  return Array.isArray(stages) ? stages : [];
};

function renderProgramList() {
  const query = $("#program-search").value.trim().toLowerCase();
  const chosen = $("#program-select").value || new URLSearchParams(location.search).get("program");
  const matches = programData.programs.filter((row) => [row.name, row.college, row.track, row.mission, ...row.focus_areas].join(" ").toLowerCase().includes(query));
  $("#program-select").innerHTML = catalog.colleges.map((college) => {
    const rows = matches.filter((row) => row.college_id === college.id);
    return rows.length ? `<optgroup label="${esc(college.name)}">${rows.map((row) => `<option value="${esc(row.id)}">${esc(row.name)} (${esc(row.track)})</option>`).join("")}</optgroup>` : "";
  }).join("");
  if (matches.some((row) => row.id === chosen)) $("#program-select").value = chosen;
  $("#program-count").textContent = matches.length ? `${matches.length} of ${programData.programs.length} programs` : "No programs match that search.";
  renderProgram();
}

function updateProgress() {
  const row = programData.programs.find((item) => item.id === $("#program-select").value);
  const done = finishedStages().length;
  $("#program-progress").value = done;
  $("#program-progress-text").textContent = `${done} of ${row.semesters.length} stages checked off`;
}

function renderProgram() {
  const row = programData.programs.find((item) => item.id === $("#program-select").value);
  if (!row) {
    $("#program-view").innerHTML = "<p>Try a different search to see a program.</p>";
    return;
  }
  const learner = programData.learners.find((item) => item.id === $("#learner-type").value);
  const done = finishedStages();
  $("#program-view").innerHTML = `<p class="overline">${esc(row.college)} · ${esc(row.track)}</p><h3>${esc(row.name)}</h3><p>${esc(row.mission)}</p><p><strong>Made for:</strong> ${esc(row.for.join(", "))}</p><p><strong>Core courses:</strong> ${esc(row.courses.join(", "))}</p><p class="how"><strong>${esc(learner.label)}:</strong> ${esc(learner.how)} <strong>Proof to keep:</strong> ${esc(learner.proof)}</p><label for="program-progress" id="program-progress-text"></label><progress id="program-progress" max="${row.semesters.length}" value="0"></progress><ol class="stage-list">${row.semesters.map((stage) => `<li class="stage"><label><input type="checkbox" value="${esc(stage.stage)}"${done.includes(stage.stage) ? " checked" : ""}>${esc(stage.stage)} · ${esc(stage.title)}</label><p><strong>Learn:</strong> ${esc(stage.learn)}</p><p><strong>Do:</strong> ${esc(stage.do)}</p></li>`).join("")}</ol><button type="button" id="program-download">Download this study plan</button>`;
  updateProgress();
}

function setupPrograms() {
  $("#learner-type").innerHTML = programData.learners.map((item) => `<option value="${esc(item.id)}">${esc(item.label)}</option>`).join("");
  $("#program-note").textContent = `${programData.truth_boundary} Checkmarks are your own record and stay in this browser.`;
  renderProgramList();
  $("#learner-type").addEventListener("change", renderProgram);
  $("#program-select").addEventListener("change", renderProgram);
  $("#program-search").addEventListener("input", renderProgramList);
  $("#program-view").addEventListener("change", (event) => {
    if (event.target.type !== "checkbox") return;
    const progress = readProgress();
    progress[progressId()] = [...$("#program-view").querySelectorAll("input:checked")].map((box) => box.value);
    if (saveProgress(progress)) updateProgress();
    else $("#program-progress-text").textContent = "This browser is not letting the page save your progress.";
  });
  $("#program-view").addEventListener("click", (event) => {
    if (event.target.id !== "program-download") return;
    const row = programData.programs.find((item) => item.id === $("#program-select").value);
    const learner = programData.learners.find((item) => item.id === $("#learner-type").value);
    const url = URL.createObjectURL(new Blob([JSON.stringify({ learner, program: row, self_checked_stages: finishedStages(), truth_boundary: programData.truth_boundary }, null, 2)], { type: "application/json" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: `${row.id}-study-plan.json` });
    link.click();
    URL.revokeObjectURL(url);
  });
}

async function loadPrograms() {
  try {
    const response = await fetch(PROGRAMS_URL);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    programData = await response.json();
    if (programData.schema !== "dreamco.institute.programs.v1") throw new Error("unsupported program file");
    setupPrograms();
  } catch (error) {
    $("#program-view").textContent = `Programs could not be loaded: ${error.message}`;
  }
}

async function init() {
  try {
    const response = await fetch(CATALOG_URL);
    if (!response.ok) throw new Error(`Academic catalog request failed: HTTP ${response.status}`);
    catalog = await response.json();
    if (catalog.schema !== "dreamco.institute.academic_catalog.v1") throw new Error("Unsupported academic catalog schema.");
    renderColleges();
    renderCourses();
    $("#college-filter").addEventListener("change", renderCourses);
    $("#course-search").addEventListener("input", renderCourses);
    await loadPrograms();
  } catch (error) {
    $("#college-grid").textContent = error.message;
    $("#transcript-status").textContent = "Academic catalog unavailable.";
  }
  $("#transcript-file").addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const transcript = JSON.parse(await file.text());
      renderTranscript(transcript);
      $("#transcript-status").textContent = `Loaded ${file.name}. Display only; issuer authenticity is not established by this page.`;
    } catch (error) {
      $("#transcript-status").textContent = `Transcript not loaded: ${error.message}`;
    }
  });
}
init();
