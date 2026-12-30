/**
 * Wholesale Lead Discovery Engine - Verified-Only Wholesale Retailer Search
 * Every contact field rendered here is either a real value returned by the
 * backend (which only ever contains what it actually confirmed on a live
 * site) or the literal string "Not publicly listed" — never a guessed
 * placeholder, so nothing shown here should ever cause a bounce.
 */

const NOT_LISTED = "Not publicly listed";

document.addEventListener("DOMContentLoaded", () => {
    // --- Application State ---
    const state = {
        query: "",
        neighborhood: "",
        city: "Manhattan",
        stateAbbr: "NY",
        priceTier: "",
        useCache: true,
        limit: 30,
        minScore: 0,
        currentPage: 1,
        pageSize: 6,
        results: [],
        history: [],
        isLoading: false
    };

    // --- DOM Elements ---
    const searchInput = document.getElementById("searchInput");
    const clearSearchBtn = document.getElementById("clearSearchBtn");
    const searchSubmitBtn = document.getElementById("searchSubmitBtn");
    const suggestionsBox = document.getElementById("suggestionsBox");

    const cacheModeBtn = document.getElementById("cacheModeBtn");
    const liveModeBtn = document.getElementById("liveModeBtn");
    const citySelect = document.getElementById("citySelect");
    const stateSelect = document.getElementById("stateSelect");
    const priceTierSelect = document.getElementById("priceTierSelect");
    const limitSelect = document.getElementById("limitSelect");

    const discoveryMessage = document.getElementById("discoveryMessage");

    const retailersGrid = document.getElementById("retailersGrid");
    const resultsCountBadge = document.getElementById("resultsCountBadge");
    const loadingSpinner = document.getElementById("loadingSpinner");
    const emptyState = document.getElementById("emptyState");
    const resetFiltersBtn = document.getElementById("resetFiltersBtn");

    const paginationBar = document.getElementById("paginationBar");
    const paginationInfo = document.getElementById("paginationInfo");
    const prevPageBtn = document.getElementById("prevPageBtn");
    const nextPageBtn = document.getElementById("nextPageBtn");
    const pageNumbers = document.getElementById("pageNumbers");

    const exportCsvBtn = document.getElementById("exportCsvBtn");
    const exportPdfBtn = document.getElementById("exportPdfBtn");

    const historyToggleBtn = document.getElementById("historyToggleBtn");
    const historyCount = document.getElementById("historyCount");
    const historyDrawer = document.getElementById("historyDrawer");
    const closeHistoryBtn = document.getElementById("closeHistoryBtn");
    const historyList = document.getElementById("historyList");

    // Modal Elements
    const retailerModal = document.getElementById("retailerModal");
    const closeModalBtn = document.getElementById("closeModalBtn");
    const modalCloseActionBtn = document.getElementById("modalCloseActionBtn");
    const toastNotification = document.getElementById("toastNotification");

    // --- Initialization ---
    initEventListeners();
    fetchRetailers();
    fetchHistory();

    // --- Event Listeners Setup ---
    function initEventListeners() {
        let debounceTimer;
        searchInput.addEventListener("input", (e) => {
            const val = e.target.value.trim();
            clearSearchBtn.style.display = val ? "block" : "none";

            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                fetchSuggestions(val);
            }, 250);
        });

        clearSearchBtn.addEventListener("click", () => {
            searchInput.value = "";
            clearSearchBtn.style.display = "none";
            suggestionsBox.style.display = "none";
            state.query = "";
            state.currentPage = 1;
            fetchRetailers();
        });

        searchSubmitBtn.addEventListener("click", () => {
            state.query = searchInput.value.trim();
            state.currentPage = 1;
            suggestionsBox.style.display = "none";
            fetchRetailers();
        });

        searchInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                state.query = searchInput.value.trim();
                state.currentPage = 1;
                suggestionsBox.style.display = "none";
                fetchRetailers();
            }
        });

        document.addEventListener("click", (e) => {
            if (!searchInput.contains(e.target) && !suggestionsBox.contains(e.target)) {
                suggestionsBox.style.display = "none";
            }
        });

        cacheModeBtn.addEventListener("click", () => setCacheMode(true));
        liveModeBtn.addEventListener("click", () => setCacheMode(false));

        citySelect.addEventListener("change", (e) => {
            state.city = e.target.value.trim();
            state.currentPage = 1;
            fetchRetailers();
        });

        stateSelect.addEventListener("change", (e) => {
            state.stateAbbr = e.target.value.trim();
            state.currentPage = 1;
            fetchRetailers();
        });

        priceTierSelect.addEventListener("change", (e) => {
            state.priceTier = e.target.value;
            state.currentPage = 1;
            fetchRetailers();
        });

        limitSelect.addEventListener("change", (e) => {
            state.limit = parseInt(e.target.value, 10);
            state.currentPage = 1;
            fetchRetailers();
        });

        resetFiltersBtn.addEventListener("click", () => {
            searchInput.value = "";
            clearSearchBtn.style.display = "none";
            state.query = "";
            state.neighborhood = "";
            state.city = "Manhattan";
            state.stateAbbr = "NY";
            citySelect.value = "Manhattan";
            stateSelect.value = "NY";
            state.priceTier = "";
            priceTierSelect.value = "";
            state.limit = 30;
            limitSelect.value = "30";
            fetchRetailers();
        });

        prevPageBtn.addEventListener("click", () => {
            if (state.currentPage > 1) {
                state.currentPage--;
                renderCards();
                window.scrollTo({ top: 200, behavior: "smooth" });
            }
        });

        nextPageBtn.addEventListener("click", () => {
            const totalPages = Math.ceil(state.results.length / state.pageSize);
            if (state.currentPage < totalPages) {
                state.currentPage++;
                renderCards();
                window.scrollTo({ top: 200, behavior: "smooth" });
            }
        });

        exportCsvBtn.addEventListener("click", handleExportCsv);
        exportPdfBtn.addEventListener("click", handleExportPdf);

        historyToggleBtn.addEventListener("click", () => {
            historyDrawer.style.display = "flex";
            fetchHistory();
        });

        closeHistoryBtn.addEventListener("click", () => {
            historyDrawer.style.display = "none";
        });

        historyDrawer.addEventListener("click", (e) => {
            if (e.target === historyDrawer) {
                historyDrawer.style.display = "none";
            }
        });

        closeModalBtn.addEventListener("click", () => retailerModal.style.display = "none");
        modalCloseActionBtn.addEventListener("click", () => retailerModal.style.display = "none");
        retailerModal.addEventListener("click", (e) => {
            if (e.target === retailerModal) {
                retailerModal.style.display = "none";
            }
        });
    }

    // --- Search & Data Fetching ---
    async function fetchRetailers() {
        setLoading(true);
        hideDiscoveryMessage();
        try {
            const params = new URLSearchParams({
                q: state.query,
                neighborhood: state.neighborhood,
                city: state.city,
                state: state.stateAbbr,
                price_tier: state.priceTier,
                use_cache: state.useCache,
                limit: state.limit,
                min_score: state.minScore
            });

            const res = await fetch(`/api/search?${params.toString()}`);
            if (!res.ok) throw new Error("Failed to fetch retailers");
            const data = await res.json();

            state.results = data.results || [];
            if (data.message) {
                showDiscoveryMessage(data.message);
            }
            updateResultsMeta();
            renderCards();
            fetchHistory();
        } catch (err) {
            console.error("Search error:", err);
            showToast("Search failed. Please try again.");
        } finally {
            setLoading(false);
        }
    }

    async function fetchSuggestions(val) {
        try {
            const res = await fetch(`/api/suggestions?q=${encodeURIComponent(val)}`);
            if (!res.ok) return;
            const data = await res.json();
            renderSuggestions(data.suggestions || []);
        } catch (err) {
            console.error("Suggestions error:", err);
        }
    }

    function renderSuggestions(suggestions) {
        if (!suggestions || suggestions.length === 0) {
            suggestionsBox.style.display = "none";
            return;
        }

        suggestionsBox.innerHTML = suggestions.map(s => `
            <div class="suggestion-item" data-query="${escapeHtml(s.query)}">
                <span class="suggestion-title">${escapeHtml(s.title)}</span>
                <span class="suggestion-category">${escapeHtml(s.category)}</span>
            </div>
        `).join("");

        suggestionsBox.querySelectorAll(".suggestion-item").forEach(item => {
            item.addEventListener("click", () => {
                const queryVal = item.getAttribute("data-query");
                searchInput.value = queryVal;
                clearSearchBtn.style.display = "block";
                suggestionsBox.style.display = "none";
                state.query = queryVal;
                state.currentPage = 1;
                fetchRetailers();
            });
        });

        suggestionsBox.style.display = "block";
    }

    async function fetchHistory() {
        try {
            const res = await fetch("/api/history?limit=10");
            if (!res.ok) return;
            const data = await res.json();
            state.history = data.history || [];
            historyCount.textContent = state.history.length;
            renderHistoryList();
        } catch (err) {
            console.error("History error:", err);
        }
    }

    function renderHistoryList() {
        if (state.history.length === 0) {
            historyList.innerHTML = `<p style="font-size:12px; color:var(--text-muted); text-align:center; padding:20px 0;">No past searches recorded yet.</p>`;
            return;
        }

        historyList.innerHTML = state.history.map(item => `
            <div class="history-item" data-query="${escapeHtml(item.query)}" data-nh="${escapeHtml(item.neighborhood)}">
                <div class="history-query">${escapeHtml(item.query)}</div>
                <div class="history-meta">
                    <span>${escapeHtml(item.neighborhood)} • ${item.result_count} Found</span>
                    <span>${item.timestamp.split(' ')[0]}</span>
                </div>
            </div>
        `).join("");

        historyList.querySelectorAll(".history-item").forEach(el => {
            el.addEventListener("click", () => {
                const q = el.getAttribute("data-query");
                const nh = el.getAttribute("data-nh");
                searchInput.value = q === "All Contemporary Accounts" ? "" : q;
                state.query = searchInput.value;
                state.neighborhood = (nh === "All NYC" || nh === "") ? "" : nh;

                historyDrawer.style.display = "none";
                state.currentPage = 1;
                fetchRetailers();
            });
        });
    }

    // --- Render Retailer Cards & Pagination ---
    function renderCards() {
        if (state.results.length === 0) {
            retailersGrid.innerHTML = "";
            emptyState.style.display = "block";
            paginationBar.style.display = "none";
            return;
        }

        emptyState.style.display = "none";
        paginationBar.style.display = "flex";

        const totalPages = Math.ceil(state.results.length / state.pageSize);
        if (state.currentPage > totalPages) state.currentPage = totalPages || 1;

        const startIndex = (state.currentPage - 1) * state.pageSize;
        const endIndex = Math.min(startIndex + state.pageSize, state.results.length);
        const currentSlice = state.results.slice(startIndex, endIndex);

        retailersGrid.innerHTML = currentSlice.map(r => {
            const wholesaleEmail = r.wholesale_email || "";
            const generalEmail = r.support_email || r.contact_email || "";
            const primaryEmail = wholesaleEmail || generalEmail;
            const emailLabel = wholesaleEmail ? "Wholesale Email (Verified)" : "General Email (Verified)";
            const tierText = r.priority_tier || "Needs Manual Review";
            const tierClass = tierToBadgeClass(tierText);

            return `
                <div class="retailer-card" data-id="${r.id}">
                    <div class="card-top">
                        <div>
                            <h3 class="card-store-name">${escapeHtml(r.store_name)}</h3>
                            <div class="card-neighborhood">${escapeHtml(r.neighborhood || NOT_LISTED)}</div>
                        </div>
                        <span class="fit-score-badge ${tierClass}">${escapeHtml(tierText)}</span>
                    </div>

                    <div class="card-why-fits">
                        ${escapeHtml(truncate(r.why_it_fits, 180))}
                    </div>

                    <div class="card-details-grid">
                        <div class="card-detail-item">
                            <span class="label">Phone</span>
                            <span class="value">${escapeHtml(r.phone || NOT_LISTED)}</span>
                        </div>
                        <div class="card-detail-item">
                            <span class="label">${emailLabel}</span>
                            <span class="value" title="${escapeHtml(primaryEmail || NOT_LISTED)}">${escapeHtml(truncate(primaryEmail || NOT_LISTED, 26))}</span>
                        </div>
                    </div>

                    <div class="card-footer">
                        <button class="btn-inspect">
                            Full Verification Details &rarr;
                        </button>
                    </div>
                </div>
            `;
        }).join("");

        retailersGrid.querySelectorAll(".retailer-card").forEach(card => {
            card.addEventListener("click", () => {
                const id = parseInt(card.getAttribute("data-id"), 10);
                openRetailerModal(id);
            });
        });

        paginationInfo.textContent = `Showing ${startIndex + 1}–${endIndex} of ${state.results.length} Accounts`;
        prevPageBtn.disabled = state.currentPage === 1;
        nextPageBtn.disabled = state.currentPage === totalPages;

        pageNumbers.innerHTML = "";
        for (let i = 1; i <= totalPages; i++) {
            const numBtn = document.createElement("button");
            numBtn.className = `page-num-btn ${i === state.currentPage ? 'active' : ''}`;
            numBtn.textContent = i;
            numBtn.addEventListener("click", () => {
                state.currentPage = i;
                renderCards();
                window.scrollTo({ top: 200, behavior: "smooth" });
            });
            pageNumbers.appendChild(numBtn);
        }
    }

    // --- Modal Deep-Dive: only ever shows real values or "Not publicly listed" ---
    function openRetailerModal(retailerId) {
        const retailer = state.results.find(r => r.id === retailerId);
        if (!retailer) return;

        document.getElementById("modalStoreName").textContent = retailer.store_name;
        document.getElementById("modalNeighborhood").textContent = `${retailer.neighborhood || NOT_LISTED} • NYC`;

        const scoreBadge = document.getElementById("modalScoreBadge");
        scoreBadge.textContent = retailer.priority_tier || "Needs Manual Review";

        document.getElementById("modalWhyFits").textContent = retailer.why_it_fits || "Not yet checked.";

        // Verified Social Links only — no fallback guesses
        const socialPillsBox = document.getElementById("modalSocialPills");
        const socials = [];
        if (retailer.instagram) socials.push({ name: "Instagram", url: retailer.instagram, icon: "📸" });
        if (retailer.tiktok) socials.push({ name: "TikTok", url: retailer.tiktok, icon: "🎵" });
        if (retailer.facebook) socials.push({ name: "Facebook", url: retailer.facebook, icon: "📘" });
        if (retailer.pinterest) socials.push({ name: "Pinterest", url: retailer.pinterest, icon: "📌" });
        if (retailer.linkedin) socials.push({ name: "LinkedIn", url: retailer.linkedin, icon: "💼" });

        socialPillsBox.innerHTML = socials.length
            ? socials.map(s => `
                <a href="${escapeHtml(s.url)}" target="_blank" class="social-pill">
                    <span>${s.icon}</span> ${s.name}
                </a>
            `).join("")
            : `<span class="social-pill" style="opacity:0.6;">${NOT_LISTED}</span>`;

        document.getElementById("modalWholesaleEmail").textContent = retailer.wholesale_email || NOT_LISTED;
        document.getElementById("modalSupportEmail").textContent = retailer.support_email || retailer.contact_email || NOT_LISTED;
        document.getElementById("modalPhone").textContent = retailer.phone || NOT_LISTED;
        document.getElementById("modalAddress").textContent = retailer.address || NOT_LISTED;
        document.getElementById("modalCorridor").textContent = retailer.neighborhood || NOT_LISTED;

        document.getElementById("modalBuyer").textContent = retailer.owner_name || NOT_LISTED;
        document.getElementById("modalCategories").textContent = retailer.womens_categories || retailer.store_positioning || NOT_LISTED;

        document.getElementById("modalDate").textContent = retailer.date_verified || NOT_LISTED;

        const webLink = document.getElementById("modalWebsiteLink");
        if (retailer.website) {
            webLink.href = retailer.website;
            webLink.style.display = "inline-flex";
        } else {
            webLink.style.display = "none";
        }

        retailerModal.style.display = "flex";
    }

    // --- Export Handlers ---
    function handleExportCsv() {
        const params = new URLSearchParams({
            q: state.query,
            neighborhood: state.neighborhood,
            use_cache: state.useCache,
            min_score: state.minScore
        });
        showToast("Generating CSV Spreadsheet...");
        window.location.href = `/api/export/csv?${params.toString()}`;
    }

    function handleExportPdf() {
        const params = new URLSearchParams({
            q: state.query,
            neighborhood: state.neighborhood,
            use_cache: state.useCache,
            min_score: state.minScore
        });
        showToast("Preparing PDF Report...");
        window.location.href = `/api/export/pdf?${params.toString()}`;
    }

    // --- Helper Functions ---
    function setCacheMode(useCache) {
        state.useCache = useCache;
        cacheModeBtn.classList.toggle("active", useCache);
        liveModeBtn.classList.toggle("active", !useCache);
        state.currentPage = 1;
        fetchRetailers();
    }

    function updateResultsMeta() {
        resultsCountBadge.textContent = `${state.results.length} Found`;
    }

    function showDiscoveryMessage(msg) {
        discoveryMessage.textContent = msg;
        discoveryMessage.style.display = "block";
    }

    function hideDiscoveryMessage() {
        discoveryMessage.style.display = "none";
        discoveryMessage.textContent = "";
    }

    function setLoading(isLoading) {
        state.isLoading = isLoading;
        loadingSpinner.style.display = isLoading ? "block" : "none";
        retailersGrid.style.opacity = isLoading ? "0.3" : "1";
    }

    function showToast(msg) {
        toastNotification.textContent = msg;
        toastNotification.style.display = "block";
        setTimeout(() => {
            toastNotification.style.display = "none";
        }, 3000);
    }

    function tierToBadgeClass(tierText) {
        // Covers both vocabularies the backend produces: seeded accounts use
        // "Category Match: Contact {Fully|Partially} Verified" / "Unverified";
        // live-discovered leads use "Needs Manual Review: {Strong|Partial|Low}
        // Signal". Anything unrecognized falls back to the muted "good" style
        // rather than defaulting to a falsely-confident color.
        const t = (tierText || "").toLowerCase();
        if (t.includes("fully verified") || t.includes("strong signal")) return "badge-elite";
        if (t.includes("partially verified") || t.includes("partial signal")) return "badge-high";
        return "badge-good";
    }

    function truncate(str, len) {
        if (!str) return "";
        return str.length > len ? str.substring(0, len) + "..." : str;
    }

    function escapeHtml(str) {
        if (!str) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
});
