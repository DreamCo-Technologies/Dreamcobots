import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import {chromium} from "@playwright/test";
import {serve,PREFIX} from "../tools/verify_pages_browser.mjs";

test("real browser: authorized game asset study to original atlas, game render and portable save", {timeout:60000},async()=>{
  const server=await serve(fileURLToPath(new URL("../website",import.meta.url)));
  let browser;
  try{
    browser=await chromium.launch({headless:true,executablePath:process.env.DREAMCO_CHROMIUM_EXECUTABLE||undefined});
    const page=await browser.newPage({acceptDownloads:true,viewport:{width:1280,height:900}});
    const errors=[];page.on("pageerror",e=>errors.push(e.message));
    await page.route("**/*",route=>route.request().url().startsWith(server.origin+PREFIX)?route.continue():route.abort());
    const url=server.origin+PREFIX+"game-builder.html";
    await page.goto(url);
    const pixel=()=>page.locator("#board").evaluate(c=>Array.from(c.getContext("2d").getImageData(1,1,1,1).data));
    const before=await pixel();
    const png=await page.evaluate(()=>{
      const c=document.createElement("canvas");c.width=64;c.height=32;
      const ctx=c.getContext("2d");ctx.fillStyle="#e6173c";ctx.fillRect(0,0,32,32);ctx.fillStyle="#2244bb";ctx.fillRect(32,0,32,32);return c.toDataURL().split(",")[1];
    });
    const file={name:"synthetic-sprite-sheet.png",mimeType:"image/png",buffer:Buffer.from(png,"base64")};
    await page.locator("#game-graphics details summary").click();
    await page.locator("#graphics-source").setInputFiles(file);
    await page.locator("#graphics-study").click();
    assert.match(await page.locator("#graphics-status").textContent(),/permission/);
    assert.equal(await page.locator("#graphics-palette").isDisabled(),true);
    await page.locator("#graphics-rights").check();
    await page.locator("#graphics-study").click();
    await page.waitForFunction(()=>document.querySelector("#graphics-status").textContent.includes("analysis complete"));
    const analysis=JSON.parse(await page.locator("#graphics-analysis").textContent());
    assert.deepEqual([analysis.width,analysis.height,analysis.tileGrid.cells],[64,32,2]);
    assert.equal(analysis.palette.length,2);
    assert.equal(analysis.sourcePixelsRetained,false);
    await page.locator("#graphics-palette").check();
    await page.locator("#graphics-prompt").fill("pixel forest");
    await page.locator("#graphics-build").click();
    assert.match(await page.locator("#graphics-status").textContent(),/Generated 7 original forest/);
    assert.equal(await page.locator("#graphics-apply").isDisabled(),false);
    const painted=await page.locator("#graphics-preview").evaluate(c=>c.getContext("2d").getImageData(10,10,1,1).data[3]);
    assert.equal(painted,255);
    await page.locator("#graphics-apply").click();
    assert.notDeepEqual(await pixel(),before);
    const beforeExport=await pixel();
    const [image4k]=await Promise.all([page.waitForEvent("download"),page.locator("#game-png-4k").click()]);
    const image=await readFile(await image4k.path());
    assert.equal(image.readUInt32BE(16),3840);assert.equal(image.readUInt32BE(20),2160);
    assert.ok(image.length>10000);
    const decoded=await page.evaluate(async(bytes)=>{
      const bitmap=await createImageBitmap(new Blob([Uint8Array.from(bytes)],{type:"image/png"}));
      const c=document.createElement("canvas");c.width=bitmap.width;c.height=bitmap.height;
      const ctx=c.getContext("2d",{willReadFrequently:true});ctx.drawImage(bitmap,0,0);
      const colors=[[0,0],[1000,500],[1920,1080],[2500,1400],[3839,2159]].map(([x,y])=>Array.from(ctx.getImageData(x,y,1,1).data).join(","));
      bitmap.close();return {size:[c.width,c.height],distinct:new Set(colors).size};
    },Array.from(image));
    assert.deepEqual(decoded.size,[3840,2160]);assert.ok(decoded.distinct>1);
    assert.deepEqual(await pixel(),beforeExport);
    assert.deepEqual(await page.locator("#board").evaluate(c=>[c.width,c.height]),[640,400]);
    const [svgDownload]=await Promise.all([page.waitForEvent("download"),page.locator("#graphics-svg").click()]);
    const svg=await readFile(await svgDownload.path(),"utf8");
    assert.match(svg,/<svg/);assert.doesNotMatch(svg,/<image|data:|<script|<foreignObject/i);
    const [pngDownload]=await Promise.all([page.waitForEvent("download"),page.locator("#graphics-png").click()]);
    const exported=await readFile(await pngDownload.path());
    assert.equal(exported.readUInt32BE(16),448);assert.equal(exported.readUInt32BE(20),64);
    assert.notDeepEqual(exported,file.buffer);
    const [jsonDownload]=await Promise.all([page.waitForEvent("download"),page.locator("#graphics-json").click()]);
    const manifest=JSON.parse(await readFile(await jsonDownload.path(),"utf8"));assert.equal(manifest.assets.length,7);
    const [gameDownload]=await Promise.all([page.waitForEvent("download"),page.locator("#save").click()]);
    const saved=await readFile(await gameDownload.path());const level=JSON.parse(saved.toString());
    assert.deepEqual(level.style.graphics,{sprite:"pixel",texture:"grass"});
    assert.equal(level.style.floor,manifest.palette.floor);
    const applied=await pixel();
    await page.reload();
    assert.deepEqual(await pixel(),before);
    await page.locator("#load").setInputFiles({name:"game.json",mimeType:"application/json",buffer:saved});
    await page.waitForFunction(()=>document.querySelector("#status").textContent.startsWith("Loaded "));
    assert.deepEqual(await pixel(),applied);
    await page.setViewportSize({width:390,height:844});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    assert.deepEqual(errors,[]);
  }finally{await browser?.close();await server.close();}
});

test("real browser: native UHD world render, PNG and short silent movie", {timeout:120000},async()=>{
  const server=await serve(fileURLToPath(new URL("../website",import.meta.url)));
  let browser;
  try{
    browser=await chromium.launch({headless:true,executablePath:process.env.DREAMCO_CHROMIUM_EXECUTABLE||undefined,args:["--enable-unsafe-swiftshader"]});
    const page=await browser.newPage();
    await page.route("**/*",r=>r.request().url().startsWith(server.origin+PREFIX)?r.continue():r.abort());
    await page.goto(server.origin+PREFIX+"dream-maker.html");
    const proof=await page.evaluate(async()=>{
      const canvas=document.createElement("canvas"),view=DreamView.create(canvas);
      const state=DreamWorld.create({seed:"4k-proof",kind:"collect",dims:3});
      const size=view.size(3840,2160);
      const gl=canvas.getContext("webgl2");
      view.draw(DreamView.scene(state,16/9));gl.finish();
      const points=[[0,0],[1920,1080],[100,2000],[3700,1500]];
      const pixels=points.map(([x,y])=>{const px=new Uint8Array(4);gl.readPixels(x,y,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);return Array.from(px).join(",");});
      const error=gl.getError();
      const png=await new Promise(resolve=>canvas.toBlob(resolve,"image/png"));
      if(!png)throw new Error("UHD PNG export unavailable");
      const bitmap=await createImageBitmap(png);
      const decoded=[bitmap.width,bitmap.height];bitmap.close();view.free();
      // Deliberately silent, synthetic original test frames. No music or third-party content.
      const film={seconds:0.5,scenes:[{start:0,end:0.5,media:null}]};
      const silence={rate:48000,left:new Float32Array(24000),right:new Float32Array(24000)};
      const movie=await DreamFilmExport.make(film,silence,{width:3840,height:2160,fps:24,
        paint:(ctx,w,h,t)=>{ctx.fillStyle="#173655";ctx.fillRect(0,0,w,h);ctx.fillStyle="#ff9900";ctx.fillRect(t*w,0,400,h);}});
      if(!movie||!movie.blob)throw new Error("UHD movie export unavailable");
      const video=document.createElement("video"),url=URL.createObjectURL(movie.blob);
      try{
        await new Promise((resolve,reject)=>{
          const timer=setTimeout(()=>reject(new Error("UHD movie metadata unavailable")),15000);
          video.onloadedmetadata=()=>{clearTimeout(timer);resolve();};
          video.onerror=()=>{clearTimeout(timer);reject(new Error("UHD movie could not be decoded"));};
          video.preload="metadata";video.src=url;
        });
        return {size,decoded,distinct:new Set(pixels).size,error,video:[video.videoWidth,video.videoHeight],bytes:movie.blob.size,frames:movie.frames,way:movie.way};
      }finally{video.removeAttribute("src");video.load();URL.revokeObjectURL(url);}
    });
    assert.deepEqual(proof.size,[3840,2160]);assert.deepEqual(proof.decoded,[3840,2160]);
    assert.ok(proof.distinct>1);assert.equal(proof.error,0);
    assert.deepEqual(proof.video,[3840,2160]);assert.ok(proof.bytes>1000);
    if(proof.way==="frame by frame")assert.equal(proof.frames,12);
  }finally{await browser?.close();await server.close();}
});
