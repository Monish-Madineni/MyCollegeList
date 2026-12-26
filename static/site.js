document.querySelectorAll("[data-delete-list]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Delete this list and all its preferences?")) event.preventDefault();
  });
});

const accountMenu = document.querySelector(".account-menu");
if (accountMenu) {
  document.addEventListener("click", (event) => {
    if (!accountMenu.contains(event.target)) accountMenu.open = false;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && accountMenu.open) {
      accountMenu.open = false;
      accountMenu.querySelector("summary").focus();
    }
  });
}

const themeToggle = document.querySelector("[data-theme-toggle]");

if (themeToggle) {
  const root = document.documentElement;
  const icon = themeToggle.querySelector(".theme-icon");
  const label = themeToggle.querySelector(".theme-label");

  function updateThemeToggle() {
    const dark = root.dataset.theme === "dark";
    themeToggle.setAttribute("aria-pressed", String(dark));
    icon.textContent = dark ? "☾" : "☀";
    label.textContent = dark ? "Dark" : "Light";
  }

  updateThemeToggle();
  themeToggle.hidden = false;
  themeToggle.addEventListener("click", () => {
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    updateThemeToggle();
    try {
      localStorage.setItem("mcl-theme", theme);
    } catch {}
  });
}

const lookup = document.querySelector("[data-lookup]");

if (lookup) {
  const input = lookup.querySelector("input");
  const list = lookup.querySelector(".suggestions");
  const status = lookup.querySelector("[data-lookup-status]");
  let timer;
  let pending;

  function clearSuggestions() {
    clearTimeout(timer);
    pending?.abort();
    list.replaceChildren();
    list.hidden = true;
    status.textContent = "";
  }

  input.addEventListener("input", () => {
    clearSuggestions();
    const query = input.value.trim();
    if (query.length < 2) return;

    timer = setTimeout(async () => {
      const request = new AbortController();
      pending = request;
      try {
        const response = await fetch("/college_suggestions?" + new URLSearchParams({q: query}), {
          signal: request.signal
        });
        if (!response.ok) return;
        const {results} = await response.json();
        if (request.signal.aborted) return;

        for (const result of results) {
          const item = document.createElement("li");
          const link = document.createElement("a");
          link.href = result.url;
          link.textContent = result.inst_code + " · " + result.inst_name;
          item.append(link);
          list.append(item);
        }
        list.hidden = results.length === 0;
        status.textContent = results.length
          ? results.length + " suggestions. Press Tab to review them."
          : "No college suggestions.";
      } catch (error) {
        if (!request.signal.aborted) status.textContent = "Suggestions unavailable. You can still submit your search.";
      }
    }, 175);
  });

  lookup.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && (!list.hidden || pending)) {
      event.preventDefault();
      clearSuggestions();
      input.focus();
    }
  });

  document.addEventListener("click", (event) => {
    if (!lookup.contains(event.target)) clearSuggestions();
  });

  lookup.addEventListener("focusout", (event) => {
    if (!lookup.contains(event.relatedTarget)) clearSuggestions();
  });
}

const branchPicker = document.querySelector("[data-branches]");
if (branchPicker) {
  branchPicker.addEventListener("change", () => {
    const selected = [...branchPicker.querySelectorAll("input:checked")];
    const summary = branchPicker.querySelector("[data-branch-summary]");
    summary.textContent = selected.length ? selected.map((item) => item.value).join(", ") : "CSE (default)";
  });
}

const filters = document.querySelector("[data-filters]");
if (filters?.elements.lower_rank) {
  const {lower_rank: lower, upper_rank: upper} = filters.elements;
  function validateRange() {
    upper.setCustomValidity("");
    if (upper.value && Number(upper.value) < Number(lower.value)) {
      upper.setCustomValidity("Enter an ending rank at least as high as the starting rank.");
    }
  }
  lower.addEventListener("input", validateRange);
  upper.addEventListener("input", validateRange);
  validateRange();
}
