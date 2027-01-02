// GameTitan original graphics. No model, network, source image pixels, or executable asset code.
(function (root) {
  "use strict";
  const ROLES = ["floor", "wall", "coin", "goal", "hazard", "player", "sky"];
  const COLOR_KEYS = ["sky", "floor", "wall", "coin", "goal", "hazard", "player"];
  const THEMES = [
    ["space", /\b(space|neon|sci-fi|galaxy|cyber)\b/i, "stars", ["#10162e", "#252c50", "#5a518c", "#ffd166", "#4ef1cc", "#ff617c", "#b5dcff"]],
    ["forest", /\b(forest|grass|nature|jungle)\b/i, "grass", ["#94d8eb", "#426b42", "#76523c", "#ffe66d", "#e5f9bb", "#c84b5a", "#6aa6f1"]],
    ["ocean", /\b(ocean|water|sea|underwater)\b/i, "waves", ["#17466d", "#205e72", "#34859a", "#ffcf75", "#c7f9cc", "#ff7b79", "#f4f2ed"]],
    ["desert", /\b(desert|sand|dungeon|stone|castle)\b/i, "stone", ["#c98f60", "#ba9467", "#705744", "#ffde69", "#3c9673", "#b33e41", "#285d9d"]],
    ["arcade", /\b(arcade|pixel|retro|cartoon|angular|rounded|grid)\b/i, "grid", ["#1f2045", "#3a4166", "#7976a7", "#ffce52", "#5edfab", "#ff697a", "#d7e4ff"]]
  ];
  const HEX = /^#[0-9a-f]{6}$/i;
  const NAMED = { red:"#dc3545",blue:"#3b82f6",green:"#22c55e",gold:"#eab308",purple:"#a855f7",
    pink:"#ec4899",white:"#f8fafc",black:"#111827",orange:"#f97316",teal:"#14b8a6",gray:"#64748b" };

  const TILE = 64;
  const MAX_FILE = 16 * 1024 * 1024;
  const MAX_PIXELS = 16 * 1024 * 1024;
  const MAX_SAMPLE = 128;
  const sum = (r, g, b) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
  function rgb(hex) { return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)); }
  function hex(r, g, b) { return "#" + [r,g,b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2,"0")).join(""); }
  function contrast(color) { return sum(...rgb(color)) > 130 ? "#101827" : "#f8fafc"; }
  function mix(color, other, ratio) { const a=rgb(color), b=rgb(other); return hex(...a.map((v,i)=>v*(1-ratio)+b[i]*ratio)); }
  function validate(style) {
    if (!style || !["pixel","rounded","angular"].includes(style.sprite) || !["grid","stone","waves","stars","grass"].includes(style.texture))
      throw new Error("Invalid graphics style.");
    return {sprite:style.sprite,texture:style.texture};
  }
  function validatePalette(palette) {
    const out={};
    for(const role of COLOR_KEYS) {
      if(typeof palette?.[role]!=="string" || !HEX.test(palette[role])) throw new Error("Invalid color for "+role);
      out[role]=palette[role].toLowerCase();
    }
    return out;
  }
  function make(prompt, studiedColors) {
    if(typeof prompt!=="string" || !prompt.trim() || prompt.length>1000) throw new Error("Describe a game look in 1–1000 characters.");
    const chosen=THEMES.find(t=>t[1].test(prompt));
    if(!chosen) throw new Error("Choose a supported visual direction: space, forest, ocean, desert, or arcade.");
    const palette=Object.fromEntries(COLOR_KEYS.map((k,i)=>[k,chosen[3][i]]));
    // Explicit opt-in uses only aggregated palette colors, blended with original theme colors.
    if(studiedColors!==undefined) {
      if(!Array.isArray(studiedColors) || !studiedColors.length || studiedColors.length>8 || studiedColors.some(v=>typeof v!=="string"||!HEX.test(v))) throw new Error("No valid studied palette.");
      const shades=studiedColors.slice().sort((a,b)=>sum(...rgb(a))-sum(...rgb(b)));
      palette.sky=mix(palette.sky,shades[0],0.45);
      palette.floor=mix(palette.floor,shades[Math.floor(shades.length/2)],0.4);
      palette.wall=mix(palette.wall,shades[shades.length-1],0.35);
    }
    // Direct user color preferences take precedence over theme and studied colors.
    const options = Object.keys(NAMED).join("|");
    const pattern = new RegExp("\\b(" + COLOR_KEYS.join("|") + ")\\s+(?:(?:is|to|color|=)\\s+)?(#[0-9a-fA-F]{6}|(?:" + options + ")\\b)(?![0-9a-zA-Z])", "gi");
    for (const match of prompt.matchAll(pattern)) {
      const color=match[2].toLowerCase();
      palette[match[1].toLowerCase()]=HEX.test(color)?color:NAMED[color];
    }
    const sprite=/\b(pixel|retro)\b/i.test(prompt)?"pixel":/\b(angular|sharp|polygon)\b/i.test(prompt)?"angular":"rounded";
    return {schema:"dreamco.game.graphics.v1",theme:chosen[0],palette:validatePalette(palette),graphics:validate({sprite,texture:chosen[2]})};
  }
  // Canvas and SVG exports use identical normalized, original geometry.
  function primitives(role,palette,graphics) {
    const p=validatePalette(palette), g=validate(graphics);
    if(!ROLES.includes(role)) throw new Error("Unknown game asset role.");
    const r=(x,y,w,h,c)=>({kind:"rect",x,y,w,h,c});
    const c=(x,y,radius,fill)=>({kind:"circle",x,y,radius,c:fill});
    const poly=(points,fill)=>({kind:"polygon",points,c:fill});
    const fill=p[role], edge=contrast(fill), detail=mix(fill,edge,0.23);
    if(role==="floor"||role==="wall"||role==="sky"){
      const out=[r(0,0,64,64,fill)];
      if(g.texture==="grid"||g.texture==="stone"){
        for(let y=0;y<64;y+=16){out.push(r(0,y,64,2,detail));for(let x=0;x<64;x+=16)out.push(r((x+(g.texture==="stone"&&y%32?8:0))%64,y,2,16,detail));}
      } else if(g.texture==="stars"){
        for(const [x,y] of [[8,12],[24,40],[40,8],[56,48]])out.push(r(x,y,3,3,detail));
      } else if(g.texture==="waves"){
        for(let y=6;y<64;y+=16)for(let x=0;x<64;x+=16)out.push(r(x,y+(x%32?4:0),10,2,detail));
      } else { for(let y=8;y<64;y+=16)for(let x=8;x<64;x+=16)out.push(poly([[x-2,y+5],[x,y-5],[x+2,y+5]],detail)); }
      return out;
    }
    const shape=g.sprite==="pixel"?r(12,12,40,40,fill):g.sprite==="angular"?poly([[32,6],[58,32],[32,58],[6,32]],fill):c(32,32,22,fill);
    if(role==="coin")return [shape,c(32,32,9,detail)];
    if(role==="goal")return [r(8,8,48,48,fill),r(18,18,28,28,detail),r(28,28,8,8,edge)];
    if(role==="hazard")return [g.sprite==="pixel"?r(10,15,44,38,fill):poly([[32,6],[59,55],[5,55]],fill),r(19,34,8,5,edge),r(37,34,8,5,edge)];
    return [shape,r(19,24,6,7,edge),r(39,24,6,7,edge),r(24,40,16,4,edge)];
  }
  function draw(ctx,role,x,y,size,palette,graphics) {
    const scale=size/TILE;
    for(const item of primitives(role,palette,graphics)){
      ctx.fillStyle=item.c;
      if(item.kind==="rect")ctx.fillRect(x+item.x*scale,y+item.y*scale,item.w*scale,item.h*scale);
      else {
        ctx.beginPath();
        if(item.kind==="circle")ctx.arc(x+item.x*scale,y+item.y*scale,item.radius*scale,0,2*Math.PI);
        else {item.points.forEach(([a,b],i)=>i?ctx.lineTo(x+a*scale,y+b*scale):ctx.moveTo(x+a*scale,y+b*scale));ctx.closePath();}
        ctx.fill();
      }
    }
  }
  function atlas(pack){
    const palette=validatePalette(pack.palette), graphics=validate(pack.graphics);
    const assets=ROLES.map((role,i)=>({role,x:i*TILE,y:0,width:TILE,height:TILE,transparent:!["floor","wall","sky"].includes(role)}));
    const svg=assets.map(a=>{
      const shapes=primitives(a.role,palette,graphics).map(v=>{
        if(v.kind==="rect")return `<rect x="${v.x}" y="${v.y}" width="${v.w}" height="${v.h}" fill="${v.c}"/>`;
        if(v.kind==="circle")return `<circle cx="${v.x}" cy="${v.y}" r="${v.radius}" fill="${v.c}"/>`;
        return `<polygon points="${v.points.map(p=>p.join(",")).join(" ")}" fill="${v.c}"/>`;
      }).join("");
      return `<g transform="translate(${a.x} 0)">${shapes}</g>`;
    }).join("");
    return {svg:`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${ROLES.length*TILE} ${TILE}" width="${ROLES.length*TILE}" height="${TILE}">${svg}</svg>`,
      manifest:{schema:"dreamco.game.graphics-atlas.v1",width:ROLES.length*TILE,height:TILE,assets,palette,graphics,source:"original_procedural_geometry",externalAssets:false}};
  }
  function authorized(value) { if(value!==true)throw new Error("Confirm that you own or have permission to study the game asset."); }
  function bounds(width,height) {
    if(!Number.isInteger(width)||!Number.isInteger(height)||width<1||height<1||width>4096||height>4096||width*height>MAX_PIXELS)throw new Error("Asset exceeds 4096×4096 pixel bounds.");
  }
  function header(bytes,allowed) {
    authorized(allowed);
    if(!(bytes instanceof Uint8Array)||bytes.length<16||bytes.length>MAX_FILE)throw new Error("Expected an image, at most 16 MiB.");
    const d=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
    const png=[137,80,78,71,13,10,26,10];
    if(png.every((v,i)=>bytes[i]===v)){
      if(bytes.length<33||d.getUint32(8)!==13||String.fromCharCode(...bytes.slice(12,16))!=="IHDR")throw new Error("Malformed PNG header.");
      const width=d.getUint32(16),height=d.getUint32(20);bounds(width,height);return {format:"png",width,height,mime:"image/png"};
    }
    if(bytes[0]===255&&bytes[1]===216){
      for(let i=2;i<bytes.length-3;){
        if(bytes[i++]!==255)throw new Error("Malformed JPEG marker.");
        while(bytes[i]===255)i++;
        const marker=bytes[i++];
        if(marker===217||marker===218)break;
        if(marker===1||(marker>=208&&marker<=215))continue;
        if(i+2>bytes.length)break;
        const length=d.getUint16(i);
        if(length<2||i+length>bytes.length)throw new Error("Malformed JPEG segment.");
        if([192,193,194].includes(marker)){
          if(length<8)throw new Error("Malformed JPEG dimensions.");
          const height=d.getUint16(i+3),width=d.getUint16(i+5);bounds(width,height);return {format:"jpeg",width,height,mime:"image/jpeg"};
        }
        i+=length;
      }
      throw new Error("JPEG dimensions unavailable.");
    }
    throw new Error("Only PNG and JPEG assets are supported; SVG, archives and executable files are not decoded.");
  }
  function analyze(data,width,height,allowed){
    authorized(allowed);
    if(!(data instanceof Uint8ClampedArray)||!Number.isInteger(width)||!Number.isInteger(height)||width<1||height<1||width>MAX_SAMPLE||height>MAX_SAMPLE||data.length!==width*height*4)throw new Error("Invalid bounded RGBA sample.");
    const bins=new Map();let transparent=0,edges=0,comparisons=0,light=0,visible=0,minX=width,minY=height,maxX=-1,maxY=-1;
    const luminance=i=>sum(data[i],data[i+1],data[i+2]);
    for(let i=0;i<data.length;i+=4){
      if(data[i+3]<128){transparent++;continue;}
      light+=luminance(i);visible++;
      const px=(i/4)%width,py=Math.floor(i/4/width);
      minX=Math.min(minX,px);minY=Math.min(minY,py);maxX=Math.max(maxX,px);maxY=Math.max(maxY,py);
      const k=(data[i]>>4)*256+(data[i+1]>>4)*16+(data[i+2]>>4);
      const v=bins.get(k)||[0,0,0,0];v[0]++;v[1]+=data[i];v[2]+=data[i+1];v[3]+=data[i+2];bins.set(k,v);
      for(const j of [i% (4*width)?i-4:-1,i>=4*width?i-4*width:-1]){
        if(j<0||data[j+3]<128)continue;
        comparisons++;if(Math.abs(luminance(i)-luminance(j))>=32)edges++;
      }
    }
    const palette=Array.from(bins.entries()).sort((a,b)=>b[1][0]-a[1][0]||a[0]-b[0]).slice(0,8).map(([,v])=>({color:hex(v[1]/v[0],v[2]/v[0],v[3]/v[0]),fraction:Math.round(v[0]/visible*10000)/10000}));
    return {sampleWidth:width,sampleHeight:height,palette,transparentFraction:transparent/(width*height),meanLuminance:visible?light/visible:null,edgeDensity:comparisons?edges/comparisons:null,visibleSampleBounds:visible?{x:minX,y:minY,width:maxX-minX+1,height:maxY-minY+1}:null,sourcePixelsRetained:false};
  }
  function grid(width,height,tile){bounds(width,height);if(!Number.isInteger(tile)||tile<8||tile>512||width%tile||height%tile)return null;return {tileSize:tile,columns:width/tile,rows:height/tile,cells:width*height/(tile*tile),inferred:false};}
  root.DreamGameGraphics={make,validate,validatePalette,draw,atlas,header,analyze,grid,ROLES,TILE,MAX_FILE,MAX_SAMPLE};
})(typeof globalThis!=="undefined"?globalThis:this);
