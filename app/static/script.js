"use strict";

document.addEventListener("DOMContentLoaded", () => {
    const searchForm = document.querySelector(".search-page-form");
    const searchResults = document.querySelector("#search-results");
    const searchStatus = document.querySelector("#search-status");

    if (searchForm && searchResults && searchStatus && window.fetch) {
        searchForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            searchStatus.textContent = "Searching products.";

            const query = new URLSearchParams(new FormData(searchForm));

            try {
                const response = await fetch(`${searchForm.action}?${query.toString()}`, {
                    headers: { Accept: "text/html" }
                });

                if (!response.ok) {
                    searchStatus.textContent = `Search failed (HTTP ${response.status}).`;
                    return;
                }

                const documentFromResponse = new DOMParser().parseFromString(
                    await response.text(),
                    "text/html"
                );
                const updatedResults = documentFromResponse.querySelector("#search-results");

                if (!updatedResults) {
                    searchStatus.textContent = "Search response did not contain results.";
                    return;
                }

                searchResults.replaceChildren(
                    ...Array.from(updatedResults.childNodes, (node) => node.cloneNode(true))
                );
                history.replaceState(null, "", `${searchForm.action}?${query.toString()}`);
                searchStatus.textContent = "Search results updated.";
            } catch {
                searchStatus.textContent = "Search failed. Check your connection and try again.";
            }
        });
    }

    document.querySelectorAll(".archive-form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!window.confirm("Archive this product? Its stock history will be preserved.")) {
                event.preventDefault();
            }
        });
    });

    document.querySelectorAll(".stock-form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            const quantity = form.elements.namedItem("quantity");
            if (!quantity || !quantity.value || Number(quantity.value) < 1) {
                event.preventDefault();
                if (quantity) {
                    quantity.setCustomValidity("Enter a positive whole-number quantity.");
                    quantity.reportValidity();
                    quantity.addEventListener("input", () => quantity.setCustomValidity(""), { once: true });
                }
            }
        });
    });
});