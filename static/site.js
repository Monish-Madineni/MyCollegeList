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
    icon.querySelector("path").setAttribute("d", dark
      ? "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z"
      : "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2");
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
  let selected = -1;

  function clearSuggestions() {
    clearTimeout(timer);
    pending?.abort();
    selected = -1;
    input.removeAttribute("aria-activedescendant");
    input.setAttribute("aria-expanded", "false");
    list.replaceChildren();
    list.hidden = true;
    status.textContent = "";
  }

  input.addEventListener("input", () => {
    clearSuggestions();
    const query = input.value.trim();
    if (query.length < 2) return;

    timer = setTimeout(async () => {
      status.textContent = "Searching…";
      const request = new AbortController();
      pending = request;
      try {
        const response = await fetch("/college_suggestions?" + new URLSearchParams({q: query}), {
          signal: request.signal
        });
        if (!response.ok) throw new Error();
        const {results} = await response.json();
        if (request.signal.aborted) return;

        for (const result of results) {
          const item = document.createElement("li");
          item.id = "option-" + list.children.length;
          item.setAttribute("role", "option");
          item.setAttribute("aria-selected", "false");
          const code = document.createElement("strong");
          code.textContent = result.inst_code;
          item.append(code, result.inst_name);
          item.dataset.url = result.url;
          item.addEventListener("mousedown", e => e.preventDefault());
          item.addEventListener("click", () => location.assign(result.url));
          list.append(item);
        }
        list.hidden = results.length === 0;
        input.setAttribute("aria-expanded", String(!list.hidden));
        status.textContent = results.length ? "" : "No match. Try a name or college code.";
      } catch (error) {
        if (!request.signal.aborted) status.textContent = "Suggestions unavailable. You can still submit your search.";
      }
    }, 175);
  });

  lookup.addEventListener("keydown", (event) => {
    const options = [...list.children];
    if (event.target === input && options.length && ["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const down = event.key === "ArrowDown";
      selected = selected < 0 ? (down ? 0 : options.length - 1)
        : (selected + (down ? 1 : -1) + options.length) % options.length;
      options.forEach((option, i) => option.setAttribute("aria-selected", String(i === selected)));
      input.setAttribute("aria-activedescendant", options[selected].id);
      options[selected].scrollIntoView({block: "nearest"});
    } else if (event.target === input && event.key === "Enter" && selected >= 0) {
      event.preventDefault();
      location.assign(options[selected].dataset.url);
    } else if (event.key === "Escape") {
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
  const search = branchPicker.querySelector("[data-branch-search]");
  branchPicker.querySelector("[data-clear]").onclick = () => {
    branchPicker.querySelectorAll(":checked").forEach(box => box.checked = false);
    search.value = "";
    search.dispatchEvent(new Event("input"));
    branchPicker.dispatchEvent(new Event("change"));
    search.focus();
  };
  branchPicker.closest("form").addEventListener("submit", event => {
    if (!branchPicker.querySelector(":checked")) {
      event.preventDefault();
      branchPicker.open = true;
      search.setCustomValidity("Choose at least one branch.");
      search.reportValidity();
    }
  });
  branchPicker.addEventListener("change", () => {
    search.setCustomValidity("");
    const selected = [...branchPicker.querySelectorAll("input:checked")];
    const summary = branchPicker.querySelector("[data-branch-summary]");
    summary.textContent = selected.length ? selected.map((item) => item.value).join(", ") : "Select a branch";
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


function filterItems(input, items, container) {
  if (!input) return;
  input.addEventListener("input", () => {
    const term = input.value.trim().toLowerCase();
    items.forEach(item => {
      const text = item.querySelector("summary") || item;
      item.hidden = !text.textContent.toLowerCase().includes(term);
    });
    container.querySelector("[data-none]").hidden = [...items].some(item => !item.hidden);
  });
}
filterItems(document.querySelector("[data-branch-search]"), document.querySelectorAll(".branch-options label"), branchPicker);
filterItems(document.querySelector("[data-course-search]"), document.querySelectorAll(".course"), document.querySelector(".college-cutoffs"));

document.querySelectorAll("[data-remove]").forEach(button => {
  button.onclick = () => confirm(button.getAttribute("aria-label") + " from this list?");
});
document.querySelectorAll(".discussion-form textarea, .inline-reply-form textarea, #question-title").forEach(field => {
  field.oninput = () => field.setCustomValidity(field.value.trim() ? "" : "Enter some text first.");
});

const toggle = document.querySelector(".filters-toggle");
if (toggle) {
  toggle.hidden = false;
  toggle.onclick = () => {
    const expanded = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.textContent = expanded ? "Hide filters" : "Edit filters";
  };
}

const tray = document.querySelector('[data-tray]');
const comparison = document.querySelector('[data-comparison]');
let picks = [];
try { picks = JSON.parse(sessionStorage.getItem('compare') || '[]'); } catch {}
if (comparison) picks = new FormData(comparison).getAll('codes').filter(Boolean);
function syncPicks() {
  try { sessionStorage.setItem('compare', JSON.stringify(picks)); } catch {}
  const params = new URLSearchParams();
  picks.forEach(code => params.append('codes',code));
  tray.href = '/compare?' + params;
  tray.textContent = picks.length ? 'Compare ('+picks.length+')' : 'Compare';
  const context = new URLSearchParams(location.search);
  for (const field of ['phase','caste','gender','branch']) {
    if (context.has(field)) params.set(field,context.get(field));
  }
  if (context.getAll('courses').length === 1) params.set('branch',context.get('courses'));
  const shortcut = document.querySelector('[data-shortcut]');
  shortcut.parentElement.hidden = !!comparison || !picks.length;
  shortcut.href = '/compare?' + params;
  shortcut.textContent = 'View comparison (' + picks.length + '/4)';
  document.querySelectorAll('[data-pick]').forEach(button => {
    const selected = picks.includes(button.dataset.pick);
    button.setAttribute('aria-pressed',String(selected));
    if (button.nextElementSibling?.matches('.open-comparison')) button.nextElementSibling.remove();
    if (selected) {
      const open = shortcut.cloneNode(true);
      open.removeAttribute('data-shortcut');
      open.className = 'open-comparison';
      button.after(open);
    }
    button.textContent = selected ? 'Remove comparison' : 'Compare';
    button.onclick = () => {
      if (selected) picks = picks.filter(x=>x!==button.dataset.pick);
      else if (picks.length < 4) picks.push(button.dataset.pick);
      else return alert('Remove one college before adding another.');
      syncPicks();
    };
  });
}
window.addEventListener('pageshow', () => {
  try { picks = JSON.parse(sessionStorage.getItem('compare') || '[]'); } catch {}
  syncPicks();
});
syncPicks();
