(() => {
    "use strict";

    const $ = (id) => document.getElementById(id);
    const MAX_BYTES = 10 * 1024 * 1024;
    const DEFAULT_CENTER = [10.85, 76.27];          // Kerala, used when there are no reports
    const COLORS = { low: "#16a34a", medium: "#f59e0b", high: "#dc2626" };

    let token = null;           // id of the analysed photo
    let source = "manual";      // where the location came from: exif, browser or manual
    let map = null;
    let markers = null;

    // ------------------------------------------------------------ helpers
    function showStatus(text, isError) {
        const box = $("status");
        box.textContent = text;
        box.classList.toggle("error", Boolean(isError));
        box.hidden = !text;
    }

    function cell(row, text) {
        const td = document.createElement("td");
        td.textContent = text;            // textContent keeps user data safe
        row.appendChild(td);
    }

    function resetResult() {
        token = null;
        source = "manual";
        $("result").hidden = true;
        $("done").hidden = true;
        $("reportForm").hidden = false;
        $("submitBtn").disabled = false;
        showStatus("");
    }

    // ------------------------------------------------------------ analyse
    async function analyse(file) {
        resetResult();
        if (!file) return;
        if (file.size > MAX_BYTES) {
            showStatus("Photo is too large. Please use a photo under 10 MB.", true);
            return;
        }
        showStatus("Analysing the photo...");
        const form = new FormData();
        form.append("photo", file);
        try {
            const res = await fetch("/api/detect", { method: "POST", body: form });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
            showResult(data);
        } catch (err) {
            showStatus(err instanceof TypeError ? "Could not reach the server. Please try again." : err.message, true);
        }
    }

    function showResult(data) {
        token = data.token;
        $("result").hidden = false;
        $("resultImage").src = data.image;

        const badge = $("severityBadge");
        const sev = data.severity;
        badge.className = "badge " + sev;
        if (sev === "none") {
            badge.textContent = "No road damage detected";
            showStatus("No road damage was detected in this photo. Try a clearer, closer photo of the damaged road.");
        } else {
            badge.textContent = "Severity: " + sev.toUpperCase();
            showStatus("");
        }

        const body = $("detTable");
        body.replaceChildren();
        data.detections.forEach((d) => {
            const tr = document.createElement("tr");
            cell(tr, d.label);
            cell(tr, Math.round(d.confidence * 100) + "%");
            cell(tr, (d.area * 100).toFixed(1) + "%");
            cell(tr, d.severity);
            body.appendChild(tr);
        });
        $("detTable").closest(".table-wrap").hidden = data.detections.length === 0;

        $("reportForm").hidden = sev === "none";
        if (sev === "none") return;

        if (data.gps) {
            $("lat").value = data.gps.lat;
            $("lon").value = data.gps.lon;
            source = "exif";
            $("locNote").textContent = "Location was read from the photo. You can change it if it is wrong.";
        } else {
            $("lat").value = "";
            $("lon").value = "";
            source = "manual";
            $("locNote").textContent =
                "This photo has no GPS location. Tap 'Use my current location' or type the coordinates " +
                "(in Google Maps, long-press the spot and copy the numbers).";
        }
        $("result").scrollIntoView({ behavior: "smooth", block: "start" });
    }

    // ----------------------------------------------------------- location
    function useMyLocation() {
        if (!navigator.geolocation) {
            showStatus("Your browser cannot share its location. Please type the coordinates.", true);
            return;
        }
        $("locBtn").disabled = true;
        $("locBtn").textContent = "Finding location...";
        navigator.geolocation.getCurrentPosition(
            (pos) => {
                $("lat").value = pos.coords.latitude.toFixed(6);
                $("lon").value = pos.coords.longitude.toFixed(6);
                source = "browser";
                $("locNote").textContent = "Using your current location.";
                $("locBtn").disabled = false;
                $("locBtn").textContent = "Use my current location";
            },
            () => {
                showStatus("Could not get your location. Please allow location access or type the coordinates.", true);
                $("locBtn").disabled = false;
                $("locBtn").textContent = "Use my current location";
            },
            { enableHighAccuracy: true, timeout: 15000 }
        );
    }

    // ------------------------------------------------------------- submit
    async function submitReport() {
        const lat = parseFloat($("lat").value);
        const lon = parseFloat($("lon").value);
        if (!Number.isFinite(lat) || !Number.isFinite(lon) ||
            lat < -90 || lat > 90 || lon < -180 || lon > 180) {
            showStatus("Please enter a valid latitude and longitude.", true);
            return;
        }
        showStatus("Submitting...");
        $("submitBtn").disabled = true;
        try {
            const res = await fetch("/api/report", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    token, lat, lon, source,
                    name: $("name").value, phone: $("phone").value,
                }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || "Could not submit the report.");
            showStatus("");
            $("reportForm").hidden = true;
            $("doneMsg").textContent = "Report #" + data.id + " submitted. Thank you for helping fix our roads!";
            $("done").hidden = false;
            loadReports();
        } catch (err) {
            $("submitBtn").disabled = false;
            showStatus(err instanceof TypeError ? "Could not reach the server. Please try again." : err.message, true);
        }
    }

    // ---------------------------------------------------------------- map
    function popupContent(r) {
        const box = document.createElement("div");
        box.className = "popup";
        const title = document.createElement("strong");
        title.textContent = r.damage_type || "Road damage";
        box.appendChild(title);
        [["Severity", r.severity], ["Status", r.status], ["Reported", r.created_at]].forEach(([k, v]) => {
            const line = document.createElement("div");
            line.textContent = k + ": " + v;
            box.appendChild(line);
        });
        if (r.image) {
            const img = document.createElement("img");
            img.src = r.image;
            img.alt = "Reported damage";
            box.appendChild(img);
        }
        return box;
    }

    function initMap() {
        const mapBox = $("mapBox");
        if (!window.L) {
            mapBox.textContent = "The map could not load. Please check your internet connection.";
            return false;
        }
        map = L.map(mapBox).setView(DEFAULT_CENTER, 7);
        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors",
        }).addTo(map);
        markers = L.layerGroup().addTo(map);
        return true;
    }

    async function loadReports() {
        let reports = [];
        try {
            const res = await fetch("/api/reports");
            if (res.ok) reports = await res.json();
        } catch (e) { /* keep the page working even if this fails */ }

        $("statTotal").textContent = reports.length;
        $("statProgress").textContent = reports.filter((r) => r.status === "In progress").length;
        $("statFixed").textContent = reports.filter((r) => r.status === "Fixed").length;
        $("mapEmpty").hidden = reports.length > 0;

        if (!map) return;
        markers.clearLayers();
        const points = [];
        reports.forEach((r) => {
            if (r.lat === null || r.lon === null) return;
            L.circleMarker([r.lat, r.lon], {
                radius: 10, color: "#fff", weight: 2,
                fillColor: COLORS[r.severity] || "#2563eb", fillOpacity: 0.95,
            }).bindPopup(popupContent(r)).addTo(markers);
            points.push([r.lat, r.lon]);
        });
        if (points.length === 1) map.setView(points[0], 14);
        else if (points.length > 1) map.fitBounds(points, { padding: [30, 30], maxZoom: 15 });
    }

    // --------------------------------------------------------------- init
    function chooseFile(input) {
        const file = input.files[0];
        input.value = "";                 // lets the same photo be chosen again
        analyse(file);
    }

    $("uploadBtn").addEventListener("click", () => $("uploadInput").click());
    $("cameraBtn").addEventListener("click", () => $("cameraInput").click());
    $("uploadInput").addEventListener("change", (e) => chooseFile(e.target));
    $("cameraInput").addEventListener("change", (e) => chooseFile(e.target));
    $("locBtn").addEventListener("click", useMyLocation);
    $("submitBtn").addEventListener("click", submitReport);
    $("againBtn").addEventListener("click", () => {
        resetResult();
        $("report").scrollIntoView({ behavior: "smooth" });
    });
    ["lat", "lon"].forEach((id) => $(id).addEventListener("input", () => { source = "manual"; }));

    initMap();
    loadReports();
})();