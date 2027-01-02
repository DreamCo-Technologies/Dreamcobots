/* Industry Builder core: every major industry with its real tools,
   equipment, software and structures to design/build from. */
(function (root) {
  "use strict";
  var INDUSTRIES = [
    { id: "construction", name: "Construction", structures: ["House frame", "Concrete foundation", "Steel tower", "Bridge", "Road segment", "Warehouse"],
      equipment: ["Excavator", "Crane", "Bulldozer", "Concrete mixer", "Dump truck", "Scaffolding", "Forklift"],
      tools: ["Laser level", "Nail gun", "Circular saw", "Drill", "Tape measure", "Welding rig"],
      software: ["AutoCAD", "Revit (BIM)", "Procore", "Bluebeam", "SketchUp", "Primavera P6"] },
    { id: "interior", name: "Interior design", structures: ["Living room", "Kitchen", "Bathroom", "Office floor", "Retail store", "Restaurant dining"],
      equipment: ["Sofa set", "Kitchen island", "Lighting rig", "Wardrobe wall", "Desk cluster", "Display shelving"],
      tools: ["Laser measure", "Color palette", "Fabric samples", "Mood board", "Floor-plan ruler"],
      software: ["SketchUp", "Planner 5D", "AutoCAD", "3ds Max", "Chief Architect", "Canva"] },
    { id: "architecture", name: "Architecture & engineering", structures: ["Skyscraper", "Hospital", "School", "Stadium", "Airport terminal", "Data center"],
      equipment: ["Survey drone", "Total station", "3D scanner", "Wind tunnel model", "Soil tester"],
      tools: ["Blueprint set", "Structural calculator", "Scale model kit"],
      software: ["Revit", "ArchiCAD", "Rhino + Grasshopper", "STAAD.Pro", "Civil 3D", "Lumion"] },
    { id: "automotive", name: "Automotive", structures: ["Assembly line", "Paint booth", "Test track", "Dealership", "Repair bay", "EV charging hub"],
      equipment: ["Robot arm", "Car lift", "Diagnostic scanner", "Wheel aligner", "Engine hoist", "Dyno"],
      tools: ["Torque wrench", "OBD reader", "Impact driver", "Multimeter"],
      software: ["CATIA", "SolidWorks", "AutoCAD", "Shop management system", "ECU tuner"] },
    { id: "manufacturing", name: "Manufacturing", structures: ["Factory floor", "Clean room", "Packaging line", "Quality lab", "Storage silo"],
      equipment: ["CNC machine", "3D printer", "Injection molder", "Conveyor", "Robotic welder", "Press brake"],
      tools: ["Calipers", "Micrometer", "Torque driver", "Inspection camera"],
      software: ["SolidWorks", "Fusion 360", "SAP", "MES dashboard", "PLC programmer"] },
    { id: "agriculture", name: "Agriculture & farming", structures: ["Barn", "Greenhouse", "Irrigation field", "Silo", "Livestock pen", "Orchard rows"],
      equipment: ["Tractor", "Combine harvester", "Seeder", "Sprayer drone", "Irrigation pivot", "Baler"],
      tools: ["Soil probe", "Moisture meter", "Pruning kit", "GPS receiver"],
      software: ["John Deere Operations Center", "Climate FieldView", "FarmLogs", "QGIS"] },
    { id: "healthcare", name: "Healthcare", structures: ["Emergency room", "Operating theater", "Clinic rooms", "Pharmacy", "Rehab gym", "Ambulance bay"],
      equipment: ["MRI scanner", "Ventilator", "Patient monitor", "Surgical robot", "X-ray machine", "Hospital beds"],
      tools: ["Stethoscope", "Ultrasound probe", "Defibrillator", "Sterilizer"],
      software: ["Epic EHR", "PACS imaging", "Scheduling system", "Telemedicine platform"] },
    { id: "restaurant", name: "Restaurant & food", structures: ["Commercial kitchen", "Dining room", "Bar", "Drive-thru", "Bakery", "Food truck"],
      equipment: ["Range oven", "Walk-in fridge", "Fryer station", "Espresso machine", "Prep counters", "POS terminals"],
      tools: ["Chef knives", "Thermometer", "Scale", "Mixer"],
      software: ["Toast POS", "Square", "Inventory tracker", "Reservation system", "Delivery apps"] },
    { id: "retail", name: "Retail & commerce", structures: ["Store floor", "Checkout lanes", "Stock room", "Fitting rooms", "Warehouse aisle", "Pickup counter"],
      equipment: ["Shelving units", "Barcode scanners", "Forklift", "Refrigerated cases", "Security gates"],
      tools: ["Price gun", "Handheld inventory scanner", "Label printer"],
      software: ["Shopify", "Square POS", "Inventory management", "CRM", "Accounting (QuickBooks)"] },
    { id: "logistics", name: "Logistics & transport", structures: ["Distribution center", "Loading docks", "Rail yard", "Port terminal", "Airport cargo", "Truck depot"],
      equipment: ["Semi trucks", "Container crane", "Forklifts", "Conveyor sorters", "Pallet racking", "Drones"],
      tools: ["RF scanner", "Load straps", "Dock leveler"],
      software: ["WMS", "Route optimizer", "Fleet GPS tracking", "TMS", "Customs software"] },
    { id: "energy", name: "Energy & utilities", structures: ["Solar farm", "Wind turbines", "Substation", "Battery storage", "Water treatment", "Power plant"],
      equipment: ["Solar panels", "Inverters", "Transformers", "Turbine blades", "Battery racks", "Pumps"],
      tools: ["Multimeter", "Thermal camera", "Insulation tester", "Torque wrench"],
      software: ["SCADA", "PVsyst", "GIS mapping", "Grid simulator", "Asset management"] },
    { id: "film", name: "Film, media & games", structures: ["Sound stage", "Green screen set", "Recording studio", "Edit bay", "Motion-capture volume", "Streaming studio"],
      equipment: ["Cinema camera", "Lighting kit", "Boom mic", "Drone", "Render farm", "Capture suits"],
      tools: ["Clapperboard", "Color chart", "Audio recorder", "Gimbal"],
      software: ["Unreal Engine", "Unity", "Blender", "Premiere Pro", "DaVinci Resolve", "Pro Tools"] }
  ];
  var COSTS = { structure: 25000, equipment: 8000, tool: 600, software: 1200 };
  function estimate(plan) {
    var total = 0, counts = { structure: 0, equipment: 0, tool: 0, software: 0 };
    (plan || []).forEach(function (item) { if (COSTS[item.kind] != null) { total += COSTS[item.kind]; counts[item.kind]++; } });
    return { total: total, counts: counts, note: "Rough planning estimate only — get real quotes before spending." };
  }
  function validatePlan(industryId, plan) {
    var ind = INDUSTRIES.find(function (i) { return i.id === industryId; });
    if (!ind) return { ok: false, problems: ["Unknown industry"] };
    var allowed = { structure: ind.structures, equipment: ind.equipment, tool: ind.tools, software: ind.software };
    var problems = [];
    (plan || []).forEach(function (item) {
      if (!allowed[item.kind] || allowed[item.kind].indexOf(item.name) === -1)
        problems.push(item.name + " is not a standard " + item.kind + " for " + ind.name);
    });
    if (!(plan || []).some(function (i) { return i.kind === "structure"; })) problems.push("Add at least one structure to build.");
    return { ok: problems.length === 0, problems: problems };
  }
  root.DreamIndustry = { INDUSTRIES: INDUSTRIES, estimate: estimate, validatePlan: validatePlan };
})(typeof window !== "undefined" ? window : globalThis);
