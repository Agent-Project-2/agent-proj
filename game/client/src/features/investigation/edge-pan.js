export const PAN_SETTINGS = { edgeWidth: 64, maxSpeed: 460 };

export function panSpeed(x, width, { edgeWidth, maxSpeed } = PAN_SETTINGS) {
  const band = Math.min(edgeWidth, width / 2);
  if (x < 0 || x > width || band <= 0) return 0;
  const distance = Math.min(x, width - x);
  if (distance >= band) return 0;
  const t = 1 - distance / band;
  return (x < width / 2 ? -1 : 1) * maxSpeed * t * t;
}

export function attachPan(viewport, isBlocked) {
  const controller = new AbortController();
  const options = { signal: controller.signal };
  let speed = 0;
  let frame = 0;
  let previous = 0;
  let offset = viewport.scrollLeft;
  function stop() {
    cancelAnimationFrame(frame);
    frame = 0;
    previous = 0;
    speed = 0;
  }
  function tick(now) {
    if (isBlocked() || document.hidden) return stop();
    const limit = viewport.scrollWidth - viewport.clientWidth;
    const elapsed = previous ? Math.min(0.05, (now - previous) / 1000) : 0;
    previous = now;
    offset = Math.max(0, Math.min(limit, offset + speed * elapsed));
    viewport.scrollLeft = offset;
    if ((offset <= 0 && speed < 0) || (offset >= limit && speed > 0)) return stop();
    frame = requestAnimationFrame(tick);
  }
  viewport.addEventListener(
    "pointermove",
    (event) => {
      if (event.pointerType !== "mouse" || isBlocked()) return stop();
      const box = viewport.getBoundingClientRect();
      speed = panSpeed(event.clientX - box.left, box.width);
      if (!speed) return stop();
      if (!frame) {
        offset = viewport.scrollLeft;
        frame = requestAnimationFrame(tick);
      }
    },
    options,
  );
  viewport.addEventListener("pointerleave", stop, options);
  viewport.addEventListener("pointercancel", stop, options);
  viewport.addEventListener(
    "keydown",
    (event) => {
      if (isBlocked() || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      stop();
      event.preventDefault();
      viewport.scrollLeft += event.key === "ArrowLeft" ? -64 : 64;
    },
    options,
  );
  window.addEventListener("blur", stop, options);
  document.addEventListener("visibilitychange", stop, options);
  return () => {
    stop();
    controller.abort();
  };
}
