// The practice form's school list. Like the lists on real forms, it searches after a pause in typing and keeps only what you pick.
const SCHOOLS = ["Arizona State University", "Colorado State University", "James Madison University", "Marquette University", "Ohio State University",
  "University of California - Berkeley", "University of Colorado - Boulder", "University of Illinois - Chicago", "University of Texas at Austin", "University of Washington",
  "University of Wisconsin - Madison", "University of Wisconsin - Milwaukee"];
const box = document.getElementById("school-0"), list = document.getElementById("schools");
let timer, picked = "";
const show = (names) => {
  list.replaceChildren(...names.map((name) => {
    const option = Object.assign(document.createElement("li"), { textContent: name });
    option.setAttribute("role", "option");
    option.addEventListener("mousedown", (e) => { e.preventDefault(); box.value = picked = name; show([]); });
    return option;
  }));
  box.setAttribute("aria-expanded", String(names.length > 0));
};
box.addEventListener("input", () => {
  clearTimeout(timer);
  picked = "";
  const typed = box.value.trim().toLowerCase();
  timer = setTimeout(() => show(typed ? SCHOOLS.filter((s) => s.toLowerCase().includes(typed)) : []), 400);
});
box.addEventListener("blur", () => { clearTimeout(timer); show([]); box.value = picked; });

// Like many real forms, there's no end date for a job you still have.
const now = document.getElementById("current-role-0"), end = document.getElementById("work-end-0");
now.addEventListener("change", () => { end.disabled = now.checked; if (now.checked) end.value = ""; });
