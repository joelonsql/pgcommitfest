(() => {
    const dataElement = document.getElementById("bugfix-overview-data");
    const tooltip = document.getElementById("bugfix-bubble-tooltip");
    const dialog = document.getElementById("bugfix-group-dialog");
    if (!dataElement || !tooltip || !dialog) return;

    const groups = JSON.parse(dataElement.textContent);
    const title = document.getElementById("bugfix-group-title");
    const meta = document.getElementById("bugfix-group-meta");
    const search = document.getElementById("bugfix-dialog-search");
    const resultCount = document.getElementById("bugfix-dialog-result-count");
    const tableHead = document.getElementById("bugfix-dialog-head");
    const tableBody = document.getElementById("bugfix-dialog-body");
    const closeButton = document.getElementById("bugfix-dialog-close");
    const visibleTotal = document.getElementById("bugfix-visible-total");
    const unratedCount = document.getElementById("bugfix-unrated-count");
    const productionOnly = document.getElementById("bugfix-production-only");
    const filterButtons = [...document.querySelectorAll(".bugfix-status-filter")];
    const bubbles = [...document.querySelectorAll(".bugfix-bubble")];
    const columns = [
        "Patch",
        "ID",
        "Reported in production",
        "Status",
        "Commitfest",
        "Tags",
        "Likelihood",
        "Severity",
        "Ver",
        "CI status",
        "Stats",
        "Author",
        "Reviewers",
        "Committer",
        "Num cfs",
        "Latest mail",
    ];
    const collator = new Intl.Collator(undefined, {
        numeric: true,
        sensitivity: "base",
    });
    const levelRank = { Unknown: 0, Low: 1, Medium: 2, High: 3 };
    let activeBubble = null;
    let tooltipBubble = null;
    let activeGroup = null;
    let sortColumn = "Reported in production";
    let sortDirection = -1;

    function visibleGroup(group) {
        if (!productionOnly.checked) return group;
        const patches = group.patches.filter(
            (patch) => patch["Reported in production"] === "YES",
        );
        return { ...group, patches, count: patches.length };
    }

    function hideTooltip() {
        tooltip.hidden = true;
        if (tooltipBubble) tooltipBubble.removeAttribute("aria-describedby");
        tooltipBubble = null;
    }

    function positionTooltip(bubble) {
        const anchor = bubble.getBoundingClientRect();
        const card = tooltip.getBoundingClientRect();
        const margin = 10;
        let left = anchor.right + margin;
        if (left + card.width > window.innerWidth - margin) {
            left = anchor.left - card.width - margin;
        }
        left = Math.max(margin, left);
        const top = Math.max(
            margin,
            Math.min(anchor.top, window.innerHeight - card.height - margin),
        );
        tooltip.style.left = `${left}px`;
        tooltip.style.top = `${top}px`;
    }

    function showTooltip(bubble) {
        if (dialog.open) return;
        const source = groups[bubble.dataset.groupKey];
        if (!source) return;
        const group = visibleGroup(source);
        hideTooltip();
        tooltipBubble = bubble;
        const heading = document.createElement("strong");
        heading.textContent = group.title;
        const count = document.createElement("span");
        count.textContent = `${group.count} ${group.count === 1 ? "patch" : "patches"}`;
        tooltip.replaceChildren(heading, count);
        tooltip.hidden = false;
        bubble.setAttribute("aria-describedby", "bugfix-bubble-tooltip");
        positionTooltip(bubble);
    }

    function updateSortHeaders() {
        for (const header of tableHead.querySelectorAll("th")) {
            const column = header.dataset.column;
            const isSorted = column === sortColumn;
            header.setAttribute(
                "aria-sort",
                isSorted ? (sortDirection > 0 ? "ascending" : "descending") : "none",
            );
            const button = header.querySelector("button");
            button.textContent = `${column}${isSorted ? (sortDirection > 0 ? " ↑" : " ↓") : ""}`;
        }
    }

    function renderRows() {
        if (!activeGroup) return;
        const needle = search.value.trim().toLocaleLowerCase();
        const matching = activeGroup.patches.filter((patch) =>
            !needle || columns.some((column) =>
                String(patch[column] ?? "").toLocaleLowerCase().includes(needle),
            ),
        );
        matching.sort((a, b) => {
            let comparison;
            if (sortColumn === "ID" || sortColumn === "Num cfs") {
                comparison = Number(a[sortColumn]) - Number(b[sortColumn]);
            } else if (sortColumn === "Likelihood" || sortColumn === "Severity") {
                comparison = (levelRank[a[sortColumn]] ?? 0) -
                    (levelRank[b[sortColumn]] ?? 0);
            } else {
                comparison = collator.compare(
                    String(a[sortColumn] ?? ""),
                    String(b[sortColumn] ?? ""),
                );
            }
            return comparison * sortDirection || Number(a.id) - Number(b.id);
        });

        const fragment = document.createDocumentFragment();
        for (const patch of matching) {
            const row = document.createElement("tr");
            row.dataset.href = patch.url;
            for (const column of columns) {
                const cell = document.createElement("td");
                if (column === "Patch") {
                    const link = document.createElement("a");
                    link.href = patch.url;
                    link.textContent = patch[column] || "—";
                    cell.append(link);
                } else {
                    cell.textContent = patch[column] || "—";
                }
                row.append(cell);
            }
            fragment.append(row);
        }
        if (matching.length === 0) {
            const row = document.createElement("tr");
            row.className = "bugfix-no-results";
            const cell = document.createElement("td");
            cell.colSpan = columns.length;
            cell.textContent = "No patches match this search.";
            row.append(cell);
            fragment.append(row);
        }
        tableBody.replaceChildren(fragment);
        resultCount.textContent = needle
            ? `Showing ${matching.length} of ${activeGroup.count}`
            : `${activeGroup.count} ${activeGroup.count === 1 ? "patch" : "patches"}`;
        updateSortHeaders();
    }

    function openGroup(bubble) {
        const source = groups[bubble.dataset.groupKey];
        if (!source) return;
        const group = visibleGroup(source);
        hideTooltip();
        activeBubble = bubble;
        activeGroup = group;
        sortColumn = "Reported in production";
        sortDirection = -1;
        search.value = "";
        title.textContent = group.title;
        meta.textContent = `${group.count} ${group.count === 1 ? "patch" : "patches"}.  Choose a row to open its patch page.`;
        renderRows();
        dialog.showModal();
        search.focus();
    }

    function applyFilters(status) {
        hideTooltip();
        let allCount = 0;
        const statusCounts = new Map();
        for (const bubble of bubbles) {
            const group = visibleGroup(groups[bubble.dataset.groupKey]);
            const count = group.count;
            allCount += count;
            statusCounts.set(bubble.dataset.status,
                (statusCounts.get(bubble.dataset.status) || 0) + count);
            bubble.dataset.count = count;
            bubble.querySelector(".bugfix-bubble-count").textContent = count;
            bubble.style.setProperty("--bugfix-bubble-size",
                `${Math.max(28, Math.round(18 * Math.sqrt(count)))}px`);
            const place = group.severity === "Unrated"
                ? `unrated ${count === 1 ? "patch" : "patches"}.`
                : `${count === 1 ? "patch" : "patches"}.  ${group.severity} severity, ${group.likelihood} likelihood.`;
            bubble.setAttribute("aria-label", `${group.status}: ${count} ${place}`);
            bubble.hidden = count === 0 ||
                (status !== "all" && bubble.dataset.status !== status);
        }
        for (const button of filterButtons) {
            button.setAttribute("aria-pressed", String(button.dataset.status === status));
            const count = button.dataset.status === "all"
                ? allCount : (statusCounts.get(button.dataset.status) || 0);
            button.querySelector("small").textContent = `(${count})`;
        }

        let total = 0;
        for (const cell of document.querySelectorAll(".bugfix-cell")) {
            const count = [...cell.querySelectorAll(".bugfix-bubble:not([hidden])")]
                .reduce((sum, bubble) => sum + Number(bubble.dataset.count), 0);
            total += count;
            cell.querySelector(".bugfix-cell-count").textContent = count;
            cell.querySelector(".bugfix-empty-cell").hidden = count !== 0;
            cell.setAttribute(
                "aria-label",
                `${cell.dataset.severity} severity, ${cell.dataset.likelihood} likelihood: ${count} ${count === 1 ? "patch" : "patches"}`,
            );
        }
        if (unratedCount) {
            const unrated = unratedCount.closest(".bugfix-unrated");
            const count = [...unrated.querySelectorAll(".bugfix-bubble:not([hidden])")]
                .reduce((sum, bubble) => sum + Number(bubble.dataset.count), 0);
            total += count;
            unratedCount.textContent = count;
            unrated.querySelector(".bugfix-empty-cell").hidden = count !== 0;
        }
        visibleTotal.textContent = total;
    }

    const headerRow = document.createElement("tr");
    for (const column of columns) {
        const header = document.createElement("th");
        header.scope = "col";
        header.dataset.column = column;
        const button = document.createElement("button");
        button.type = "button";
        button.addEventListener("click", () => {
            if (sortColumn === column) {
                sortDirection *= -1;
            } else {
                sortColumn = column;
                sortDirection = [
                    "Reported in production",
                    "Likelihood",
                    "Severity",
                    "Latest mail",
                ].includes(column) ? -1 : 1;
            }
            renderRows();
        });
        header.append(button);
        headerRow.append(header);
    }
    tableHead.append(headerRow);

    for (const bubble of bubbles) {
        bubble.addEventListener("mouseenter", () => showTooltip(bubble));
        bubble.addEventListener("mouseleave", hideTooltip);
        bubble.addEventListener("focus", () => showTooltip(bubble));
        bubble.addEventListener("blur", hideTooltip);
        bubble.addEventListener("click", () => openGroup(bubble));
    }
    for (const button of filterButtons) {
        button.addEventListener("click", () => {
            const selected = document.querySelector('.bugfix-status-filter[aria-pressed="true"]');
            const status = selected === button && button.dataset.status !== "all"
                ? "all"
                : button.dataset.status;
            applyFilters(status);
        });
    }
    productionOnly.addEventListener("change", () => {
        const selected = document.querySelector('.bugfix-status-filter[aria-pressed="true"]');
        applyFilters(selected.dataset.status);
    });
    search.addEventListener("input", renderRows);
    closeButton.addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (event) => {
        if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener("close", () => {
        activeGroup = null;
        if (activeBubble) activeBubble.focus({ preventScroll: true });
        hideTooltip();
    });
    tableBody.addEventListener("click", (event) => {
        if (event.target.closest("a")) return;
        const row = event.target.closest("tr[data-href]");
        if (row) window.location.assign(row.dataset.href);
    });
    window.addEventListener("resize", () => {
        if (tooltipBubble) positionTooltip(tooltipBubble);
    });
})();
