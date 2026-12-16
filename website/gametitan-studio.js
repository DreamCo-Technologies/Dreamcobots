(function () {
  "use strict";
  const STORAGE_KEY = "dreamco.gametitan.studio.scene.v1";
  const SCHEMA = "dreamco.gametitan.scene.v1";
  const MAX_OBJECTS = 500;
  const canvas = document.getElementById("scene-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const status = document.getElementById("studio-status");
  const fields = {
    name: document.getElementById("object-name"),
    x: document.getElementById("pos-x"), y: document.getElementById("pos-y"), z: document.getElementById("pos-z"),
    dx: document.getElementById("dim-x"), dy: document.getElementById("dim-y"), dz: document.getElementById("dim-z"),
    color: document.getElementById("object-color")
  };
  let nextId = 1;
  let selectedId = null;
  let scene = {
    schema: SCHEMA,
    project: { id: "local-project", title: "Untitled GameTitan Project", units: "meters" },
    settings: { grid_spacing: 1, offline: true },
    objects: []
  };

  function say(message) { status.textContent = message; }
  function validNumber(value) { return Number.isFinite(Number(value)); }
  function validate(value) {
    if (!value || value.schema !== SCHEMA || !value.project || !value.settings ||
        value.settings.offline !== true || !Array.isArray(value.objects) || value.objects.length > MAX_OBJECTS) {
      throw new Error("Invalid or non-offline GameTitan scene.");
    }
    const ids = new Set();
    value.objects.forEach(function (item) {
      if (!item || typeof item.id !== "string" || ids.has(item.id) ||
          !["box", "sphere", "cylinder", "plane", "light", "camera", "spawn"].includes(item.kind)) {
        throw new Error("Scene object identity or kind is invalid.");
      }
      ids.add(item.id);
      ["position", "rotation", "scale", "dimensions"].forEach(function (key) {
        if (!Array.isArray(item[key]) || item[key].length !== 3 || !item[key].every(validNumber)) {
          throw new Error("Object " + key + " must contain three finite numbers.");
        }
      });
      if (!item.scale.every(function (n) { return Number(n) > 0; }) ||
          !item.dimensions.every(function (n) { return Number(n) > 0; }) ||
          !/^#[0-9a-f]{6}$/i.test(item.color)) {
        throw new Error("Object scale, dimensions, or color is invalid.");
      }
    });
    if (!validNumber(value.settings.grid_spacing) || Number(value.settings.grid_spacing) <= 0) {
      throw new Error("Grid spacing must be greater than zero.");
    }
    return JSON.parse(JSON.stringify(value));
  }
  function project(x, y, z) {
    const scale = 34;
    return { x: canvas.width * 0.52 + (x - z) * scale, y: canvas.height * 0.56 + (x + z) * scale * 0.5 - y * scale };
  }
  function polygon(points, fill, stroke) {
    ctx.beginPath();
    points.forEach(function (p, index) {
      const v = project(p[0], p[1], p[2]);
      if (index === 0) ctx.moveTo(v.x, v.y); else ctx.lineTo(v.x, v.y);
    });
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.strokeStyle = stroke || "#0b1220";
    ctx.stroke();
  }
  function drawGrid() {
    const spacing = Number(scene.settings.grid_spacing) || 1;
    ctx.strokeStyle = "rgba(164,190,220,.22)";
    ctx.lineWidth = 1;
    for (let i = -10; i <= 10; i += 1) {
      const a = project(i * spacing, 0, -10 * spacing);
      const b = project(i * spacing, 0, 10 * spacing);
      const c = project(-10 * spacing, 0, i * spacing);
      const d = project(10 * spacing, 0, i * spacing);
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.moveTo(c.x, c.y); ctx.lineTo(d.x, d.y); ctx.stroke();
    }
  }
  function drawObject(item) {
    const x = Number(item.position[0]), y = Number(item.position[1]), z = Number(item.position[2]);
    const w = Number(item.dimensions[0]) * Number(item.scale[0]);
    const h = Number(item.dimensions[1]) * Number(item.scale[1]);
    const d = Number(item.dimensions[2]) * Number(item.scale[2]);
    const x0=x-w/2, x1=x+w/2, z0=z-d/2, z1=z+d/2;
    const selected = item.id === selectedId;
    const outline = selected ? "#facc15" : "#0b1220";
    if (item.kind === "sphere" || item.kind === "light" || item.kind === "camera" || item.kind === "spawn") {
      const center = project(x, y + h, z);
      ctx.beginPath(); ctx.ellipse(center.x, center.y, Math.max(7,w*12), Math.max(5,d*7), 0, 0, Math.PI*2);
      ctx.fillStyle = item.color; ctx.fill(); ctx.strokeStyle = outline; ctx.lineWidth = selected ? 3 : 1; ctx.stroke();
      ctx.fillStyle = "#f8fafc"; ctx.font = "12px sans-serif"; ctx.fillText(item.name, center.x + 10, center.y - 8);
      return;
    }
    polygon([[x0,y+h,z0],[x1,y+h,z0],[x1,y+h,z1],[x0,y+h,z1]], item.color, outline);
    polygon([[x0,y,z1],[x1,y,z1],[x1,y+h,z1],[x0,y+h,z1]], shade(item.color, -22), outline);
    polygon([[x1,y,z0],[x1,y,z1],[x1,y+h,z1],[x1,y+h,z0]], shade(item.color, -42), outline);
    const label = project(x, y+h, z);
    ctx.fillStyle="#f8fafc"; ctx.font="12px sans-serif"; ctx.fillText(item.name,label.x+8,label.y-8);
  }
  function shade(hex, amount) {
    const n=parseInt(hex.slice(1),16), r=Math.max(0,Math.min(255,(n>>16)+amount));
    const g=Math.max(0,Math.min(255,((n>>8)&255)+amount));
    const b=Math.max(0,Math.min(255,(n&255)+amount));
    return "#" + [r,g,b].map(v=>v.toString(16).padStart(2,"0")).join("");
  }
  function draw() {
    ctx.fillStyle="#101827"; ctx.fillRect(0,0,canvas.width,canvas.height);
    drawGrid();
    scene.objects.forEach(drawObject);
  }
  function persist() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(scene)); }
    catch (_) { say("Browser storage is unavailable; export the project JSON to preserve your work."); }
  }
  function renderList() {
    const list=document.getElementById("object-list");
    list.replaceChildren();
    scene.objects.forEach(function (item) {
      const button=document.createElement("button");
      button.type="button"; button.className="btn btn-outline";
      button.textContent=item.name + " · " + item.kind;
      button.setAttribute("aria-pressed", String(item.id===selectedId));
      button.addEventListener("click", function(){ select(item.id); });
      list.appendChild(button);
    });
  }
  function select(id) {
    selectedId=id;
    const item=scene.objects.find(x=>x.id===id);
    Object.keys(fields).forEach(key=>{ fields[key].disabled=!item; });
    if(item){
      fields.name.value=item.name; fields.x.value=item.position[0]; fields.y.value=item.position[1]; fields.z.value=item.position[2];
      fields.dx.value=item.dimensions[0]; fields.dy.value=item.dimensions[1]; fields.dz.value=item.dimensions[2]; fields.color.value=item.color;
    }
    renderList(); draw();
  }
  function add(kind) {
    if(scene.objects.length>=MAX_OBJECTS){say("Scene object limit reached.");return;}
    const id="object-"+nextId++;
    scene.objects.push({id:id,name:kind[0].toUpperCase()+kind.slice(1)+" "+(nextId-1),kind:kind,
      position:[(scene.objects.length%5)*2,0,Math.floor(scene.objects.length/5)*2],rotation:[0,0,0],
      scale:[1,1,1],dimensions:[1,1,1],color:"#7eb6ff"});
    select(id); persist(); say("Added "+kind+". This scene remains local to this browser.");
  }
  function updateSelected() {
    const item=scene.objects.find(x=>x.id===selectedId); if(!item)return;
    const position=[fields.x.value,fields.y.value,fields.z.value].map(Number);
    const dimensions=[fields.dx.value,fields.dy.value,fields.dz.value].map(Number);
    if(!position.every(Number.isFinite)||!dimensions.every(n=>Number.isFinite(n)&&n>0)||!fields.name.value.trim()){
      say("Use a name and finite positions with positive dimensions.");return;
    }
    item.name=fields.name.value.trim(); item.position=position; item.dimensions=dimensions; item.color=fields.color.value;
    draw(); renderList(); persist(); say("Scene object updated.");
  }
  document.querySelectorAll("[data-add-kind]").forEach(button=>button.addEventListener("click",()=>add(button.dataset.addKind)));
  document.getElementById("delete-object").addEventListener("click",function(){
    if(!selectedId)return;
    scene.objects=scene.objects.filter(item=>item.id!==selectedId); selectedId=null; select(null); persist(); say("Selected object removed.");
  });
  Object.values(fields).forEach(field=>field.addEventListener("change",updateSelected));
  document.getElementById("grid-spacing").addEventListener("change",function(){
    const value=Number(this.value); if(!Number.isFinite(value)||value<=0){say("Grid spacing must be greater than zero.");return;}
    scene.settings.grid_spacing=value; draw(); persist();
  });
  document.getElementById("export-scene").addEventListener("click",function(){
    try {
      const safe=validate(scene);
      const blob=new Blob([JSON.stringify(safe,null,2)+"\n"],{type:"application/json"});
      const url=URL.createObjectURL(blob); const link=document.createElement("a");
      link.href=url; link.download=safe.project.id+"-scene.json"; link.click(); URL.revokeObjectURL(url);
      say("Validated scene JSON exported.");
    } catch(error){say(error.message);}
  });
  document.getElementById("import-scene").addEventListener("change",function(event){
    const file=event.target.files && event.target.files[0]; if(!file)return;
    const reader=new FileReader();
    reader.onload=function(){
      try {
        scene=validate(JSON.parse(String(reader.result))); nextId=scene.objects.length+1;
        selectedId=null; select(null); document.getElementById("grid-spacing").value=scene.settings.grid_spacing;
        draw(); renderList(); persist(); say("Scene imported and validated locally.");
      } catch(error){say("Import rejected: "+error.message);}
      event.target.value="";
    };
    reader.onerror=function(){say("The selected scene file could not be read.");};
    reader.readAsText(file);
  });
  try {
    const saved=localStorage.getItem(STORAGE_KEY);
    if(saved) scene=validate(JSON.parse(saved));
  } catch (_) { say("Saved local draft was invalid; started a clean scene."); }
  document.getElementById("grid-spacing").value=scene.settings.grid_spacing;
  renderList(); draw();
  window.GametitanStudio = { validate: validate, getScene: function(){return JSON.parse(JSON.stringify(scene));} };
}());
