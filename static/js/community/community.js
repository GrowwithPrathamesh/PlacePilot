import { apiRequest } from "/js/api.js";

document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("peopleSearch");
    const filters = document.querySelectorAll(".filter");
    const grid = document.getElementById("peopleGrid");
    const empty = document.getElementById("peopleEmpty");
    const loading = document.getElementById("peopleLoading");
    const errorBox = document.getElementById("peopleError");

    let selectedFilter = "all";
    let searchTimer = null;
    let activeController = null;
    let requestSequence = 0;

    async function loadMembers() {
        const sequence = ++requestSequence;

        if (activeController) {
            activeController.abort();
        }

        activeController = new AbortController();

        grid.replaceChildren();
        empty.hidden = true;
        errorBox.hidden = true;
        loading.hidden = false;

        const params = new URLSearchParams({
            role: selectedFilter,
            search: searchInput.value.trim()
        });

        try {
            const response = await apiRequest(
                `/api/v1/community/members/?${params.toString()}`,
                { signal: activeController.signal }
            );

            if (sequence !== requestSequence) return;

            const members = response?.data?.members ?? [];
            renderMembers(members);

        } catch (error) {
            if (error?.aborted || sequence !== requestSequence) return;

            grid.replaceChildren();
            empty.hidden = true;
            errorBox.textContent =
                error?.message || "Unable to load community members. Please try again.";
            errorBox.hidden = false;

        } finally {
            if (sequence === requestSequence) {
                loading.hidden = true;
            }
        }
    }

    function createElement(tag, className, content = "") {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = content;
        return element;
    }

    function addDetail(parent, text) {
        if (!text) return;

        parent.appendChild(
            createElement("p", "member-detail", text)
        );
    }

    function addTagSection(parent, heading, items) {
        if (!items || items.length === 0) return;

        const section = createElement("div", "member-section");
        section.appendChild(
            createElement("div", "member-section-title", heading)
        );

        const tags = createElement("div", "member-tags");

        items.forEach(item => {
            if (item) {
                tags.appendChild(
                    createElement("span", "member-tag", item)
                );
            }
        });

        section.appendChild(tags);
        parent.appendChild(section);
    }

    function addProfileLinks(parent, member) {
        const links = [
            { label: "GitHub", url: member.github_url },
            { label: "LinkedIn", url: member.linkedin_url },
            { label: "Portfolio", url: member.portfolio_url }
        ];

        const container = createElement("div", "member-links");

        links.forEach(item => {
            if (!item.url) return;

            try {
                const url = new URL(item.url);

                if (url.protocol !== "https:" && url.protocol !== "http:") {
                    return;
                }

                const link = createElement("a", "", item.label);
                link.href = url.href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";

                container.appendChild(link);

            } catch {
                // Ignore invalid profile URLs.
            }
        });

        if (container.children.length > 0) {
            parent.appendChild(container);
        }
    }

    function createMemberCard(member) {
        const card = createElement("article", "member-card");

        const header = createElement("div", "member-header");

        const name = member.name || "Community Member";
        const initials = name
            .trim()
            .split(/\s+/)
            .filter(Boolean)
            .slice(0, 2)
            .map(word => word[0])
            .join("")
            .toUpperCase() || "U";

        header.appendChild(
            createElement("div", "member-avatar", initials)
        );

        const info = createElement("div", "member-info");

        info.appendChild(
            createElement("h3", "", name)
        );

        const roleLabel = member.role === "TPO" ? "TPO" : "Student";

        info.appendChild(
            createElement("span", "member-role", roleLabel)
        );

        header.appendChild(info);
        card.appendChild(header);

        if (member.role === "STUDENT") {
            addDetail(card, member.department);

            if (member.batch) {
                addDetail(card, `Batch: ${member.batch}`);
            }

            if (member.target_role) {
                addDetail(card, `Target Role: ${member.target_role}`);
            }

            addTagSection(card, "Skills", member.skills || []);

            if (member.interests) {
                addTagSection(card, "Career Interests", [
                    member.interests
                ]);
            }

            addProfileLinks(card, member);

        } else if (member.role === "TPO") {
            addDetail(card, member.designation);
            addDetail(card, member.department);
        }

        return card;
    }

    function renderMembers(members) {
        grid.replaceChildren();

        if (members.length === 0) {
            empty.hidden = false;
            return;
        }

        empty.hidden = true;

        members.forEach(member => {
            grid.appendChild(createMemberCard(member));
        });
    }

    // Search with a short delay to avoid sending a request for every keystroke.
    searchInput.addEventListener("input", () => {
        clearTimeout(searchTimer);

        searchTimer = setTimeout(() => {
            loadMembers();
        }, 300);
    });

    // Student / TPO / Everyone filters.
    filters.forEach(button => {
        button.addEventListener("click", () => {
            filters.forEach(filter => {
                filter.classList.remove("active");
            });

            button.classList.add("active");
            selectedFilter = button.dataset.filter;

            loadMembers();
        });
    });

    // Load members when the page opens.
    loadMembers();
});