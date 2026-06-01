// shared language and dark/light preference logic
// this file does not control page content; main.js and details.js render their own text

(function () {
    const THEME_KEY = "heritageTheme";
    const LANGUAGE_KEY = "heritageLanguage";
    const OLD_LANGUAGE_KEY = "preferredLanguage";

    const supportedLanguages = ["en", "sv", "de", "fr", "es", "it", "ar", "uk", "pl", "zh"];

    function getLanguage() {
        return localStorage.getItem(LANGUAGE_KEY) || localStorage.getItem(OLD_LANGUAGE_KEY) || "en";
    }

    function getTheme() {
        return localStorage.getItem(THEME_KEY) || "light";
    }

    function saveLanguage(language) {
        const safeLanguage = supportedLanguages.includes(language) ? language : "en";

        localStorage.setItem(LANGUAGE_KEY, safeLanguage);
        localStorage.setItem(OLD_LANGUAGE_KEY, safeLanguage);

        document.documentElement.lang = safeLanguage;
        document.documentElement.dir = safeLanguage === "ar" ? "rtl" : "ltr";
        document.body.classList.toggle("rtl", safeLanguage === "ar");

        const languageSelect = document.getElementById("languageSelect");

        if (languageSelect && languageSelect.value !== safeLanguage) {
            languageSelect.value = safeLanguage;
        }

        window.dispatchEvent(new CustomEvent("heritageLanguageChanged", {
            detail: {
                language: safeLanguage
            }
        }));

        return safeLanguage;
    }

    function applyTheme(theme) {
        const safeTheme = theme === "dark" ? "dark" : "light";

        localStorage.setItem(THEME_KEY, safeTheme);
        document.body.classList.toggle("dark-mode", safeTheme === "dark");

        const themeButton = document.getElementById("themeToggleButton");

        if (themeButton) {
            themeButton.textContent = safeTheme === "dark" ? "Light mode" : "Dark mode";
        }

        return safeTheme;
    }

    function initPreferenceControls() {
        const languageSelect = document.getElementById("languageSelect");
        const themeButton = document.getElementById("themeToggleButton");

        applyTheme(getTheme());

        if (languageSelect) {
            languageSelect.value = getLanguage();

            languageSelect.addEventListener("change", () => {
                saveLanguage(languageSelect.value);
            });
        }

        if (themeButton) {
            themeButton.addEventListener("click", () => {
                const nextTheme = getTheme() === "dark" ? "light" : "dark";
                applyTheme(nextTheme);
            });
        }

        saveLanguage(getLanguage());
    }

    window.HeritagePreferences = {
        getLanguage,
        getTheme,
        saveLanguage,
        applyTheme
    };

    document.addEventListener("DOMContentLoaded", initPreferenceControls);
})();
