(function () {
    const DEFAULT_DEV_API_ORIGIN = "http://127.0.0.1:5000";
    const STATIC_DEV_PORTS = new Set(["3000", "5173", "5500", "5501", "8080"]);

    function cleanBaseUrl(value) {
        return String(value || "").trim().replace(/\/+$/, "");
    }

    function configuredBaseUrl() {
        const metaValue = document.querySelector("meta[name='api-base-url']")?.content;
        const globalValue = window.HERITAGE_API_BASE_URL;
        let storedValue = "";

        try {
            storedValue = localStorage.getItem("heritageApiBaseUrl");
        } catch (error) {
            storedValue = "";
        }

        return cleanBaseUrl(globalValue || storedValue || metaValue);
    }

    function inferredBaseUrl() {
        const configured = configuredBaseUrl();

        if (configured) {
            return configured;
        }

        if (window.location.protocol === "file:") {
            return DEFAULT_DEV_API_ORIGIN;
        }

        const isLocalHost =
            window.location.hostname === "localhost" ||
            window.location.hostname === "127.0.0.1";

        if (isLocalHost && STATIC_DEV_PORTS.has(window.location.port)) {
            return DEFAULT_DEV_API_ORIGIN;
        }

        return "";
    }

    function apiUrl(path) {
        if (/^https?:\/\//i.test(path)) {
            return path;
        }

        const normalizedPath = path.startsWith("/") ? path : `/${path}`;
        return `${inferredBaseUrl()}${normalizedPath}`;
    }

    async function json(path, options) {
        const response = await fetch(apiUrl(path), {
            ...options,
            headers: {
                Accept: "application/json",
                ...(options?.headers || {}),
            },
        });
        const bodyText = await response.text();

        if (!bodyText) {
            return {};
        }

        try {
            return JSON.parse(bodyText);
        } catch (error) {
            const bodyStart = bodyText.trim().slice(0, 80);

            if (bodyStart.startsWith("<")) {
                throw new Error(
                    "Backend returned HTML instead of JSON. Make sure the Flask backend is running and the page is using the backend URL."
                );
            }

            throw new Error(`Backend returned a non-JSON response: ${bodyStart}`);
        }
    }

    window.heritageApi = {
        baseUrl: inferredBaseUrl,
        fetch: (path, options) => fetch(apiUrl(path), options),
        json,
        url: apiUrl,
    };
})();
