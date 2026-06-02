const bankidSection = document.getElementById("bankidSection");
const personalNumberInput = document.getElementById("personalNumberInput");
const startBankidButton = document.getElementById("startBankidButton");
const openBankidLink = document.getElementById("openBankidLink");
const bankidMessage = document.getElementById("bankidMessage");
const retryStripeButton = document.getElementById("retryStripeButton");

const stripePaymentForm = document.getElementById("stripePaymentForm");
const cardErrors = document.getElementById("cardErrors");
const payButton = document.getElementById("payButton");
const paymentMessage = document.getElementById("paymentMessage");

const POLL_INTERVAL_MS = 2000;
const MAX_POLL_ATTEMPTS = 90;
const STRIPE_JS_URL = "https://js.stripe.com/v3/";
const STRIPE_JS_TIMEOUT_MS = 10000;

let stripe = null;
let cardElement = null;
let clientSecret = "";
let pollAttempts = 0;
let pollingStopped = false;
let stripeJsLoadPromise = null;

const bankidHints = {
    outstandingTransaction: "Open BankID and approve the authentication.",
    noClient: "Start the BankID app to continue.",
    started: "BankID is open. Complete the authentication in the app.",
    userSign: "Confirm your identity in the BankID app.",
    expiredTransaction: "The BankID request expired. Start again.",
    certificateErr: "BankID could not verify the certificate.",
    userCancel: "The BankID authentication was cancelled.",
    cancelled: "The BankID authentication was cancelled.",
    startFailed: "BankID could not start. Try again."
};

function delay(milliseconds) {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function normalizePersonalNumber(value) {
    return String(value || "").replace(/[\s-]/g, "");
}

function setBankidReadyForRetry(message) {
    pollingStopped = true;
    startBankidButton.disabled = false;
    personalNumberInput.disabled = false;
    openBankidLink.classList.add("hidden");
    bankidMessage.textContent = message;
}

function bankidMessageFor(data) {
    return bankidHints[data.hintCode] || "Waiting for BankID authentication...";
}

function stripeJsLoadErrorMessage() {
    return (
        "Stripe.js could not be loaded securely from js.stripe.com. " +
        "Allow js.stripe.com and a.stripecdn.com in Norton HTTPS scanning, " +
        "then click Retry Stripe payment."
    );
}

async function loadStripeJs() {
    if (window.Stripe) {
        return true;
    }

    if (stripeJsLoadPromise) {
        return stripeJsLoadPromise;
    }

    stripeJsLoadPromise = new Promise((resolve, reject) => {
        document.getElementById("stripeJsScript")?.remove();

        const script = document.createElement("script");
        const timeoutId = window.setTimeout(() => {
            script.remove();
            reject(new Error(stripeJsLoadErrorMessage()));
        }, STRIPE_JS_TIMEOUT_MS);

        script.id = "stripeJsScript";
        script.src = STRIPE_JS_URL;
        script.async = true;
        script.addEventListener("load", () => {
            window.clearTimeout(timeoutId);

            if (window.Stripe) {
                resolve(true);
                return;
            }

            reject(new Error(stripeJsLoadErrorMessage()));
        });
        script.addEventListener("error", () => {
            window.clearTimeout(timeoutId);
            script.remove();
            reject(new Error(stripeJsLoadErrorMessage()));
        });
        document.head.appendChild(script);
    });

    try {
        return await stripeJsLoadPromise;
    } finally {
        stripeJsLoadPromise = null;
    }
}

async function loadPaymentContext() {
    try {
        const data = await window.heritageApi.json("/api/payments/context");

        if (!data.success) {
            setBankidReadyForRetry(data.error || "No payment is prepared.");
            startBankidButton.disabled = true;
        }
    } catch (error) {
        setBankidReadyForRetry(error.message);
        startBankidButton.disabled = true;
    }
}

async function startBankid() {
    const personalNumber = normalizePersonalNumber(personalNumberInput.value);

    if (!/^\d{12}$/.test(personalNumber)) {
        bankidMessage.textContent = "Enter 12 digits in YYYYMMDDXXXX format.";
        return;
    }

    startBankidButton.disabled = true;
    personalNumberInput.disabled = true;
    openBankidLink.classList.add("hidden");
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
            setBankidReadyForRetry(data.error || "Could not start BankID.");
            return;
        }

        if (data.autoStartToken) {
            const bankidUrl = `bankid:///?autostarttoken=${encodeURIComponent(data.autoStartToken)}&redirect=null`;

            openBankidLink.href = bankidUrl;
            openBankidLink.classList.remove("hidden");
            window.location.href = bankidUrl;
        }

        bankidMessage.textContent = "BankID started. Open the app and approve the authentication.";
        await pollBankid(data.orderRef);
    } catch (error) {
        setBankidReadyForRetry(error.message || "Could not start BankID.");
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
                setBankidReadyForRetry(data.error || "BankID authentication failed.");
                return;
            }

            if (data.status === "complete") {
                pollingStopped = true;
                bankidMessage.textContent = "BankID authentication completed.";
                openBankidLink.classList.add("hidden");
                await createStripePayment();
                return;
            }

            if (data.status === "failed") {
                setBankidReadyForRetry(bankidMessageFor(data));
                return;
            }

            bankidMessage.textContent = bankidMessageFor(data);
        } catch (error) {
            setBankidReadyForRetry(error.message || "Could not check BankID status.");
            return;
        }
    }

    if (!pollingStopped) {
        setBankidReadyForRetry("BankID authentication timed out. Start again.");
    }
}

async function createStripePayment() {
    paymentMessage.textContent = "Loading Stripe secure payment form...";
    retryStripeButton.classList.add("hidden");

    try {
        await loadStripeJs();
        paymentMessage.textContent = "Preparing Stripe payment...";

        const data = await window.heritageApi.json("/api/payments/payment-intent", {
            method: "POST",
        });

        if (!data.success) {
            paymentMessage.textContent = data.error || "Could not start Stripe payment.";
            retryStripeButton.classList.remove("hidden");
            return;
        }

        stripe = window.Stripe(data.publishable_key);
        clientSecret = data.client_secret;

        bankidSection.classList.add("payment-step-complete");
        stripePaymentForm.classList.remove("hidden");

        const elements = stripe.elements();
        cardElement = elements.create("card");
        cardElement.on("ready", () => {
            cardElement.focus();
        });
        cardElement.mount("#cardElement");
        cardElement.on("change", (event) => {
            cardErrors.textContent = event.error ? event.error.message : "";
        });

        paymentMessage.textContent = "";
    } catch (error) {
        paymentMessage.textContent = error.message || "Could not start Stripe payment.";
        retryStripeButton.classList.remove("hidden");
    }
}

async function confirmStripePayment(event) {
    event.preventDefault();

    if (!stripe || !cardElement || !clientSecret) {
        paymentMessage.textContent = "Stripe payment is not ready.";
        return;
    }

    payButton.disabled = true;
    cardErrors.textContent = "";
    paymentMessage.textContent = "Confirming payment...";

    const result = await stripe.confirmCardPayment(clientSecret, {
        payment_method: {
            card: cardElement,
        },
    });

    if (result.error) {
        cardErrors.textContent = result.error.message || "Stripe could not confirm the payment.";
        paymentMessage.textContent = "";
        payButton.disabled = false;
        return;
    }

    if (result.paymentIntent?.status === "succeeded") {
        window.location.href = `/payment-success?payment_intent=${encodeURIComponent(result.paymentIntent.id)}`;
        return;
    }

    paymentMessage.textContent = `Payment status: ${result.paymentIntent?.status || "unknown"}`;
    payButton.disabled = false;
}

startBankidButton?.addEventListener("click", startBankid);
retryStripeButton?.addEventListener("click", createStripePayment);
stripePaymentForm?.addEventListener("submit", confirmStripePayment);
loadPaymentContext();
