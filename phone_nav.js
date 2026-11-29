export default function ({parentElement, data, setTriggerValue}) {
  const nav = parentElement.querySelector(".meal-dock");
  const buttons = Array.from(nav.querySelectorAll("button"));
  const active = Math.max(0, buttons.findIndex(button => button.dataset.page === data.active));
  const events = new AbortController();
  const listen = (name, handler) => nav.addEventListener(name, handler, {signal: events.signal});
  const clamp = slot => Math.min(buttons.length - 1, Math.max(0, slot));

  // Cloud, embedded and standalone views reserve different amounts of header space.
  const main = nav.closest(".stMain");
  const header = document.querySelector(".stAppHeader");
  const syncHeader = () => {
    if (main && header) {
      const overlap = Math.max(0, header.getBoundingClientRect().bottom - main.getBoundingClientRect().top);
      main.style.setProperty("--meal-header-overlap", overlap + "px");
    }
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
    if (button.dataset.page === "coach") button.setAttribute("aria-haspopup", "dialog");
  });
  function paint(slot) {
    nav.style.setProperty("--slot", slot);
    buttons.forEach((button, i) => button.classList.toggle("is-lit", i === Math.round(slot)));
  }
  function select(i) {
    const page = buttons[i].dataset.page;
    // The coach is a sheet over the current page. Keep its return destination selected.
    paint(page === "coach" ? active : i);
    if (page !== "coach") document.querySelector(".stMain")?.scrollTo({top: 0});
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
  return () => { events.abort(); headerSize.disconnect(); };
}
