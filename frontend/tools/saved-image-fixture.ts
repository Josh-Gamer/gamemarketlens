// Original synthetic JPEG, created locally for UI acceptance; never supplier data.
export function savedSyntheticImage(thumbnail: boolean, variant: 1 | 2 = 1): Uint8Array {
  const canvas = document.createElement("canvas");
  canvas.width = thumbnail ? 264 : 1200; canvas.height = thumbnail ? 352 : 675;
  const context = canvas.getContext("2d")!;
  context.fillStyle = variant === 1 ? "#102a3a" : "#382644"; context.fillRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = variant === 1 ? "#0d777e" : "#745c7e";
  context.beginPath(); context.moveTo(0, canvas.height);
  context.lineTo(canvas.width * 0.35, canvas.height * 0.25);
  context.lineTo(canvas.width, canvas.height); context.fill();
  context.fillStyle = "#d7b16b"; context.beginPath();
  context.arc(canvas.width * 0.76, canvas.height * 0.24, canvas.width * 0.07, 0, Math.PI * 2); context.fill();
  context.fillStyle = "#ffffff"; context.font = (thumbnail ? "18" : "44") + "px sans-serif";
  context.fillText("SYNTHETIC", canvas.width * 0.1, canvas.height * 0.85);
  return Uint8Array.from(atob(canvas.toDataURL("image/jpeg").split(",")[1]), ch => ch.charCodeAt(0));
}