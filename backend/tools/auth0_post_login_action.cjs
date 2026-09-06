// The renderer supplies immutable GMI_AUTH0_PROFILE; this body is not deployable alone.
const isRecord = (value) =>
  value !== null && typeof value === "object" && !Array.isArray(value);

const owns = (value, key) => Object.hasOwn(value, key);

const acceptsEvent = (event) => {
  if (!isRecord(event)) return false;
  if (event.organization !== undefined) return false;
  for (const key of ["client", "connection", "user", "authentication"]) {
    if (!owns(event, key)) return false;
  }
  const client = event.client;
  const connection = event.connection;
  const user = event.user;
  const authentication = event.authentication;
  if (![client, connection, user, authentication].every(isRecord)) return false;
  if (
    !owns(client, "client_id") ||
    client.client_id !== GMI_AUTH0_PROFILE.client_identity ||
    !owns(connection, "id") ||
    connection.id !== GMI_AUTH0_PROFILE.connection_id ||
    !owns(connection, "name") ||
    connection.name !== GMI_AUTH0_PROFILE.connection_name ||
    !owns(connection, "strategy") ||
    connection.strategy !== "auth0" ||
    !owns(user, "email_verified") ||
    user.email_verified !== true ||
    !owns(authentication, "methods")
  ) return false;
  const methods = authentication.methods;
  if (!Array.isArray(methods)) return false;
  const length = methods.length;
  if (!Number.isInteger(length) || length < 1 || length > 32) return false;
  let passwordPresent = false;
  for (let index = 0; index < length; index += 1) {
    if (!owns(methods, index)) return false;
    const method = methods[index];
    if (!isRecord(method) || !owns(method, "name")) return false;
    const name = method.name;
    if (typeof name !== "string" || name.length === 0) return false;
    if (name === "pwd") passwordPresent = true;
  }
  return passwordPresent;
};

exports.onExecutePostLogin = async (event, api) => {
  let access;
  let idToken;
  let deny;
  let setCustomClaim;
  let apiAvailable = false;
  try {
    if (isRecord(api)) {
      access = api.access;
      idToken = api.idToken;
      if (isRecord(access) && isRecord(idToken)) {
        deny = access.deny;
        setCustomClaim = idToken.setCustomClaim;
        apiAvailable =
          typeof deny === "function" && typeof setCustomClaim === "function";
      }
    }
  } catch {
    throw new Error("GMI Action API failed.");
  }
  if (!apiAvailable) throw new Error("GMI Action API unavailable.");

  let accepted;
  try {
    accepted = acceptsEvent(event);
  } catch {
    throw new Error("GMI Action execution failed.");
  }

  try {
    if (!accepted) {
      Reflect.apply(deny, access, ["GMI authentication unavailable."]);
      return;
    }
    // All event evaluation is complete before this sole attempted claim.
    Reflect.apply(setCustomClaim, idToken, [
      GMI_AUTH0_PROFILE.attestation_claim_name,
      {
        v: 1,
        connection_id: GMI_AUTH0_PROFILE.connection_id,
        connection_strategy: "auth0",
        password_method_present: true,
      },
    ]);
  } catch {
    // An attempted platform effect cannot be retried or represented as rolled back.
    throw new Error("GMI Action API failed.");
  }
};
