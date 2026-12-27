import assert from "node:assert/strict";
import test from "node:test";
import { validateVisionImageBase64 } from "../server/vision-image-validation";

function png(width: number, height: number): Buffer {
  const bytes = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p8sAAAAASUVORK5CYII=","base64");
  bytes.writeUInt32BE(width,16); bytes.writeUInt32BE(height,20);
  return bytes;
}

test("accepts a PNG signature and returns dimensions from its IHDR", () => {
  const bytes=png(1,1);
  const result=validateVisionImageBase64(bytes.toString("base64"),"image/png");
  assert.equal(result.width,1); assert.equal(result.height,1);
  assert.equal(result.bytes.toString("base64"),bytes.toString("base64"));
});

test("rejects MIME spoofing and unsupported formats", () => {
  const bytes=png(1,1).toString("base64");
  assert.throws(()=>validateVisionImageBase64(bytes,"image/jpeg"),/content is invalid/);
  assert.throws(()=>validateVisionImageBase64(bytes,"image/svg+xml"),/Unsupported image MIME/);
});

test("rejects malformed and non-canonical Base64", () => {
  assert.throws(()=>validateVisionImageBase64("%%%","image/png"),/canonical Base64/);
  assert.throws(()=>validateVisionImageBase64("aGVsbG8=","image/png"),/content is invalid/);
});

test("rejects zero dimensions and decompression-bomb-sized pixel dimensions", () => {
  assert.throws(()=>validateVisionImageBase64(png(0,1).toString("base64"),"image/png"),/20-megapixel/);
  assert.throws(()=>validateVisionImageBase64(png(10000,3000).toString("base64"),"image/png"),/20-megapixel/);
});

test("rejects non-image payloads", () => {
  assert.throws(()=>validateVisionImageBase64(Buffer.from("not an image").toString("base64"),"image/png"),/content is invalid/);
});
