import { webcrypto } from "node:crypto";
import { expect, it, vi } from "vitest";
import { sealPublication } from "./sealPublication";

it("only exports an authenticated encrypted reading for the publisher's key", async () => {
  vi.stubGlobal("crypto", webcrypto);
  try {
    const pair = await crypto.subtle.generateKey({ name: "RSA-OAEP", modulusLength: 2048,
      publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["encrypt", "decrypt"]);
    const publicKey = Buffer.from(await crypto.subtle.exportKey("spki", pair.publicKey)).toString("base64");
    const text = "Saved reading · 已保存的審查稿";
    const sealed = await sealPublication(text, publicKey);
    expect(sealed).not.toContain(text);
    const envelope = JSON.parse(sealed);
    const context = new TextEncoder().encode("gml-reviewed-edition:report-463fab0a2339:v1");
    const secret = await crypto.subtle.decrypt({ name: "RSA-OAEP", label: context },
      pair.privateKey, Buffer.from(envelope.key, "base64"));
    const key = await crypto.subtle.importKey("raw", secret, "AES-GCM", false, ["decrypt"]);
    const params = { name: "AES-GCM", iv: Buffer.from(envelope.iv, "base64"), additionalData: context };
    const bytes = Buffer.from(envelope.body, "base64");
    expect(new TextDecoder().decode(await crypto.subtle.decrypt(params, key, bytes))).toBe(text);
    bytes[0] ^= 1;
    await expect(crypto.subtle.decrypt(params, key, bytes)).rejects.toThrow();
    await expect(sealPublication(text, "invalid")).rejects.toThrow();
  } finally {
    vi.unstubAllGlobals();
  }
});
