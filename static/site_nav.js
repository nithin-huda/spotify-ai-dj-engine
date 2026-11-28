/**
 * Shared Site Navigation & Session Auth Controller
 * Hydrates the top navigation bar across Studio, Library, Acoustic Lab,
 * Profile, Login, and Register pages.
 */

async function initSiteNav() {
    const navEl = document.getElementById("site-nav");
    if (!navEl) return;

    const currentPath = window.location.pathname;
    const links = [
        { href: "/", label: "DJ Studio" },
        { href: "/library", label: "Library" },
        { href: "/analytics", label: "Acoustic Lab" },
        { href: "/profile", label: "Profile" },
    ];

    let authState = { authenticated: false, user: null };
    try {
        const res = await fetch("/api/auth/me");
        if (res.ok) {
            authState = await res.json();
        }
    } catch (err) {
        console.warn("Auth session check failed", err);
    }

    const navLinksHtml = links
        .map((item) => {
            const active = currentPath === item.href ? "active" : "";
            return `<a class="nav-link ${active}" href="${item.href}">${item.label}</a>`;
        })
        .join("");

    let authHtml = `
        <a class="nav-btn-ghost ${currentPath === "/login" ? "active" : ""}" href="/login">Log In</a>
        <a class="nav-btn-primary ${currentPath === "/register" ? "active" : ""}" href="/register">Sign Up</a>
    `;

    if (authState.authenticated && authState.user) {
        const u = authState.user;
        const initials = (u.display_name || u.username || "DJ")
            .split(/\s+/)
            .slice(0, 2)
            .map((part) => part[0]?.toUpperCase() || "")
            .join("");
        authHtml = `
            <a class="user-pill" href="/profile" title="View DJ Profile">
                <span class="user-avatar" style="background:${u.avatar_color || "#1db954"}">${initials}</span>
                <span class="user-name">${u.display_name}</span>
            </a>
            <button type="button" class="nav-btn-ghost" id="nav-logout-btn">Log Out</button>
        `;
    }

    navEl.innerHTML = `
        <div class="nav-brand">
            <a href="/" class="nav-logo-link">
                <span class="nav-logo-dot"></span>
                <span>Spotify AI DJ</span>
            </a>
        </div>
        <div class="nav-links">${navLinksHtml}</div>
        <div class="nav-auth">${authHtml}</div>
    `;

    const logoutBtn = document.getElementById("nav-logout-btn");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", async () => {
            await fetch("/api/auth/logout", { method: "POST" });
            window.location.href = "/login";
        });
    }
}

document.addEventListener("DOMContentLoaded", initSiteNav);
