const dateInput = document.querySelector("#date");
const slotSelect = document.querySelector("#slot");
const phoneInput = document.querySelector("#phone");
const searchButton = document.querySelector("#search-button");
const bookButton = document.querySelector("#book-button");
const message = document.querySelector("#message");
let doctorId;
let loadedDate;
let busy = false;

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(typeof data.detail === "string" ? data.detail : "The request could not be processed.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function updateControls() {
  const ready = Boolean(doctorId) && !busy;
  dateInput.disabled = !ready;
  searchButton.disabled = !ready;
  slotSelect.disabled = !ready || loadedDate !== dateInput.value || !slotSelect.options.length;
  bookButton.disabled = slotSelect.disabled;
}

async function loadSlots() {
  slotSelect.replaceChildren();
  loadedDate = null;
  const query = new URLSearchParams({ doctor_id: doctorId, date: dateInput.value });
  const { slots } = await request("/slots?" + query);
  for (const slot of slots) {
    slotSelect.add(new Option(slot.starts_at.slice(11, 16) + " UTC", slot.id));
  }
  loadedDate = dateInput.value;
  return slots.length;
}

async function searchSlots() {
  busy = true;
  updateControls();
  try {
    const count = await loadSlots();
    message.textContent = count ? "Select an available time." : "No times are available. Choose another date.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    busy = false;
    updateControls();
  }
}

document.querySelector("#search").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!busy) searchSlots();
});

dateInput.addEventListener("change", updateControls);

document.querySelector("#booking").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (bookButton.disabled) return;
  busy = true;
  updateControls();
  try {
    const appointment = await request("/appointments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot_id: Number(slotSelect.value), phone: phoneInput.value }),
    });
    message.textContent = appointment.status + " with " + appointment.doctor + " on " +
      appointment.starts_at.slice(0, 10) + " at " + appointment.starts_at.slice(11, 16) + " UTC.";
    slotSelect.selectedOptions[0].remove();
  } catch (error) {
    message.textContent = error.message;
    if (error.status === 409) {
      try {
        const count = await loadSlots();
        message.textContent += count ? " Select another time." : " Choose another date.";
      } catch (refreshError) {
        message.textContent += " " + refreshError.message;
      }
    }
  } finally {
    busy = false;
    updateControls();
  }
});

async function startDemo() {
  try {
    const demo = await request("/demo/session", { method: "POST" });
    doctorId = demo.doctor_id;
    dateInput.value = demo.date;
    await searchSlots();
  } catch (error) {
    message.textContent = error.message;
  }
}

startDemo();
