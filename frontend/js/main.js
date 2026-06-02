let currentSite = null;
let currentLanguage =
    new URLSearchParams(window.location.search).get("lang") ||
    localStorage.getItem("heritageLanguage") ||
    localStorage.getItem("preferredLanguage") ||
    "en";

let userLocation = null;

const languageSelect = document.getElementById("languageSelect");

const teaser = document.getElementById("heritageAdTeaser");
const miniButton = document.getElementById("heritageAdMiniButton");
const openButton = document.getElementById("heritageAdOpenBtn");
const teaserMinimizeButton = document.getElementById("heritageAdMinimizeBtn");

const modalOverlay = document.getElementById("heritageModalOverlay");
const modalCloseButton = document.getElementById("heritageModalCloseBtn");
const modalMinimizeButton = document.getElementById("heritageModalMinimizeBtn");

const adLabel = document.getElementById("heritageAdLabel");
const adTitle = document.getElementById("heritageAdTitle");
const adText = document.getElementById("heritageAdText");

const modalKicker = document.getElementById("heritageModalKicker");
const modalTitle = document.getElementById("heritageModalTitle");
const modalIntro = document.getElementById("heritageModalIntro");
const modalVisitorText = document.getElementById("heritageModalVisitorText");

const countryLabel = document.getElementById("heritageCountryLabel");
const categoryLabel = document.getElementById("heritageCategoryLabel");
const listedLabel = document.getElementById("heritageListedLabel");
const criteriaLabel = document.getElementById("heritageCriteriaLabel");

const modalCountry = document.getElementById("heritageModalCountry");
const modalCategory = document.getElementById("heritageModalCategory");
const modalListed = document.getElementById("heritageModalListed");
const modalCriteria = document.getElementById("heritageModalCriteria");

const modalImage = document.getElementById("heritageModalImage");
const modalImageFallback = document.getElementById("heritageModalImageFallback");
const modalReadMore = document.getElementById("heritageModalReadMore");
const subscribeHint = document.getElementById("heritageSubscribeHint");

const subscribeForm = document.getElementById("subscribeForm");
const heritageSubscribeHint = document.getElementById("heritageSubscribeHint");
const emailInput = document.getElementById("emailInput");
const phoneInput = document.getElementById("phoneInput");
const paymentMessage = document.getElementById("paymentMessage");

const fallbackPublisherLocation = {
    latitude: 55.6050,
    longitude: 13.0038,
    source: "publisher_region",
    label: "Malmö"
};

const uiText = {
    en: {
        publisher: "Dagspressutgivarna AB",
        newspaperTitle: "Morning News",
        languageLabel: "Language",
        category: "Travel & Culture",
        articleHeadline: "Hidden history may be closer than you think",
        articleParagraphOne: "Many readers pass important cultural places without knowing their stories. Some of them are internationally protected because they represent unique parts of human history.",
        articleParagraphTwo: "Our local edition now includes short, location-based cultural information for readers who want to discover meaningful places nearby.",
        articleParagraphThree: "The service uses official World Heritage information, local language support, and optional notifications for subscribers.",
        nearbyDiscovery: "Nearby discovery",
        adTitle: "A protected World Heritage place is close to you",
        adText: "Open this short guide to see the place, its story, and why it is worth discovering.",
        modalKicker: "UNESCO World Heritage",
        readMore: "Read more",
        minimize: "Minimize",
        country: "Country",
        categoryLabel: "Category",
        listed: "Listed",
        criteria: "Criteria",
        visitorText: "Open the full guide to learn what makes this place special and why it is protected.",
        subscribeHint: "Subscribe to receive alerts when you are close to World Heritage places.",
        subscribeCta: "Get alerts near this place",
        subscribeTitle: "Get premium heritage alerts",
        subscribeText: "Enter your email and phone number, then continue securely to payment.",
        emailLabel: "Email",
        phoneLabel: "Phone number",
        subscribeButton: "Start premium subscription",
        contactRequired: "Please enter both email and phone number.",
        emailInvalid: "Please enter a valid email address.",
        phoneInvalid: "Please enter the phone number in international format, for example +46701234567.",
        creatingPayment: "Preparing secure BankID verification...",
        paymentFailed: "Could not start payment.",
        requestFailed: "Payment request failed.",
        loadingSite: "Loading nearest World Heritage site..."
    },
    sv: {
        publisher: "Dagspressutgivarna AB",
        newspaperTitle: "Morgonnyheter",
        languageLabel: "Språk",
        category: "Resor & Kultur",
        articleHeadline: "Dold historia kan finnas närmare än du tror",
        articleParagraphOne: "Många läsare passerar viktiga kulturplatser utan att känna till deras berättelser. Vissa är internationellt skyddade eftersom de representerar unika delar av mänsklighetens historia.",
        articleParagraphTwo: "Vår lokala utgåva innehåller nu kort, platsbaserad kulturinformation för läsare som vill upptäcka meningsfulla platser i närheten.",
        articleParagraphThree: "Tjänsten använder officiell världsarvsinformation, språkstöd och valfria notifieringar för prenumeranter.",
        nearbyDiscovery: "Upptäck något nära dig",
        adTitle: "En skyddad världsarvsplats finns nära dig",
        adText: "Öppna den korta guiden och se platsen, berättelsen och varför den är värd att upptäcka.",
        modalKicker: "UNESCO världsarv",
        readMore: "Läs mer",
        minimize: "Minimera",
        country: "Land",
        categoryLabel: "Kategori",
        listed: "Listad",
        criteria: "Kriterier",
        visitorText: "Öppna hela guiden för att förstå vad som gör platsen speciell och varför den skyddas.",
        subscribeHint: "Prenumerera för att få aviseringar när du är nära världsarvsplatser.",
        subscribeCta: "Få aviseringar nära denna plats",
        subscribeTitle: "Få premiumaviseringar om världsarv",
        subscribeText: "Ange din e-post och ditt telefonnummer och fortsätt säkert till betalning.",
        emailLabel: "E-post",
        phoneLabel: "Telefonnummer",
        subscribeButton: "Starta premiumprenumeration",
        contactRequired: "Ange både e-post och telefonnummer.",
        emailInvalid: "Ange en giltig e-postadress.",
        phoneInvalid: "Ange telefonnumret i internationellt format, till exempel +46701234567.",
        creatingPayment: "Förbereder säker BankID-verifiering...",
        paymentFailed: "Kunde inte starta betalningen.",
        requestFailed: "Betalningsförfrågan misslyckades.",
        loadingSite: "Laddar närmaste världsarv..."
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

    const storageKey = `heritageUiText:homepage:v2:${language}`;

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

    updateAdText();
    updateModalContent();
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

    const trimmedValue = value.trim();

    return (
        trimmedValue.startsWith("http://") ||
        trimmedValue.startsWith("https://") ||
        trimmedValue.startsWith("/")
    );
}

function findImageUrl(site) {
    if (!site) {
        return "";
    }

    const directImage = firstValue(
        site.local_image_url,
        site.cached_image_url,
        site.image_url,
        site.imageUrl,
        site.image,
        site.thumbnail_url,
        site.thumbnail,
        site.picture,
        site.photo,
        site.media_url,
        site.image_link,
        site.image_large,
        site.imageUrlLarge,
        site.logo_url
    );

    if (isValidImageUrl(directImage)) {
        return directImage.trim();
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
                return item.trim();
            }

            if (typeof item === "object" && item !== null) {
                const nestedImage = firstValue(
                    item.local_image_url,
                    item.cached_image_url,
                    item.url,
                    item.image_url,
                    item.imageUrl,
                    item.src,
                    item.href,
                    item.thumbnail,
                    item.full,
                    item.large
                );

                if (isValidImageUrl(nestedImage)) {
                    return nestedImage.trim();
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

function normalizeSiteData(rawData) {
    const site = rawData?.site || rawData?.nearest_site || rawData?.result || rawData || {};

    return {
        id: firstValue(site.id, site.site_id, site.slug, site.unique_number, site.whc_id),
        name: firstValue(site.name, site.title, site.site_name, site.en_name, "World Heritage site"),
        description: firstValue(site.description, site.short_description, site.summary, site.full_description, site.long_description, site.justification, ""),
        short_description: firstValue(site.short_description, site.description, site.summary, ""),
        full_description: firstValue(site.full_description, site.long_description, site.description, site.justification, ""),
        image_url: findImageUrl(site),
        country: firstValue(site.country, site.states, site.state, site.region, site.location, "Unknown"),
        category: firstValue(site.category, site.type, site.site_category, site.heritage_category, "World Heritage"),
        listed: firstValue(site.date_inscribed, site.inscription_year, site.year, site.listed, site.inscribed, "Unknown"),
        criteria: formatCriteria(firstValue(site.criteria, site.criterias, site.criteria_txt, site.justification_criteria, "UNESCO criteria")),
        distance_km: firstValue(site.distance_km, site.distance, ""),
        unesco_url: firstValue(site.unesco_url, site.url, site.official_url, "")
    };
}

function normalizePhone(phone) {
    return phone.replace(/\s+/g, "").replace(/-/g, "");
}

function isValidEmail(email) {
    return email.includes("@") && email.includes(".");
}

function isValidPhone(phone) {
    const cleanedPhone = normalizePhone(phone);

    if (!cleanedPhone.startsWith("+")) {
        return false;
    }

    const digitsOnly = cleanedPhone.slice(1);
    return /^\d+$/.test(digitsOnly) && digitsOnly.length >= 8 && digitsOnly.length <= 15;
}

function getBrowserLocation() {
    return new Promise((resolve) => {
        if (!navigator.geolocation) {
            resolve(null);
            return;
        }

        navigator.geolocation.getCurrentPosition(
            (position) => {
                resolve({
                    latitude: position.coords.latitude,
                    longitude: position.coords.longitude,
                    source: "browser",
                    label: "device"
                });
            },
            () => {
                resolve(null);
            },
            {
                enableHighAccuracy: false,
                timeout: 6000,
                maximumAge: 300000
            }
        );
    });
}

async function getIpLocation() {
    try {
        const data = await window.heritageApi.json(
            `/api/location/ip?fresh=${Date.now()}`,
            {
                cache: "no-store"
            }
        );

        if (!data.success && !(data.latitude || data.lat)) {
            return null;
        }

        return {
            latitude: Number(data.latitude || data.lat),
            longitude: Number(data.longitude || data.lon),
            source: "ip",
            label: [data.city, data.country].filter(Boolean).join(", ")
        };
    } catch (error) {
        return null;
    }
}

async function resolveUserLocation() {
    const ipLocation = await getIpLocation();

    if (ipLocation) {
        return ipLocation;
    }

    const browserLocation = await getBrowserLocation();

    if (browserLocation) {
        return browserLocation;
    }

    return fallbackPublisherLocation;
}

async function fetchNearestSite() {
    userLocation = await resolveUserLocation();

    const nearbyData = await window.heritageApi.json(
        `/api/sites/nearby?lat=${userLocation.latitude}&lon=${userLocation.longitude}&lang=${encodeURIComponent(currentLanguage)}`
    );

    if (!nearbyData.success) {
        throw new Error(nearbyData.error || "Could not load nearby site.");
    }

    let site = normalizeSiteData(nearbyData.site || nearbyData);

    if (site.id) {
        try {
            const detailsData = await window.heritageApi.json(`/api/sites/${encodeURIComponent(site.id)}?lang=${encodeURIComponent(currentLanguage)}`);

            if (detailsData.success) {
                const detailedSite = normalizeSiteData(detailsData.site);

                site = {
                    ...site,
                    ...detailedSite,
                    distance_km: site.distance_km || detailedSite.distance_km,
                    image_url: detailedSite.image_url || site.image_url
                };
            }
        } catch (error) {
            console.warn("Could not load detailed site data", error);
        }
    }

    return site;
}

async function loadNearestSite() {
    try {
        currentSite = await fetchNearestSite();
        updateAdText();
        updateModalContent();
    } catch (error) {
        console.error(error);
        currentSite = {
            id: "",
            name: "World Heritage",
            description: getText("loadingSite"),
            image_url: "",
            country: "Unknown",
            category: "World Heritage",
            listed: "Unknown",
            criteria: "UNESCO criteria"
        };
        updateAdText();
        updateModalContent();
    }
}

function updateAdText() {
    if (!teaser) {
        return;
    }

    const siteName = currentSite?.name || "World Heritage site";

    adLabel.textContent = getText("nearbyDiscovery");
    adTitle.textContent = `${getText("adTitle")}: ${siteName}`;
    adText.textContent = getText("adText");
    openButton.textContent = getText("readMore");

    if (miniButton) {
        miniButton.textContent = getText("nearbyDiscovery");
    }
}

function updateModalContent() {
    if (!modalOverlay || !currentSite) {
        return;
    }

    modalKicker.textContent = getText("modalKicker");
    modalTitle.textContent = currentSite.name;

    modalIntro.textContent =
        currentSite.short_description ||
        currentSite.description ||
        getText("visitorText");

    modalVisitorText.textContent = createVisitorText(currentSite);

    countryLabel.textContent = getText("country");
    categoryLabel.textContent = getText("categoryLabel");
    listedLabel.textContent = getText("listed");
    criteriaLabel.textContent = getText("criteria");

    modalCountry.textContent = currentSite.country || "Unknown";
    modalCategory.textContent = currentSite.category || "World Heritage";
    modalListed.textContent = currentSite.listed || "Unknown";
    modalCriteria.textContent = currentSite.criteria || "UNESCO criteria";

    if (subscribeHint) {
        subscribeHint.textContent = getText("subscribeHint");
    }

    modalReadMore.textContent = getText("readMore");
    modalMinimizeButton.textContent = getText("minimize");

    if (currentSite.id) {
        modalReadMore.href = `/details?site=${encodeURIComponent(currentSite.id)}&lang=${encodeURIComponent(currentLanguage)}`;
    } else {
        modalReadMore.href = "/details";
    }

    updateModalImage(currentSite);
}

async function updateModalImage(site) {
    if (!modalImage || !modalImageFallback) {
        return;
    }

    const imageUrl = site?.image_url || "";

    if (!imageUrl) {
        modalImage.removeAttribute("src");
        modalImage.classList.add("hidden");
        modalImageFallback.textContent = "No image was found in the current UNESCO data.";
        modalImageFallback.classList.remove("hidden");
        return;
    }

    modalImageFallback.classList.add("hidden");
    modalImage.classList.remove("hidden");
    modalImage.alt = site.name || "World Heritage site image";

    try {
        const cachedImageUrl = await getCachedImageUrl(site.id, imageUrl);
        modalImage.src = cachedImageUrl || imageUrl;
    } catch (error) {
        console.warn("Image cache failed. Using original image URL.", error);
        modalImage.src = imageUrl;
    }

    modalImage.onerror = () => {
        modalImage.removeAttribute("src");
        modalImage.classList.add("hidden");
        modalImageFallback.textContent = "The image could not be loaded.";
        modalImageFallback.classList.remove("hidden");
    };
}

async function getCachedImageUrl(siteId, imageUrl) {
    if (!siteId || !imageUrl || imageUrl.startsWith("/")) {
        return imageUrl;
    }

    const data = await window.heritageApi.json("/api/sites/cache-image", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            site_id: siteId,
            image_url: imageUrl,
        }),
    });

    if (!data.success || !data.local_image_url) {
        return imageUrl;
    }

    return data.local_image_url;
}

function createVisitorText(site) {
    const countryText = site.country && site.country !== "Unknown" ? ` in ${site.country}` : "";
    const distanceText = site.distance_km ? ` It is approximately ${Number(site.distance_km).toFixed(2)} km from the selected location.` : "";

    return `${site.name}${countryText} is presented as a nearby place worth discovering.${distanceText} The full guide gives more information, translation, AI help, and subscription options.`;
}

function showTeaser() {
    if (!teaser) {
        return;
    }

    teaser.classList.remove("heritage-ad-hidden");
    miniButton.classList.add("heritage-ad-hidden");
}

function minimizeTeaser() {
    teaser.classList.add("heritage-ad-hidden");
    miniButton.classList.remove("heritage-ad-hidden");
}

async function openModal() {
    if (!currentSite) {
        await loadNearestSite();
    }

    updateModalContent();
    modalOverlay.classList.remove("heritage-modal-hidden");
    document.body.style.overflow = "hidden";
}

function closeModal() {
    modalOverlay.classList.add("heritage-modal-hidden");
    document.body.style.overflow = "";
}

// this shows the subscription form without closing the heritage modal
function showSubscribeFormInsideModal() {
    if (!subscribeForm) {
        return;
    }

    subscribeForm.classList.remove("subscribe-form-hidden");
    subscribeForm.classList.add("subscribe-form-visible");

    // move the form into the modal so the user stays inside the popup window
    const subscribeBox = document.querySelector(".heritage-subscribe-box");

    if (subscribeBox && !subscribeBox.contains(subscribeForm)) {
        subscribeBox.appendChild(subscribeForm);
    }

    subscribeForm.classList.add("heritage-subscription-highlight");

    setTimeout(() => {
        subscribeForm.classList.remove("heritage-subscription-highlight");
    }, 1800);

    emailInput?.focus();
}


function focusSubscriptionForm() {
    if (!subscribeForm) {
        return;
    }

    subscribeForm.scrollIntoView({
        behavior: "smooth",
        block: "center"
    });

    subscribeForm.classList.add("heritage-subscription-highlight");

    setTimeout(() => {
        subscribeForm.classList.remove("heritage-subscription-highlight");
    }, 1800);

    emailInput?.focus();
}

function saveCheckoutNotificationContext(site) {
    if (!site?.id || !userLocation?.latitude || !userLocation?.longitude) {
        return;
    }

    localStorage.setItem(
        "heritageCheckoutContext",
        JSON.stringify({
            site_id: site.id,
            latitude: userLocation.latitude,
            longitude: userLocation.longitude,
            created_at: Date.now()
        })
    );
}

async function startCheckout(event) {
    event.preventDefault();

    const email = emailInput.value.trim();
    const phone = normalizePhone(phoneInput.value.trim());

    if (!email || !phone) {
        paymentMessage.textContent = getText("contactRequired");
        return;
    }

    if (!isValidEmail(email)) {
        paymentMessage.textContent = getText("emailInvalid");
        return;
    }

    if (!isValidPhone(phone)) {
        paymentMessage.textContent = getText("phoneInvalid");
        return;
    }

    if (!currentSite || !currentSite.id) {
        paymentMessage.textContent = getText("loadingSite");
        await loadNearestSite();

        if (!currentSite || !currentSite.id) {
            paymentMessage.textContent = "Could not connect this subscription to a heritage site.";
            return;
        }
    }

    paymentMessage.textContent = getText("creatingPayment");
    saveCheckoutNotificationContext(currentSite);

    try {
        const data = await window.heritageApi.json("/api/payments/checkout", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                email,
                phone,
                site_id: currentSite.id,
                language: currentLanguage
            }),
        });

        if (!data.success) {
            paymentMessage.textContent = data.error || getText("paymentFailed");
            return;
        }

        window.location.href = data.payment_url;
    } catch (error) {
        paymentMessage.textContent = error.message || getText("requestFailed");
        console.error(error);
    }
}

async function handleLanguageChange(language) {
    if (!language || language === currentLanguage) {
        return;
    }

    saveCurrentLanguage(language);
    await translateMissingUiText(currentLanguage);
    applyUiLanguage();
    await loadNearestSite();
}

async function initPage() {
    saveCurrentLanguage(currentLanguage);

    if (subscribeForm) {
        subscribeForm.classList.add("subscribe-form-hidden");
        subscribeForm.classList.remove("subscribe-form-visible");
    }

    if (languageSelect) {
        languageSelect.value = currentLanguage;
    }

    await translateMissingUiText(currentLanguage);
    applyUiLanguage();

    setTimeout(async () => {
        await loadNearestSite();
        showTeaser();
    }, 3000);
}

openButton?.addEventListener("click", (event) => {
    event.stopPropagation();
    openModal();
});

teaser?.addEventListener("click", (event) => {
    if (event.target === teaserMinimizeButton) {
        return;
    }

    openModal();
});

teaserMinimizeButton?.addEventListener("click", (event) => {
    event.stopPropagation();
    minimizeTeaser();
});

miniButton?.addEventListener("click", showTeaser);
modalCloseButton?.addEventListener("click", closeModal);

modalMinimizeButton?.addEventListener("click", () => {
    closeModal();
    minimizeTeaser();
});

modalOverlay?.addEventListener("click", (event) => {
    if (event.target === modalOverlay) {
        closeModal();
    }
});

/* heritageSubscribeHint?.addEventListener("click", () => {
    closeModal();
    showSubscribeForm();
    emailInput?.focus();
}); */

heritageSubscribeHint?.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();

    showSubscribeFormInsideModal();
});

subscribeForm?.addEventListener("submit", startCheckout);

document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
        closeModal();
    }
});

window.addEventListener("heritageLanguageChanged", (event) => {
    handleLanguageChange(event.detail?.language);
});

initPage();
