// Local game asset study and creation UI. Inputs are decoded only after rights and size checks.
(function(root){
  "use strict";
  function attach(apply) {
    const by=id=>document.getElementById(id);
    if(!by("game-graphics"))return;
    const g=root.DreamGameGraphics;
    let studied=null,pack=null,epoch=0;
    const say=text=>{by("graphics-status").textContent=text;};
    function resetPack(){pack=null;for(const id of ["graphics-apply","graphics-svg","graphics-png","graphics-json"])by(id).disabled=true;const c=by("graphics-preview");c.getContext("2d").clearRect(0,0,c.width,c.height);}
    function resetStudy(){
      epoch++;studied=null;by("graphics-palette").checked=false;by("graphics-palette").disabled=true;
      by("graphics-analysis").textContent="";resetPack();
    }
    for(const id of ["graphics-source","graphics-rights","graphics-tile"])by(id).addEventListener("change",resetStudy);
    by("graphics-prompt").addEventListener("input",resetPack);
    by("graphics-palette").addEventListener("change",resetPack);
    by("graphics-study").addEventListener("click",async()=>{
      resetStudy();const ticket=epoch;
      let bitmap;
      try{
        const allowed=by("graphics-rights").checked;
        if(!allowed)throw new Error("Confirm study permission first.");
        const file=by("graphics-source").files[0];
        if(!file||file.size>g.MAX_FILE)throw new Error("Select a PNG or JPEG up to 16 MiB.");
        const bytes=new Uint8Array(await file.arrayBuffer());
        if(ticket!==epoch||!by("graphics-rights").checked)return;
        const meta=g.header(bytes,allowed);
        bitmap=await createImageBitmap(new Blob([bytes],{type:meta.mime}));
        if(ticket!==epoch||!by("graphics-rights").checked)return;
        // EXIF rotation can swap dimensions; enforce both actual decoded dimensions and header bounds.
        if(bitmap.width>4096||bitmap.height>4096||bitmap.width*bitmap.height>4096*4096)throw new Error("Decoded asset exceeds bounds.");
        const canvas=document.createElement("canvas"), scale=Math.min(1,g.MAX_SAMPLE/Math.max(bitmap.width,bitmap.height));
        canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
        const ctx=canvas.getContext("2d",{willReadFrequently:true});
        ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
        const stats=g.analyze(ctx.getImageData(0,0,canvas.width,canvas.height).data,canvas.width,canvas.height,true);
        const tiles=g.grid(bitmap.width,bitmap.height,Number(by("graphics-tile").value));
        studied=stats.palette.map(p=>p.color);
        by("graphics-palette").disabled=studied.length===0;
        by("graphics-analysis").textContent=JSON.stringify({format:meta.format,width:bitmap.width,height:bitmap.height,tileGrid:tiles, ...stats},null,2);
        say("Local analysis complete. No image pixels retained or exported.");
      }catch(error){if(ticket===epoch)say(error.message);}
      finally{if(bitmap)bitmap.close();}
    });
    by("graphics-build").addEventListener("click",()=>{
      resetPack();
      try{
        pack=g.make(by("graphics-prompt").value,by("graphics-palette").checked?studied:undefined);
        const ctx=by("graphics-preview").getContext("2d");
        g.ROLES.forEach((role,i)=>g.draw(ctx,role,i*g.TILE,0,g.TILE,pack.palette,pack.graphics));
        for(const id of ["graphics-apply","graphics-svg","graphics-png","graphics-json"])by(id).disabled=false;
        say("Generated "+g.ROLES.length+" original "+pack.theme+" assets. Apply them or export an atlas.");
      }catch(error){resetPack();say(error.message);}
    });
    function save(name,content,type){
      const url=URL.createObjectURL(content instanceof Blob ? content : new Blob([content],{type}));
      const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    }
    by("graphics-apply").addEventListener("click",()=>{if(pack){try{apply(pack);say("Graphics applied. Download the game to preserve the recipe.");}catch(error){say(error.message);}}});
    by("graphics-png").addEventListener("click",()=>{
      if(!pack)return;
      // Export the already-rendered original atlas, never the input image.
      by("graphics-preview").toBlob(blob=>{if(blob)save("gametitan-atlas.png",blob,"image/png");else say("PNG export did not complete.");},"image/png");
    });
    by("graphics-svg").addEventListener("click",()=>{if(pack)save("gametitan-atlas.svg",g.atlas(pack).svg,"image/svg+xml");});
    by("graphics-json").addEventListener("click",()=>{if(pack)save("gametitan-atlas.json",JSON.stringify(g.atlas(pack).manifest,null,2),"application/json");});
  }
  root.DreamGameGraphicsUI={attach};
})(typeof globalThis!=="undefined"?globalThis:this);
