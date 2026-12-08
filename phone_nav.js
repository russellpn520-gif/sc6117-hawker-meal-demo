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

  // Exponentially damped pure-white specular sheen across the crystal dock.
  const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
  const reducedTransparency = window.matchMedia?.("(prefers-reduced-transparency: reduce)")?.matches;
  let glintRaf = 0;
  if (!reducedMotion) {
    const restX = ((active + 0.5) / buttons.length) * 100;
    const state = {x: restX, y: 20, tx: restX, ty: 20, on: 0, ton: 0};
    const tickGlint = () => {
      glintRaf = 0;
      if (events.signal.aborted) return;
      state.x += (state.tx - state.x) * 0.14;
      state.y += (state.ty - state.y) * 0.14;
      state.on += (state.ton - state.on) * 0.14;
      nav.style.setProperty("--gx", state.x.toFixed(2) + "%");
      nav.style.setProperty("--gy", state.y.toFixed(2) + "%");
      nav.style.setProperty("--glint-on", state.on.toFixed(3));
      if (Math.abs(state.tx - state.x) > 0.15 || Math.abs(state.ty - state.y) > 0.15 || Math.abs(state.ton - state.on) > 0.01) {
        glintRaf = requestAnimationFrame(tickGlint);
      }
    };
    const nudgeGlint = () => { if (!glintRaf) glintRaf = requestAnimationFrame(tickGlint); };
    nav.style.setProperty("--gx", restX.toFixed(2) + "%");
    nav.style.setProperty("--gy", "20%");
    nav.style.setProperty("--glint-on", "0");
    listen("pointermove", e => {
      const r = nav.getBoundingClientRect();
      if (!r.width || !r.height) return;
      state.tx = Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100));
      state.ty = Math.max(0, Math.min(100, ((e.clientY - r.top) / r.height) * 100));
      state.ton = 0.52;
      nudgeGlint();
    });
    listen("pointerleave", () => {
      state.tx = restX;
      state.ty = 20;
      state.ton = 0;
      nudgeGlint();
    });
  }

  // Real capsule-bevel optical edge refraction (progressive enhancement for Chromium).
  const canRefract = !reducedTransparency
    && typeof CSS !== "undefined" && CSS.supports?.("backdrop-filter", "url(#x)")
    && /Chrome|Chromium|Edg/.test(navigator.userAgent)
    && !/Firefox|OPR/.test(navigator.userAgent);
  let lensObserver = null;
  if (canRefract) {
    const SVG_NS = "http://www.w3.org/2000/svg";
    let svg = document.getElementById("meal-lens-svg-defs");
    if (!svg) {
      svg = document.createElementNS(SVG_NS, "svg");
      svg.id = "meal-lens-svg-defs";
      svg.setAttribute("aria-hidden", "true");
      svg.style.cssText = "position:fixed;width:0;height:0;pointer-events:none;overflow:hidden";
      document.body.appendChild(svg);
    }
    const buildCapsuleMap = (w, h, bevel) => {
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      if (!ctx) return "";
      const img = ctx.createImageData(w, h);
      const d = img.data;
      const r = h * 0.5;
      const left = r;
      const right = Math.max(r, w - r);
      for (let y = 0; y < h; y++) {
        const py = y + 0.5;
        for (let x = 0; x < w; x++) {
          const px = x + 0.5;
          const cx = px < left ? left : (px > right ? right : px);
          const vx = px - cx;
          const vy = py - r;
          const dist = Math.hypot(vx, vy);
          const edgeDist = r - dist;
          let R = 128, G = 128;
          if (edgeDist < bevel && dist > 0.001) {
            const u = Math.max(0, Math.min(1, 1 - edgeDist / bevel));
            const mag = Math.pow(u, 1.85);
            const nx = vx / dist;
            const ny = vy / dist;
            R = Math.max(0, Math.min(255, Math.round(128 - nx * mag * 127)));
            G = Math.max(0, Math.min(255, Math.round(128 - ny * mag * 127)));
          }
          const idx = (y * w + x) * 4;
          d[idx] = R;
          d[idx + 1] = G;
          d[idx + 2] = 128;
          d[idx + 3] = 255;
        }
      }
      ctx.putImageData(img, 0, 0);
      return canvas.toDataURL("image/png");
    };
    const lensCache = {};
    const updateFilter = (el, filterId) => {
      const rect = el.getBoundingClientRect();
      const w = Math.round(rect.width);
      const h = Math.round(rect.height);
      if (w < 24 || h < 24) return;
      const key = `${w}x${h}`;
      if (lensCache[filterId] === key && document.getElementById(filterId)) {
        el.dataset.refract = "on";
        return;
      }
      lensCache[filterId] = key;
      const bevel = Math.min(9, h * 0.20);
      const mapUrl = buildCapsuleMap(w, h, bevel);
      if (!mapUrl) return;
      let filter = document.getElementById(filterId);
      if (!filter) {
        filter = document.createElementNS(SVG_NS, "filter");
        filter.id = filterId;
        svg.appendChild(filter);
      }
      filter.setAttribute("x", "0");
      filter.setAttribute("y", "0");
      filter.setAttribute("width", String(w));
      filter.setAttribute("height", String(h));
      filter.setAttribute("filterUnits", "userSpaceOnUse");
      filter.setAttribute("primitiveUnits", "userSpaceOnUse");
      filter.setAttribute("color-interpolation-filters", "sRGB");
      filter.innerHTML =
        `<feGaussianBlur in="SourceGraphic" stdDeviation="0.9" result="soft"/>` +
        `<feImage href="${mapUrl}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="map"/>` +
        `<feDisplacementMap in="soft" in2="map" scale="7" xChannelSelector="R" yChannelSelector="G"/>`;
      el.dataset.refract = "on";
    };
    const syncLenses = () => {
      updateFilter(nav, "meal-dock-refract");
      updateFilter(coach, "meal-coach-refract");
    };
    lensObserver = new ResizeObserver(syncLenses);
    lensObserver.observe(nav);
    lensObserver.observe(coach);
    syncLenses();
  }

  const gestureEvents = {capture: true, signal: events.signal};
  const groupSelector = ".stButtonGroup [role=radiogroup]";
  let press = null;
  let swallowClick = null;
  function endDrag() {
    if (!press) return;
    const {track, dragging} = press;
    press = null;
    if (!dragging) return;
    track.classList.remove("is-dragging");
    if (track === nav) {
      paint(active);
    } else {
      for (const key of ["x", "y", "width", "height"]) track.style.removeProperty("--drag-" + key);
    }
  }

  document.addEventListener("pointerdown", e => {
    if (!e.isPrimary || e.button !== 0) return;
    endDrag();
    swallowClick = null;
    const button = e.target.closest("button");
    const track = button?.closest(".meal-dock, " + groupSelector);
    if (!track || button.disabled) return;
    const bounds = button.getBoundingClientRect();
    press = {track, id: e.pointerId, x: e.clientX, y: e.clientY,
             grab: (e.clientX - bounds.left) / bounds.width, dragging: false};
  }, gestureEvents);

  function optionAt(e, track) {
    const button = document.elementFromPoint(e.clientX, e.clientY)?.closest("button");
    return button?.parentElement === track && !button.disabled ? button : null;
  }
  document.addEventListener("pointermove", e => {
    if (!press || press.id !== e.pointerId) return;
    if (!(e.buttons & 1) || !press.track.isConnected) {
      endDrag();
      return;
    }
    const {track, x, y, grab} = press;
    if (!press.dragging) {
      const dx = Math.abs(e.clientX - x), dy = Math.abs(e.clientY - y);
      if (dy > 7 && dy > dx) { endDrag(); return; }
      if (dx < 5) return;
      track.setPointerCapture(e.pointerId);
      track.classList.add("is-dragging");
      press.dragging = true;
    }
    if (track === nav) {
      const first = buttons[0].getBoundingClientRect();
      const slot = (e.clientX - first.left) / first.width - grab;
      paint(Math.max(0, Math.min(buttons.length - 1, slot)));
    } else {
      const target = optionAt(e, track);
      if (!target) return;
      const box = track.getBoundingClientRect();
      const item = target.getBoundingClientRect();
      const left = Math.min(track.clientWidth - item.width,
                            Math.max(0, e.clientX - box.left - track.clientLeft - item.width * grab));
      track.style.setProperty("--drag-x", (left + track.scrollLeft) + "px");
      track.style.setProperty("--drag-y", (item.top - box.top - track.clientTop + track.scrollTop) + "px");
      track.style.setProperty("--drag-width", item.width + "px");
      track.style.setProperty("--drag-height", item.height + "px");
    }
  }, gestureEvents);
  document.addEventListener("pointerup", e => {
    if (!press || press.id !== e.pointerId) return;
    const {track, dragging} = press;
    endDrag();
    if (!dragging) return; // Normal taps and keyboard activation use the widget’s own click handler.
    swallowClick = track;
    const target = optionAt(e, track);
    if (!target) return; // Released outside the control.
    if (track === nav) select(buttons.indexOf(target));
    else if (target.getAttribute("aria-checked") !== "true") {
      // Let the native press finish before activating the release target once.
      setTimeout(() => {
        if (!target.isConnected || events.signal.aborted) return;
        target.focus({preventScroll: true});
        target.click();
      }, 0);
    }
  }, gestureEvents);
  const cancel = e => {
    if (press?.id === e.pointerId && (e.type === "pointercancel" || e.target === press.track)) {
      if (press.dragging) swallowClick = press.track;
      endDrag();
    }
  };
  document.addEventListener("pointercancel", cancel, gestureEvents);
  document.addEventListener("lostpointercapture", cancel, gestureEvents);
  window.addEventListener("blur", endDrag, {signal: events.signal});
  document.addEventListener("click", e => {
    if (e.detail && swallowClick?.contains(e.target)) {
      e.preventDefault();
      e.stopImmediatePropagation();
      swallowClick = null;
    }
  }, gestureEvents);
  listen("click", e => {
    const index = buttons.indexOf(e.target.closest("button"));
    if (index >= 0) select(index);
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
    if (glintRaf) cancelAnimationFrame(glintRaf);
    lensObserver?.disconnect();
    endDrag();
    events.abort();
    headerSize.disconnect();
    schemeObserver.disconnect();
    if (nav.releaseNavigation === release) delete nav.releaseNavigation;
  };
  nav.releaseNavigation = release;
  return release;
}
