const fieldset = document.querySelector("[data-options]");
const addButton = document.querySelector("[data-add]");
const MIN = 2;
const MAX = 5;

const rows = () => fieldset.querySelectorAll(".option-field");

function refresh() {
  rows().forEach((row, index) => {
    row.querySelector("input").setAttribute("aria-label", `Seçenek ${index + 1}`);
    const remove = row.querySelector("[data-remove]");
    remove.hidden = false;
    remove.disabled = rows().length <= MIN;
  });
  addButton.hidden = false;
  addButton.disabled = rows().length >= MAX;
}

addButton.addEventListener("click", () => {
  if (rows().length >= MAX) return;
  const row = rows()[0].cloneNode(true);
  row.querySelector("input").value = "";
  fieldset.append(row);
  refresh();
  row.querySelector("input").focus();
});

fieldset.addEventListener("click", (event) => {
  const remove = event.target.closest("[data-remove]");
  if (!remove || rows().length <= MIN) return;
  remove.closest(".option-field").remove();
  refresh();
  addButton.focus();
});

refresh();
