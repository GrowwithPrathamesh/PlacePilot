/**
 * Live search helper for list pages.
 * - waits for the user to pause typing (debounce)
 * - skips a request when the query did not change
 * - cancels the previous request (AbortController) and ignores any late response
 * The caller only repaints the results area, so the input keeps its text, focus and cursor.
 */
export function createLiveSearch({ elements, getParams, fetchResults, render, setBusy, onError, delay = 300 }) {
  let timer = null;
  let controller = null;
  let sequence = 0;
  let lastKey = null;

  async function run(force = false) {
    const key = JSON.stringify(getParams());
    if (!force && key === lastKey) return;
    lastKey = key;
    if (controller) controller.abort();
    controller = new AbortController();
    const mine = ++sequence;
    setBusy?.(true);
    try {
      const data = await fetchResults(getParams(), controller.signal);
      if (mine !== sequence) return;
      render(data);
    } catch (err) {
      if (err?.aborted || mine !== sequence) return;
      lastKey = null;
      onError?.(err);
    } finally {
      if (mine === sequence) setBusy?.(false);
    }
  }

  function schedule(immediate = false) {
    clearTimeout(timer);
    if (immediate) run();
    else timer = setTimeout(run, delay);
  }

  elements.forEach((el) => {
    const isText = el.tagName === "INPUT";
    el.addEventListener(isText ? "input" : "change", () => schedule(!isText));
    el.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        schedule(true);
      }
    });
  });

  return { run, setBaseline: () => { lastKey = JSON.stringify(getParams()); } };
}

export function setResultsBusy(container, busy) {
  if (!container) return;
  container.style.transition = "opacity .15s ease";
  container.style.opacity = busy ? "0.55" : "1";
  container.setAttribute("aria-busy", busy ? "true" : "false");
}
