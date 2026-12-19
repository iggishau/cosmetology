// Запись к косметологу — фронтенд
const state = {
    meta: null,
    availability: null,
    date: null,
    serviceId: null,
    masterId: null,
    slotTime: null,
};

const $ = (id) => document.getElementById(id);
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

async function getJSON(url, options) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
        throw new Error(data.detail || "Ошибка запроса");
    }
    return data;
}

function todayISO() {
    const d = new Date();
    const off = d.getTimezoneOffset();
    const local = new Date(d.getTime() - off * 60000);
    return local.toISOString().slice(0, 10);
}

function serviceName(id) {
    const s = state.meta.services.find((x) => x.id === id);
    return s ? s.name : "";
}
function servicePrice(id) {
    const s = state.meta.services.find((x) => x.id === id);
    return s ? s.price : 0;
}
function masterName(id) {
    const m = state.meta.masters.find((x) => x.id === id);
    return m ? m.name : "";
}

function renderServices() {
    const box = $("services");
    box.innerHTML = "";
    state.meta.services.forEach((s) => {
        const el = document.createElement("div");
        el.className = "card";
        el.innerHTML = `<div class="name">${s.name}</div><div class="price">${s.price} руб.</div>`;
        el.addEventListener("click", () => {
            state.serviceId = s.id;
            state.masterId = null;
            state.slotTime = null;
            renderServices();
            renderMasters();
            renderSlots();
            renderSummary();
            updateButtons();
        });
        if (state.serviceId === s.id) el.classList.add("selected");
        box.appendChild(el);
    });
}

function mastersForService() {
    return state.meta.masters.filter((m) => m.service_ids.includes(state.serviceId));
}

function renderMasters() {
    const box = $("masters");
    box.innerHTML = "";
    if (!state.serviceId) {
        box.innerHTML = `<span class="note">Сначала выберите услугу</span>`;
        return;
    }
    mastersForService().forEach((m) => {
        const el = document.createElement("div");
        el.className = "card";
        el.innerHTML = `<div class="name">${m.name}</div>`;
        el.addEventListener("click", () => {
            state.masterId = m.id;
            state.slotTime = null;
            renderMasters();
            renderSlots();
            renderSummary();
            updateButtons();
        });
        if (state.masterId === m.id) el.classList.add("selected");
        box.appendChild(el);
    });
}

function availabilityOpen() {
    return state.availability && state.availability.open;
}

function renderSlots() {
    const box = $("slots");
    const note = $("slot-note");
    box.innerHTML = "";
    note.textContent = "";

    if (!state.date) {
        note.textContent = "Сначала выберите дату";
        return;
    }
    if (!state.availability) {
        return;
    }
    if (!state.availability.open) {
        note.textContent = "Салон не работает в этот день (работаем Пн–Сб).";
        return;
    }
    if (!state.serviceId || !state.masterId) {
        note.textContent = "Выберите услугу и мастера, чтобы увидеть свободное время";
        return;
    }

    const master = state.availability.masters.find((m) => m.id === state.masterId);
    if (!master) {
        note.textContent = "Мастер недоступен в этот день";
        return;
    }

    master.free_slots.forEach((time) => addSlot(box, time, false));
    if (state.availability.special_available) {
        addSlot(box, state.availability.special_slot, true);
    }
    if (!master.free_slots.length && !state.availability.special_available) {
        note.textContent = "Свободного времени нет — добавьтесь в лист ожидания";
    }
}

function addSlot(box, time, special) {
    const el = document.createElement("div");
    el.className = "slot" + (special ? " special" : "");
    el.textContent = time;
    if (special) el.title = "Последнее место — бронируется один раз на весь салон";
    el.addEventListener("click", () => {
        state.slotTime = time;
        renderSlots();
        renderSummary();
        updateButtons();
    });
    if (state.slotTime === time) el.classList.add("selected");
    box.appendChild(el);
}

function renderSummary() {
    const section = $("summary-section");
    const box = $("summary");
    box.innerHTML = "";
    if (!state.serviceId || !state.slotTime) {
        section.hidden = true;
        return;
    }
    section.hidden = false;
    const price = servicePrice(state.serviceId);
    const rows = [
        ["Дата", state.date],
        ["Услуга", serviceName(state.serviceId)],
        ["Мастер", masterName(state.masterId)],
        ["Время", state.slotTime],
        ["Цена", `${price} руб.`],
    ];
    rows.forEach(([k, v]) => {
        const row = document.createElement("div");
        row.className = "row";
        row.innerHTML = `<span>${k}</span><span>${v}</span>`;
        box.appendChild(row);
    });
    const total = document.createElement("div");
    total.className = "row total";
    total.innerHTML = `<span>Стоимость</span><span>${price} руб.</span>`;
    box.appendChild(total);
}

function emailValid() {
    return EMAIL_RE.test($("email").value.trim());
}

function updateButtons() {
    const bookingReady =
        state.date && state.serviceId && state.masterId && state.slotTime && emailValid();
    const waitlistReady = state.serviceId && emailValid();
    $("book-btn").disabled = !bookingReady;
    $("waitlist-btn").disabled = !waitlistReady;
}

function showMessage(text, kind) {
    const el = $("message");
    el.textContent = text;
    el.className = "message " + kind;
    el.hidden = false;
}

async function loadAvailability() {
    if (!state.date) {
        state.availability = null;
        renderSlots();
        updateButtons();
        return;
    }
    try {
        state.availability = await getJSON(`/api/availability?booking_date=${state.date}`);
    } catch (e) {
        showMessage("Не удалось загрузить доступное время: " + e.message, "error");
        state.availability = null;
    }
    renderSlots();
    updateButtons();
}

async function book() {
    try {
        const payload = {
            date: state.date,
            slot_time: state.slotTime,
            service_id: state.serviceId,
            master_id: state.masterId,
            email: $("email").value.trim(),
        };
        const data = await getJSON("/api/bookings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const emailNote = data.email_sent
            ? "Письмо с подтверждением отправлено на email."
            : "Внимание: письмо не отправлено (" + (data.email_error || "SMTP не настроен") + ").";
        showMessage(
            "Запись подтверждена!\n" +
                `Дата: ${state.date}, время: ${state.slotTime}, мастер: ${masterName(state.masterId)}, ` +
                `услуга: ${serviceName(state.serviceId)}, стоимость: ${data.price} руб.\n` + emailNote,
            data.email_sent ? "success" : "warn"
        );
        await loadAvailability();
    } catch (e) {
        showMessage(e.message, "error");
    }
}

async function joinWaitlist() {
    try {
        const payload = {
            email: $("email").value.trim(),
            service_id: state.serviceId,
            master_id: state.masterId || null,
            date: state.date || null,
            slot_time: state.slotTime || null,
        };
        const data = await getJSON("/api/waitlist", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const emailNote = data.email_sent
            ? "Письмо с пометкой «в лист ожидания!» отправлено на email."
            : "Внимание: письмо не отправлено (" + (data.email_error || "SMTP не настроен") + ").";
        showMessage("Вы добавлены в лист ожидания.\n" + emailNote, data.email_sent ? "success" : "warn");
    } catch (e) {
        showMessage(e.message, "error");
    }
}

async function init() {
    $("date").min = todayISO();

    $("date").addEventListener("change", (e) => {
        state.date = e.target.value || null;
        state.slotTime = null;
        loadAvailability();
    });
    $("email").addEventListener("input", updateButtons);
    $("book-btn").addEventListener("click", book);
    $("waitlist-btn").addEventListener("click", joinWaitlist);

    try {
        state.meta = await getJSON("/api/meta");
    } catch (e) {
        showMessage("Не удалось загрузить данные: " + e.message, "error");
        return;
    }
    renderServices();
    renderMasters();
    renderSlots();
    updateButtons();
}

init();
