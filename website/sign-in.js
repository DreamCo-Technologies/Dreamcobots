(() => {
  const safeReturnTo = (value) => {
    if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) return null;
    try {
      const target = new URL(value, location.origin);
      if (target.origin !== location.origin || target.pathname === "/sign-in.html" || target.pathname.startsWith("/api/")) return null;
      return `${target.pathname}${target.search}${target.hash}`;
    } catch {
      return null;
    }
  };

  const status = new URLSearchParams(location.search).get("status");
  if (status === "success") {
    try {
      const target = safeReturnTo(sessionStorage.getItem("buddy.returnTo"));
      sessionStorage.removeItem("buddy.returnTo");
      if (target) {
        location.replace(target);
        return;
      }
    } catch {
      // Authentication is still successful if session storage is unavailable.
    }
  }

  const message = document.getElementById("auth-status");
  const buttons = [...document.querySelectorAll('[id$="-login"]')];
  if (status === "success") {
    message.textContent = "You are signed in. Buddy received only the profile identity needed for this session.";
  }
  if (status === "failed") {
    message.textContent = "Sign-in was not completed. No Buddy session was created.";
  }

  fetch("/api/auth/providers", { cache: "no-store" })
    .then((response) => response.ok ? response.json() : Promise.reject())
    .then(({ providers }) => {
      providers.forEach((provider) => {
        const button = document.getElementById(`${provider.provider}-login`);
        if (!button) return;
        if (provider.configured) {
          button.href = `/api/auth/${provider.provider}/start`;
        } else {
          button.setAttribute("aria-disabled", "true");
          button.href = "#setup";
          button.classList.add("disabled");
        }
      });
      message.textContent = providers.every((provider) => provider.configured)
        ? "Google and Apple sign-in are ready on this backend."
        : "One or more providers still need backend configuration. The setup links below explain what to add.";
    })
    .catch(() => {
      buttons.forEach((button) => {
        button.setAttribute("aria-disabled", "true");
        button.href = "#setup";
        button.classList.add("disabled");
      });
      message.textContent = "No Buddy authentication backend is connected to this Pages preview.";
    });
})();
