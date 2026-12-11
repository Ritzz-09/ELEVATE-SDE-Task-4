const routes = new Map();
let notFoundHandler = null;

export function registerRoute(path, handler) {
  routes.set(normalizePath(path), handler);
}

export function setNotFoundHandler(handler) {
  notFoundHandler = handler;
}

export function normalizePath(path) {
  if (!path || path === "/") return "/";
  return path.replace(/\/+$/, "") || "/";
}

function splitTarget(pathWithQuery) {
  const qIndex = pathWithQuery.indexOf("?");
  if (qIndex === -1) {
    return { pathname: normalizePath(pathWithQuery), search: "" };
  }
  return {
    pathname: normalizePath(pathWithQuery.slice(0, qIndex)),
    search: pathWithQuery.slice(qIndex)
  };
}

export function navigate(pathWithQuery, { replace = false } = {}) {
  const { pathname, search } = splitTarget(pathWithQuery);
  const nextUrl = `${pathname}${search}`;
  const currentUrl = `${normalizePath(window.location.pathname)}${window.location.search}`;

  if (nextUrl !== currentUrl) {
    if (replace) {
      window.history.replaceState({}, "", nextUrl);
    } else {
      window.history.pushState({}, "", nextUrl);
    }
  }
  renderCurrentRoute();
}

export function renderCurrentRoute() {
  const path = normalizePath(window.location.pathname);
  const handler = routes.get(path);
  if (handler) {
    handler(path);
  } else if (notFoundHandler) {
    notFoundHandler(path);
  }
  window.scrollTo(0, 0);
}

export function startRouter() {
  window.addEventListener("popstate", () => {
    renderCurrentRoute();
  });

  document.addEventListener("click", (event) => {
    const anchor = event.target.closest("a[data-link]");
    if (!anchor) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const href = anchor.getAttribute("href");
    if (href) {
      navigate(href);
    }
  });

  renderCurrentRoute();
}
