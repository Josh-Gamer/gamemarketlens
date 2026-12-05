/** Seal an owned reading for the local publisher without putting its text on the system clipboard. */
export async function sealPublication(content: string, recipient: string): Promise<string> {
  if (!/^[A-Za-z0-9+/]{392}$/.test(recipient)) throw new Error("Invalid publishing key");
  const der = Uint8Array.from(atob(recipient), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey("spki", der,
    { name: "RSA-OAEP", hash: "SHA-256" }, false, ["encrypt"]);
  const algorithm = key.algorithm as RsaHashedKeyAlgorithm;
  if (algorithm.modulusLength !== 2048 || algorithm.publicExponent.join(",") !== "1,0,1") {
    throw new Error("Invalid publishing key");
  }
  const aes = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, true, ["encrypt"]);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const context = new TextEncoder().encode("gml-reviewed-edition:report-463fab0a2339:v1");
  const bytes = new TextEncoder().encode(content);
  if (!bytes.length || bytes.length > 65_536) throw new Error("Invalid reading length");
  const body = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: context }, aes, bytes);
  const wrapped = await crypto.subtle.encrypt({ name: "RSA-OAEP", label: context }, key,
    await crypto.subtle.exportKey("raw", aes));
  function base64(data: ArrayBuffer | Uint8Array) {
    return btoa(Array.from(new Uint8Array(data instanceof Uint8Array ? data.buffer : data),
      n => String.fromCharCode(n)).join(""));
  }
  return JSON.stringify({ version: 1, key: base64(wrapped), iv: base64(iv), body: base64(body) });
}
