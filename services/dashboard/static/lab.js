let sessionId = null;
let pollHandle = null;
let lastTimelineLength = 0;
let displayedConfigSignature = null;

const createPanel = document.getElementById("create-panel");
const workspace = document.getElementById("lab-workspace");
const connectionStatus = document.getElementById("lab-connection-status");

function numberValue(id) {
    return Number(document.getElementById(id).value);
}

function activeConfig() {
    return {
        alert_delay_seconds: numberValue("active-alert-delay"),
        notification_delay_seconds: numberValue("active-notification-delay"),
        enable_test_notifications: document.getElementById("active-notifications-enabled").checked,
        motion_hold_seconds: numberValue("active-motion-hold"),
        hvac_min_temperature_c: numberValue("active-hvac-min"),
        hvac_max_temperature_c: numberValue("active-hvac-max"),
        hvac_co2_threshold_ppm: numberValue("active-co2-threshold"),
        power_threshold_w: numberValue("active-power-threshold"),
        light_delay_seconds: numberValue("active-light-delay"),
    };
}

function createConfig() {
    return {
        alert_delay_seconds: numberValue("create-alert-delay"),
        notification_delay_seconds: numberValue("create-notification-delay"),
        enable_test_notifications: document.getElementById("create-notifications-enabled").checked,
        motion_hold_seconds: numberValue("create-motion-hold"),
        hvac_min_temperature_c: 20,
        hvac_max_temperature_c: 24,
        hvac_co2_threshold_ppm: 1000,
        power_threshold_w: numberValue("create-power-threshold"),
        light_delay_seconds: numberValue("create-light-delay"),
    };
}

async function api(url, options = {}, automatic = false) {
    const headers = {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(automatic ? { "X-CSRC-Auto-Refresh": "1" } : {}),
        ...(options.headers ?? {}),
    };

    const response = await fetch(url, {
        cache: "no-store",
        ...options,
        headers,
    });

    const payload = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(payload.error ?? `HTTP ${response.status}`);
    }

    return payload;
}

async function createSession() {
    try {
        const result = await api("/api/lab/sessions", {
            method: "POST",
            body: JSON.stringify({ config: createConfig() }),
        });

        sessionId = result.session_id;
        displayedConfigSignature = null;
        document.getElementById("session-id").textContent = sessionId;
        document.getElementById("active-alert-delay").value =
            document.getElementById("create-alert-delay").value;
        document.getElementById("active-motion-hold").value =
            document.getElementById("create-motion-hold").value;
        document.getElementById("active-notification-delay").value =
            document.getElementById("create-notification-delay").value;
        document.getElementById("active-notifications-enabled").checked =
            document.getElementById("create-notifications-enabled").checked;
        document.getElementById("active-power-threshold").value =
            document.getElementById("create-power-threshold").value;
        document.getElementById("active-light-delay").value =
            document.getElementById("create-light-delay").value;

        createPanel.hidden = true;
        workspace.hidden = false;
        lastTimelineLength = 0;
        startPolling();
        await loadSession(false);
    } catch (error) {
        showError(error);
    }
}

function startPolling() {
    stopPolling();
    pollHandle = setInterval(() => loadSession(true), 1000);
}

function stopPolling() {
    if (pollHandle !== null) {
        clearInterval(pollHandle);
        pollHandle = null;
    }
}

async function loadSession(automatic = true) {
    if (!sessionId) {
        return;
    }

    try {
        const session = await api(
            `/api/lab/sessions/${sessionId}`,
            {},
            automatic,
        );

        renderSession(session);
        connectionStatus.textContent = "Lab connected";
    } catch (error) {
        if (!automatic) {
            showError(error);
        } else {
            connectionStatus.textContent = "Lab connection error";
        }
    }
}

async function sendSensor(sensor, value) {
    if (!sessionId) {
        return;
    }

    try {
        await api(`/api/lab/sessions/${sessionId}/sensor`, {
            method: "POST",
            body: JSON.stringify({ sensor, value }),
        });
    } catch (error) {
        showError(error);
    }
}

async function resetSession() {
    if (!sessionId) {
        return;
    }

    try {
        await api(`/api/lab/sessions/${sessionId}/reset`, {
            method: "POST",
            body: JSON.stringify({ config: activeConfig() }),
        });
        lastTimelineLength = 0;
    } catch (error) {
        showError(error);
    }
}

async function deleteSession() {
    if (!sessionId) {
        return;
    }

    try {
        await api(`/api/lab/sessions/${sessionId}`, {
            method: "DELETE",
        });
    } catch (error) {
        showError(error);
        return;
    }

    stopPolling();
    sessionId = null;
    displayedConfigSignature = null;
    workspace.hidden = true;
    createPanel.hidden = false;
    connectionStatus.textContent = "Lab ready";
    renderEmptyRoom();
}

async function startScenario() {
    if (!sessionId) {
        return;
    }

    try {
        await api(`/api/lab/sessions/${sessionId}/scenario`, {
            method: "POST",
            body: JSON.stringify({
                action: "start",
                name: document.getElementById("scenario-name").value,
                step_delay_seconds: numberValue("scenario-step-delay"),
                return_delay_seconds: numberValue("scenario-return-delay"),
            }),
        });
    } catch (error) {
        showError(error);
    }
}

async function stopScenario() {
    if (!sessionId) {
        return;
    }

    try {
        await api(`/api/lab/sessions/${sessionId}/scenario`, {
            method: "POST",
            body: JSON.stringify({ action: "stop" }),
        });
    } catch (error) {
        showError(error);
    }
}

function formatBoolean(value, yes, no) {
    if (value === null || value === undefined) {
        return "Unknown";
    }
    return value ? yes : no;
}

function formatNumber(value, suffix, digits = 0) {
    if (value === null || value === undefined) {
        return "Unknown";
    }
    return `${Number(value).toFixed(digits)} ${suffix}`;
}

function formatReason(reason) {
    const labels = {
        window_open: "Window open",
        room_unused: "Room unused",
        high_co2: "High CO₂",
        temperature_low: "Temperature below target",
        temperature_high: "Temperature above target",
        normal_conditions: "Normal conditions",
        zero_power: "No power draw",
        within_threshold: "Within power threshold",
        above_threshold: "Above power threshold",
    };

    if (!reason) {
        return "No decision yet";
    }

    return labels[reason] ?? reason.replaceAll("_", " ");
}

function renderSession(session) {
    document.getElementById("session-id").textContent = session.session_id;
    document.getElementById("session-room-name").textContent = session.room_id;

    const configSignature = session.config ? JSON.stringify(session.config) : null;
    if (session.config && configSignature !== displayedConfigSignature) {
        displayedConfigSignature = configSignature;
        document.getElementById("active-alert-delay").value =
            session.config.alert_delay_seconds;
        document.getElementById("active-motion-hold").value =
            session.config.motion_hold_seconds;
        document.getElementById("active-notification-delay").value =
            session.config.notification_delay_seconds;
        document.getElementById("active-notifications-enabled").checked =
            session.config.enable_test_notifications === true;
        document.getElementById("active-hvac-min").value =
            session.config.hvac_min_temperature_c;
        document.getElementById("active-hvac-max").value =
            session.config.hvac_max_temperature_c;
        document.getElementById("active-co2-threshold").value =
            session.config.hvac_co2_threshold_ppm;
        document.getElementById("active-power-threshold").value =
            session.config.power_threshold_w;
        document.getElementById("active-light-delay").value =
            session.config.light_delay_seconds;
    }

    renderRoom(session.room);
    renderScenario(session.scenario);
    renderTimeline(session.events ?? []);
}

function renderRoom(room) {
    if (!room) {
        renderEmptyRoom();
        return;
    }

    const scene = document.getElementById("room-scene");
    const windowVisual = document.getElementById("window-visual");
    const person = document.getElementById("person-visual");
    const presence = document.getElementById("presence-glow");
    const motion = document.getElementById("motion-waves");
    const hvac = document.getElementById("hvac-visual");
    const beacon = document.getElementById("alert-beacon");
    const roomUsePill = document.getElementById("room-use-pill");

    windowVisual.classList.toggle("open", room.window_open === true);
    person.classList.toggle("visible", room.occupied === true);
    presence.classList.toggle("visible", room.room_in_use === true);
    motion.classList.toggle("visible", room.motion_detected === true);
    scene.classList.toggle("lights-on", room.light_on === true);
    scene.classList.toggle("power-high", room.power_mode === "high");
    document.getElementById("lamp-visual").classList.toggle("on", room.light_on === true);
    document.getElementById("lamp-label").textContent =
        room.light_on === null || room.light_on === undefined ? "LIGHT UNKNOWN" : room.light_on ? "LIGHT ON" : "LIGHT OFF";

    scene.classList.toggle("alert-active", room.alert_active === true);
    beacon.classList.toggle("active", room.alert_active === true);

    const hvacMode = room.hvac_mode ?? "unknown";
    hvac.className = "hvac-visual";
    if (["heat", "cool", "ventilate", "auto"].includes(hvacMode)) {
        hvac.classList.add("active", hvacMode);
    }

    document.getElementById("hvac-mode-label").textContent = hvacMode.toUpperCase();
    document.getElementById("visual-temperature").textContent =
        formatNumber(room.temperature_c, "°C", 1);
    document.getElementById("visual-co2").textContent =
        formatNumber(room.co2_ppm, "ppm");
    document.getElementById("visual-power").textContent =
        formatNumber(room.power_w, "W");

    document.getElementById("window-value").textContent =
        formatBoolean(room.window_open, "Open", "Closed");
    document.getElementById("occupancy-value").textContent =
        formatBoolean(room.occupied, "Occupied", "Empty");
    document.getElementById("motion-value").textContent =
        formatBoolean(room.motion_detected, "Detected", "Clear");

    const roomUse = formatBoolean(room.room_in_use, "In use", "Unused");
    roomUsePill.textContent = roomUse;
    roomUsePill.className = "room-use";
    roomUsePill.classList.add(
        room.room_in_use === null || room.room_in_use === undefined
            ? "unknown"
            : room.room_in_use
                ? "positive"
                : "neutral"
    );

    document.getElementById("output-room-use").textContent = roomUse;
    document.getElementById("output-hvac").textContent = hvacMode.toUpperCase();
    document.getElementById("output-hvac-reason").textContent =
        formatReason(room.hvac_reason);
    document.getElementById("output-light").textContent =
        formatBoolean(room.light_on, "On", "Off");
    document.getElementById("output-power").textContent =
        room.power_mode ? `${room.power_mode.toUpperCase()} · ${formatNumber(room.power_w, "W")}` : "Unknown";
    document.getElementById("output-power-reason").textContent = formatReason(room.power_reason);
    document.getElementById("output-power-card").classList.toggle("power-high", room.power_mode === "high");

    const alertCard = document.getElementById("output-alert-card");
    alertCard.classList.toggle("active", room.alert_active === true);
    document.getElementById("output-alert").textContent =
        room.alert_active ? "Active" : "Clear";
}

function renderEmptyRoom() {
    renderRoom({
        window_open: null,
        occupied: null,
        motion_detected: null,
        temperature_c: null,
        co2_ppm: null,
        power_w: null,
        power_mode: null,
        power_reason: null,
        light_on: null,
        room_in_use: null,
        alert_active: false,
        hvac_mode: null,
        hvac_reason: null,
    });
}

function renderScenario(scenario) {
    const status = document.getElementById("scenario-status");
    const running = scenario?.running === true;

    status.textContent = running
        ? `Running: ${scenario.name}`
        : scenario?.name
            ? `Last: ${scenario.name}`
            : "Idle";
    status.classList.toggle("running", running);
}

function renderTimeline(events) {
    const timeline = document.getElementById("timeline");

    if (events.length === 0) {
        timeline.innerHTML = '<div class="timeline-empty">No Lab events yet.</div>';
        lastTimelineLength = 0;
        return;
    }

    timeline.replaceChildren();

    for (const event of events) {
        const row = document.createElement("div");
        row.className = `timeline-event ${event.type ?? "event"}`;

        const time = document.createElement("span");
        time.className = "timeline-time";
        time.textContent = new Date(event.timestamp * 1000).toLocaleTimeString();

        const type = document.createElement("span");
        type.className = "timeline-type";
        type.textContent = event.type ?? "event";

        const message = document.createElement("span");
        message.className = "timeline-message";
        message.textContent = event.message ?? "Lab event";

        row.append(time, type, message);
        timeline.appendChild(row);
    }

    if (events.length !== lastTimelineLength) {
        timeline.scrollTop = timeline.scrollHeight;
        lastTimelineLength = events.length;
    }
}

function showError(error) {
    connectionStatus.textContent = `Lab error: ${error.message}`;
    console.error(error);
}

document.getElementById("create-session").addEventListener("click", createSession);
document.getElementById("reset-session").addEventListener("click", resetSession);
document.getElementById("delete-session").addEventListener("click", deleteSession);
document.getElementById("start-scenario").addEventListener("click", startScenario);
document.getElementById("stop-scenario").addEventListener("click", stopScenario);

document.querySelectorAll("[data-sensor][data-value]").forEach(button => {
    button.addEventListener("click", () => {
        const sensor = button.dataset.sensor;
        const value = button.dataset.value === "true";
        sendSensor(sensor, value);
    });
});

document.getElementById("detect-motion").addEventListener("click", async () => {
    await sendSensor("motion", true);
    setTimeout(() => sendSensor("motion", false), 600);
});

const temperatureInput = document.getElementById("temperature-input");
temperatureInput.addEventListener("input", () => {
    document.getElementById("temperature-preview").textContent =
        `${Number(temperatureInput.value).toFixed(1)} °C`;
});
document.getElementById("apply-temperature").addEventListener("click", () => {
    sendSensor("temperature", Number(temperatureInput.value));
});

const co2Input = document.getElementById("co2-input");
co2Input.addEventListener("input", () => {
    document.getElementById("co2-preview").textContent =
        `${Number(co2Input.value).toFixed(0)} ppm`;
});
document.getElementById("apply-co2").addEventListener("click", () => {
    sendSensor("co2", Number(co2Input.value));
});

const powerInput = document.getElementById("power-input");
powerInput.addEventListener("input", () => {
    document.getElementById("power-preview").textContent = `${Number(powerInput.value).toFixed(0)} W`;
});
document.getElementById("apply-power").addEventListener("click", () => {
    sendSensor("power", Number(powerInput.value));
});

renderEmptyRoom();
