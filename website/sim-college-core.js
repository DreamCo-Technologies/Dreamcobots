/* Sim College core: Sims + open-city life simulation for humans, AI,
   robots and software to learn from. Catalog covers school subjects,
   Occupational Outlook Handbook occupation groups/titles, courses incl.
   OSHA, tools/equipment, sourcing/networking/shipping, hobbies, hustles,
   animals and vehicles. Starter catalog, expandable; BLS OOH is source
   for occupation structure (bls.gov/ooh). */
(function (root) {
  "use strict";
  var OCCUPATIONS = {
    "Management": ["Chief Executive","General Manager","Operations Manager","Project Manager","Construction Manager","Restaurant Manager","Sales Manager","HR Manager","IT Manager","Farm Manager"],
    "Business & Financial": ["Accountant","Auditor","Financial Analyst","Loan Officer","Insurance Underwriter","Market Research Analyst","Budget Analyst","Tax Examiner","Purchasing Agent","Logistics Analyst"],
    "Computer & Math": ["Software Developer","Data Scientist","Cybersecurity Analyst","Network Architect","Database Administrator","Web Developer","AI/ML Engineer","Statistician","Systems Analyst","Support Specialist"],
    "Architecture & Engineering": ["Architect","Civil Engineer","Mechanical Engineer","Electrical Engineer","Aerospace Engineer","Chemical Engineer","Surveyor","Drafter","Engineering Technician","Environmental Engineer"],
    "Life, Physical & Social Science": ["Biologist","Chemist","Physicist","Geoscientist","Psychologist","Economist","Urban Planner","Lab Technician","Conservation Scientist","Astronomer"],
    "Community & Social Service": ["Social Worker","Counselor","Probation Officer","Community Health Worker","Clergy","Health Educator"],
    "Legal": ["Lawyer","Judge","Paralegal","Court Reporter","Mediator","Title Examiner"],
    "Education & Library": ["Preschool Teacher","Elementary Teacher","High School Teacher","College Professor","Special Education Teacher","Librarian","Instructional Coordinator","Teacher Assistant"],
    "Arts, Design & Media": ["Graphic Designer","Art Director","Photographer","Video Editor","Writer","Journalist","Animator","Interior Designer","Fashion Designer","Musician"],
    "Healthcare Practitioners": ["Physician","Registered Nurse","Dentist","Pharmacist","Physical Therapist","Surgeon","Veterinarian","Paramedic","Radiologic Technologist","Dental Hygienist"],
    "Healthcare Support": ["Nursing Assistant","Home Health Aide","Medical Assistant","Phlebotomist","Massage Therapist","Orderly"],
    "Protective Service": ["Police Officer","Firefighter","EMT","Correctional Officer","Security Guard","Detective","Lifeguard","Animal Control Worker"],
    "Food Preparation & Serving": ["Chef","Cook","Waiter/Waitress","Bartender","Baker","Food Prep Worker","Fast Food Worker","Barista"],
    "Building & Grounds": ["Janitor","Landscaper","Groundskeeper","Pest Control Worker","Tree Trimmer"],
    "Personal Care & Service": ["Hairdresser","Barber","Childcare Worker","Fitness Trainer","Funeral Director","Tour Guide","Concierge","Animal Caretaker"],
    "Sales": ["Retail Salesperson","Cashier","Real Estate Agent","Insurance Sales Agent","Wholesale Rep","Advertising Sales Agent","Travel Agent","Telemarketer"],
    "Office & Administrative": ["Secretary","Bookkeeper","Customer Service Rep","Dispatcher","Receptionist","Data Entry Clerk","Mail Clerk","Office Clerk"],
    "Farming, Fishing & Forestry": ["Farmer","Rancher","Fisher","Logger","Forest Worker","Agricultural Worker"],
    "Construction & Extraction": ["Carpenter","Electrician","Plumber","Construction Laborer","Roofer","Welder","Crane Operator","Miner","Oil/Gas Worker","Mason"],
    "Installation, Maintenance & Repair": ["Auto Mechanic","HVAC Technician","Industrial Mechanic","Elevator Repairer","Locksmith","Appliance Repairer","Aircraft Mechanic","Millwright"],
    "Production": ["Machinist","Assembler","Welder/Cutter","Baker (production)","Quality Inspector","Packaging Operator","Power Plant Operator","Textile Worker"],
    "Transportation & Material Moving": ["Truck Driver","Bus Driver","Taxi Driver","Pilot","Flight Attendant","Sailor","Forklift Operator","Warehouse Worker","Delivery Driver","Railroad Worker"],
    "Military": ["Enlisted Service Member","Military Officer","Special Forces","Military Police","Combat Engineer"]
  };
  var SCHOOL = ["Math","Reading & Writing","Science (Biology)","Science (Chemistry)","Science (Physics)","Earth & Space Science","History","Geography","Civics & Government","Economics","Foreign Languages","Art","Music","Physical Education","Health","Computer Science","Engineering/STEM","Home Economics","Wood/Metal Shop","Agriculture","Business","Psychology","Philosophy","Religion/World Cultures"];
  var COURSES = ["OSHA 10 General Industry","OSHA 30 Construction","OSHA Forklift Certification","OSHA Fall Protection","OSHA Hazard Communication","First Aid & CPR","Food Handler Certification","CDL Truck Driving","Welding Certification","Electrician Apprenticeship","Plumbing Apprenticeship","HVAC Certification","Real Estate License","Cosmetology License","Nursing (CNA/LPN/RN)","EMT Certification","Pilot License","Boating Safety","Hunter Safety","Coding Bootcamp","Data Analytics Certificate","Project Management (PMP)","Accounting (CPA prep)","Teaching Certificate","Childcare Certification","Security Guard License","Barber License","Auto Mechanic (ASE)","Solar Installation","Drone Pilot (Part 107)"];
  var HOBBIES = ["Fishing","Hunting","Gardening","Cooking","Baking","Painting","Photography","Music production","Guitar","Chess","Video games","Coding","Woodworking","Knitting/Sewing","Hiking","Camping","Skateboarding","Basketball","Soccer","Weightlifting","Yoga","Astronomy","Model building","Collecting","Dancing","Writing","Podcasting","Streaming","Car restoration","Motorcycles"];
  var HUSTLES = ["Reselling/flipping","Dropshipping","Print on demand","Freelancing","Tutoring","Lawn care","Snow removal","Car detailing","Pressure washing","House cleaning","Moving help","Delivery driving","Rideshare","Pet sitting","Babysitting","Handyman services","Social media content","Affiliate marketing","Vending machines","Storage units","Scrap metal","Firewood sales","Farmers market stall","Food truck","Mobile mechanic","DJ services","Photography gigs","Junk removal","Holiday decorating"];
  var ANIMALS = ["Dog","Cat","Horse","Cow","Pig","Chicken","Goat","Sheep","Duck","Rabbit","Fish (aquarium)","Parrot","Snake","Turtle","Bee colony","Alpaca","Donkey","Deer (wildlife)","Bear (wildlife)","Wolf (wildlife)"];
  var VEHICLES = ["Bicycle","Scooter","Motorcycle","Sedan","Pickup truck","SUV","Sports car","Semi truck","Box truck","Forklift","Tractor","Excavator","Crane","Bulldozer","Bus","RV","Boat","Jet ski","Airplane","Helicopter","Drone","Train","ATV","Snowmobile","Golf cart","Ambulance","Fire truck","Police car"];
  var SUPPLY_CHAIN = ["Product sourcing (suppliers, wholesale, Alibaba/manufacturers)","Negotiating prices & MOQs","Quality inspection","Importing/customs & tariffs","Warehousing & inventory","Packaging & labeling","Shipping (USPS/UPS/FedEx/freight)","Last-mile delivery","Returns & refunds","Networking (events, mentors, partners)","Marketing & sales channels","Customer service"];
  function catalog() {
    var jobs = [];
    Object.keys(OCCUPATIONS).forEach(function (g) { OCCUPATIONS[g].forEach(function (t) { jobs.push({ group: g, title: t }); }); });
    return { occupations: jobs, school: SCHOOL, courses: COURSES, hobbies: HOBBIES, hustles: HUSTLES,
      animals: ANIMALS, vehicles: VEHICLES, supplyChain: SUPPLY_CHAIN,
      counts: { occupations: jobs.length, groups: Object.keys(OCCUPATIONS).length, school: SCHOOL.length,
        courses: COURSES.length, hobbies: HOBBIES.length, hustles: HUSTLES.length, animals: ANIMALS.length, vehicles: VEHICLES.length } };
  }
  function search(query) {
    var q = String(query || "").toLowerCase(), out = [], c = catalog();
    c.occupations.forEach(function (j) { if ((j.title + " " + j.group).toLowerCase().includes(q)) out.push({ kind: "job", name: j.title, detail: j.group }); });
    [["school", c.school], ["course", c.courses], ["hobby", c.hobbies], ["hustle", c.hustles], ["animal", c.animals], ["vehicle", c.vehicles]]
      .forEach(function (pair) { pair[1].forEach(function (n) { if (n.toLowerCase().includes(q)) out.push({ kind: pair[0], name: n }); }); });
    return out.slice(0, 60);
  }
  /* Sims-style life loop */
  function newLife(name) {
    return { name: name || "Student", day: 1, hour: 8, money: 500, job: null, course: null, hobby: null,
      needs: { hunger: 80, energy: 90, fun: 70, social: 60, hygiene: 85, comfort: 75 },
      skills: {}, inventory: [], orders: [], pet: null, vehicle: "Bicycle", log: ["Day 1: Welcome to Sim College."] };
  }
  function clamp(v) { return Math.max(0, Math.min(100, Math.round(v))); }
  function act(state, action, arg) {
    var n = state.needs;
    function log(s) { state.log.push("Day " + state.day + " " + state.hour + ":00 " + s); state.log = state.log.slice(-40); }
    if (action === "work") {
      if (!state.job) return "Pick a job first.";
      state.money += 120; n.energy -= 25; n.hunger -= 20; n.fun -= 10; state.hour += 8;
      state.skills[state.job] = (state.skills[state.job] || 0) + 1;
      log("Worked a shift as " + state.job + " (+$120, skill " + state.skills[state.job] + ").");
    } else if (action === "study") {
      state.course = arg || state.course || "Math";
      n.energy -= 15; n.fun -= 5; state.hour += 3;
      state.skills[state.course] = (state.skills[state.course] || 0) + 1;
      log("Studied " + state.course + " (level " + state.skills[state.course] + ").");
    } else if (action === "eat") { if (state.money < 15) return "Not enough money for food."; state.money -= 15; n.hunger = clamp(n.hunger + 45); state.hour += 1; log("Ate a meal (-$15).");
    } else if (action === "sleep") { n.energy = 100; n.hunger -= 15; state.day++; state.hour = 8; log("Slept. New day.");
    } else if (action === "hobby") { state.hobby = arg || state.hobby || "Fishing"; n.fun = clamp(n.fun + 35); n.energy -= 10; state.hour += 2;
      state.skills[state.hobby] = (state.skills[state.hobby] || 0) + 1; log("Enjoyed " + state.hobby + ".");
    } else if (action === "socialize") { n.social = clamp(n.social + 35); n.fun = clamp(n.fun + 15); state.hour += 2; log("Hung out with friends / networking.");
    } else if (action === "shower") { n.hygiene = 100; n.comfort = clamp(n.comfort + 10); state.hour += 1; log("Showered and cleaned up.");
    } else if (action === "order") { /* sourcing -> shipping -> sell chain */
      var cost = 60; if (state.money < cost) return "Need $60 to source a product batch.";
      state.money -= cost; state.orders.push({ stage: "sourced", daysLeft: 2 });
      log("Sourced a product batch (-$60). Shipping in 2 days.");
    } else if (action === "pet") { state.pet = arg || state.pet || "Dog"; n.fun = clamp(n.fun + 20); n.social = clamp(n.social + 15); state.hour += 1; log("Cared for your " + state.pet + ".");
    } else if (action === "drive") { state.vehicle = arg || state.vehicle; n.fun = clamp(n.fun + 10); n.energy -= 5; state.hour += 1; log("Drove around town in your " + state.vehicle + ".");
    } else return "Unknown action.";
    if (state.hour >= 24) { state.day++; state.hour -= 24; }
    /* orders advance daily handled in sleep; also tick here */
    Object.keys(n).forEach(function (k) { n[k] = clamp(n[k]); });
    return state.log[state.log.length - 1];
  }
  function advanceDay(state) {
    state.orders.forEach(function (o) {
      if (o.stage === "sourced") { o.daysLeft--; if (o.daysLeft <= 0) { o.stage = "in stock"; state.inventory.push("Product batch"); state.log.push("Shipment arrived: product batch in stock."); } }
    });
    return state;
  }
  function sell(state) {
    var i = state.inventory.indexOf("Product batch");
    if (i < 0) return "Nothing in stock to sell yet.";
    state.inventory.splice(i, 1); state.money += 140; state.hour += 2;
    state.log.push("Sold product batch (+$140).");
    return state.log[state.log.length - 1];
  }
  
  /* Expansion: more OOH titles + per-job tools/equipment/positions */
  var MORE = {
    "Management": ["Medical/Health Services Manager","Natural Sciences Manager","Public Relations Manager","Training Manager","Lodging Manager","Funeral Home Manager","Gaming Manager","Compensation Manager"],
    "Business & Financial": ["Actuary","Appraiser","Claims Adjuster","Compliance Officer","Credit Counselor","Fundraiser","Management Analyst","Meeting/Event Planner","Personal Financial Advisor"],
    "Computer & Math": ["Computer Programmer","Information Security Analyst","Operations Research Analyst","Computer Hardware Engineer","Quality Assurance Analyst"],
    "Architecture & Engineering": ["Biomedical Engineer","Computer Hardware Engineer","Health/Safety Engineer","Industrial Engineer","Marine Engineer","Materials Engineer","Mining Engineer","Nuclear Engineer","Petroleum Engineer","Landscape Architect"],
    "Healthcare Practitioners": ["Chiropractor","Optometrist","Podiatrist","Audiologist","Dietitian","Occupational Therapist","Speech-Language Pathologist","Respiratory Therapist","Physician Assistant","Nurse Practitioner"],
    "Construction & Extraction": ["Boilermaker","Cement Mason","Drywall Installer","Glazier","Insulation Worker","Ironworker","Painter","Pipelayer","Plasterer","Sheet Metal Worker","Solar Photovoltaic Installer","Tile Setter"],
    "Installation, Maintenance & Repair": ["Automotive Body Repairer","Diesel Mechanic","Electrical Power-Line Installer","Electronic Equipment Repairer","Maintenance Worker","Medical Equipment Repairer","Small Engine Mechanic","Telecom Equipment Installer","Wind Turbine Technician"],
    "Production": ["Cabinetmaker","CNC Tool Operator","Food Processing Worker","Jeweler","Metal/Plastic Machine Worker","Printing Press Operator","Semiconductor Processor","Sewing Machine Operator","Woodworker"],
    "Transportation & Material Moving": ["Air Traffic Controller","Cargo/Freight Agent","Crane/Tower Operator","Excavating Machine Operator","Industrial Truck Operator","Laborer/Material Mover","Packer/Packager","Railroad Conductor","Ship Engineer","Subway/Streetcar Operator","Tank Car Loader"],
    "Education & Library": ["Adult Literacy Teacher","Career/Technical Teacher","Kindergarten Teacher","Middle School Teacher","Museum Technician","Postsecondary Teacher","School Counselor"],
    "Arts, Design & Media": ["Actor","Announcer/DJ","Broadcast Technician","Dancer/Choreographer","Film/Video Editor","Floral Designer","Industrial Designer","Merchandise Displayer","Producer/Director","Public Relations Specialist","Technical Writer"],
    "Protective Service": ["Bailiff","Crossing Guard","Fish/Game Warden","Parking Enforcement Officer","Private Detective","Transportation Security Screener"],
    "Personal Care & Service": ["Animal Trainer","Baggage Porter","Casino Gaming Worker","Embalmer","Manicurist/Pedicurist","Mortician","Recreation Worker","Skincare Specialist","Ushers/Lobby Attendant"],
    "Sales": ["Counter/Rental Clerk","Door-to-Door Sales Worker","Model","Parts Salesperson","Real Estate Broker","Sales Engineer","Securities/Commodities Sales Agent"],
    "Office & Administrative": ["Billing Clerk","Cargo/Freight Agent","Court Clerk","File Clerk","Hotel Desk Clerk","Insurance Claims Clerk","Library Assistant","Loan Interviewer","New Accounts Clerk","Payroll Clerk","Postal Service Worker","Production Clerk","Statistical Assistant","Switchboard Operator"],
    "Farming, Fishing & Forestry": ["Animal Breeder","Fallers","Fishing/Hunting Worker","Graders/Sorters Agricultural","Logging Equipment Operator"],
    "Food Preparation & Serving": ["Dishwasher","Food Batchmaker","Food Server Nonrestaurant","Host/Hostess","Short Order Cook"],
    "Building & Grounds": ["Maid/Housekeeping Cleaner"],
    "Healthcare Support": ["Dental Assistant","Medical Equipment Preparer","Medical Transcriptionist","Occupational Therapy Assistant","Optician","Physical Therapist Assistant","Psychiatric Technician","Veterinary Assistant"],
    "Community & Social Service": ["Health Education Specialist","Marriage/Family Therapist","Mental Health Counselor","Rehabilitation Counselor","School Social Worker","Substance Abuse Counselor"],
    "Legal": ["Arbitrator/Mediator","Law Clerk"],
    "Life, Physical & Social Science": ["Anthropologist","Archaeologist","Atmospheric Scientist","Biochemist","Clinical Lab Technologist","Environmental Science Technician","Forensic Science Technician","Genetic Counselor","Hydrologist","Microbiologist","Nuclear Technician","Sociologist","Zoologist"]
  };
  Object.keys(MORE).forEach(function (g) {
    if (!OCCUPATIONS[g]) OCCUPATIONS[g] = [];
    MORE[g].forEach(function (t) { if (!OCCUPATIONS[g].includes(t)) OCCUPATIONS[g].push(t); });
  });
  var GROUP_TOOLS = {
    "Construction & Extraction": { tools: ["hammer","tape measure","level","drill","saw","wrench set"], equipment: ["crane","excavator","scaffold","cement mixer","forklift"], positions: ["apprentice","journeyman","foreman","superintendent"], safety: ["OSHA 30","hard hat","fall protection","PPE"] },
    "Healthcare Practitioners": { tools: ["stethoscope","blood pressure cuff","thermometer","syringe"], equipment: ["X-ray","MRI","ventilator","patient monitor","EHR software"], positions: ["resident","attending","charge nurse","specialist"], safety: ["HIPAA","infection control","sharps safety"] },
    "Computer & Math": { tools: ["laptop","code editor","terminal","version control"], equipment: ["servers","cloud platform","GPU cluster"], positions: ["junior developer","senior developer","tech lead","architect"], safety: ["cybersecurity hygiene","data privacy"] },
    "Transportation & Material Moving": { tools: ["GPS","logbook/ELD","load straps"], equipment: ["semi truck","forklift","pallet jack","crane"], positions: ["driver","dispatcher","fleet manager"], safety: ["CDL rules","hours of service","cargo securement"] },
    "Farming, Fishing & Forestry": { tools: ["shovel","pruners","soil tester"], equipment: ["tractor","combine","irrigation","greenhouse"], positions: ["farmhand","equipment operator","farm manager"], safety: ["pesticide safety","equipment lockout"] },
    "Food Preparation & Serving": { tools: ["chef knife","cutting board","thermometer"], equipment: ["oven","grill","mixer","POS system"], positions: ["prep cook","line cook","sous chef","head chef"], safety: ["food handler card","knife safety","sanitation"] },
    "Education & Library": { tools: ["lesson plans","whiteboard","gradebook"], equipment: ["projector","library catalog","LMS software"], positions: ["teacher assistant","teacher","department head","principal"], safety: ["child safety","emergency procedures"] },
    "Production": { tools: ["calipers","hand tools","inspection gauges"], equipment: ["CNC machine","assembly line","3D printer","robotic arm"], positions: ["operator","machinist","quality inspector","plant manager"], safety: ["OSHA machine guarding","lockout/tagout","PPE"] },
    "Installation, Maintenance & Repair": { tools: ["multimeter","socket set","diagnostic scanner"], equipment: ["lift","welder","HVAC gauges"], positions: ["helper","technician","master technician","shop owner"], safety: ["lockout/tagout","electrical safety","ASE/OSHA"] },
    "Protective Service": { tools: ["radio","first aid kit","body camera"], equipment: ["patrol vehicle","fire engine","ambulance"], positions: ["officer","sergeant","captain","chief"], safety: ["de-escalation","CPR/AED","hazmat awareness"] }
  };
  var DEFAULT_TOOLS = { tools: ["computer","phone","notebook"], equipment: ["office software","internet"], positions: ["entry level","experienced","lead","manager"], safety: ["workplace safety basics"] };
  function jobProfile(title) {
    var group = null;
    Object.keys(OCCUPATIONS).forEach(function (g) { if (OCCUPATIONS[g].includes(title)) group = g; });
    if (!group) return null;
    var t = GROUP_TOOLS[group] || DEFAULT_TOOLS;
    return { title: title, group: group, tools: t.tools, equipment: t.equipment, positions: t.positions, safety: t.safety,
      courses: COURSES.filter(function (c) { return c.toLowerCase().includes(title.split(" ")[0].toLowerCase()); }).concat(t.safety) };
  }
  /* AI / robot / software student: policy runner over the same life loop */
  function runAgent(days, job, course) {
    var life = newLife("AI Student"); life.job = job || "Electrician";
    var actions = 0;
    for (var d = 0; d < (days || 7); d++) {
      var plan = ["work", "study", "eat", "hobby", "socialize", "shower", "pet", "sleep"];
      if (d === 0) act(life, "order");
      if (life.inventory.length) sell(life);
      plan.forEach(function (a) {
        var arg = a === "study" ? (course || "OSHA 30 Construction") : a === "hobby" ? "Coding" : a === "pet" ? "Dog" : null;
        if (a === "sleep") advanceDay(life);
        act(life, a, arg); actions++;
      });
    }
    var needsAvg = Object.values(life.needs).reduce(function (a, b) { return a + b; }, 0) / 6;
    return { days: days || 7, job: life.job, money: life.money, skills: life.skills,
      needsAverage: Math.round(needsAvg), actions: actions, log: life.log,
      verdict: life.money > 500 && needsAvg >= 40 ? "Thriving student" : "Needs support" };
  }

  root.DreamSimCollege = { jobProfile: jobProfile, runAgent: runAgent, catalog: catalog, search: search, newLife: newLife, act: act, advanceDay: advanceDay, sell: sell, OCCUPATIONS: OCCUPATIONS };
})(typeof window !== "undefined" ? window : globalThis);
