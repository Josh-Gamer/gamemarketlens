"use strict";

// Test-only driver for reviewed renderer bytes. VM is not an OS security sandbox.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");
const { TextDecoder } = require("node:util");

const LIMIT = 262144;
const REASON = "GMI authentication unavailable.";
const ERRORS = Object.freeze({
  "GMI Action API unavailable.": "api_unavailable",
  "GMI Action API failed.": "api_failed",
  "GMI Action execution failed.": "execution_failed",
});
const CANONICAL = Object.freeze({
  client_identity: 'synthetic "client" \\ \u{1f3ae} \u2028\u2029 ";globalThis.injected=true;//',
  connection_id: 'synthetic-"connection"\\id',
  connection_name: "Synthetic-Database",
  attestation_claim_name: "https://synthetic-claims.example:443/claims/auth0-session-attestation",
});
const fault = () => {
  const error = new Error("SYNTHETIC_PRIVATE_ERROR");
  error.stack = "SYNTHETIC_PRIVATE_STACK";
  throw error;
};

function readBounded(filename, limit) {
  const descriptor = fs.openSync(filename, "r");
  try {
    if (!fs.fstatSync(descriptor).isFile()) throw new Error("driver");
    const bytes = Buffer.alloc(limit + 1);
    let length = 0;
    while (length <= limit) {
      const read = fs.readSync(descriptor, bytes, length, bytes.length - length, null);
      if (read === 0) return bytes.subarray(0, length);
      length += read;
    }
    throw new Error("driver");
  } finally {
    fs.closeSync(descriptor);
  }
}

function freeze(value) {
  const seen = new WeakSet();
  const pending = [value];
  while (pending.length) {
    const item = pending.pop();
    if (item === null || !["object", "function"].includes(typeof item) || seen.has(item)) continue;
    seen.add(item);
    for (const descriptor of Object.values(Object.getOwnPropertyDescriptors(item))) {
      if (Object.hasOwn(descriptor, "value")) pending.push(descriptor.value);
    }
    Object.freeze(item);
  }
  return value;
}

function blocked(object, keys) {
  for (const key of keys) Object.defineProperty(object, key, { get: fault });
  return object;
}

function eventFor(profile = CANONICAL) {
  return {
    client: { client_id: profile.client_identity },
    connection: { id: profile.connection_id, name: profile.connection_name, strategy: "auth0" },
    user: { email_verified: true },
    authentication: { methods: [{ name: "pwd" }] },
  };
}

function apiFor({ denyThrows = false, claimThrows = false } = {}) {
  const attempts = { deny: 0, claim: 0 };
  const claims = [];
  const denials = [];
  const access = {
    deny(reason) {
      assert.equal(this, access);
      attempts.deny += 1;
      if (denyThrows) fault();
      denials.push(reason);
    },
  };
  const idToken = {
    setCustomClaim(name, value) {
      assert.equal(this, idToken);
      attempts.claim += 1;
      if (claimThrows) fault();
      claims.push([name, value]);
    },
  };
  const api = blocked({ access, idToken }, [
    "accessToken", "authentication", "user", "roles", "groups", "redirect",
    "cache", "session", "refreshToken", "transaction", "multifactor", "samlResponse",
  ]);
  return { api, access, idToken, attempts, claims, denials };
}

function loaded(source) {
  const sandbox = blocked({ exports: Object.create(null) }, [
    "process", "require", "fetch", "console", "setTimeout", "setInterval",
    "setImmediate", "queueMicrotask", "XMLHttpRequest", "WebSocket", "Deno", "Bun",
  ]);
  const context = vm.createContext(sandbox, {
    codeGeneration: { strings: false, wasm: false },
  });
  new vm.Script(source, { filename: "reviewed-action.cjs" }).runInContext(context, { timeout: 1000 });
  assert.deepEqual(Object.keys(sandbox.exports), ["onExecutePostLogin"]);
  assert.equal(typeof sandbox.exports.onExecutePostLogin, "function");
  assert.equal(vm.runInContext("Object.isFrozen(GMI_AUTH0_PROFILE)", context, { timeout: 1000 }), true);
  return context;
}

async function invoke(context, event, fixture = apiFor(), options = {}) {
  const frozen = options.frozen !== false;
  const api = Object.hasOwn(options, "api") ? options.api : fixture.api;
  if (frozen) freeze(event);
  freeze(fixture.api);
  context.event = event;
  context.api = api;
  let error;
  let value;
  try {
    // The timeout encloses entrypoint execution, not just module evaluation.
    const promise = new vm.Script("exports.onExecutePostLogin(event, api)")
      .runInContext(context, { timeout: 1000 });
    assert.equal(typeof promise.then, "function");
    value = await promise;
  } catch (caught) {
    error = caught;
  } finally {
    delete context.event;
    delete context.api;
  }
  let outcome;
  if (error !== undefined) {
    assert.equal(error.name, "Error");
    assert.ok(Object.hasOwn(ERRORS, error.message));
    assert.equal(error.cause, undefined);
    assert.equal(String(error.stack).includes("SYNTHETIC_PRIVATE"), false);
    outcome = ERRORS[error.message];
  } else {
    assert.equal(value, undefined);
    outcome = fixture.denials.length ? "denied" : "success";
  }
  return { outcome, claims: fixture.claims, denials: fixture.denials, attempts: fixture.attempts };
}

function expect(result, outcome, profile = CANONICAL) {
  assert.equal(result.outcome, outcome);
  if (outcome === "success") {
    assert.deepEqual(result.attempts, { deny: 0, claim: 1 });
    assert.deepEqual(result.denials, []);
    assert.equal(result.claims.length, 1);
    const [name, value] = result.claims[0];
    assert.equal(name, profile.attestation_claim_name);
    assert.deepEqual(Object.keys(value), ["v", "connection_id", "connection_strategy", "password_method_present"]);
    assert.deepEqual(JSON.parse(JSON.stringify(value)), {
      v: 1, connection_id: profile.connection_id,
      connection_strategy: "auth0", password_method_present: true,
    });
  } else if (outcome === "denied") {
    assert.deepEqual(result.attempts, { deny: 1, claim: 0 });
    assert.deepEqual(result.denials, [REASON]);
    assert.deepEqual(result.claims, []);
  } else {
    assert.deepEqual(result.claims, []);
    assert.deepEqual(result.denials, []);
  }
}

async function behavior(source, profile, bytes) {
  assert.deepEqual(profile, CANONICAL);
  const run = async (name, change, outcome = "denied", options = {}) => {
    await test(name, async () => {
      const event = eventFor();
      const changed = change(event);
      const input = changed === undefined ? event : changed;
      const before = options.frozen === false ? null : Object.getOwnPropertyDescriptors(freeze(input));
      const result = await invoke(loaded(source), input, apiFor(), options);
      expect(result, outcome);
      if (before !== null) assert.deepEqual(Object.getOwnPropertyDescriptors(input), before);
    });
  };
  for (const name of ["sign-in", "sign-up", "existing-session-pwd"]) {
    await run(name, (event) => { event.transaction = { protocol: name }; }, "success");
  }
  for (const key of ["client", "connection", "user", "authentication"]) {
    await run("missing-" + key, (event) => { delete event[key]; });
    await run("inherited-" + key, (event) => {
      Object.setPrototypeOf(event, { [key]: event[key] }); delete event[key];
    });
    for (const [label, value] of [["null", null], ["array", []], ["string", "record"], ["bool", true], ["number", 1]]) {
      await run("shape-" + key + "-" + label, (event) => { event[key] = value; });
    }
  }
  const fields = [
    ["client", "client_id"], ["connection", "id"], ["connection", "name"],
    ["connection", "strategy"], ["user", "email_verified"], ["authentication", "methods"],
  ];
  for (const [parent, key] of fields) {
    await run("missing-" + parent + "-" + key, (event) => { delete event[parent][key]; });
    await run("inherited-" + parent + "-" + key, (event) => {
      Object.setPrototypeOf(event[parent], { [key]: event[parent][key] }); delete event[parent][key];
    });
    for (const [label, value] of [["null", null], ["array", []], ["object", {}], ["false", false], ["number", 1], ["string", "wrong"]]) {
      await run("wrong-" + parent + "-" + key + "-" + label, (event) => { event[parent][key] = value; });
    }
  }
  for (const value of [undefined, null, false, 1, "event", []]) {
    await test("malformed-event-" + typeof value + "-" + String(value), async () => {
      expect(await invoke(loaded(source), value), "denied");
    });
  }
  for (const parent of ["client", "connection"]) {
    const key = parent === "client" ? "client_id" : "name";
    for (const transform of [(s) => s.toLowerCase(), (s) => " " + s, (s) => s + " "]) {
      await run("exact-string-" + parent, (event) => { event[parent][key] = transform(event[parent][key]); });
    }
  }
  for (const name of ["PWD", " pwd", "pwd ", "passkey", "federated", "email", "mfa", "unknown", " "]) {
    await run("no-exact-pwd-" + JSON.stringify(name), (event) => { event.authentication.methods = [{ name }]; });
  }
  for (const [label, item] of [
    ["null", null], ["bool", false], ["number", 1], ["string", "pwd"], ["array", []],
    ["missing", {}], ["empty-name", { name: "" }], ["number-name", { name: 1 }],
    ["bool-name", { name: true }], ["null-name", { name: null }],
    ["object-name", { name: new String("pwd") }], ["inherited-name", Object.create({ name: "pwd" })],
  ]) {
    await run("malformed-item-after-pwd-" + label, (event) => {
      event.authentication.methods.push(item);
    });
  }
  for (const length of [1, 32, 33]) {
    for (const position of new Set([0, Math.floor(length / 2), length - 1])) {
      await run("methods-" + length + "-pwd-at-" + position, (event) => {
        event.authentication.methods = Array.from({ length }, (_, index) => ({ name: index === position ? "pwd" : "unknown" }));
      }, length <= 32 ? "success" : "denied");
    }
  }
  await run("duplicate-and-mixed-methods", (event) => {
    event.authentication.methods = ["pwd", "pwd", "mfa", "email", "unknown", " "].map((name) => ({ name }));
  }, "success");
  await test("methods-length-read-once-before-bounded-iteration", async () => {
    const event = eventFor();
    let reads = 0;
    event.authentication.methods = new Proxy(event.authentication.methods, {
      get(target, key, receiver) {
        if (key === "length" && ++reads > 1) fault();
        return Reflect.get(target, key, receiver);
      },
    });
    expect(await invoke(loaded(source), event, apiFor(), { frozen: false }), "success");
    assert.equal(reads, 1);
  });
  for (const [label, value] of [["undefined", undefined], ["null", null], ["string", "1"], ["bool", true], ["fraction", 1.5], ["nan", NaN]]) {
    await test("malformed-proxy-array-length-" + label, async () => {
      const event = eventFor();
      event.authentication.methods = new Proxy(event.authentication.methods, {
        get(target, key, receiver) { return key === "length" ? value : Reflect.get(target, key, receiver); },
      });
      expect(await invoke(loaded(source), event, apiFor(), { frozen: false }), "denied");
    });
  }
  await run("sparse-hole", (event) => { event.authentication.methods.length = 2; });
  await run("inherited-array-index", (event) => {
    event.authentication.methods.length = 2;
    Object.setPrototypeOf(event.authentication.methods, Object.assign(Object.create(Array.prototype), { 1: { name: "pwd" } }));
  });
  for (const timestamp of [undefined, null, "old", "2999-01-01", 42, {}, []]) {
    await run("ignored-timestamp-" + typeof timestamp, (event) => {
      event.authentication.methods[0].timestamp = timestamp;
    }, "success");
  }
  await run("unread-timestamp-and-metadata-and-secrets", (event) => {
    blocked(event, ["secrets", "stats", "request"]);
    blocked(event.client, ["metadata"]);
    blocked(event.user, ["app_metadata", "user_metadata", "roles", "identities", "email", "user_id"]);
    blocked(event.authentication.methods[0], ["timestamp", "extra"]);
  }, "success");
  await run("organization-own-undefined", (event) => { event.organization = undefined; }, "success");
  await run("organization-inherited-undefined", (event) => { Object.setPrototypeOf(event, { organization: undefined }); }, "success");
  for (const [label, value] of [["null", null], ["false", false], ["empty", ""], ["object", {}], ["real-shaped", { id: "synthetic-org" }], ["array", []], ["number", 0], ["symbol", Symbol("synthetic")]]) {
    await run("organization-" + label, (event) => { event.organization = value; });
    await run("organization-inherited-" + label, (event) => { Object.setPrototypeOf(event, { organization: value }); });
  }
  for (const [parent, key] of [[null, "organization"], ...fields, [null, "client"]]) {
    await run("event-getter-fault-" + parent + "-" + key, (event) => {
      Object.defineProperty(parent === null ? event : event[parent], key, { get: fault });
    }, "execution_failed");
  }
  await run("event-proxy-fault", (event) => new Proxy(event, { getOwnPropertyDescriptor: fault }), "execution_failed", { frozen: false });
  await run("method-getter-fault", (event) => {
    Object.defineProperty(event.authentication.methods[0], "name", { get: fault });
  }, "execution_failed");

  for (const value of [undefined, null, [], "api", 1, {}, { access: {}, idToken: {} }]) {
    await test("unavailable-api-" + typeof value, async () => {
      const fixture = apiFor();
      expect(await invoke(loaded(source), eventFor(), fixture, { api: value }), "api_unavailable");
      assert.deepEqual(fixture.attempts, { deny: 0, claim: 0 });
    });
  }
  for (const surface of ["access", "idToken"]) {
    for (const value of [null, [], true, 1, "surface"]) {
      await test("unavailable-surface-" + surface + "-" + typeof value, async () => {
        const fixture = apiFor(); fixture.api[surface] = value;
        expect(await invoke(loaded(source), eventFor(), fixture), "api_unavailable");
        assert.deepEqual(fixture.attempts, { deny: 0, claim: 0 });
      });
    }
    await test("api-surface-getter-fault-" + surface, async () => {
      const fixture = apiFor(); Object.defineProperty(fixture.api, surface, { get: fault });
      expect(await invoke(loaded(source), eventFor(), fixture), "api_failed");
      assert.deepEqual(fixture.attempts, { deny: 0, claim: 0 });
    });
  }
  for (const [surface, method] of [["access", "deny"], ["idToken", "setCustomClaim"]]) {
    for (const value of [undefined, null, {}, "function", true]) {
      await test("unavailable-method-" + method + "-" + typeof value, async () => {
        const fixture = apiFor(); fixture[surface][method] = value;
        expect(await invoke(loaded(source), eventFor(), fixture), "api_unavailable");
        assert.deepEqual(fixture.attempts, { deny: 0, claim: 0 });
      });
    }
    await test("api-method-getter-fault-" + method, async () => {
      const fixture = apiFor(); Object.defineProperty(fixture[surface], method, { get: fault });
      expect(await invoke(loaded(source), eventFor(), fixture), "api_failed");
      assert.deepEqual(fixture.attempts, { deny: 0, claim: 0 });
    });
  }
  await test("api-getters-read-once-and-receivers-preserved", async () => {
    const fixture = apiFor();
    const reads = { access: 0, idToken: 0, deny: 0, setCustomClaim: 0 };
    for (const [object, key] of [[fixture.api, "access"], [fixture.api, "idToken"], [fixture.access, "deny"], [fixture.idToken, "setCustomClaim"]]) {
      const value = object[key];
      Object.defineProperty(object, key, { get() { if (++reads[key] > 1) fault(); return value; } });
    }
    expect(await invoke(loaded(source), eventFor(), fixture), "success");
    assert.deepEqual(reads, { access: 1, idToken: 1, deny: 1, setCustomClaim: 1 });
  });
  for (const claimThrows of [false, true]) {
    await test(claimThrows ? "attempted-claim-unknown-effect-no-deny" : "attempted-deny-no-retry", async () => {
      const fixture = apiFor({ claimThrows, denyThrows: !claimThrows });
      const event = eventFor(); if (!claimThrows) event.user.email_verified = false;
      const result = await invoke(loaded(source), event, fixture);
      expect(result, "api_failed");
      assert.deepEqual(result.attempts, { deny: claimThrows ? 0 : 1, claim: claimThrows ? 1 : 0 });
    });
  }
  await test("api-preflight-precedes-event-getters", async () => {
    const event = blocked({}, ["organization"]);
    expect(await invoke(loaded(source), event, apiFor(), { api: null }), "api_unavailable");
  });
  await test("same-loaded-module-success-deny-success-and-fresh-claims", async () => {
    const context = loaded(source);
    const first = await invoke(context, eventFor()); expect(first, "success");
    first.claims[0][1].connection_id = "synthetic-tampering-after-call";
    const rejected = eventFor(); rejected.user.email_verified = false;
    expect(await invoke(context, rejected), "denied");
    const final = await invoke(context, eventFor()); expect(final, "success");
    assert.notEqual(first.claims[0][1], final.claims[0][1]);
    assert.equal(context.injected, undefined);
  });
  await test("frozen-input-identities-and-content-preserved", async () => {
    const event = freeze(eventFor());
    const identities = [event.client, event.connection, event.user, event.authentication, event.authentication.methods, event.authentication.methods[0]];
    const before = JSON.stringify(event);
    expect(await invoke(loaded(source), event), "success");
    assert.equal(JSON.stringify(event), before);
    assert.deepEqual(identities, [event.client, event.connection, event.user, event.authentication, event.authentication.methods, event.authentication.methods[0]]);
    identities.forEach((value) => assert.equal(Object.isFrozen(value), true));
  });
  await test("reviewed-source-export-and-dependency-surface", () => {
    const body = source.split("\n").slice(3).join("\n");
    assert.equal((body.match(/exports\./g) || []).length, 1);
    assert.doesNotMatch(body, /\b(?:require|import|eval|Function|process|fetch|console|setTimeout|setInterval)\s*[.(]/);
    assert.equal(Buffer.byteLength(source), bytes.length);
    assert.equal(source.includes("SYNTHETIC_PRIVATE"), false);
  });
}

async function main() {
  const version = process.versions.node.split(".").map(Number);
  if (version[0] !== 22 || version[1] < 12 || process.env.NODE_OPTIONS || process.env.NODE_PATH) throw new Error("driver");
  if (process.argv.length !== 4 || !["--artifact", "--capture"].includes(process.argv[2])) throw new Error("driver");
  const filename = path.resolve(process.argv[3]);
  const bytes = readBounded(filename, 65536);
  const source = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
  const body = readBounded(path.join(__dirname, "../../tools/auth0_post_login_action.cjs"), 65536);
  const lines = source.split("\n");
  const prefix = "const GMI_AUTH0_PROFILE = Object.freeze(";
  if (
    lines[0] !== "// GMI Auth0 Action contract v1; runtime=node22; trigger=post-login/v3" ||
    lines[1] !== '"use strict";' || !lines[2].startsWith(prefix) || !lines[2].endsWith(");") ||
    !bytes.subarray(Buffer.byteLength(lines.slice(0, 3).join("\n") + "\n")).equals(body) ||
    source.includes("\r") || !source.endsWith("\n") || source.endsWith("\n\n")
  ) throw new Error("driver");
  const profile = JSON.parse(lines[2].slice(prefix.length, -2));
  assert.deepEqual(Object.keys(profile), Object.keys(CANONICAL));
  if (process.argv[2] === "--artifact") {
    await behavior(source, profile, bytes);
    return;
  }
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > LIMIT) throw new Error("driver");
    chunks.push(chunk);
  }
  const event = JSON.parse(new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(Buffer.concat(chunks)));
  const { outcome, claims, denials } = await invoke(loaded(source), event);
  const output = Buffer.from(JSON.stringify({ outcome, claims, denials }) + "\n", "utf8");
  if (output.length > LIMIT) throw new Error("driver");
  if (!readBounded(filename, 65536).equals(bytes)) throw new Error("driver");
  process.stdout.write(output);
}

main().catch(() => {
  process.stderr.write("Auth0 Action test driver failed.\n");
  process.exitCode = 1;
});
