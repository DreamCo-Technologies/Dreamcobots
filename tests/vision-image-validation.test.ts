import assert from "node:assert/strict";
import test from "node:test";
import { validateVisionImageBase64 } from "../server/vision-image-validation";

function png(width: number, height: number): Buffer {
  const bytes = Buffer.alloc(24);
  Buffer.from([0x89,0x50,0x4e,0x47,0x0d,0x0a,0x1a,0x0a]).copy(bytes,0);
  bytes.writeUInt32BE(13,8); bytes.write("IHDR",12,"ascii");
  bytes.writeUInt32BE(width,16); bytes.writeUInt32BE(height,20);
  return bytes;
}

test("accepts valid PNG bytes and returns verified dimensions", () => {
  const bytes=png(640,480);
  const result=validateVisionImageBase64(bytes.toString("base64"),"image/png");
  assert.equal(result.width,640); assert.equal(result.height,480);
  assert.equal(result.bytes.toString("base64"),bytes.toString("base64"));
});

test("rejects MIME spoofing and unsupported formats", () => {
  const bytes=png(10,10).toString("base64");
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
