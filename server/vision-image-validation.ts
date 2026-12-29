import { Buffer } from "node:buffer";

export const MAX_VISION_IMAGE_BYTES = 6 * 1024 * 1024;
export const MAX_VISION_IMAGE_PIXELS = 20_000_000;
export const ALLOWED_VISION_MIME_TYPES = ["image/jpeg", "image/png", "image/webp"] as const;
export type VisionImageMimeType = (typeof ALLOWED_VISION_MIME_TYPES)[number];

export type ValidatedVisionImage = {
  bytes: Buffer;
  mimeType: VisionImageMimeType;
  width: number;
  height: number;
};

function dimensions(bytes: Buffer, mime: VisionImageMimeType): { width: number; height: number } | undefined {
  if (mime === "image/png") {
    if (bytes.length < 24 || bytes.toString("hex", 0, 8) !== "89504e470d0a1a0a" || bytes.toString("ascii", 12, 16) !== "IHDR") return;
    return { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) };
  }
  if (mime === "image/jpeg") {
    if (bytes.length < 4 || bytes[0] !== 0xff || bytes[1] !== 0xd8) return;
    const sof = new Set([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf]);
    let offset = 2;
    while (offset + 4 <= bytes.length) {
      if (bytes[offset] !== 0xff) return;
      while (offset < bytes.length && bytes[offset] === 0xff) offset++;
      const marker = bytes[offset++];
      if (marker === 0xd9 || marker === 0xda) return;
      if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
      if (offset + 2 > bytes.length) return;
      const segmentLength = bytes.readUInt16BE(offset);
      if (segmentLength < 2 || offset + segmentLength > bytes.length) return;
      if (sof.has(marker)) {
        if (segmentLength < 7) return;
        return { height: bytes.readUInt16BE(offset + 3), width: bytes.readUInt16BE(offset + 5) };
      }
      offset += segmentLength;
    }
    return;
  }
  if (bytes.length < 30 || bytes.toString("ascii", 0, 4) !== "RIFF" || bytes.toString("ascii", 8, 12) !== "WEBP") return;
  const chunk = bytes.toString("ascii", 12, 16);
  if (chunk === "VP8X") {
    return { width: 1 + bytes.readUIntLE(24, 3), height: 1 + bytes.readUIntLE(27, 3) };
  }
  if (chunk === "VP8L" && bytes[20] === 0x2f) {
    const b1=bytes[21], b2=bytes[22], b3=bytes[23], b4=bytes[24];
    return { width: 1 + (((b2 & 0x3f) << 8) | b1), height: 1 + (((b4 & 0x0f) << 10) | (b3 << 2) | ((b2 & 0xc0) >> 6)) };
  }
  if (chunk === "VP8 " && bytes[23] === 0x9d && bytes[24] === 0x01 && bytes[25] === 0x2a) {
    return { width: bytes.readUInt16LE(26) & 0x3fff, height: bytes.readUInt16LE(28) & 0x3fff };
  }
  return;
}

export function validateVisionImageBase64(value: unknown, mimeValue: unknown): ValidatedVisionImage {
  if (typeof mimeValue !== "string" || !(ALLOWED_VISION_MIME_TYPES as readonly string[]).includes(mimeValue)) {
    throw new Error("Unsupported image MIME type. Use JPEG, PNG, or WebP.");
  }
  if (typeof value !== "string" || value.length === 0 || value.length > Math.ceil(MAX_VISION_IMAGE_BYTES * 4 / 3) + 4 || value.length % 4 !== 0 || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value)) {
    throw new Error("Image must be canonical Base64 within the upload size limit.");
  }
  const bytes = Buffer.from(value, "base64");
  if (!bytes.length || bytes.length > MAX_VISION_IMAGE_BYTES || bytes.toString("base64") !== value) {
    throw new Error("Image is empty, malformed, or exceeds the upload size limit.");
  }
  const mimeType = mimeValue as VisionImageMimeType;
  const size = dimensions(bytes, mimeType);
  if (!size || !Number.isSafeInteger(size.width) || !Number.isSafeInteger(size.height) || size.width < 1 || size.height < 1 || size.width * size.height > MAX_VISION_IMAGE_PIXELS) {
    throw new Error("Image content is invalid or exceeds the 20-megapixel limit.");
  }
  return { bytes, mimeType, width: size.width, height: size.height };
}
