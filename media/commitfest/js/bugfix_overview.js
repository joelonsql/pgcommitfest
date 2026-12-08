(() => {
    const dataElement = document.getElementById("bugfix-overview-data");
    const tooltip = document.getElementById("bugfix-tooltip");
    if (!dataElement || !tooltip) return;

    const details = JSON.parse(dataElement.textContent);
    let activeMarker = null;
    let hideTimer = null;

    function cancelHide() {
        if (hideTimer !== null) {
            clearTimeout(hideTimer);
            hideTimer = null;
        }
    }

    function hide() {
        cancelHide();
        tooltip.hidden = true;
        if (activeMarker) activeMarker.removeAttribute("aria-describedby");
        activeMarker = null;
    }

    function scheduleHide() {
        cancelHide();
        hideTimer = setTimeout(hide, 180);
    }

    function positionTooltip(marker) {
        const anchor = marker.getBoundingClientRect();
        const card = tooltip.getBoundingClientRect();
        const margin = 12;
        let left = anchor.right + margin;
        if (left + card.width > window.innerWidth - margin) {
            left = anchor.left - card.width - margin;
        }
        left = Math.max(margin, left);
        const top = Math.max(
            margin,
            Math.min(anchor.top - margin, window.innerHeight - card.height - margin),
        );
        tooltip.style.left = `${left}px`;
        tooltip.style.top = `${top}px`;
    }

    function show(marker) {
        const patch = details[marker.dataset.patchId];
        if (!patch) return;
        cancelHide();
        if (activeMarker) activeMarker.removeAttribute("aria-describedby");
        activeMarker = marker;
        tooltip.replaceChildren();

        const heading = document.createElement("h2");
        heading.textContent = "Bugfix patch";
        tooltip.append(heading);
        const list = document.createElement("dl");
        for (const [label, value] of Object.entries(patch)) {
            const term = document.createElement("dt");
            term.textContent = label;
            const description = document.createElement("dd");
            description.textContent = value || "—";
            list.append(term, description);
        }
        tooltip.append(list);
        tooltip.hidden = false;
        marker.setAttribute("aria-describedby", "bugfix-tooltip");
        positionTooltip(marker);
    }

    for (const marker of document.querySelectorAll(".bugfix-marker")) {
        marker.removeAttribute("title");
        marker.addEventListener("mouseenter", () => show(marker));
        marker.addEventListener("mouseleave", scheduleHide);
        marker.addEventListener("focus", () => show(marker));
        marker.addEventListener("blur", scheduleHide);
    }
    tooltip.addEventListener("mouseenter", cancelHide);
    tooltip.addEventListener("mouseleave", scheduleHide);
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") hide();
    });
    window.addEventListener("resize", () => {
        if (activeMarker) positionTooltip(activeMarker);
    });
})();
