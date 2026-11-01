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
            </div>

            <div class="state-list">
                ${createMetric("Window", formatBoolean(room.window_open, "Open", "Closed"))}
                ${createMetric("Occupancy", formatBoolean(room.occupied, "Occupied", "Empty"))}
                ${createMetric("Motion", formatBoolean(room.motion_detected, "Detected", "No motion"))}
            </div>

            <div class="control-panel">
                <div>
                    <span class="metric-label">HVAC</span>
                    <strong>${hvacMode}</strong>
                    <small>${titleCaseReason(room.hvac_reason)}</small>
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
