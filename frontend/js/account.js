const subscriptionIdInput = document.getElementById("subscriptionIdInput");
const personalNumberInput = document.getElementById("accountPersonalNumberInput");
const startBankidButton = document.getElementById("accountStartBankidButton");
const openBankidLink = document.getElementById("accountOpenBankidLink");
const logoutButton = document.getElementById("accountLogoutButton");
const bankidMessage = document.getElementById("accountBankidMessage");
const accountPanel = document.getElementById("accountPanel");

const subscriptionIdText = document.getElementById("accountSubscriptionId");
const accountStatus = document.getElementById("accountStatus");
const detailsForm = document.getElementById("accountDetailsForm");
const nameInput = document.getElementById("accountNameInput");
const emailInput = document.getElementById("accountEmailInput");
const phoneInput = document.getElementById("accountPhoneInput");
const detailsMessage = document.getElementById("accountDetailsMessage");

const visitedSiteForm = document.getElementById("visitedSiteForm");
const visitedSiteInput = document.getElementById("visitedSiteInput");
const muteVisitedSiteInput = document.getElementById("muteVisitedSiteInput");
const visitedSiteList = document.getElementById("visitedSiteList");
const visitedSiteMessage = document.getElementById("visitedSiteMessage");

const notificationSiteList = document.getElementById("notificationSiteList");
const notificationMessage = document.getElementById("notificationMessage");
const deleteAccountButton = document.getElementById("deleteAccountButton");
const deleteAccountMessage = document.getElementById("deleteAccountMessage");

const POLL_INTERVAL_MS = 2000;
const MAX_POLL_ATTEMPTS = 90;

let subscription = null;
let pollingStopped = false;
let pollAttempts = 0;

function getSubscriptionId() {
    return subscriptionIdInput.value.trim();
}

function normalizePersonalNumber(value) {
    return String(value || "").replace(/[\s-]/g, "");
}

function delay(milliseconds) {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function setReadyForBankid(message) {
    pollingStopped = true;
    startBankidButton.disabled = false;
    personalNumberInput.disabled = false;
    openBankidLink.classList.add("hidden");
    bankidMessage.textContent = message;
}

function showBankidRequired(message) {
    accountPanel.classList.add("hidden");
    logoutButton.classList.add("hidden");
    setReadyForBankid(message || "Complete BankID authentication to manage this account.");
}

async function accountJson(path, options) {
    const data = await window.heritageApi.json(path, options);

    if (data.requires_bankid) {
        showBankidRequired(data.error);
    }

    return data;
}

function renderSiteList(target, sites, emptyText, withControls) {
    target.innerHTML = "";

    if (!sites.length) {
        const item = document.createElement("li");
        item.className = "account-site-empty";
        item.textContent = emptyText;
        target.appendChild(item);
        return;
    }

    sites.forEach((site) => {
        const item = document.createElement("li");
        const text = document.createElement("span");
        text.textContent = site.country
            ? `${site.name} (${site.country})`
            : site.name;
        item.appendChild(text);

        if (withControls) {
            const button = document.createElement("button");
            button.type = "button";
            button.className = site.muted ? "secondary-button" : "danger-button";
            button.textContent = site.muted ? "Resume alerts" : "Mute alerts";
            button.addEventListener("click", () => updateSiteNotifications(site.id, !site.muted));
            item.appendChild(button);
        }

        target.appendChild(item);
    });
}

function renderAccount() {
    if (!subscription) {
        return;
    }

    accountPanel.classList.remove("hidden");
    logoutButton.classList.remove("hidden");
    subscriptionIdText.textContent = subscription.id;
    accountStatus.textContent = subscription.active ? "Premium active" : "Inactive";
    nameInput.value = subscription.display_name || "";
    emailInput.value = subscription.email || "";
    phoneInput.value = subscription.phone || "";

    renderSiteList(
        visitedSiteList,
        subscription.visited_sites || [],
        "No visited places have been saved yet.",
        false
    );
    renderSiteList(
        notificationSiteList,
        subscription.notification_sites || [],
        "No heritage sites are connected to this account yet.",
        true
    );
}

async function loadAccount() {
    const subscriptionId = getSubscriptionId();

    if (!subscriptionId) {
        showBankidRequired("Enter your subscription ID.");
        return;
    }

    bankidMessage.textContent = "Loading your account...";

    try {
        const data = await accountJson(`/api/subscriptions/${encodeURIComponent(subscriptionId)}`);

        if (!data.success) {
            bankidMessage.textContent = data.error || "Could not load this account.";
            return;
        }

        subscription = data.subscription;
        bankidMessage.textContent = "BankID authentication completed.";
        renderAccount();
    } catch (error) {
        bankidMessage.textContent = error.message;
    }
}

async function startBankid() {
    const subscriptionId = getSubscriptionId();
    const personalNumber = normalizePersonalNumber(personalNumberInput.value);

    if (!subscriptionId) {
        bankidMessage.textContent = "Enter your subscription ID.";
        return;
    }

    if (!/^\d{12}$/.test(personalNumber)) {
        bankidMessage.textContent = "Enter 12 digits in YYYYMMDDXXXX format.";
        return;
    }

    startBankidButton.disabled = true;
    personalNumberInput.disabled = true;
    accountPanel.classList.add("hidden");
    bankidMessage.textContent = "Starting BankID...";
    pollingStopped = false;
    pollAttempts = 0;

    try {
        const data = await window.heritageApi.json("/bankid/auth", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                personalNumber,
            }),
        });

        if (!data.success) {
            setReadyForBankid(data.error || "Could not start BankID.");
            return;
        }

        if (data.autoStartToken) {
            openBankidLink.href = `bankid:///?autostarttoken=${encodeURIComponent(data.autoStartToken)}&redirect=null`;
            openBankidLink.classList.remove("hidden");
        }

        bankidMessage.textContent = "Open BankID and approve the authentication.";
        await pollBankid(data.orderRef);
    } catch (error) {
        setReadyForBankid(error.message || "Could not start BankID.");
    }
}

async function pollBankid(orderRef) {
    while (!pollingStopped && pollAttempts < MAX_POLL_ATTEMPTS) {
        await delay(POLL_INTERVAL_MS);
        pollAttempts += 1;

        try {
            const data = await window.heritageApi.json("/bankid/collect", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    orderRef,
                }),
            });

            if (!data.success) {
                setReadyForBankid(data.error || "BankID authentication failed.");
                return;
            }

            if (data.status === "complete") {
                pollingStopped = true;
                personalNumberInput.value = "";
                personalNumberInput.disabled = false;
                startBankidButton.disabled = false;
                openBankidLink.classList.add("hidden");
                await loadAccount();
                return;
            }

            if (data.status === "failed") {
                setReadyForBankid("BankID authentication failed. Start again.");
                return;
            }

            bankidMessage.textContent = "Waiting for BankID authentication...";
        } catch (error) {
            setReadyForBankid(error.message || "Could not check BankID status.");
            return;
        }
    }

    if (!pollingStopped) {
        setReadyForBankid("BankID authentication timed out. Start again.");
    }
}

async function updateAccountDetails(event) {
    event.preventDefault();
    detailsMessage.textContent = "Saving...";

    try {
        const data = await accountJson(`/api/subscriptions/${encodeURIComponent(getSubscriptionId())}`, {
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                display_name: nameInput.value,
                email: emailInput.value,
                phone: phoneInput.value,
            }),
        });

        if (!data.success) {
            detailsMessage.textContent = data.error || "Could not update the account.";
            return;
        }

        subscription = data.subscription;
        detailsMessage.textContent = "Account details updated.";
        renderAccount();
    } catch (error) {
        detailsMessage.textContent = error.message;
    }
}

async function addVisitedSite(event) {
    event.preventDefault();
    visitedSiteMessage.textContent = "Saving...";

    try {
        const data = await accountJson(`/api/subscriptions/${encodeURIComponent(getSubscriptionId())}/visited-sites`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                site_id: visitedSiteInput.value,
                mute_notifications: muteVisitedSiteInput.checked,
            }),
        });

        if (!data.success) {
            visitedSiteMessage.textContent = data.error || "Could not save this visited place.";
            return;
        }

        subscription = data.subscription;
        visitedSiteInput.value = "";
        muteVisitedSiteInput.checked = false;
        visitedSiteMessage.textContent = "Visited place saved.";
        renderAccount();
    } catch (error) {
        visitedSiteMessage.textContent = error.message;
    }
}

async function updateSiteNotifications(siteId, muted) {
    notificationMessage.textContent = "Saving...";

    try {
        const data = await accountJson(
            `/api/subscriptions/${encodeURIComponent(getSubscriptionId())}/notification-sites/${encodeURIComponent(siteId)}`,
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    muted,
                }),
            }
        );

        if (!data.success) {
            notificationMessage.textContent = data.error || "Could not update notifications.";
            return;
        }

        subscription = data.subscription;
        notificationMessage.textContent = muted
            ? "Future alerts for this site are muted."
            : "Future alerts for this site are enabled.";
        renderAccount();
    } catch (error) {
        notificationMessage.textContent = error.message;
    }
}

async function deleteAccount() {
    const confirmed = window.confirm(
        "Delete your account and stop future heritage alerts? This cannot be undone."
    );

    if (!confirmed) {
        return;
    }

    deleteAccountMessage.textContent = "Deleting...";

    try {
        const data = await accountJson(`/api/subscriptions/${encodeURIComponent(getSubscriptionId())}`, {
            method: "DELETE",
        });

        if (!data.success) {
            deleteAccountMessage.textContent = data.error || "Could not delete the account.";
            return;
        }

        subscription = null;
        accountPanel.classList.add("hidden");
        bankidMessage.textContent = "Your account was deleted. Future heritage alerts have stopped.";
    } catch (error) {
        deleteAccountMessage.textContent = error.message;
    }
}

async function logout() {
    await window.heritageApi.json("/bankid/logout", {
        method: "POST",
    });
    subscription = null;
    showBankidRequired("You are logged out.");
}

async function checkExistingAuthentication() {
    const querySubscriptionId = new URLSearchParams(window.location.search).get("subscription_id");

    if (querySubscriptionId) {
        subscriptionIdInput.value = querySubscriptionId;
    }

    if (!getSubscriptionId()) {
        return;
    }

    try {
        const data = await window.heritageApi.json("/bankid/status");

        if (data.verified) {
            await loadAccount();
        }
    } catch (error) {
        bankidMessage.textContent = error.message;
    }
}

startBankidButton.addEventListener("click", startBankid);
detailsForm.addEventListener("submit", updateAccountDetails);
visitedSiteForm.addEventListener("submit", addVisitedSite);
deleteAccountButton.addEventListener("click", deleteAccount);
logoutButton.addEventListener("click", logout);

checkExistingAuthentication();
