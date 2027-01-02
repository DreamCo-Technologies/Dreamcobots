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
  root.DreamSimCollege = { catalog: catalog, search: search, newLife: newLife, act: act, advanceDay: advanceDay, sell: sell, OCCUPATIONS: OCCUPATIONS };
})(typeof window !== "undefined" ? window : globalThis);
