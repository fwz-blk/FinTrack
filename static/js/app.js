(() => {
  const transactionDialog = document.getElementById("transaction-dialog");
  const transactionForm = transactionDialog?.querySelector("form");
  const themeVersionKey = "fintrack-theme-version";
  try {
    if (localStorage.getItem(themeVersionKey) !== "metallic-chic-v2") {
      localStorage.setItem(themeVersionKey, "metallic-chic-v2");
      document.documentElement.classList.remove("dark-mode");
    }
  } catch {
    // The workspace must still work when browser storage is blocked.
  }

  ["budgets", "goals", "bills"].forEach((resource) => {
    const cards = document.querySelectorAll(`[data-api-resource="${resource}"]`);
    if (!cards.length) return;
    fetch(`/api/v1/${resource}`, { headers: { Accept: "application/json" } })
      .then((response) => response.ok ? response.json() : null)
      .then((payload) => {
        if (!payload || !Array.isArray(payload.data)) return;
        const byId = new Map(payload.data.map((item) => [String(item.id), item]));
        cards.forEach((card) => {
          const item = byId.get(card.dataset.resourceId);
          const name = card.querySelector("[data-resource-name]");
          if (item && name && item.name) name.firstChild.textContent = item.name;
        });
      })
      .catch((error) => console.error(`${resource} API request failed`, error));
  });

  transactionForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = transactionForm.querySelector("button[type='submit']");
    if (submit.disabled) return;
    const error = transactionForm.querySelector("[data-transaction-error]");
    const originalLabel = submit.textContent;
    const body = new FormData(transactionForm);
    submit.disabled = true;
    submit.textContent = "Saving…";
    error.classList.add("hidden");
    try {
      const response = await fetch(transactionForm.action, {
        method: "POST",
        headers: { Accept: "application/json" },
        body,
      });
      if (response.status === 201) {
        window.location.reload();
        return;
      }
      if (response.redirected) {
        error.textContent = "Your session expired. Sign in again before saving.";
      } else if (response.status === 413) {
        error.textContent = "The receipt is too large. Choose a smaller file.";
      } else if (response.headers.get("Content-Type")?.includes("application/json")) {
        const payload = await response.json();
        error.textContent = payload.error || "Could not save the transaction.";
      } else {
        error.textContent = "Could not save the transaction. Refresh the page if your session expired.";
      }
    } catch {
      error.textContent = "Could not reach FinTrack. Check your connection and try again.";
    }
    error.classList.remove("hidden");
    submit.disabled = false;
    submit.textContent = originalLabel;
  });

  document.addEventListener("click", (event) => {
    const menuToggle = event.target.closest("[data-menu-toggle]");
    if (menuToggle) {
      const sidebar = document.getElementById("app-sidebar");
      const open = sidebar && sidebar.classList.toggle("open");
      menuToggle.setAttribute("aria-expanded", String(Boolean(open)));
    }
    const profileToggle = event.target.closest("[data-profile-toggle]");
    if (profileToggle) {
      const target = document.getElementById("profile-menu");
      target.classList.toggle("hidden");
      profileToggle.setAttribute("aria-expanded", String(!target.classList.contains("hidden")));
    }
    if (!event.target.closest(".menu-wrap")) {
      document.querySelectorAll(".popover").forEach((item) => item.classList.add("hidden"));
    }
    if (event.target.closest("[data-open-modal]") && transactionDialog && !transactionDialog.open) {
      transactionDialog.showModal();
    }
    if (event.target.closest("[data-close-modal]")) transactionDialog?.close();
    if (transactionDialog && event.target === transactionDialog) {
      const bounds = transactionDialog.getBoundingClientRect();
      if (event.clientX < bounds.left || event.clientX > bounds.right ||
          event.clientY < bounds.top || event.clientY > bounds.bottom) {
        transactionDialog.close();
      }
    }
    const toggle = event.target.closest("[data-toggle]");
    if (toggle) toggle.classList.toggle("on");
    const settingsTab = event.target.closest("[data-settings-tab]");
    if (settingsTab) {
      const tab = settingsTab.dataset.settingsTab;
      document.querySelectorAll("[data-settings-tab]").forEach((item) => item.classList.toggle("active", item === settingsTab));
      document.querySelectorAll("[data-settings-panel]").forEach((panel) => panel.classList.toggle("hidden", panel.dataset.settingsPanel !== tab));
      history.replaceState(null, "", `${window.location.pathname}?tab=${tab}`);
    }
    if (event.target.matches("[data-loading]")) return;
    const transactionType = event.target.closest("[data-transaction-type]");
    if (transactionType) {
      const form = transactionType.form;
      const typeInput = form.elements.transaction_type;
      const selectedType = transactionType.dataset.transactionType;
      if (typeInput) typeInput.value = selectedType;
      form.querySelectorAll("[data-transaction-type]").forEach((button) => {
        const isSelected = button.dataset.transactionType === selectedType;
        button.classList.toggle("selected", isSelected);
        button.setAttribute("aria-pressed", String(isSelected));
        button.classList.toggle("income", isSelected && selectedType === "income");
        button.classList.toggle("expense", isSelected && selectedType === "expense");
      });
    }
  });

  document.querySelectorAll("[data-goal-transaction]").forEach((select) => {
    select.addEventListener("change", () => {
      const { date, amount } = select.selectedOptions[0].dataset;
      const fields = select.form.elements;
      if (!date) {
        fields.amount.removeAttribute("max");
        return;
      }
      fields.date.value = date;
      fields.amount.max = amount;
      if (!fields.amount.value) fields.amount.value = amount;
    });
  });

  document.querySelectorAll("form").forEach((form) => {
    if (form === transactionForm) return;
    form.addEventListener("submit", (event) => {
      let valid = true;
      form.querySelectorAll("[required]").forEach((field) => {
        const error = field.parentElement.querySelector(".field-error");
        if (!field.value && field.type !== "checkbox") {
          valid = false;
          field.setAttribute("aria-invalid", "true");
          if (error) error.textContent = "This field is required.";
        } else {
          field.removeAttribute("aria-invalid");
          if (error) error.textContent = "";
        }
      });
      if (!valid) event.preventDefault();
      else {
        const submit = form.querySelector("button[type='submit']");
        if (submit) {
          submit.disabled = true;
          submit.dataset.originalText = submit.textContent;
          submit.textContent = "Saving…";
        }
      }
    });
  });
})();
