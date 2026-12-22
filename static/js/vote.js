const form = document.querySelector("[data-vote]");
const bar = document.querySelector(".bar");
let pending = false;
let done = false;

function render(data) {
  data.options.forEach((option) => {
    const row = form.querySelector(`[data-option-id="${option.id}"]`);
    if (!row || option.percent === null) return;
    row.querySelector(".option__fill").style.width = `${option.percent}%`;
    row.querySelector(".option__percent").textContent = `%${option.percent}`;
    const mine = option.id === data.voted_option_id;
    row.classList.toggle("option--mine", mine);
    row.querySelector(".option__mark").hidden = !mine;
  });

  bar.classList.remove("bar--hidden");
  const segments = data.options.map((option, index) => {
    const segment = document.createElement("span");
    segment.className = `bar__seg opt-${index}`;
    segment.style.width = "0";
    return segment;
  });
  bar.replaceChildren(...segments);
  // Genişlik bir sonraki karede verilir ki geçiş animasyonu çalışsın.
  requestAnimationFrame(() => {
    segments.forEach((segment, index) => (segment.style.width = `${data.options[index].percent}%`));
  });
  document.querySelector("[data-badge]").textContent = data.badge;
  document.querySelector("[data-total]").textContent = data.total;

  // disabled yerine aria-disabled: klavye odağı kaybolmasın.
  done = true;
  form.querySelectorAll("button").forEach((button) => button.setAttribute("aria-disabled", "true"));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (pending || done) return;
  pending = true;
  form.setAttribute("aria-busy", "true");

  const body = new FormData(form);
  body.set("option_id", event.submitter.value);

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body,
      headers: { Accept: "application/json", "X-CSRFToken": body.get("csrfmiddlewaretoken") },
    });
    const data = await response.json();
    if (data.options) render(data);
    window.showToast(data.message || data.error);
  } catch {
    window.showToast("Oy gönderilemedi. Sayfayı yenileyip tekrar dene.");
  } finally {
    pending = false;
    form.removeAttribute("aria-busy");
  }
});
