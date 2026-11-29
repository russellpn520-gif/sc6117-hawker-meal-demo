export default function ({parentElement, data, setTriggerValue}) {
  const nav = parentElement.querySelector(".meal-dock");
  const coach = parentElement.querySelector(".meal-coach-entry");
  const buttons = Array.from(nav.querySelectorAll("button"));
  const active = Math.max(0, buttons.findIndex(button => button.dataset.page === data.active));
  // Streamlit can render fresh data into the same DOM without unmounting it.
  // Replace gesture handlers, observers and any unfinished restore on every render.
  nav.releaseNavigation?.();
  const events = new AbortController();
  const viewport = window.visualViewport;
  if (viewport) {
    const sizeSheet = () => document.documentElement.style.setProperty("--coach-visible-height", viewport.height + "px");
    sizeSheet();
    viewport.addEventListener("resize", sizeSheet, {signal: events.signal});
  }
  const listen = (name, handler) => nav.addEventListener(name, handler, {signal: events.signal});
  const clamp = slot => Math.min(buttons.length - 1, Math.max(0, slot));

  // Cloud, embedded and standalone views reserve different amounts of header space.
  const main = nav.closest(".stMain");
  // Only this browser tab owns these positions. Keep practice and personal views separate.
  let history = main?.mealNavigation;
  if (main && (!history || history.practice !== data.practice)) {
    history = main.mealNavigation = {practice: data.practice, positions: {}, pending: null};
  }
  const destinationMarker = {diary: ".meal-rhythm", training: ".st-key-training_calendar, .st-key-body_measurements"};
  if (main && history.pending === data.active) {
    const deadline = performance.now() + 2500;
    const restore = () => {
      if (events.signal.aborted || history.pending !== data.active) return;
      const marker = destinationMarker[data.active];
      const rendered = !marker || main.querySelector(marker);
      const idle = main.closest(".stApp")?.dataset.testScriptState === "notRunning";
      const offset = history.positions[data.active] || 0;
      const hasRoom = main.scrollHeight - main.clientHeight >= offset - 1;
      if ((rendered && idle && hasRoom) || performance.now() >= deadline) {
        main.scrollTop = offset;
        history.pending = null;
      } else {
        requestAnimationFrame(restore);
      }
    };
    requestAnimationFrame(restore);
    const cancelRestore = () => { history.pending = null; };
    for (const name of ["pointerdown", "wheel", "keydown"]) {
      main.addEventListener(name, cancelRestore, {once: true, passive: true, signal: events.signal});
    }
  }
  // Streamlit mounts dialogs outside .stApp. Match the app’s selected scheme,
  // including a user override that differs from the device preference.
  const app = main?.closest(".stApp");
  const syncScheme = () => document.documentElement.style.setProperty("--meal-dialog-scheme", getComputedStyle(app).colorScheme);
  const schemeObserver = new MutationObserver(syncScheme);
  if (app) {
    syncScheme();
    schemeObserver.observe(app, {attributes: true, attributeFilter: ["class", "style"]});
  }
  const header = document.querySelector(".stAppHeader");
  const dock = nav.closest(".st-key-phone_dock");
  const syncFog = () => {
    if (!main || !dock) return;
    const stickyTop = main.getBoundingClientRect().top + parseFloat(getComputedStyle(dock).top);
    const stuck = main.scrollTop > 0 && dock.getBoundingClientRect().top <= stickyTop + 1;
    if (dock.dataset.stuck !== String(stuck)) dock.dataset.stuck = String(stuck);
  };
  main?.addEventListener("scroll", syncFog, {passive: true, signal: events.signal});
  const syncHeader = () => {
    if (main && header) {
      const overlap = Math.max(0, header.getBoundingClientRect().bottom - main.getBoundingClientRect().top);
      main.style.setProperty("--meal-header-overlap", overlap + "px");
    }
    syncFog();
  };
  const headerSize = new ResizeObserver(syncHeader);
  if (header) headerSize.observe(header);
  if (main) headerSize.observe(main);
  syncHeader();

  nav.setAttribute("aria-label", data.navLabel);
  buttons.forEach((button, i) => {
    button.querySelector(".dock-label").textContent = data.labels[i];
    if (i === active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  coach.querySelector(".dock-label").textContent = data.labels[3];
  coach.addEventListener("click", () => setTriggerValue("navigate", "coach"), {signal: events.signal});

  function paint(slot) {
    nav.style.setProperty("--slot", slot);
    buttons.forEach((button, i) => button.classList.toggle("is-lit", i === Math.round(slot)));
  }
  function select(i) {
    const page = buttons[i].dataset.page;
    paint(i);
    if (main) {
      history.positions[data.active] = main.scrollTop;
      // Photo opens the camera or current draft. The other tabs resume reading.
      if (page === "photo" || page === data.active) history.positions[page] = 0;
      history.pending = page;
    }
    setTriggerValue("navigate", page);
  }
  paint(active);
  nav.classList.remove("is-dragging");

  let touch = null;
  let suppressClick = false;
  const snapBack = () => {
    touch = null;
    nav.classList.remove("is-dragging");
    paint(active);
  };

  listen("pointerdown", e => {
    const index = buttons.indexOf(e.target.closest("button"));
    if (index < 0 || !e.isPrimary || e.button !== 0) return;
    suppressClick = false;
    touch = {id: e.pointerId, x: e.clientX, y: e.clientY, index,
             width: buttons[index].getBoundingClientRect().width, dragging: false};
  });
  listen("pointermove", e => {
    if (!touch || touch.id !== e.pointerId) return;
    const dx = e.clientX - touch.x, dy = e.clientY - touch.y;
    if (!touch.dragging) {
      if (Math.abs(dy) > 8 && Math.abs(dy) > Math.abs(dx)) {
        suppressClick = true;
        snapBack();
        return;
      }
      if (Math.abs(dx) < 5) return;
      touch.dragging = true;
      nav.setPointerCapture(e.pointerId);
      nav.classList.add("is-dragging");
    }
    const shift = dx / touch.width;
    paint(clamp(touch.index + shift));
  });
  listen("pointerup", e => {
    if (!touch || e.pointerId !== touch.id) return;
    const drag = touch;
    touch = null;
    nav.classList.remove("is-dragging");
    if (!drag.dragging) return; // Native click also supports keyboard and assistive technology.
    suppressClick = true;
    const bounds = nav.getBoundingClientRect();
    if (e.clientY < bounds.top - 20 || e.clientY > bounds.bottom + 20 ||
        e.clientX < bounds.left - 20 || e.clientX > bounds.right + 20) {
      paint(active);
      return;
    }
    select(Math.round(clamp(drag.index + (e.clientX - drag.x) / drag.width)));
  });
  listen("pointercancel", () => { suppressClick = true; snapBack(); });
  listen("lostpointercapture", e => {
    // On touchscreens capture transfers from the pressed button to the track.
    if (e.target === nav && touch?.id === e.pointerId) snapBack();
  });
  listen("pointerleave", e => { if (touch?.id === e.pointerId && !touch.dragging) snapBack(); });
  listen("click", e => {
    const index = buttons.indexOf(e.target.closest("button"));
    if (index >= 0 && (!suppressClick || e.detail === 0)) select(index);
    suppressClick = false;
  });
  listen("keydown", e => {
    const index = buttons.indexOf(e.target.closest("button"));
    if (index < 0 || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    const next = e.key === "Home" ? 0 : e.key === "End" ? buttons.length - 1 :
      (index + (e.key === "ArrowLeft" ? -1 : 1) + buttons.length) % buttons.length;
    buttons[next].focus();
  });
  const release = () => {
    events.abort();
    headerSize.disconnect();
    schemeObserver.disconnect();
    if (nav.releaseNavigation === release) delete nav.releaseNavigation;
  };
  nav.releaseNavigation = release;
  return release;
}
