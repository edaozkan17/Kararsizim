function hideLater(toast) {
  setTimeout(() => toast.remove(), 3000);
}

window.showToast = (text) => {
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.textContent = text;
  document.querySelector(".toasts").append(toast);
  hideLater(toast);
};

document.querySelectorAll(".toast").forEach(hideLater);
