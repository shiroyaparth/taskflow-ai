const $ = (id) => document.getElementById(id);
const form = $("f"), btn = form.querySelector("button"), isReset = !!$("password");
const token = new URLSearchParams(location.hash.slice(1)).get("token");
const say = (text, ok) => { $("msg").textContent = text; $("msg").className = "text-sm mb-2 " + (ok ? "text-success" : "text-danger"); };
if (isReset) {
  $("show").onchange = (e) => ["password", "confirm"].forEach((i) => ($(i).type = e.target.checked ? "text" : "password"));
  if (!token) { say("This link is incomplete. Request a new one."); btn.disabled = true; }
}
form.onsubmit = async (e) => {
  e.preventDefault();
  if (isReset && $("password").value !== $("confirm").value) return say("Passwords do not match.");
  const label = btn.textContent; btn.disabled = true; btn.textContent = "Working…"; say("");
  let done = false;
  try {
    const res = await fetch(API_BASE_URL + (isReset ? "/reset-password" : "/forgot-password"), {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(isReset ? { token, password: $("password").value } : { email: $("email").value.trim() }),
    });
    const data = await res.json();
    say(typeof data.detail === "string" ? data.detail : data.message || "Check your input and try again.", res.ok);
    done = isReset && res.ok;
    if (done) { localStorage.removeItem("access_token"); history.replaceState(null, "", location.pathname); }
  } catch (err) { say("Could not reach the server. Try again."); }
  btn.textContent = label; btn.disabled = done;
};
