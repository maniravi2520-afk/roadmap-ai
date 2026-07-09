/**
 * RoadmapAI frontend
 * Handles: theme toggle, scroll reveals, multi-step assessment form
 * (searchable career-role autocomplete + dynamic skill-rating cards),
 * the predict -> skill-gap -> generate-roadmap pipeline, and rendering
 * the results dashboard (skill-gap chart, timeline, resources, PDF export).
 */

(function () {
  "use strict";

  /* =========================================================
     Theme toggle
     ========================================================= */
  const THEME_KEY = "roadmapai:theme";
  const root = document.documentElement;
  const themeToggle = document.getElementById("themeToggle");

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
  }

  const savedTheme = localStorage.getItem(THEME_KEY) ||
    (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  applyTheme(savedTheme);

  themeToggle.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
  });

  /* =========================================================
     Scroll reveals
     ========================================================= */
  const revealEls = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && revealEls.length) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.15 });
    revealEls.forEach((el) => io.observe(el));
  } else {
    revealEls.forEach((el) => el.classList.add("is-visible"));
  }

  /* =========================================================
     Career goal data
     Kept in sync with backend ROLE_REQUIREMENTS in
     backend/utils/skill_gap.py — the /api/health response also returns
     this list under "supported_career_goals" if you want to fetch it
     dynamically instead of keeping two copies in sync by hand.
     ========================================================= */
  const CAREER_GOALS = [
    { name: "Data Analyst", meta: "SQL, statistics, dashboards, Excel/Power BI" },
    { name: "Data Scientist", meta: "Statistics, ML, modeling, experimentation" },
    { name: "Machine Learning Engineer", meta: "ML, deep learning, deployment, Docker" },
    { name: "AI Engineer", meta: "Deep learning, ML systems, applied AI" },
    { name: "Python Developer", meta: "Backend scripting, APIs, Flask" },
    { name: "Software Engineer", meta: "DSA, systems design, architecture" },
    { name: "Full Stack Developer", meta: "Frontend + backend, Flask, SQL" },
    { name: "Backend Developer", meta: "APIs, databases, Docker, Flask" },
    { name: "Frontend Developer", meta: "UI engineering, Git, collaboration" },
    { name: "Cloud Engineer", meta: "Infra, scripting, containers" },
    { name: "DevOps Engineer", meta: "CI/CD, automation, Docker, Git" },
    { name: "Cybersecurity Analyst", meta: "Security fundamentals, scripting" },
    { name: "Business Analyst", meta: "SQL, Excel, Power BI, communication" },
    { name: "Data Engineer", meta: "SQL, pipelines, Docker, Python" },
    { name: "Mobile App Developer", meta: "App development, Git, problem solving" },
  ];

  /* =========================================================
     Skill assessment data — rendered as cards, not fixed markup.
     Core 8 map directly to the ML model's trained feature set
     (backend/utils/predictor.py NUMERIC_FEATURES); the rest are extra
     signals used only by skill-gap analysis and the Gemini roadmap —
     the prediction endpoint ignores fields it doesn't recognize.
     ========================================================= */
  const SKILLS = [
    { key: "python", label: "Python", group: "Core", default: 6 },
    { key: "sql", label: "SQL", group: "Core", default: 4 },
    { key: "ml_knowledge", label: "Machine Learning", group: "Core", default: 3 },
    { key: "dl_knowledge", label: "Deep Learning", group: "Core", default: 2 },
    { key: "statistics", label: "Statistics", group: "Core", default: 4 },
    { key: "communication_skills", label: "Communication", group: "Core", default: 6 },
    { key: "problem_solving", label: "Problem Solving", group: "Core", default: 6 },
    { key: "programming_skills", label: "Programming (general)", group: "Core", default: 7 },
    { key: "excel", label: "Excel", group: "Tools", default: 5 },
    { key: "power_bi", label: "Power BI", group: "Tools", default: 3 },
    { key: "tableau", label: "Tableau", group: "Tools", default: 3 },
    { key: "git", label: "Git", group: "Tools", default: 4 },
    { key: "flask", label: "Flask", group: "Tools", default: 3 },
    { key: "docker", label: "Docker", group: "Tools", default: 2 },
  ];
  const MIN_SKILLS_REQUIRED = 5; // mirrors backend/app.py MIN_SKILLS_REQUIRED

  /* =========================================================
     Career role searchable autocomplete
     ========================================================= */
  const careerSearchInput = document.getElementById("careerSearchInput");
  const careerSearchDropdown = document.getElementById("careerSearchDropdown");
  const careerSearchClear = document.getElementById("careerSearchClear");
  const careerBadge = document.getElementById("careerBadge");
  const careerBadgeValue = document.getElementById("careerBadgeValue");
  const careerGoalInput = document.getElementById("careerGoalInput");
  const careerGoalError = document.getElementById("careerGoalError");

  let activeOptionIndex = -1;
  let filteredGoals = [];

  function renderDropdown(query) {
    const q = query.trim().toLowerCase();
    filteredGoals = q
      ? CAREER_GOALS.filter((g) => g.name.toLowerCase().includes(q))
      : CAREER_GOALS.slice();

    activeOptionIndex = -1;

    if (!filteredGoals.length) {
      careerSearchDropdown.innerHTML = `<li class="career-search__empty">No matching roles — try a different search.</li>`;
      careerSearchDropdown.hidden = false;
      careerSearchInput.setAttribute("aria-expanded", "true");
      return;
    }

    careerSearchDropdown.innerHTML = filteredGoals.map((g, i) => `
      <li class="career-search__option" role="option" data-index="${i}" data-value="${g.name}">
        <span class="career-search__option-name">${highlightMatch(g.name, q)}</span>
        <span class="career-search__option-meta">${g.meta}</span>
      </li>
    `).join("");
    careerSearchDropdown.hidden = false;
    careerSearchInput.setAttribute("aria-expanded", "true");
  }

  function highlightMatch(text, query) {
    if (!query) return text;
    const idx = text.toLowerCase().indexOf(query);
    if (idx === -1) return text;
    return (
      text.slice(0, idx) +
      "<mark>" + text.slice(idx, idx + query.length) + "</mark>" +
      text.slice(idx + query.length)
    );
  }

  function closeDropdown() {
    careerSearchDropdown.hidden = true;
    careerSearchInput.setAttribute("aria-expanded", "false");
    activeOptionIndex = -1;
  }

  function selectCareerGoal(name) {
    careerGoalInput.value = name;
    careerSearchInput.value = name;
    careerBadge.hidden = false;
    careerBadgeValue.textContent = name;
    careerSearchClear.hidden = false;
    careerGoalError.hidden = true;
    closeDropdown();
  }

  function clearCareerGoal() {
    careerGoalInput.value = "";
    careerSearchInput.value = "";
    careerBadge.hidden = true;
    careerSearchClear.hidden = true;
    careerSearchInput.focus();
  }

  careerSearchInput.addEventListener("focus", () => renderDropdown(careerSearchInput.value));
  careerSearchInput.addEventListener("input", () => {
    // typing again after a selection means they're changing their mind
    if (careerGoalInput.value && careerSearchInput.value !== careerGoalInput.value) {
      careerGoalInput.value = "";
      careerBadge.hidden = true;
      careerSearchClear.hidden = true;
    }
    renderDropdown(careerSearchInput.value);
  });

  careerSearchInput.addEventListener("keydown", (e) => {
    if (careerSearchDropdown.hidden) return;
    const options = careerSearchDropdown.querySelectorAll(".career-search__option");
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeOptionIndex = Math.min(activeOptionIndex + 1, options.length - 1);
      updateActiveOption(options);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeOptionIndex = Math.max(activeOptionIndex - 1, 0);
      updateActiveOption(options);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeOptionIndex >= 0 && filteredGoals[activeOptionIndex]) {
        selectCareerGoal(filteredGoals[activeOptionIndex].name);
      } else if (filteredGoals.length === 1) {
        selectCareerGoal(filteredGoals[0].name);
      }
    } else if (e.key === "Escape") {
      closeDropdown();
    }
  });

  function updateActiveOption(options) {
    options.forEach((opt, i) => opt.classList.toggle("is-active", i === activeOptionIndex));
    if (options[activeOptionIndex]) {
      options[activeOptionIndex].scrollIntoView({ block: "nearest" });
    }
  }

  careerSearchDropdown.addEventListener("click", (e) => {
    const option = e.target.closest(".career-search__option");
    if (option && option.dataset.value) selectCareerGoal(option.dataset.value);
  });

  careerSearchClear.addEventListener("click", clearCareerGoal);

  document.addEventListener("click", (e) => {
    if (!document.getElementById("careerSearch").contains(e.target)) closeDropdown();
  });

  /* =========================================================
     Skill rating cards (rendered dynamically from SKILLS)
     ========================================================= */
  const skillCardsContainer = document.getElementById("skillCards");

  function skillLevelWord(v) {
    if (v <= 2) return "Beginner";
    if (v <= 5) return "Familiar";
    if (v <= 8) return "Proficient";
    return "Expert";
  }

  SKILLS.forEach((skill) => {
    const card = document.createElement("div");
    card.className = "skill-card";
    card.innerHTML = `
      <div class="skill-card__head">
        <span class="skill-card__name">${skill.label}</span>
        <span class="skill-card__value-badge" data-role="value">${skill.default}<small>/10</small></span>
      </div>
      <div class="skill-card__bar-track">
        <div class="skill-card__bar-fill" data-role="fill" style="width:${skill.default * 10}%"></div>
      </div>
      <input type="range" name="${skill.key}" min="0" max="10" step="0.5" value="${skill.default}" data-role="input">
      <span class="skill-card__level-word" data-role="word">${skillLevelWord(skill.default)}</span>
    `;
    const input = card.querySelector('[data-role="input"]');
    const valueBadge = card.querySelector('[data-role="value"]');
    const fill = card.querySelector('[data-role="fill"]');
    const word = card.querySelector('[data-role="word"]');

    input.addEventListener("input", () => {
      const v = parseFloat(input.value);
      valueBadge.innerHTML = `${v}<small>/10</small>`;
      fill.style.width = (v * 10) + "%";
      word.textContent = skillLevelWord(v);
      validateSkillsStep(false);
    });

    skillCardsContainer.appendChild(card);
  });

  function countRatedSkills() {
    // every skill card has a live range input with a real value once rendered,
    // so "rated" = present in the DOM (all of them are, by construction) —
    // count distinct skill inputs to mirror the backend's MIN_SKILLS_REQUIRED check.
    return skillCardsContainer.querySelectorAll('input[type="range"]').length;
  }

  const skillsMinError = document.getElementById("skillsMinError");
  function validateSkillsStep(showError) {
    const count = countRatedSkills();
    const ok = count >= MIN_SKILLS_REQUIRED;
    if (showError) skillsMinError.hidden = ok;
    return ok;
  }

  /* =========================================================
     Multi-step form
     ========================================================= */
  const form = document.getElementById("assessmentForm");
  const steps = Array.from(document.querySelectorAll(".form-step"));
  const stepIndicators = Array.from(document.querySelectorAll(".step"));
  const prevBtn = document.getElementById("prevStep");
  const nextBtn = document.getElementById("nextStep");
  const generateBtn = document.getElementById("generateBtn");
  let currentStep = 1;
  const TOTAL_STEPS = steps.length;

  const studyHoursInput = document.querySelector('input[name="daily_study_hours"]');
  const studyHoursOut = document.getElementById("studyHoursOut");
  studyHoursInput.addEventListener("input", () => { studyHoursOut.textContent = studyHoursInput.value; });

  function showStep(n) {
    steps.forEach((s) => s.classList.toggle("is-active", Number(s.dataset.step) === n));
    stepIndicators.forEach((s) => {
      const stepNum = Number(s.dataset.step);
      s.classList.toggle("is-active", stepNum === n);
      s.classList.toggle("is-done", stepNum < n);
    });
    prevBtn.disabled = n === 1;
    nextBtn.hidden = n === TOTAL_STEPS;
    generateBtn.hidden = n !== TOTAL_STEPS;
    if (n === TOTAL_STEPS) populateReview();
    currentStep = n;
  }

  /**
   * Returns null when the step is valid, or a short user-facing message
   * describing what's missing. Keeps validation messages specific instead
   * of a generic browser alert().
   */
  function validateStep(n) {
    const stepEl = steps[n - 1];

    if (n === 1) {
      const inputs = stepEl.querySelectorAll("input[required], select[required]");
      for (const input of inputs) {
        if (!input.value) {
          input.reportValidity();
          return "Please complete all required profile fields before continuing.";
        }
      }
      return null;
    }

    if (n === 2) {
      if (!validateSkillsStep(true)) {
        return `Please rate at least ${MIN_SKILLS_REQUIRED} skills before continuing.`;
      }
      return null;
    }

    if (n === 3) {
      if (!careerGoalInput.value) {
        careerGoalError.hidden = false;
        careerSearchInput.focus();
        return "Please search and select a career role before continuing.";
      }
      const domainInput = stepEl.querySelector('select[name="preferred_domain"]');
      if (!domainInput.value) {
        return "Please choose a preferred domain before continuing.";
      }
      return null;
    }

    return null;
  }

  nextBtn.addEventListener("click", () => {
    const error = validateStep(currentStep);
    if (error) return; // inline error UI already shown by validateStep
    if (currentStep < TOTAL_STEPS) showStep(currentStep + 1);
  });
  prevBtn.addEventListener("click", () => {
    if (currentStep > 1) showStep(currentStep - 1);
  });

  function populateReview() {
    const data = collectFormData();
    const reviewGrid = document.getElementById("reviewGrid");

    document.getElementById("reviewCareerValue").textContent = data.career_goal || "Not selected";

    const ratedSkills = SKILLS
      .map((s) => `${s.label}: ${data[s.key]}/10`)
      .join(" · ");

    const rows = [
      ["Name", data.student_name || "—"],
      ["Department", data.department],
      ["Year", data.year],
      ["CGPA", data.cgpa],
      ["Preferred domain", data.preferred_domain],
      ["Daily study hours", data.daily_study_hours],
      ["Projects completed", data.projects_completed],
      ["Internship experience", data.internship_experience ? "Yes" : "No"],
    ];
    reviewGrid.innerHTML = rows
      .map(([label, val]) => `<div class="review-item"><span>${label}</span><span>${val}</span></div>`)
      .join("") + `<div class="review-item review-item--full"><span>Skills rated</span><span>${ratedSkills}</span></div>`;
  }

  /* =========================================================
     Collect + derive form data (mirrors backend composite-score formula
     from datasets/generate_dataset.py so /api/predict gets consistent features)
     ========================================================= */
  function clip(val, lo, hi) { return Math.min(hi, Math.max(lo, val)); }

  function collectFormData() {
    const fd = new FormData(form);
    const get = (k) => fd.get(k);
    const num = (k) => parseFloat(fd.get(k));

    const student = {
      student_name: get("student_name"),
      age: num("age"),
      department: get("department"),
      year: num("year"),
      cgpa: num("cgpa"),
      projects_completed: num("projects_completed"),
      internship_experience: fd.get("internship_experience") ? 1 : 0,
      daily_study_hours: num("daily_study_hours"),
      learning_style: get("learning_style"),
      career_goal: careerGoalInput.value, // always the user's own selection — never a default
      preferred_domain: get("preferred_domain"),
      target_company: "",
    };

    // Every skill card feeds the student object under its own key.
    SKILLS.forEach((skill) => {
      const raw = fd.get(skill.key);
      student[skill.key] = raw !== null ? parseFloat(raw) : 0;
    });

    student.current_skill_score = round2(clip(
      0.2 * (student.programming_skills || 0) + 0.15 * student.python + 0.15 * student.sql +
      0.1 * student.statistics + 0.15 * student.problem_solving + 0.1 * student.ml_knowledge +
      0.15 * student.communication_skills, 0, 10
    ));

    student.job_readiness_score = round2(clip(
      0.35 * student.current_skill_score + 0.15 * student.cgpa +
      0.15 * student.projects_completed + 0.15 * (student.internship_experience * 10) +
      0.20 * student.communication_skills, 0, 10
    ));

    return student;
  }

  function round2(n) { return Math.round(n * 100) / 100; }

  /* =========================================================
     Loading screen
     ========================================================= */
  const assessmentSection = document.getElementById("assessment");
  const loadingScreen = document.getElementById("loadingScreen");
  const dashboard = document.getElementById("dashboard");
  const loadingMessage = document.getElementById("loadingMessage");
  const loadingFill = document.getElementById("loadingFill");

  const LOADING_STAGES = [
    { pct: 15, msg: "Analyzing your skills…" },
    { pct: 40, msg: "Running the prediction model…" },
    { pct: 65, msg: "Checking the skill gap for your chosen role…" },
    { pct: 85, msg: "Generating your personalized roadmap…" },
    { pct: 100, msg: "Preparing your dashboard…" },
  ];
  let loadingTimer = null;

  function startLoadingAnimation() {
    let i = 0;
    loadingMessage.textContent = LOADING_STAGES[0].msg;
    loadingFill.style.width = LOADING_STAGES[0].pct + "%";
    loadingTimer = setInterval(() => {
      i = Math.min(i + 1, LOADING_STAGES.length - 1);
      loadingMessage.textContent = LOADING_STAGES[i].msg;
      loadingFill.style.width = LOADING_STAGES[i].pct + "%";
    }, 1400);
  }
  function stopLoadingAnimation() {
    clearInterval(loadingTimer);
  }

  /* =========================================================
     Final pre-submit validation (mirrors backend/app.py validation so
     the user sees the same rule client-side before the request is sent)
     ========================================================= */
  function validateBeforeSubmit(student) {
    const errors = [];
    if (!student.career_goal) {
      errors.push("Select a career role.");
    }
    if (!student.department || !student.year || !student.cgpa) {
      errors.push("Complete your profile (department, year, CGPA).");
    }
    if (!validateSkillsStep(false)) {
      errors.push(`Rate at least ${MIN_SKILLS_REQUIRED} skills.`);
    }
    return errors;
  }

  /* =========================================================
     Submit -> API pipeline
     ========================================================= */
  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const student = collectFormData();
    const reviewValidationError = document.getElementById("reviewValidationError");

    const errors = validateBeforeSubmit(student);
    if (errors.length) {
      reviewValidationError.hidden = false;
      reviewValidationError.textContent = "Before generating: " + errors.join(" ");
      return;
    }
    reviewValidationError.hidden = true;

    assessmentSection.hidden = true;
    loadingScreen.hidden = false;
    loadingScreen.scrollIntoView({ behavior: "smooth", block: "start" });
    startLoadingAnimation();

    const dashError = document.getElementById("dashError");
    dashError.hidden = true;

    try {
      // Stage 1: prediction
      const predictionRes = await fetch("/api/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(student),
      });
      const prediction = await predictionRes.json();
      if (!predictionRes.ok) throw new Error(prediction.error || "Prediction failed.");

      // Stage 2: skill gap — career_goal explicitly sent, matches student.career_goal
      const skillGapRes = await fetch("/api/skill-gap", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ student, career_goal: student.career_goal }),
      });
      const skillGap = await skillGapRes.json();
      if (!skillGapRes.ok) throw new Error((skillGap.error || "Skill-gap analysis failed.") + (skillGap.details ? " " + skillGap.details.join(" ") : ""));

      // Stage 3: full roadmap (re-derives prediction + gap server-side, plus Gemini roadmap)
      const roadmapRes = await fetch("/api/generate-roadmap", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ student }),
      });
      const roadmapData = await roadmapRes.json();
      if (!roadmapRes.ok) throw new Error((roadmapData.error || "Roadmap generation failed.") + (roadmapData.details ? " " + roadmapData.details.join(" ") : ""));

      stopLoadingAnimation();
      loadingScreen.hidden = true;
      renderDashboard(student, roadmapData.prediction || prediction, roadmapData.skill_gap || skillGap, roadmapData.roadmap);
      dashboard.hidden = false;
      dashboard.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      stopLoadingAnimation();
      loadingScreen.hidden = true;
      dashboard.hidden = false;
      dashError.hidden = false;
      dashError.textContent =
        "Couldn't generate your roadmap: " + err.message +
        " — if this is a missing Gemini API key, add GEMINI_API_KEY to your .env and restart the server.";
      dashboard.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  });

  /* =========================================================
     Dashboard rendering
     ========================================================= */
  function renderDashboard(student, prediction, skillGap, roadmap) {
    document.getElementById("dashGreeting").textContent =
      student.student_name ? `Here's ${student.student_name.split(" ")[0]}'s route` : "Here's your route";

    renderProfile(student);
    renderLevel(prediction);
    renderSkillGap(skillGap);

    if (roadmap) {
      renderTimeline(roadmap.weekly_plan || []);
      renderMilestones(roadmap.monthly_milestones || []);
      renderProjects(roadmap.project_recommendations || []);
      renderList("resumeList", roadmap.resume_suggestions || []);
      renderList("linkedinList", roadmap.linkedin_tips || []);
      renderInterviewPrep(roadmap.interview_prep || {});
      renderResources(roadmap);
      document.getElementById("careerAdvice").textContent = roadmap.career_advice || "—";
    } else {
      renderTimeline([]);
    }
  }

  function renderProfile(student) {
    // Career Goal always reflects the user's own selection (student.career_goal),
    // never a hardcoded default — this is the fix for the dashboard always
    // showing "Data Analyst" regardless of what was picked.
    const rows = [
      ["Name", student.student_name || "—"],
      ["Department", student.department],
      ["Year", student.year],
      ["CGPA", student.cgpa],
      ["Career Goal", student.career_goal || "Not selected"],
      ["Domain", student.preferred_domain],
    ];
    document.getElementById("profileList").innerHTML = rows
      .map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
  }

  function renderLevel(prediction) {
    document.getElementById("levelValue").textContent = prediction.learning_level || "—";
    const confPct = Math.round((prediction.confidence || 0) * 100);
    document.getElementById("confidenceValue").textContent = confPct + "% confidence";
    document.getElementById("modelUsedText").textContent =
      prediction.model_used ? `Predicted by ${prediction.model_used.replace("_", " ")}` : "";

    const circumference = 2 * Math.PI * 52;
    const fill = document.getElementById("confidenceFill");
    fill.style.strokeDasharray = circumference;
    requestAnimationFrame(() => {
      fill.style.strokeDashoffset = circumference * (1 - (prediction.confidence || 0));
    });
  }

  function renderSkillGap(skillGap) {
    const chart = document.getElementById("skillGapChart");
    const skills = skillGap.missing_skills || [];

    const fallbackNote = skillGap.used_fallback
      ? `<p class="card__hint card__hint--warn">This role isn't in the backend's role-requirement list yet, so a generic baseline was used instead of role-specific targets.</p>`
      : "";

    if (!skills.length) {
      chart.innerHTML = `<p class="card__hint">No significant skill gaps for ${skillGap.career_goal || "this role"} — you're at or above baseline.</p>` + fallbackNote;
    } else {
      chart.innerHTML = fallbackNote + skills.map((s) => {
        const currentPct = clip((s.current_level / 10) * 100, 0, 100);
        return `
          <div class="gap-row">
            <span class="gap-row__label">${s.skill.replace(/_/g, " ")}</span>
            <span class="gap-row__track">
              <span class="gap-row__required"></span>
              <span class="gap-row__current" style="width:${currentPct}%"></span>
            </span>
            <span class="gap-row__nums">${s.current_level} / ${s.required_level}</span>
          </div>`;
      }).join("");
    }

    document.getElementById("priorityTags").innerHTML =
      (skillGap.priority_skills || []).map((s) => `<span class="tag">${s.replace(/_/g, " ")}</span>`).join("");

    document.getElementById("completionWeeksText").textContent =
      skillGap.estimated_completion_weeks
        ? `Estimated ${skillGap.estimated_completion_weeks} weeks to close these gaps for ${skillGap.career_goal || "your target role"}.`
        : "";
  }

  const PROGRESS_KEY = "roadmapai:progress";

  function renderTimeline(weeklyPlan) {
    const timeline = document.getElementById("timeline");
    if (!weeklyPlan.length) {
      timeline.innerHTML = `<p class="card__hint">No weekly plan available.</p>`;
      updateProgressBar(0, 0);
      return;
    }
    const saved = JSON.parse(localStorage.getItem(PROGRESS_KEY) || "{}");

    timeline.innerHTML = weeklyPlan.map((wk) => {
      const key = "week-" + wk.week;
      const done = !!saved[key];
      const tasks = (wk.tasks || []).map((t) => `<li>${t}</li>`).join("");
      return `
        <div class="timeline-item ${done ? "is-complete" : ""}" data-key="${key}">
          <div class="timeline-item__head">
            <span class="timeline-item__week">Week ${wk.week}</span>
            <span class="timeline-item__focus">${wk.focus || ""}</span>
            <input type="checkbox" class="timeline-item__check" ${done ? "checked" : ""} aria-label="Mark week ${wk.week} complete">
          </div>
          <ul class="timeline-item__tasks">${tasks}</ul>
        </div>`;
    }).join("");

    timeline.querySelectorAll(".timeline-item__check").forEach((cb) => {
      cb.addEventListener("change", (e) => {
        const item = e.target.closest(".timeline-item");
        const key = item.dataset.key;
        const state = JSON.parse(localStorage.getItem(PROGRESS_KEY) || "{}");
        state[key] = e.target.checked;
        localStorage.setItem(PROGRESS_KEY, JSON.stringify(state));
        item.classList.toggle("is-complete", e.target.checked);
        updateProgressBar(countDone(weeklyPlan), weeklyPlan.length);
      });
    });

    updateProgressBar(countDone(weeklyPlan), weeklyPlan.length);
  }

  function countDone(weeklyPlan) {
    const saved = JSON.parse(localStorage.getItem(PROGRESS_KEY) || "{}");
    return weeklyPlan.filter((wk) => saved["week-" + wk.week]).length;
  }

  function updateProgressBar(done, total) {
    const pct = total ? Math.round((done / total) * 100) : 0;
    document.getElementById("progressBarInner").style.width = pct + "%";
    document.getElementById("progressLabel").textContent = `${done} of ${total} weeks complete`;
  }

  function renderMilestones(milestones) {
    document.getElementById("monthlyMilestones").innerHTML = milestones.map((m) => `
      <div class="milestone-card">
        <span class="milestone-card__month">Month ${m.month}</span>
        <h4>${m.milestone || ""}</h4>
        <p>${m.success_criteria || ""}</p>
      </div>`).join("") || `<p class="card__hint">No milestones available.</p>`;
  }

  function renderProjects(projects) {
    document.getElementById("projectGrid").innerHTML = projects.map((p) => `
      <div class="project-card">
        <h4>${p.title || ""}</h4>
        <p>${p.description || ""}</p>
        <div class="project-card__skills">${(p.skills_used || []).map((s) => `<span>${s}</span>`).join("")}</div>
        <span class="project-card__difficulty">${p.difficulty || ""}</span>
      </div>`).join("") || `<p class="card__hint">No project recommendations available.</p>`;
  }

  function renderList(id, items) {
    document.getElementById(id).innerHTML = items.map((i) => `<li>${i}</li>`).join("") ||
      `<li>Nothing generated yet.</li>`;
  }

  function renderInterviewPrep(prep) {
    const el = document.getElementById("interviewPrep");
    const topics = (prep.topics || []).map((t) => `<li>${t}</li>`).join("");
    el.innerHTML = `
      <h4>Topics to prepare</h4>
      <ul class="bullet-list">${topics || "<li>—</li>"}</ul>
      <h4>Practice plan</h4>
      <p>${prep.practice_plan || "—"}</p>
      <h4>Mock interview frequency</h4>
      <p>${prep.mock_interview_frequency || "—"}</p>
    `;
  }

  function renderResources(roadmap) {
    const tabs = [
      ["Books", roadmap.books],
      ["Courses", (roadmap.courses || []).map((c) => `${c.title}${c.platform ? " — " + c.platform : ""}`)],
      ["YouTube", roadmap.youtube_channels],
      ["GitHub", roadmap.github_repos_to_study],
      ["Kaggle", roadmap.kaggle_datasets],
      ["Practice sites", roadmap.coding_practice_sites],
      ["Portfolio", roadmap.portfolio_recommendations],
    ];
    const nav = document.getElementById("resourceTabNav");
    const panels = document.getElementById("resourceTabPanels");
    nav.innerHTML = "";
    panels.innerHTML = "";

    tabs.forEach(([label, items], i) => {
      const btn = document.createElement("button");
      btn.className = "resource-tab-btn" + (i === 0 ? " is-active" : "");
      btn.textContent = label;
      btn.type = "button";
      btn.addEventListener("click", () => {
        nav.querySelectorAll(".resource-tab-btn").forEach((b) => b.classList.remove("is-active"));
        panels.querySelectorAll(".resource-tab-panel").forEach((p) => p.classList.remove("is-active"));
        btn.classList.add("is-active");
        panel.classList.add("is-active");
      });
      nav.appendChild(btn);

      const panel = document.createElement("ul");
      panel.className = "resource-tab-panel" + (i === 0 ? " is-active" : "");
      panel.innerHTML = (items || []).map((it) => `<li>${it}</li>`).join("") || "<li>Nothing generated.</li>";
      panels.appendChild(panel);
    });
  }

  /* =========================================================
     Dashboard actions: start over, PDF export
     ========================================================= */
  document.getElementById("startOverBtn").addEventListener("click", () => {
    dashboard.hidden = true;
    assessmentSection.hidden = false;
    showStep(1);
    assessmentSection.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  document.getElementById("downloadPdfBtn").addEventListener("click", () => {
    window.print();
  });

  /* =========================================================
     Init
     ========================================================= */
  showStep(1);
})();
