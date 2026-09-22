"use strict";

// Independent of C1 and of the native Resend mail transport. Deployment must
// replace these five literals through the offline renderer; no event selects a URL.
const DEPLOYMENT = Object.freeze({
  issuer: "__GMI_ISSUER__",
  targetOrigin: "__GMI_TARGET_ORIGIN__",
  tenant: "__GMI_TENANT__",
  connectionId: "__GMI_CONNECTION_ID__",
  keyId: "__GMI_KEY_ID__",
});
const crypto = require("node:crypto");
const https = require("node:https");
const PATH = "/api/v1/auth/password-change-events";
const DOMAIN = "GMI-PASSWORD-CHANGE\n1";
const TOTAL_MS = 10000;

function bounded(value, maximum) {
  if (typeof value !== "string" || value.length < 1 || value.length > maximum ||
      !/^[\x21-\x7e]+$/.test(value)) throw new Error("Notification unavailable.");
  return value;
}

function prepare(event, config, key, deliveryId, sentAt) {
  bounded(config.issuer, 2048);
  bounded(config.targetOrigin, 2048);
  const target = new URL(config.targetOrigin);
  const issuer = new URL(config.issuer);
  if (target.protocol !== "https:" || target.origin !== config.targetOrigin ||
      target.hostname !== target.host || target.username || target.password ||
      issuer.protocol !== "https:" || issuer.origin + "/" !== config.issuer ||
      issuer.hostname !== issuer.host || issuer.username || issuer.password ||
      !/^[A-Za-z0-9_-]{1,32}$/.test(config.keyId) ||
      !Buffer.isBuffer(key) || key.length !== 32 ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(deliveryId) ||
      !Number.isSafeInteger(sentAt) || sentAt < 0 || sentAt > 9999999999)
    throw new Error("Notification unavailable.");
  bounded(config.tenant, 128);
  bounded(config.connectionId, 128);
  if (event?.tenant?.id !== config.tenant ||
      event?.connection?.id !== config.connectionId ||
      event?.connection?.strategy !== "auth0") throw new Error("Notification unavailable.");
  const subject = bounded(event?.user?.user_id, 255);
  // Optional provider values remain absent. Neither correlation_id nor local time
  // becomes an Auth0 event ID or password-change occurrence timestamp.
  const rawReset = event.user.last_password_reset;
  const reset = rawReset === undefined || rawReset === null ? null :
    bounded(rawReset, 40);
  const body = Buffer.from(JSON.stringify({
    v: 1, issuer: config.issuer, tenant: config.tenant,
    connection_id: config.connectionId, connection_strategy: "auth0",
    subject, last_password_reset: reset,
  }), "utf8");
  if (body.length > 4096) throw new Error("Notification unavailable.");
  const digest = crypto.createHash("sha256").update(body).digest("hex");
  const canonical = [DOMAIN, "POST", PATH, config.targetOrigin, config.keyId,
    String(sentAt), deliveryId, digest].join("\n");
  const signature = crypto.createHmac("sha256", key).update(canonical, "ascii").digest("hex");
  return Object.freeze({body, headers: Object.freeze({
    "content-type": "application/json", "content-length": String(body.length),
    "x-gmi-key-id": config.keyId, "x-gmi-sent-at": String(sentAt),
    "x-gmi-delivery-id": deliveryId, "x-gmi-signature": "v1=" + signature,
  })});
}

function send(delivery, origin, request = https.request, budgetMs = TOTAL_MS) {
  // One request, no redirects, no retry, no detached Promise.race. Destruction
  // closes the owned socket before the promise settles, including timeout paths.
  return new Promise((resolve) => {
    let req;
    let timer;
    let success = false;
    let completed = false;
    const finish = () => {
      if (completed) return;
      completed = true;
      clearTimeout(timer);
      resolve(success);
    };
    try {
      req = request(origin + PATH, {
        method: "POST", headers: delivery.headers, agent: false,
      }, (res) => {
        // Receipt existence is reconciled separately; response bodies are never logged.
        success = res.statusCode === 200;
        res.on("error", () => { success = false; req.destroy(); });
        res.destroy();
        req.destroy();
      });
      req.on("error", () => { success = false; req.destroy(); });
      req.on("close", finish);
      timer = setTimeout(() => { success = false; req.destroy(); }, budgetMs);
      req.end(delivery.body);
    } catch (_) {
      success = false;
      if (req) req.destroy();
      else finish();
    }
  });
}

exports.onExecutePostChangePassword = async (event) => {
  try {
    const encoded = event?.secrets?.GMI_PASSWORD_CHANGE_HMAC_KEY;
    if (typeof encoded !== "string" || !/^[A-Za-z0-9_-]{43}$/.test(encoded)) return;
    const key = Buffer.from(encoded, "base64url");
    if (key.length !== 32 || key.toString("base64url") !== encoded) return;
    const delivery = prepare(event, DEPLOYMENT, key, crypto.randomUUID(), Math.floor(Date.now() / 1000));
    await send(delivery, DEPLOYMENT.targetOrigin);
  } catch (_) {
    // Nonblocking Auth0 notification: never log secret/event/exception material.
  }
};

// Offline tests execute the same artifact and signing implementation.
exports._prepare = prepare;
exports._send = send;
