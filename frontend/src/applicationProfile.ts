/** Public startup configuration only. Never inspect URL parameters or browser storage. */
export type ApplicationProfile =
  | Readonly<{ kind: "local" }>
  | Readonly<{ kind: "protected"; origin: string }>;

export function resolveApplicationProfile(
  value: unknown,
  apiBase: unknown,
  location: Pick<Location, "href" | "origin" | "protocol">
): ApplicationProfile {
  if (value === undefined || value === "local") return Object.freeze({ kind: "local" });
  if (value !== "protected") throw new Error("Invalid application profile.");
  if (apiBase !== undefined && apiBase !== "") {
    throw new Error("Protected mode requires same-origin API requests.");
  }
  const url = new URL(location.href);
  if (location.protocol !== "https:" || url.protocol !== "https:" ||
      url.username || url.password || !url.hostname ||
      location.origin !== url.origin || url.origin === "null") {
    throw new Error("Protected mode requires a valid HTTPS origin.");
  }
  return Object.freeze({ kind: "protected", origin: url.origin });
}
