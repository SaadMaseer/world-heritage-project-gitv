// details page logic only

let currentLanguage =
    new URLSearchParams(window.location.search).get("lang") ||
    localStorage.getItem("heritageLanguage") ||
    localStorage.getItem("preferredLanguage") ||
    "en";

let currentSite = null;

const languageSelect = document.getElementById("languageSelect");

const siteTitle = document.getElementById("siteTitle");
const siteImage = document.getElementById("siteImage");
const siteCategory = document.getElementById("siteCategory");
const siteRegion = document.getElementById("siteRegion");
const siteYear = document.getElementById("siteYear");
const siteCriteria = document.getElementById("siteCriteria");
const siteShortDescription = document.getElementById("siteShortDescription");
const siteFullDescription = document.getElementById("siteFullDescription");
const fullTextPanel = document.getElementById("fullTextPanel");
const readMoreBtn = document.getElementById("readMoreBtn");
const accountLink = document.getElementById("accountLink");

const muteBtn = document.getElementById("muteBtn");
const muteMessage = document.getElementById("muteMessage");

const aiForm = document.getElementById("aiForm");
const questionInput = document.getElementById("questionInput");
const aiAnswerBox = document.getElementById("aiAnswerBox");
const aiSource = document.getElementById("aiSource");
const aiAnswer = document.getElementById("aiAnswer");
const aiPremiumMessage = document.getElementById("aiPremiumMessage");

const uiText = {
    en: {
        isolatedLanding: "Dedicated World Heritage page",
        languageLabel: "Language",
        readMore: "Read More",
        readLess: "Show Less",
        muteTitle: "Visited this site?",
        muteText: "You can mute future alerts for this location if you have already visited it.",
        muteButton: "Have you visited this site? Click here to mute future alerts for this location.",
        muteSuccess: "Future alerts for this site are now muted.",
        muteError: "Could not mute this site.",
        aiTitle: "Ask about this World Heritage site",
        aiText: "The AI assistant only answers questions about this specific UNESCO site.",
        questionLabel: "Your question",
        askButton: "Ask AI",
        aiLoading: "Asking AI...",
        aiError: "Could not get an AI answer.",
        privacyNote: "Privacy note: this page uses only the subscription ID and site ID needed to provide the service.",
        missingSite: "Missing site in the link.",
        loading: "Loading UNESCO information...",
        category: "Category",
        country: "Country",
        listed: "Listed",
        criteria: "Criteria",
        summarySection: "Summary",
        integritySection: "Integrity",
        credibilitySection: "Credibility",
        protectionSection: "Protection",
        managementSection: "Management",
        moreDetailsSection: "More details",
        integrityFallback: "Detailed integrity information is not available in the current dataset.",
        credibilityFallback: "Detailed credibility information is not available in the current dataset.",
        protectionFallback: "Detailed protection information is not available in the current dataset.",
        managementFallback: "Detailed management information is not available in the current dataset.",
        unknown: "Unknown",
        close: "Close"
    },
    sv: {
        isolatedLanding: "Dedikerad världsarvssida",
        languageLabel: "Språk",
        readMore: "Läs mer",
        readLess: "Visa mindre",
        muteTitle: "Har du besökt denna plats?",
        muteText: "Du kan stänga av framtida aviseringar för denna plats om du redan har besökt den.",
        muteButton: "Har du besökt denna plats? Klicka här för att stänga av framtida aviseringar för denna plats.",
        muteSuccess: "Framtida aviseringar för denna plats är nu avstängda.",
        muteError: "Kunde inte stänga av aviseringar för denna plats.",
        aiTitle: "Fråga om detta världsarv",
        aiText: "AI-assistenten svarar bara på frågor om just denna UNESCO-plats.",
        questionLabel: "Din fråga",
        askButton: "Fråga AI",
        aiLoading: "Frågar AI...",
        aiError: "Kunde inte hämta ett AI-svar.",
        privacyNote: "Integritetsnotis: denna sida använder bara prenumerations-ID och plats-ID som behövs för tjänsten.",
        missingSite: "Plats saknas i länken.",
        loading: "Laddar UNESCO-information...",
        category: "Kategori",
        country: "Land",
        listed: "Listad",
        criteria: "Kriterier",
        summarySection: "Sammanfattning",
        integritySection: "Integritet",
        credibilitySection: "Trovärdighet",
        protectionSection: "Skydd",
        managementSection: "Förvaltning",
        moreDetailsSection: "Mer information",
        integrityFallback: "Detaljerad integritetsinformation finns inte i den aktuella dataseten.",
        credibilityFallback: "Detaljerad trovärdighetsinformation finns inte i den aktuella dataseten.",
        protectionFallback: "Detaljerad skyddsinformation finns inte i den aktuella dataseten.",
        managementFallback: "Detaljerad förvaltningsinformation finns inte i den aktuella dataseten.",
        unknown: "Okänt",
        close: "Stäng"
    }
};

function getText(key) {
    const selected = uiText[currentLanguage] || uiText.en;
    return selected[key] || uiText.en[key] || key;
}

async function translateMissingUiText(language) {
    if (uiText[language]) {
        return;
    }

    const storageKey = `heritageUiText:details:v2:${language}`;

    try {
        const storedPack = JSON.parse(localStorage.getItem(storageKey) || "null");

        if (storedPack && typeof storedPack === "object") {
            uiText[language] = storedPack;
            return;
        }
    } catch (error) {
        localStorage.removeItem(storageKey);
    }

    try {
        const data = await window.heritageApi.json("/api/translation/payload", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                payload: uiText.en,
                target_language: language,
            }),
        });

        uiText[language] = data.translated || { ...uiText.en };

        if (JSON.stringify(uiText[language]) !== JSON.stringify(uiText.en)) {
            localStorage.setItem(storageKey, JSON.stringify(uiText[language]));
        }
    } catch (error) {
        uiText[language] = { ...uiText.en };
    }
}

function getQueryParam(name) {
    return new URLSearchParams(window.location.search).get(name);
}

function saveCurrentLanguage(language) {
    currentLanguage = language || "en";
    localStorage.setItem("heritageLanguage", currentLanguage);
    localStorage.setItem("preferredLanguage", currentLanguage);
}

function applyUiLanguage() {
    document.documentElement.lang = currentLanguage;
    document.documentElement.dir = currentLanguage === "ar" ? "rtl" : "ltr";
    document.body.classList.toggle("rtl", currentLanguage === "ar");

    document.querySelectorAll("[data-i18n]").forEach((element) => {
        const key = element.getAttribute("data-i18n");
        element.textContent = getText(key);
    });

    if (languageSelect && languageSelect.value !== currentLanguage) {
        languageSelect.value = currentLanguage;
    }

    if (readMoreBtn && fullTextPanel) {
        readMoreBtn.textContent = fullTextPanel.classList.contains("hidden")
            ? getText("readMore")
            : getText("readLess");
    }
}

function firstValue(...values) {
    for (const value of values) {
        if (value !== undefined && value !== null && String(value).trim() !== "") {
            return value;
        }
    }

    return "";
}

function isValidImageUrl(value) {
    if (!value || typeof value !== "string") {
        return false;
    }

    return value.startsWith("http://") || value.startsWith("https://") || value.startsWith("/");
}

function findImageUrl(site) {
    const directImage = firstValue(
        site.image_url,
        site.imageUrl,
        site.image,
        site.thumbnail_url,
        site.thumbnail,
        site.picture,
        site.photo,
        site.media_url,
        site.image_link
    );

    if (isValidImageUrl(directImage)) {
        return directImage;
    }

    const imageArrays = [
        site.images,
        site.image_urls,
        site.gallery,
        site.media,
        site.photos,
        site.pictures
    ];

    for (const imageArray of imageArrays) {
        if (!Array.isArray(imageArray)) {
            continue;
        }

        for (const item of imageArray) {
            if (typeof item === "string" && isValidImageUrl(item)) {
                return item;
            }

            if (typeof item === "object" && item !== null) {
                const nestedImage = firstValue(
                    item.url,
                    item.image_url,
                    item.src,
                    item.href,
                    item.thumbnail,
                    item.full
                );

                if (isValidImageUrl(nestedImage)) {
                    return nestedImage;
                }
            }
        }
    }

    return "";
}

function formatCriteria(criteria) {
    if (Array.isArray(criteria)) {
        return criteria.join(", ");
    }

    return String(criteria || "");
}

function normalizeSiteData(site) {
    return {
        id: firstValue(site.id, site.site_id, site.slug, site.unique_number, site.whc_id),
        name: firstValue(site.name, site.title, site.site_name, "World Heritage"),
        image_url: findImageUrl(site),
        category: firstValue(site.category, site.type, site.site_category, site.heritage_category, ""),
        country: firstValue(site.country, site.states, site.state, site.region, ""),
        listed: firstValue(site.date_inscribed, site.inscription_year, site.year, site.listed, ""),
        criteria: formatCriteria(firstValue(site.criteria, site.criterias, site.criteria_txt, "")),
        short_description: firstValue(site.short_description, site.description, site.summary, ""),
        full_description: firstValue(site.full_description, site.long_description, site.description, site.justification, ""),
        unesco_url: firstValue(site.unesco_url, site.url, site.official_url, "")
    };
}

function splitDescriptionIntoParagraphs(description) {
    if (!description) {
        return [];
    }

    const normalized = String(description)
        .replace(/\r\n/g, "\n")
        .replace(/\r/g, "\n")
        .trim();

    const paragraphs = normalized
        .split(/\n{2,}/)
        .map((part) => part.trim())
        .filter(Boolean);

    if (paragraphs.length > 1) {
        return paragraphs;
    }

    const sentenceParts = normalized
        .split(/(?<=[.!?])\s+/u)
        .map((part) => part.trim())
        .filter(Boolean);

    if (sentenceParts.length <= 2) {
        return [normalized];
    }

    const grouped = [];
    for (let i = 0; i < sentenceParts.length; i += 2) {
        grouped.push(sentenceParts.slice(i, i + 2).join(" "));
    }

    return grouped;
}

function createDescriptionSection(title, content) {
    const section = document.createElement("section");
    const heading = document.createElement("h3");
    const paragraph = document.createElement("p");

    heading.textContent = title;
    paragraph.textContent = content;

    section.appendChild(heading);
    section.appendChild(paragraph);
    return section;
}

function sectionFromKeywords(paragraphs, keywords) {
    const lowerKeywords = keywords.map((keyword) => keyword.toLowerCase());

    for (const paragraph of paragraphs) {
        const content = paragraph.toLowerCase();

        if (lowerKeywords.some((keyword) => content.includes(keyword))) {
            return paragraph;
        }
    }

    return "";
}

function renderFullDescription(description) {
    siteFullDescription.innerHTML = "";

    const paragraphs = splitDescriptionIntoParagraphs(description);
    const usedParagraphs = new Set();
    const sections = [];

    const summaryText = currentSite.short_description || paragraphs[0] || "";

    if (summaryText) {
        sections.push({
            title: getText("summarySection"),
            content: summaryText,
        });
        usedParagraphs.add(summaryText);
    }

    const integrityText = sectionFromKeywords(paragraphs, ["integrity", "authenticity", "outstanding universal value", "value"]);
    sections.push({
        title: getText("integritySection"),
        content: integrityText || getText("integrityFallback"),
    });
    if (integrityText) {
        usedParagraphs.add(integrityText);
    }

    const credibilityText = sectionFromKeywords(paragraphs, ["criteria", "justification", "exceptional", "outstanding", "importance"]);
    sections.push({
        title: getText("credibilitySection"),
        content: credibilityText || currentSite.criteria || getText("credibilityFallback"),
    });
    if (credibilityText) {
        usedParagraphs.add(credibilityText);
    }

    const protectionText = sectionFromKeywords(paragraphs, ["protection", "preservation", "protected", "conservation", "threat"]);
    sections.push({
        title: getText("protectionSection"),
        content: protectionText || getText("protectionFallback"),
    });
    if (protectionText) {
        usedParagraphs.add(protectionText);
    }

    const managementText = sectionFromKeywords(paragraphs, ["management", "plan", "governance", "administer", "manage"]);
    sections.push({
        title: getText("managementSection"),
        content: managementText || getText("managementFallback"),
    });
    if (managementText) {
        usedParagraphs.add(managementText);
    }

    for (const paragraph of paragraphs) {
        if (!usedParagraphs.has(paragraph) && paragraph !== summaryText) {
            sections.push({
                title: getText("moreDetailsSection"),
                content: paragraph,
            });
            usedParagraphs.add(paragraph);
        }
    }

    sections.forEach((section) => {
        siteFullDescription.appendChild(
            createDescriptionSection(section.title, section.content)
        );
    });
}

async function loadSite() {
    const siteId = getQueryParam("site");

    if (!siteId) {
        siteTitle.textContent = getText("missingSite");
        siteShortDescription.textContent = "";
        return;
    }

    siteShortDescription.textContent = getText("loading");

    try {
        const data = await window.heritageApi.json(`/api/sites/${encodeURIComponent(siteId)}?lang=${encodeURIComponent(currentLanguage)}`);

        if (!data.success) {
            siteTitle.textContent = "World Heritage";
            siteShortDescription.textContent = data.error || "Site not found.";
            return;
        }

        currentSite = normalizeSiteData(data.site);
        renderSite();
    } catch (error) {
        siteTitle.textContent = "World Heritage";
        siteShortDescription.textContent = "Backend connection failed.";
        console.error(error);
    }
}

function renderSite() {
    if (!currentSite) {
        return;
    }

    document.title = currentSite.name;
    siteTitle.textContent = currentSite.name;

    if (currentSite.image_url) {
        siteImage.src = currentSite.image_url;
        siteImage.alt = currentSite.name;
        siteImage.classList.remove("hidden");
    } else {
        siteImage.removeAttribute("src");
        siteImage.classList.add("hidden");
    }

    siteCategory.textContent = currentSite.category
        ? `${getText("category")}: ${currentSite.category}`
        : "";

    siteRegion.textContent = currentSite.country
        ? `${getText("country")}: ${currentSite.country}`
        : "";

    siteYear.textContent = currentSite.listed
        ? `${getText("listed")}: ${currentSite.listed}`
        : "";

    siteCriteria.textContent = currentSite.criteria
        ? `${getText("criteria")}: ${currentSite.criteria}`
        : "";

    siteShortDescription.textContent =
        currentSite.short_description ||
        currentSite.full_description ||
        "";

    renderFullDescription(
        currentSite.full_description ||
        currentSite.short_description ||
        ""
    );

}

async function muteCurrentSite() {
    const subscriptionId = getQueryParam("subscription_id");

    if (!subscriptionId) {
        muteMessage.textContent = "Missing subscription ID.";
        return;
    }

    if (!currentSite) {
        muteMessage.textContent = "Site is not loaded yet.";
        return;
    }

    muteMessage.textContent = "Saving...";

    try {
        const data = await window.heritageApi.json(`/api/subscriptions/${subscriptionId}/mute-site`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                site_id: currentSite.id,
            }),
        });

        if (!data.success) {
            muteMessage.textContent = data.error || getText("muteError");
            return;
        }

        muteMessage.textContent = getText("muteSuccess");
    } catch (error) {
        muteMessage.textContent = getText("muteError");
        console.error(error);
    }
}

async function askAi(event) {
    event.preventDefault();

    const question = questionInput.value.trim();

    if (!question || !currentSite) {
        return;
    }

    aiAnswerBox.classList.remove("hidden");
    aiSource.textContent = getText("aiLoading");
    aiAnswer.textContent = "";

    try {
        const data = await window.heritageApi.json("/api/ai/ask", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                site_id: currentSite.id,
                question,
                language: currentLanguage,
                subscription_id: getQueryParam("subscription_id"),
            }),
        });

        if (!data.success) {
            aiSource.textContent = getText("aiError");
            aiAnswer.textContent = data.error || "";
            return;
        }

        aiSource.textContent = `Source: ${data.source}`;
        aiAnswer.textContent = data.answer;
    } catch (error) {
        aiSource.textContent = getText("aiError");
        aiAnswer.textContent = error.message;
        console.error(error);
    }
}

function createCloseButton() {
    if (document.getElementById("detailsCloseHomeBtn")) {
        return;
    }

    const closeButton = document.createElement("button");
    closeButton.id = "detailsCloseHomeBtn";
    closeButton.className = "details-close-home-btn";
    closeButton.type = "button";
    closeButton.textContent = "×";
    closeButton.setAttribute("aria-label", getText("close"));

    closeButton.addEventListener("click", () => {
        window.location.href = "/";
    });

    document.body.appendChild(closeButton);
}

function configureSubscriberControls() {
    const subscriptionId = getQueryParam("subscription_id");

    if (accountLink && subscriptionId) {
        accountLink.href = `/account?subscription_id=${encodeURIComponent(subscriptionId)}`;
    }

    if (!subscriptionId) {
        aiForm?.classList.add("hidden");
        aiPremiumMessage?.classList.remove("hidden");
        return;
    }

    aiForm?.classList.remove("hidden");
    aiPremiumMessage?.classList.add("hidden");
}

async function handleLanguageChange(language) {
    if (!language || language === currentLanguage) {
        return;
    }

    saveCurrentLanguage(language);
    await translateMissingUiText(currentLanguage);
    applyUiLanguage();
    await loadSite();
}

readMoreBtn?.addEventListener("click", () => {
    const shouldOpen = fullTextPanel.classList.contains("hidden");

    fullTextPanel.classList.toggle("hidden", !shouldOpen);
    readMoreBtn.textContent = shouldOpen ? getText("readLess") : getText("readMore");
});

muteBtn?.addEventListener("click", muteCurrentSite);
aiForm?.addEventListener("submit", askAi);

window.addEventListener("heritageLanguageChanged", (event) => {
    handleLanguageChange(event.detail?.language);
});

async function initDetailsPage() {
    saveCurrentLanguage(currentLanguage);
    createCloseButton();
    configureSubscriberControls();
    await translateMissingUiText(currentLanguage);
    applyUiLanguage();
    await loadSite();
}

initDetailsPage();
