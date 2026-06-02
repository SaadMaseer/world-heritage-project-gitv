const statusText = document.getElementById("statusText");
const subscriptionBox = document.getElementById("subscriptionBox");
const contactText = document.getElementById("contactText");
const subscriptionIdText = document.getElementById("subscriptionIdText");
const shortcutSubscriptionId = document.getElementById("shortcutSubscriptionId");
const notificationText = document.getElementById("notificationText");
const detailsLink = document.getElementById("detailsLink");
const accountLink = document.getElementById("accountLink");
const errorText = document.getElementById("errorText");

function getQueryParam(name) {
    const params = new URLSearchParams(window.location.search);
    return params.get(name);
}

function readCheckoutContext(siteId) {
    try {
        const context = JSON.parse(localStorage.getItem("heritageCheckoutContext") || "{}");
        const isRecent = Date.now() - Number(context.created_at || 0) < 60 * 60 * 1000;

        if (
            isRecent &&
            context.site_id === siteId &&
            context.latitude !== undefined &&
            context.longitude !== undefined
        ) {
            return {
                latitude: Number(context.latitude),
                longitude: Number(context.longitude)
            };
        }
    } catch (error) {
        console.warn("Could not read checkout notification context", error);
    }

    return null;
}

function formatNotificationResult(data) {
    if (data.reason) {
        return data.reason;
    }

    if (Array.isArray(data.results) && data.results.length > 0) {
        return data.results
            .map((result) => `${result.channel}: ${result.status}`)
            .join(", ");
    }

    return data.status || "checked";
}

async function triggerInitialNotification(subscription, siteId) {
    if (!notificationText || !subscription?.id || !siteId) {
        return;
    }

    const notificationKey = `heritageInitialNotification:${subscription.id}:${siteId}`;

    if (localStorage.getItem(notificationKey)) {
        notificationText.textContent = "Initial alert already checked for this subscription.";
        return;
    }

    notificationText.textContent = "Sending your first alert by email and SMS...";

    const checkoutContext = readCheckoutContext(siteId);
    const endpoint = checkoutContext
        ? "/api/notifications/proximity-check"
        : "/api/notifications/notify-subscriber";

    const body = checkoutContext
        ? {
            subscription_id: subscription.id,
            latitude: checkoutContext.latitude,
            longitude: checkoutContext.longitude,
            channel: "both"
        }
        : {
            subscription_id: subscription.id,
            site_id: siteId,
            channel: "both"
        };

    try {
        const data = await window.heritageApi.json(endpoint, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify(body),
        });

        if (data.success || data.triggered) {
            localStorage.setItem(notificationKey, "sent");
            localStorage.removeItem("heritageCheckoutContext");
            notificationText.textContent = `Alert result: ${formatNotificationResult(data)}`;
            return;
        }

        notificationText.textContent = data.error || data.reason || "Alert could not be sent.";
    } catch (error) {
        notificationText.textContent = "Payment worked, but the alert request failed.";
        console.error(error);
    }
}

async function verifyPayment() {
    const paymentIntentId = getQueryParam("payment_intent");

    if (!paymentIntentId) {
        statusText.textContent = "Missing Stripe PaymentIntent id.";
        return;
    }

    try {
        const data = await window.heritageApi.json(`/api/payments/verify-intent/${encodeURIComponent(paymentIntentId)}`);

        console.log("Payment verification result:", data);

        if (!data.success) {
            statusText.textContent = "Payment could not be verified.";
            errorText.textContent = data.error || "Unknown payment verification error.";
            return;
        }

        if (data.payment_status !== "succeeded") {
            statusText.textContent = `Payment status: ${data.payment_status}`;
            return;
        }

        const subscription = data.subscription;
        const siteId = data.site_id;

        statusText.textContent = "Payment verified.";
        contactText.textContent = `Email: ${subscription.email || "missing"} | Phone: ${subscription.phone || "missing"}`;
        subscriptionIdText.textContent = `Subscription ID: ${subscription.id}`;

        if (shortcutSubscriptionId) {
            shortcutSubscriptionId.textContent = subscription.id;
        }

        if (siteId) {
            detailsLink.href = `/details?site=${encodeURIComponent(siteId)}&subscription_id=${subscription.id}`;
        } else {
            detailsLink.href = `/`;
            errorText.textContent = "Payment worked, but no site was connected to this subscription. Please return to the newspaper page and open the heritage ad again.";
        }

        accountLink.href = `/account?subscription_id=${encodeURIComponent(subscription.id)}`;

        subscriptionBox.classList.remove("hidden");
        await triggerInitialNotification(subscription, siteId);
    } catch (error) {
        statusText.textContent = "Could not connect to backend.";
        errorText.textContent = error.message;
        console.error(error);
    }
}

verifyPayment();
