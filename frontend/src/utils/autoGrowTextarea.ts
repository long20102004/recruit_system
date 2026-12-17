/**
 * Ô nhập dài (textarea.input, textarea.cvu-input) tự giãn theo nội dung thay vì hiện thanh cuộn.
 * Trình duyệt hỗ trợ CSS `field-sizing: content` (xem hl.css) thì không cần JS; còn lại (Firefox,
 * Safari cũ) dùng phương án dự phòng: đo scrollHeight khi gõ, khi focus và khi textarea mới xuất hiện.
 */
const SELECTOR = "textarea.input, textarea.cvu-input";
const MAX_VIEWPORT_RATIO = 0.7;

function fit(el: HTMLTextAreaElement) {
  const border = el.offsetHeight - el.clientHeight;
  el.style.height = "auto";
  const max = window.innerHeight * MAX_VIEWPORT_RATIO;
  el.style.height = `${Math.min(el.scrollHeight + border, max)}px`;
}

export function installTextareaAutoGrow() {
  if (typeof window === "undefined") return;
  if (typeof CSS !== "undefined" && CSS.supports?.("field-sizing", "content")) return;

  const onEvent = (e: Event) => {
    const t = e.target;
    if (t instanceof HTMLTextAreaElement && t.matches(SELECTOR)) fit(t);
  };
  document.addEventListener("input", onEvent, true);
  document.addEventListener("focusin", onEvent, true);

  let scheduled = false;
  const fitAll = () => {
    scheduled = false;
    document.querySelectorAll<HTMLTextAreaElement>(SELECTOR).forEach(fit);
  };
  const schedule = () => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(fitAll);
  };
  new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true });
  window.addEventListener("resize", schedule);
  schedule();
}
