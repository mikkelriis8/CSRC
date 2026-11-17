const roomsEndpoint = "/api/rooms";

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

function titleCaseReason(reason) {
    if (!reason) {
        return "Unknown";
    }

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

    return labels[reason] ?? reason.replaceAll("_", " ");
}

function stateClass(value) {
    if (value === null || value === undefined) {
        return "unknown";
    }
    return value ? "positive" : "neutral";
}

function createMetric(label, value) {
    return `
        <div class="metric">
            <span class="metric-label">${label}</span>
            <strong>${value}</strong>
        </div>
    `;
}

function createRoomCard(room) {
    const roomUse = formatBoolean(room.room_in_use, "In use", "Unused");
    const alertLabel = room.alert_active ? "Window alert" : "Clear";
    const hvacMode = room.hvac_mode ? room.hvac_mode.toUpperCase() : "UNKNOWN";
    const powerMode = room.power_mode ? room.power_mode.toUpperCase() : "UNKNOWN";

    return `
        <article class="room-card ${room.alert_active ? "room-card-alert" : ""}">
            <div class="room-heading">
                <div>
                    <p class="room-label">Room</p>
                    <h2>${room.room_id}</h2>
                </div>
                <span class="room-use ${stateClass(room.room_in_use)}">${roomUse}</span>
            </div>

            <div class="environment-grid">
                ${createMetric("Temperature", formatNumber(room.temperature_c, "°C", 1))}
                ${createMetric("CO₂", formatNumber(room.co2_ppm, "ppm"))}
                ${createMetric("Power", formatNumber(room.power_w, "W"))}
            </div>

            <div class="state-list">
                ${createMetric("Window", formatBoolean(room.window_open, "Open", "Closed"))}
                ${createMetric("Occupancy", formatBoolean(room.occupied, "Occupied", "Empty"))}
                ${createMetric("Motion", formatBoolean(room.motion_detected, "Detected", "No motion"))}
                ${createMetric("Lighting (desired)", formatBoolean(room.light_on, "On", "Off"))}
            </div>

            <div class="control-panel">
                <div>
                    <span class="metric-label">HVAC</span>
                    <strong>${hvacMode}</strong>
                    <small>${titleCaseReason(room.hvac_reason)}</small>
                </div>

                <div class="power-state ${room.power_mode === "high" ? "power-high" : ""}">
                    <span class="metric-label">Power status</span>
                    <strong>${powerMode}</strong>
                    <small>${titleCaseReason(room.power_reason)}</small>
                </div>

                <div class="alert-state ${room.alert_active ? "active" : ""}">
                    <span class="metric-label">Alert</span>
                    <strong>${alertLabel}</strong>
                </div>
            </div>
        </article>
    `;
}

function renderRooms(rooms) {
    const grid = document.getElementById("room-grid");
    const emptyState = document.getElementById("empty-state");

    document.getElementById("room-count").textContent = rooms.length;
    document.getElementById("alert-count").textContent = rooms.filter(room => room.alert_active).length;
    document.getElementById("power-high-count").textContent = rooms.filter(room => room.power_mode === "high").length;

    if (rooms.length === 0) {
        grid.innerHTML = "";
        emptyState.hidden = false;
        return;
    }

    emptyState.hidden = true;
    grid.innerHTML = rooms.map(createRoomCard).join("");
}

async function loadRooms(automatic = false) {
    const connectionStatus =
        document.getElementById("connection-status");

    try {
        const response = await fetch(
            roomsEndpoint,
            {
                cache: "no-store",
                headers: automatic
                    ? { "X-CSRC-Auto-Refresh": "1" }
                    : {}
            }
        );

        if (!response.ok) {
            throw new Error(
                `HTTP ${response.status}`
            );
        }

        const rooms = await response.json();
        renderRooms(rooms);

        connectionStatus.textContent =
            "Dashboard online";
    } catch (error) {
        connectionStatus.textContent =
            "Dashboard connection error";

        console.error(
            "Failed to load room twins:",
            error
        );
    }
}

loadRooms();

setInterval(
    () => loadRooms(true),
    1000
);

const cloudEndpoint = "/api/cloud/rooms/111/history";

function formatCloudValue(value) {
    if (value === null || value === undefined) {
        return "Unknown";
    }

    if (typeof value === "object") {
        return JSON.stringify(value);
    }

    return String(value);
}



function renderCloudHistory(data) {
    const tbody = document.getElementById("cloud-history-body");

    if (!Array.isArray(data.events)) {
        throw new Error("Invalid Azure history response");
    }

    tbody.replaceChildren();

    const labels = {
        "sensors/temperature": "Temperature",
        "sensors/co2": "CO₂",
        "sensors/window": "Window",
        "decision/room_use": "Room Use",
        "decision/alarm": "Alarm",
        "hvac/requested": "HVAC"
    };

    if (data.events.length === 0) {
        const row = tbody.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 3;
        cell.textContent = "No historical events found.";
        return;
    }

    for (const event of data.events) {
        const row = tbody.insertRow();

        // Event time
        const date = new Date(event.event_time);
        row.insertCell().textContent =
            event.event_time && !Number.isNaN(date.getTime())
                ? date.toLocaleString()
                : "Unknown";

        // Sensor / Event name
        const topic = event.topic ?? "";
        const match = Object.keys(labels).find(
            key => topic.endsWith(`/${key}/state`)
        );

        row.insertCell().textContent =
            match ? labels[match] : topic || "Unknown";

        // Historical value
        let value = event.value;

        if (value === null || value === undefined) {
            value = "—";
        } else if (match === "sensors/temperature") {
            value = `${value} °C`;
        } else if (match === "sensors/co2") {
            value = `${value} ppm`;
        } else if (match === "decision/room_use") {
            value = value === true ? "In use" : "Not in use";
        } else if (typeof value === "object") {
            value = JSON.stringify(value);
        }

        row.insertCell().textContent = String(value);
    }
}



let cloudRequestInProgress = false;

async function loadCloudState() {
    if (cloudRequestInProgress) {
        return;
    }

    cloudRequestInProgress = true;

    const status = document.getElementById("cloud-status");
    const lastRefresh = document.getElementById("cloud-last-refresh");
    const refreshButton = document.getElementById("cloud-refresh-button");

    refreshButton.disabled = true;

    try {
        const response = await fetch(cloudEndpoint, {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        renderCloudHistory(data);

        status.textContent =
             `Azure connected - ${data.events.length} historical events`;

        lastRefresh.textContent =
            `Last successful update: ${new Date().toLocaleTimeString()}`;

    } catch (error) {
        status.textContent =
            `Azure unavailable: ${error.message}`;

        console.error("Cloud state request failed:", error);

    } finally {
        refreshButton.disabled = false;
        cloudRequestInProgress = false;
    }
}

document.getElementById("cloud-refresh-button")
    .addEventListener("click", loadCloudState);

loadCloudState();

setInterval(loadCloudState, 10000);
