export function readGmiPairingMarker(): unknown {
  const marker = document.getElementById("gmi-steam-page-handoff-marker");
  if (!marker) return null;
  return {
    handoff_protocol: marker.getAttribute("data-handoff-protocol"),
    capture_protocol: marker.getAttribute("data-capture-protocol"),
    pairing_id: marker.getAttribute("data-pairing-id"),
    bridge_nonce: marker.getAttribute("data-bridge-nonce"),
    steam_app_id: Number(marker.getAttribute("data-steam-app-id")),
    research_object_revision: Number(marker.getAttribute("data-research-object-revision")),
    expires_at: marker.getAttribute("data-expires-at")
  };
}