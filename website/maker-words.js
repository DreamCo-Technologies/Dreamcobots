// Turns plain words into games, simulations, movies, ads and hustle plans. It follows word rules in the browser. It is not an AI model.
(function (root) {
  const cut = function (text, most) { return String(text || "").replace(/\s+/g, " ").trim().slice(0, most); };
  const up = function (text) { return text ? text[0].toUpperCase() + text.slice(1) : text; };
  const NUMBERS = { no: 0, zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, twelve: 12, fifteen: 15, twenty: 20, thirty: 30, sixty: 60 };
  const NUMBER = "(\\d+|" + Object.keys(NUMBERS).join("|") + ")";
  const value = function (word) { return /^\d+$/.test(word) ? Number(word) : NUMBERS[word]; };
  const count = function (text, noun) { const m = text.match(new RegExp("\\b" + NUMBER + "(?: more| extra)?(?: [a-z]+)? (?:" + noun + ")\\b")); return m ? value(m[1]) : null; };

  const look = function (sky, low, floor, wall, item, foe, goal, player, light) { return { sky: sky, low: low, floor: floor, wall: wall, item: item, foe: foe, goal: goal, player: player, light: light || "#fff4dc" }; };
  const THEMES = {
    space: [/\b(space|star|galaxy|alien|moon|rocket|planet|mars)/, look("#04030f", "#1a1440", "#3b3560", "#6d5fb0", "#ffe066", "#ff4d6d", "#4dffd2", "#7fc4ff", "#e8e4ff")],
    ocean: [/\b(ocean|sea|underwater|shark|fish|beach|pirate)/, look("#0a5a7d", "#3fb0c0", "#c9b57e", "#2a8f9c", "#ffd166", "#c23a5c", "#8dffdf", "#ff9f6e")],
    forest: [/\b(forest|jungle|tree|garden|farm|dinosaur)/, look("#3f8fce", "#bfe3f2", "#5b9a4c", "#7a5a3c", "#ffd23f", "#8c2f6b", "#ffe66d", "#ff7a4d")],
    desert: [/\b(desert|sand|egypt|pyramid|western|cowboy)/, look("#e08a45", "#f7cf94", "#dcb56b", "#b27a42", "#2ac4b0", "#a2292c", "#6a3cff", "#2f6f8c", "#ffe9c2")],
    ice: [/\b(ice|snow|winter|frozen|arctic|christmas)/, look("#5aa7e0", "#e3f3ff", "#e6f1fb", "#8fbce6", "#ff9a3d", "#5a2aa8", "#2dc653", "#e0393e")],
    lava: [/\b(lava|volcano|fire|dragon)/, look("#160604", "#7a2410", "#3f2a28", "#7a4334", "#ffd60a", "#ff5a1f", "#8dff3a", "#dfe6f2", "#ffb58a")],
    candy: [/\b(candy|sweet|cake|ice cream)/, look("#ff9fcf", "#ffe3f1", "#fff0b8", "#ff8fb4", "#8a3ffc", "#4a2a5c", "#12d6a0", "#1f9fd1")],
    city: [/\b(city|town|street|urban|downtown|police|taxi)/, look("#4b84c4", "#cfe0ef", "#6f7885", "#59637a", "#ffd23f", "#e0282e", "#3fd07a", "#f2f5fa")],
    spooky: [/\b(night|dark|spooky|haunted|ghost|horror|zombie|halloween|vampire)/, look("#07070f", "#2a2a48", "#33334a", "#54547a", "#ffc94d", "#8df01a", "#ff8a3c", "#dfe3ee", "#c5d0ff")],
    day: [/\b(sunny|day)\b/, look("#3f86d8", "#cfe6fb", "#7fa86a", "#9aa7c4", "#ffd23f", "#e0415f", "#2fe08a", "#2f7bff")]
  };
  const COLORS = { red: "#e63946", orange: "#f3722c", yellow: "#ffd23f", green: "#2dc653", blue: "#3a86ff", purple: "#8338ec", pink: "#ff70a6", white: "#f8f9fa", black: "#101014", gray: "#8d99ae", grey: "#8d99ae", brown: "#7f4f24", gold: "#ffbf00", teal: "#2a9d8f" };
  const PARTS = { sky: "sky", floor: "floor", ground: "floor", wall: "wall", walls: "wall", blocks: "wall", coin: "item", coins: "item", stars: "item", player: "player", hero: "player", car: "player", character: "player", exit: "goal", goal: "goal", enemies: "foe", enemy: "foe", monsters: "foe", rivals: "foe" };
  const FOES = "enem(?:y|ies)|monsters?|ghosts?|zombies?|robots?|aliens?|dragons?|sharks?|spiders?|bad guys?|rivals?|cars?|racers?|opponents?|guards?|dinosaurs?|vampires?|drones?|npcs?|pedestrians?|targets?";
  const ITEMS = "coins?|stars?|gems?|diamonds?|crystals?|keys?|treasures?|apples?|candies|pizzas?|hearts?|fish|prizes?|bones?|eggs?|flowers?|books?|missions?|deliveries|delivery|switches|switch";

  const SIMS = [["ecosystem", /\b(ecosystem|rabbits?|fox(es)?|predators?|prey|food chain|wildlife|animals? population)\b/], ["spread", /\b(virus|flu|disease|epidemic|pandemic|illness|germs?|infection|vaccin\w+)\b/], ["orbit", /\b(orbit|satellite|launch a rocket|rocket launch|gravity assist|space ?flight)\b/], ["cannon", /\b(cannon|projectile|catapult|trajectory|artillery|basketball shot|throw a ball)\b/], ["hustle", /\b(hustle|side job|gig|start(ing)? a business|business simulat\w+)\b/], ["shop", /\b(shop|store|lemonade|bakery|restaurant|economy|supply and demand|profit|money|business)\b/], ["traffic", /\b(traffic|intersection|stop ?lights?|road network)\b/]];
  // References describe a genre only; no titles, characters, assets or levels are imported.
  const INSPIRATION = [
    ["city", /\b(grand theft auto|gta|open[ -]world(?: city| urban)?|city sandbox|urban adventure|city missions?)\b/i],
    ["race", /\b(need for speed|street rac(?:e|ing)|arcade rac(?:e|ing)|racing simulator)\b/i],
    ["shooter", /\b(call of duty|cod|first[ -]person shooter|fps|tactical shooter)\b/i]
  ];
  function inspiration(words) { return INSPIRATION.find(function (row) { return row[1].test(words); }); }
  // A single, extensible capability catalog for the browser and Python adapter.
  // A missing subsystem is a requirement, never an implemented feature claim.
  const genre = function (id, family, label, match, example, kind, missing, sim, activity) {
    return Object.freeze({ id: id, family: family, label: label, match: match, example: example,
      kind: kind || null, status: !kind ? "custom_required" : missing ? "local_prototype" : "local_playable",
      missing: Object.freeze(missing ? missing.split("|") : []), sim: sim || null, activity: activity || null, dimensions: Object.freeze(kind === "tabletop" ? [2] : kind ? [3,4] : []) });
  };
  const GENRES = Object.freeze([
    // Specific subgenres precede broader parent families.
    genre("metroidvania","Action","Metroidvania",/\bmetroidvania\b/i,"Create an original metroidvania game","platform","interconnected map|ability-gated backtracking|persistent inventory"),
    genre("battle_royale","Action","Battle royale",/\bbattle royale\b/i,"Create an original battle royale game","survival","shrinking zone|large multiplayer matches|loot and elimination rules"),
    genre("extraction_shooter","Action","Extraction shooter",/\bextraction shooter\b/i,"Create an original extraction shooter game","shooter","persistent inventory|extraction objectives|online matchmaking"),
    genre("bullet_hell","Action","Bullet hell / shoot 'em up",/\b(bullet hell|bullet heaven|shoot ['’]?em up|shmup)\b/i,"Create an original bullet hell game","shooter","projectile patterns|scrolling stages|dodging scoring"),
    genre("immersive_sim","Action","Immersive simulation",/\bimmersive sim\b/i,"Create an original immersive sim game","city","systemic interactions|branching quests|persistent inventory"),
    genre("stealth","Action","Stealth",/\b(stealth|sneak|infiltration)\b/i,"Create an original stealth game","collect","line-of-sight|sound detection|stealth scoring"),
    genre("fighting_brawler","Action","Fighting / brawler",/\b(fighting|fighter|beat ['’]?em up|brawler|martial arts|combo fighter)\b/i,"Create an original fighting game","tabletop","real-time melee hitboxes|move frame data|animation and rollback netcode",null,"fighter"),
    genre("fps_tps_shooter","Action","First / third-person shooter",/\b(call of duty|fps|tps|first[ -]person shooter|third[ -]person shooter|shooter|tactical shooter|space blaster)\b/i,"Create an original arena shooter game","shooter","first-person camera/aim|campaign|networked matches"),
    genre("platformer","Action","Platformer / parkour",/\b(platformer|platform jumping|platform game|parkour|side.scroller|jumping game|obby)\b/i,"Create an original platformer game","platform","true 2D side-scrolling|moving platforms|advanced movement abilities"),
    genre("open_world","Adventure","Open-world urban sandbox",/\b(grand theft auto|gta|open[ -]world city|open[ -]world urban|city sandbox|city missions?|urban adventure)\b/i,"Create an original open-world city game","city","streamed persistent world|vehicles with full physics|advanced mission system"),
    genre("walking_simulator","Adventure","Walking simulator / exploration",/\b(walking simulator|walking sim|exploration game)\b/i,"Create an original walking simulator game","collect","environmental storytelling|persistent discovery"),
    genre("point_click","Adventure","Point-and-click adventure",/\b(point.and.click|point and click)\b/i,"Create an original point-and-click game","tabletop","authored scene art|larger inventory combinations|branching dialogue",null,"adventure"),
    genre("action_adventure","Adventure","Action-adventure / quests",/\b(action.adventure|adventure game|quest game|open.world)\b/i,"Create an original action-adventure game","collect","combat progression|quest state machine|inventory"),
    genre("roguelike_roguelite","Role-playing","Roguelike / roguelite",/\b(roguelike|roguelite|procedural dungeon crawler|permadeath)\b/i,"Create an original roguelike game","collect","procedural rooms|permadeath loop|items and run progression"),
    genre("rpg_jrpg_arpg","Role-playing","RPG / JRPG / ARPG / CRPG",/\b(rpg|jrpg|arpg|crpg|role.playing|roleplay game|dungeon crawler)\b/i,"Create an original RPG game","collect","experience and stats|skill trees|loot|dialogue and quests"),
    genre("moba","Strategy","MOBA",/\b(moba|multiplayer online battle arena)\b/i,"Create an original MOBA game","tabletop","real-time team controls|human multiplayer and authoritative networking|shop and map design",null,"moba"),
    genre("tower_defense","Strategy","Tower defense",/\b(tower defen[cs]e|turret defense)\b/i,"Create an original tower defense game","tabletop","real-time path following|placeable map geometry|larger upgrade trees",null,"tower"),
    genre("auto_battler","Strategy","Auto battler",/\b(auto.battler|auto.chess)\b/i,"Create an original auto battler game","tabletop","unit pool and draft opponents|combat animation|online matches",null,"auto"),
    genre("turn_based_tactics","Strategy","Turn-based tactics",/\b(turn.based tactics|tactical grid|tactical rpg)\b/i,"Create an original turn-based tactics game","tabletop","multi-unit movement|terrain and cover|tactical AI",null,"strategy"),
    genre("rts_grand_strategy","Strategy","RTS / turn-based / 4X strategy",/\b(rts|4x strategy|grand strategy|real.time strategy|turn.based strategy|strategy game)\b/i,"Create an original RTS strategy game","tabletop","real-time unit orders|fog of war|tech progression|grand campaign",null,"strategy"),
    genre("racing_vehicle","Sports & vehicles","Arcade / kart / circuit racing",/\b(need for speed|street rac(?:e|ing)|racing|race game|kart|drift|rally|motorsport)\b/i,"Create an original racing game","race","advanced suspension and tire simulation|vehicle customization|network races"),
    genre("vehicle_combat","Sports & vehicles","Vehicle combat",/\b(vehicle combat|car combat|tank battle)\b/i,"Create an original vehicle combat game","tabletop","real-time vehicle physics|collision geometry|combat vehicle AI and network matches",null,"vehicle"),
    genre("precision_sports","Sports & vehicles","Precision target sports",/\b(archery|darts|precision (?:target )?sports?|target sports?|target challenge|ball throwing)\b/i,"Create an original precision target sports game","target","real sport-specific equipment and regulations"),
    genre("sports_athletics","Sports & vehicles","Team & individual sports",/\b(sports?|soccer|football|basketball|baseball|tennis|hockey|golf|bowling|cricket|rugby|volleyball|boxing|skating)\b/i,"Create an original sports game","target","sport-specific ball rules|team formations|referee|season and leagues"),
    genre("horror_stealth","Survival & horror","Survival horror",/\b(horror|scary game|thriller|haunted game)\b/i,"Create an original horror game","survival","sound detection|resource scarcity|tension director"),
    genre("survival_crafting","Survival & horror","Survival / crafting / base building",/\b(survival|survive|crafting|base building|hunger game|wilderness survival)\b/i,"Create an original survival game","survival","inventory and crafting recipes|shelters|weather and hunger"),
    genre("sandbox_voxel","Creative & sandbox","Voxel / physics sandbox",/\b(voxel|sandbox building|creative sandbox|sandbox game|minecraft|terraform)\b/i,"Create an original voxel sandbox game","tabletop","editable volumetric voxel blocks|3D/4D chunk streaming|crafting and save",null,"build"),
    genre("construction","Creative & sandbox","Construction / level editor",/\b(construction game|level editor|building design game)\b/i,"Create an original construction game","tabletop","complex structural solver|full level editor",null,"build"),
    genre("match_three","Puzzle & casual","Match-three / tile puzzle",/\b(match[ -]?3|match.three|tile matching)\b/i,"Create an original match-three puzzle game","tabletop","larger level catalog|special tiles|stage progression",null,"match3"),
    genre("physics_puzzle","Puzzle & casual","Physics puzzle",/\b(physics puzzle|contraption|projectile puzzle)\b/i,"Create an original physics puzzle game","simulation","arbitrary constraints and physics puzzle editor","cannon"),
    genre("puzzle_logic","Puzzle & casual","Spatial / logic / maze puzzle",/\b(puzzle|maze (?:puzzle|game)|riddle|escape room|logic game|switches)\b/i,"Create an original spatial puzzle game","puzzle",null),
    genre("word_trivia","Puzzle & casual","Word / trivia / quiz",/\b(word game|trivia|quiz|crossword|spelling game|vocabulary game)\b/i,"Create an original trivia quiz game","quiz","arbitrary auto-authored trivia|crossword and word grids"),
    genre("arcade_casual","Puzzle & casual","Arcade / casual / hypercasual",/\b(arcade game|hypercasual|casual game|collecting game|endless runner|incremental|idle game)\b/i,"Create an original arcade collecting game","collect","endless progression|idle resource systems"),
    genre("rhythm_music","Music & story","Rhythm / dance / audio-reactive",/\b(rhythm|dance game|music game|beat game|guitar game|note lanes)\b/i,"Create an original rhythm dance game","tabletop","audio-reactive beatmaps|DSP sample clock|audio latency calibration",null,"rhythm"),
    genre("visual_novel_narrative","Music & story","Visual novel / interactive fiction",/\b(visual novel|interactive fiction|dating sim|branching narrative|choice.based story)\b/i,"Create an original visual novel game","tabletop","authored character art|expanded branching script|save history",null,"story"),
    genre("deckbuilder","Tabletop & cards","Deckbuilder / collectible cards",/\b(deckbuilder|deck.building|tcg|collectible card|trading card)\b/i,"Create an original deckbuilder game","tabletop","large card pool|persistent deck progression|opponent variety",null,"deck"),
    genre("traditional_board","Tabletop & cards","Traditional board / tabletop",/\b(chess|checkers|backgammon|go board game|tabletop (?:board )?game|dice game)\b/i,"Create an original tabletop board game","tabletop","game-specific rules for chess/checkers/etc|advanced opponent solver",null,"board"),
    genre("card_board_tabletop","Tabletop & cards","Card / board games",/\b(card game|board game|cards|poker|solitaire)\b/i,"Create an original card or board game","tabletop","game-specific board rules|large card sets|additional opponents",null,"deck"),
    genre("life_sim","Management & simulation","Life / social simulation",/\b(life sim|life simulation|pet sim|virtual pet|social simulator)\b/i,"Create an original life simulation game","tabletop","relationships|persistent saves|full agent needs and schedules",null,"life"),
    genre("farming_sim","Management & simulation","Farming / gardening simulation",/\b(farming sim(?:ulator|ulation)?|farming game|farm simulator|gardening game)\b/i,"Create an original farming simulator game","simulation","plant growth|seasons|inventory and harvest economy","ecosystem"),
    genre("factory_automation","Management & simulation","Factory / automation",/\b(factory|automation game|conveyor|logistics game)\b/i,"Create an original factory automation game","tabletop","arbitrary conveyor routing|power and production graphs|large factories",null,"factory"),
    genre("city_tycoon_management","Management & simulation","City builder / tycoon / colony",/\b(city builder|tycoon|colony sim|management game|business simulation|shop simulator)\b/i,"Create an original tycoon management game","simulation","city construction|agent needs|utilities and logistics","shop"),
    genre("transport_sim","Management & simulation","Transport / traffic / logistics",/\b(traffic|transport simulation|train simulator|bus simulator|shipping simulator)\b/i,"Create an original traffic simulation game","simulation","vehicle networks|routes and timetables|full logistics","traffic"),
    genre("flight_space_sim","Management & simulation","Flight / orbital / space simulator",/\b(flight sim|flight game|orbital|rocket launch|space exploration sim|airplane simulator|space simulator)\b/i,"Create an original orbital simulation game","simulation","aircraft flight model|cockpit controls|6DOF and terrain","orbit"),
    genre("ecosystem_sim","Management & simulation","Ecosystem / biology simulation",/\b(ecosystem|wildlife simulation|food chain|population simulation)\b/i,"Create an original ecosystem simulation game","simulation",null,"ecosystem"),
    genre("engineering_digital_twin","Management & simulation","Digital twin / engineering / robotics",/\b(digital twin|industrial simulation|robotics simulation|gis simulation|fluid simulation|cfd simulation|cad simulation)\b/i,"Create an original engineering digital twin simulation",null,"validated numerical solver|sensor bridge|GIS and CAD integration"),
    genre("social_deduction","Social & multiplayer","Social deduction",/\b(social deduction|deduction multiplayer)\b/i,"Create an original social deduction game","tabletop","real hidden-role multiplayer|private communication|network voting",null,"social"),
    genre("party_minigames","Social & multiplayer","Party / minigames",/\b(party game|minigames|party minigames)\b/i,"Create an original party minigames game","tabletop","local multiplayer controls|larger minigame library|matchmaking",null,"party"),
    genre("mmo_social_party","Social & multiplayer","MMO / co-op / social worlds",/\b(mmorpg|mmo|metaverse|social world|online co.op|co.op multiplayer)\b/i,"Create an original MMO social world game",null,"authoritative network|persistent profiles|matchmaking|moderation"),
    genre("vr_ar_spatial","Spatial & emerging","VR / AR / XR spatial",/\b(vr (?:spatial )?game|ar (?:spatial )?game|xr (?:spatial )?game|virtual reality|augmented reality|mixed reality|hand tracking)\b/i,"Create an original VR spatial game",null,"OpenXR device input|stereo rendering|spatial anchors"),
    genre("educational_serious","Education","Education / serious / training",/\b(educational|stem game|training game|serious game|learning game)\b/i,"Create an original educational math game","quiz","subject-specific validated rubrics|teacher controls"),
    genre("coding_game","Education","Coding / programming game",/\b(coding game|programming game|vibe coding game|robot maze)\b/i,"Create an original coding game","code",null),
    genre("reverse_engineering_game","Education","Reverse-engineering logic game",/\b(reverse.engineering game|mystery machine|detective game|code breaker)\b/i,"Create an original reverse-engineering game","detective",null)
  ]);
  function genreMatches(words) { const text = String(words); return GENRES.filter(function (g) { return g.match.test(text); }); }
  function genreCatalog() { return GENRES.map(function (g) { const {match, ...record} = g; return record; }); }
  function genreById(id) { return GENRES.find(function (g) { return g.id === id; }); }

  // Preference recommendations are deliberately separate from genre detection.
  // A favorite title suggests candidates; it does not prove the player likes them.
  const PART_RUNTIMES = Object.freeze({
    city: ["open_world", "Original city sandbox game with missions"],
    race: ["racing_vehicle", "Original arcade racing game with laps"],
    shooter: ["fps_tps_shooter", "Original arena shooter game"],
    collect: ["arcade_casual", "Original arcade collecting game"],
    platform: ["platformer", "Original platformer game"],
    survival: ["survival_crafting", "Original timed survival game"],
    puzzle: ["puzzle_logic", "Original spatial puzzle game with switches"],
    target: ["precision_sports", "Original precision target sports game"],
    quiz: ["educational_serious", "Original educational math game"],
    code: ["coding_game", "Original coding game"],
    detective: ["reverse_engineering_game", "Original reverse-engineering game"],
    "simulation:cannon": ["physics_puzzle", "Original projectile physics puzzle game"],
    "simulation:ecosystem": ["ecosystem_sim", "Original ecosystem simulation game"],
    "simulation:shop": ["city_tycoon_management", "Original tycoon management game"],
    "simulation:traffic": ["transport_sim", "Original traffic simulation game"],
    "simulation:orbit": ["flight_space_sim", "Original orbital simulation game"],
    "tabletop:match3": ["match_three", "Original match-three puzzle game"],
    "tabletop:deck": ["deckbuilder", "Original deckbuilder game"],
    "tabletop:board": ["traditional_board", "Original tabletop board game"],
    "tabletop:strategy": ["turn_based_tactics", "Original turn-based tactics game"],
    "tabletop:auto": ["auto_battler", "Original auto battler game"],
    "tabletop:tower": ["tower_defense", "Original tower defense game"],
    "tabletop:build": ["construction", "Original construction game"],
    "tabletop:factory": ["factory_automation", "Original factory automation game"],
    "tabletop:life": ["life_sim", "Original life simulation game"],
    "tabletop:story": ["visual_novel_narrative", "Original visual novel game"],
    "tabletop:adventure": ["point_click", "Original point-and-click game"],
    "tabletop:fighter": ["fighting_brawler", "Original fighting game"],
    "tabletop:social": ["social_deduction", "Original social deduction game"],
    "tabletop:party": ["party_minigames", "Original party minigames game"],
    "tabletop:rhythm": ["rhythm_music", "Original visual rhythm game"],
    "tabletop:moba": ["moba", "Original MOBA game"],
    "tabletop:vehicle": ["vehicle_combat", "Original vehicle combat game"]
  });
  const part = (id, label, match, runtimes) => Object.freeze({ id, label, match, runtimes: Object.freeze(runtimes) });
  const CORE_PARTS = Object.freeze([
    part("city_missions", "City missions and pickups", /\b(missions?|deliveries|city sandbox)\b/i, ["city"]),
    part("driving", "Arcade driving", /\b(driving|drive)\b/i, ["city", "race"]),
    part("walk_drive", "Switch between walking and driving", /\b(walk[ -]?(?:and|or|to|\/) ?driv\w*|walk.drive)\b/i, ["city"]),
    part("racing_laps", "Lap racing against rivals", /\b(racing|races?|laps?|rivals?)\b/i, ["race"]),
    part("arena_action", "Third-person arena shooting", /\b(shooting|gunplay|arena combat|arena shooter)\b/i, ["shooter"]),
    part("exploration", "Exploration and collecting", /\b(explor\w*|collect\w*|treasure hunt)\b/i, ["collect", "city"]),
    part("platform_jumps", "Platform jumping", /\b(platform\w*|jumping|parkour)\b/i, ["platform"]),
    part("timed_survival", "Timed survival challenge", /\b(surviv\w*|timed challenge)\b/i, ["survival"]),
    part("switch_puzzles", "Numbered switch puzzles", /\b(puzzles?|switches|logic puzzle)\b/i, ["puzzle"]),
    part("target_scores", "Target scoring challenges", /\b(targets?|archery|darts|target scoring)\b/i, ["target"]),
    part("math_quiz", "Math quiz challenges", /\b(math|maths|quiz|trivia)\b/i, ["quiz"]),
    part("programming", "Programming puzzles", /\b(coding|programming|robot maze)\b/i, ["code"]),
    part("deduction", "Machine deduction puzzles", /\b(deduction|code breaker|mystery machine)\b/i, ["detective"]),
    part("projectile_physics", "Projectile trajectory experiment", /\b(projectile|trajectory|catapult)\b/i, ["simulation:cannon"]),
    part("ecosystem_model", "Ecosystem population experiment", /\b(ecosystem|food chain|wildlife)\b/i, ["simulation:ecosystem"]),
    part("shop_economy", "Shop economy experiment", /\b(shop|shop economy|profit|store management)\b/i, ["simulation:shop"]),
    part("traffic_model", "Traffic flow experiment", /\b(traffic|traffic lights|road network)\b/i, ["simulation:traffic"]),
    part("orbital_model", "Orbital motion experiment", /\b(orbital|orbit|spaceflight)\b/i, ["simulation:orbit"]),
    part("drifting", "Advanced drifting and handling", /\b(drift\w*|tire physics|car handling)\b/i, []),
    part("vehicle_customization", "Vehicle customization", /\b(car customi[sz]\w*|vehicle customi[sz]\w*|car upgrades?|tuning)\b/i, []),
    part("tactical_play", "Tactical team combat", /\b(tactical combat|tactical play|team combat|cover system)\b/i, []),
    part("online_play", "Online multiplayer", /\b(multiplayer|online play|co[ -]op|online matches)\b/i, []),
    part("branching_story", "Branching stories and choices", /\b(story choices|branching (?:story|stories|dialogue)|story missions|storytelling)\b/i, ["tabletop:story"]),
    part("character_growth", "Character progression and skill trees", /\b(level(?:ing|ling) up|skill trees?|character progression|character customi[sz]\w*)\b/i, []),
    part("crafting", "Crafting and building", /\b(craft\w*|base building|building blocks|voxel)\b/i, []),
    part("stealth_system", "Stealth and detection", /\b(stealth|sneak\w*|sound detection)\b/i, []),
    part("world_streaming", "Seamless persistent worlds", /\b(world streaming|seamless world|persistent world|free roam)\b/i, []),
    part("dynamic_weather", "Dynamic weather and day/night cycle", /\b(weather|day[ -]night|day\/night)\b/i, []),
    part("rhythm_timing", "Visual rhythm timing and cue judgment", /\b(rhythm|beat judgment|note lanes)\b/i, ["tabletop:rhythm"]),
    part("strategy_rules", "Resource and tactical strategy", /\b(strategy|resource management|unit orders|tech tree)\b/i, ["tabletop:strategy"]),
    part("card_rules", "Card effects and turn rules", /\b(cards?|deckbuild\w*|turn order)\b/i, ["tabletop:deck"]),
    part("line_board", "Turn-based line making", /\b(line making|board game)\b/i, ["tabletop:board"]),
    part("match_tiles", "Tile swapping and cascading matches", /\b(match.three|match.?3|tile matching)\b/i, ["tabletop:match3"]),
    part("tower_waves", "Tower placement and wave defense", /\b(tower defense|wave defense)\b/i, ["tabletop:tower"]),
    part("draft_teams", "Team drafting and synergy battles", /\b(auto.battler|team draft|synergy battle)\b/i, ["tabletop:auto"]),
    part("block_placement", "2D block placement and support", /\b(block placement|construction game|bridge building)\b/i, ["tabletop:build"]),
    part("factory_line", "Assembly line and production logic", /\b(factory|assembly line|production logic)\b/i, ["tabletop:factory"]),
    part("life_needs", "Needs and household resources", /\b(life sim|household|manage needs)\b/i, ["tabletop:life"]),
    part("inventory_puzzle", "Click exploration and inventory puzzles", /\b(point.and.click|inventory puzzle)\b/i, ["tabletop:adventure"]),
    part("duel_turns", "Turn-based dueling and stamina", /\b(fighting|fighter|turn.based duel)\b/i, ["tabletop:fighter"]),
    part("clue_votes", "Clue investigation and voting", /\b(social deduction|clue investigation)\b/i, ["tabletop:social"]),
    part("party_rounds", "Mini-game round sequence", /\b(party game|minigames)\b/i, ["tabletop:party"]),
    part("hero_lanes", "Hero lane battles and abilities", /\b(moba|lane battle|hero abilities)\b/i, ["tabletop:moba"]),
    part("vehicle_duel", "Turn-based vehicle arena duels", /\b(vehicle combat|car combat|vehicle duel)\b/i, ["tabletop:vehicle"])
  ]);
  function runtimeFor(g) { return g.kind === "tabletop" ? "tabletop:" + g.activity : g.kind === "simulation" ? "simulation:" + g.sim : g.kind; }
  function allParts() {
    const related = {
      drifting:["racing_vehicle"], vehicle_customization:["racing_vehicle","open_world"], tactical_play:["fps_tps_shooter","battle_royale","extraction_shooter"],
      online_play:["mmo_social_party","moba","fps_tps_shooter","racing_vehicle","battle_royale","party_minigames"],
      branching_story:["visual_novel_narrative","action_adventure","rpg_jrpg_arpg","open_world"],
      character_growth:["rpg_jrpg_arpg","roguelike_roguelite","mmo_social_party"], crafting:["survival_crafting","sandbox_voxel","construction"],
      stealth_system:["stealth","horror_stealth"], world_streaming:["open_world","sandbox_voxel"], dynamic_weather:["survival_crafting","farming_sim"],
      rhythm_timing:["rhythm_music"], strategy_rules:["rts_grand_strategy","turn_based_tactics","moba"], card_rules:["deckbuilder","card_board_tabletop","traditional_board"]
    };
    const records = CORE_PARTS.map(p => ({ ...p, genres: Array.from(new Set(GENRES.filter(g => p.runtimes.includes(runtimeFor(g))).map(g => g.id).concat(related[p.id] || []))) }));
    // Every category's declared missing systems become selectable design requirements,
    // rather than being silently treated as completed gameplay.
    for (const g of GENRES) for (const [i, label] of g.missing.entries()) {
      const existing = records.find(p => p.label.toLowerCase() === label.toLowerCase() && !p.runtimes.length);
      if (existing) { if (!existing.genres.includes(g.id)) existing.genres.push(g.id); }
      else records.push({ id: "gap_" + g.id + "_" + i, label, match: null, runtimes: [], genres: [g.id] });
    }
    return records;
  }
  function wantsGameParts(text) { return /\b(?:favou?rite|best|preferred) (?:game )?(?:parts|mechanics|features)\b|\b(?:parts|mechanics|features) (?:that )?(?:i|we|users?|players?) (?:like|love|enjoy)\b|\b(?:combine|mix|blend)\b.{0,140}\bgames?\b/i.test(String(text)); }
  function gamePartSuggestions(text) {
    if (typeof text !== "string" || text.length > 6000) throw new Error("Describe favorite game parts in up to 6000 characters.");
    const genres = genreMatches(text);
    const ids = new Set(genres.map(g => g.id));
    const clauses = text.split(/[.;!\n]+|\b(?:but|however|except)\b|\band\s+(?=i\b|don.t\b|do not\b|not\b|hate\b|avoid\b|dislike\b)/i);
    const result = [];
    for (const p of allParts()) {
      const byGenre = p.genres.some(id => ids.has(id));
      const direct = p.match ? p.match.test(text) : text.toLowerCase().includes(p.label.toLowerCase());
      if (!byGenre && !direct) continue;
      const statements = clauses.filter(c => p.match ? p.match.test(c) : c.toLowerCase().includes(p.label.toLowerCase()));
      let liked = false, disliked = false;
      for (const c of statements) {
        const no = /\b(?:don't|do not|not|dislike|hate|avoid|without|no)\b/i.test(c);
        const yes = /\b(?:i (?:really )?(?:love|like|enjoy|prefer|want)|my favou?rite|i care most about)\b/i.test(c);
        if (no) disliked = true;
        else if (yes) liked = true;
      }
      result.push({ id: p.id, label: p.label, local: p.runtimes.length > 0, rating: liked && !disliked ? 3 : disliked && !liked ? -1 : 0,
        reason: liked && !disliked ? "Stated preference — review" : disliked && !liked ? "Stated avoidance — review" : direct ? "Mechanic mentioned — not rated" : "Genre suggestion — not rated" });
    }
    // Unknown titles have no inferred preference or fake feature history.
    if (!result.length) for (const p of CORE_PARTS) result.push({ id: p.id, label: p.label, local: p.runtimes.length > 0, rating: 0, reason: "General option — not rated" });
    return result.sort((a,b) => b.rating - a.rating || Number(b.local) - Number(a.local) || a.label.localeCompare(b.label) || a.id.localeCompare(b.id));
  }
  function planGameParts(ratings, dims = 3) {
    if (!Array.isArray(ratings) || ratings.length > 250 || ![2,3,4].includes(dims)) throw new Error("Use a bounded list of part ratings and 2D, 3D or 4D.");
    const parts = new Map(allParts().map(p => [p.id,p])), seen = new Set(), selected = [], excluded = [];
    for (const entry of ratings) {
      if (!entry || typeof entry.id !== "string" || !parts.has(entry.id) || seen.has(entry.id) || !Number.isInteger(entry.rating) || entry.rating < -1 || entry.rating > 3) throw new Error("Invalid or duplicate game part rating.");
      seen.add(entry.id);
      const item = { ...parts.get(entry.id), rating: entry.rating };
      if (entry.rating > 0) selected.push(item);
      else if (entry.rating === -1) excluded.push(item);
    }
    if (!selected.length || selected.length > 30 || excluded.length > 30) throw new Error("Select 1–30 desired parts and at most 30 exclusions.");
    const order = (a,b) => b.rating - a.rating || a.id.localeCompare(b.id);
    selected.sort(order); excluded.sort(order);
    // Exclusions apply before choosing a runtime, including unavoidable core mechanics.
    const banned = new Set(excluded.flatMap(p => p.runtimes));
    const scored = Object.keys(PART_RUNTIMES).filter(r => !banned.has(r) && (dims!==2 || r.startsWith("tabletop:"))).map(r => ({r, score: selected.reduce((sum,p) => sum + (p.runtimes.includes(r) ? p.rating : 0), 0)}))
      .filter(x => x.score > 0).sort((a,b) => b.score-a.score || a.r.localeCompare(b.r));
    const runtime = scored[0]?.r || null;
    const previewDims = runtime && runtime.startsWith("tabletop:") ? 2 : dims;
    const item = p => ({id:p.id, label:p.label, rating:p.rating});
    const local = selected.filter(p => runtime && p.runtimes.includes(runtime)).map(item);
    const remaining = selected.filter(p => !runtime || !p.runtimes.includes(runtime)).map(item);
    const brief = [
      "Create an original " + dims + "D game with its own title, world, characters, art, music and code.",
      "Prioritize these user-confirmed mechanics: " + selected.map(p => p.label + " (priority " + p.rating + "/3)").join("; ") + ".",
      excluded.length ? "Avoid: " + excluded.map(p => p.label).join("; ") + "." : "",
      "Implement and playtest each selected mechanic; do not copy specific existing games, assets, levels or distinctive content."
    ].filter(Boolean).join("\n");
    return { schema: "dreamco.gametitan.preference_plan.v1", dims, selected:selected.map(item), excluded:excluded.map(item), runtime,
      preview: runtime ? { genre_id: PART_RUNTIMES[runtime][0], prompt: PART_RUNTIMES[runtime][1] + " in " + previewDims + "D", dims: previewDims } : null,
      local, remaining, brief, customRequired: remaining.length > 0 || (runtime && previewDims !== dims) || excluded.some(p => !p.runtimes.length) };
  }
  const KINDS = [
    ["code", /\b(vibe.?cod\w*|coding|programming|program a robot|learn to code|robot maze)\b/],
    ["detective", /\b(reverse.?engineer\w*|mystery machine|detective|crack the|secret rule|code ?breaker|hack(er|ing)?|escape room|puzzle)\b/],
    ["quiz", /\b(quiz|trivia|maths?|times tables?|multiplication|addition|subtraction|division|spelling|vocabulary|exam|test (?:my|the|for)|flash ?cards?|teach\w*|lesson)\b/],
    ["race", /\b(rac(?:e|ing|er)|driv(?:e|ing)|karts?|laps?|cars?|motorcycles?|formula)\b/],
    ["survival", /\b(surviv\w+|last as long|waves?|stay alive|hold out|horde|zombies)\b/],
    ["shooter", /\b(shoot\w*|blaster|laser|battle|fight\w*|war|tank|attack|defend|gun|army|boss)\b/],
    ["platform", /\b(platform\w*|jump\w*|climb\w*|parkour|obby|obstacle course|tower)\b/],
    ["collect", /\b(collect\w*|maze|labyrinth|dungeon|castle|treasure|find|gather|hunt|adventure|explor\w*|coins?|stealth|sneak)\b/]
  ];
  const NOT_YET = /\b(chess|checkers|cards?|poker|solitaire|sudoku|crossword|tetris|match.?3|tower defen[cs]e|minecraft|sandbox building|multiplayer|online|mmo|sports?|football|soccer|basketball|baseball|fishing|cooking|dating|visual novel|farming sim|rhythm|guitar|pinball|golf|bowling|word game|turn.?based|strategy|card)\b/;

  function sums(text, random) {
    const kind = /\b(times|multiplication|multiply)\b/.test(text) ? "\u00d7" : /\b(division|divide|dividing)\b/.test(text) ? "\u00f7" : /\b(subtract\w*|minus|take away)\b/.test(text) ? "\u2212" : /\b(add(ing|ition)?|plus|sums?)\b/.test(text) ? "+" : null;
    const table = text.match(/\b(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten|twelve)s? times/);
    const most = /\b(easy|kinder\w*|first grade|young)\b/.test(text) ? 5 : /\b(hard|big)\b/.test(text) ? 20 : 12;
    const total = Math.min(20, Math.max(3, count(text, "questions?|problems?|rounds?") || 6));
    const list = [];
    const seen = new Set();
    for (let tries = 0; list.length < total && tries < 400; tries += 1) {
      const sign = kind || ["+", "\u2212", "\u00d7"][Math.floor(random() * 3)];
      let a = 1 + Math.floor(random() * most), b = 1 + Math.floor(random() * most);
      if (table) b = value(table[1]);
      if (sign === "\u2212" && b > a) { const k = a; a = b; b = k; }
      if (sign === "\u00f7") a *= b;
      const answer = sign === "+" ? a + b : sign === "\u2212" ? a - b : sign === "\u00d7" ? a * b : a / b;
      const q = a + " " + sign + " " + b + " = ?";
      if (seen.has(q)) continue;
      seen.add(q);
      const options = new Set([answer]);
      while (options.size < 3) { const near = answer + Math.round((random() * 2 - 1) * Math.max(3, answer * 0.3)); if (near >= 0) options.add(near); }
      const order = root.DreamWorld.shuffle(Array.from(options), random);
      list.push({ q: q, options: order.map(String), answer: order.indexOf(answer) });
    }
    return list;
  }

  /** Questions a teacher types: one line each, "Question? right answer | wrong | wrong". */
  function questions(text, seed) {
    const random = root.DreamWorld.randomFrom("mix" + (seed || ""));
    return String(text).split(/\n+/).map(function (line) {
      const m = line.match(/^\s*(?:\d+[.)]\s*)?(.+?[?:=])\s*(.+\|.+)$/);
      if (!m) return null;
      const options = m[2].split("|").map(function (o) { return cut(o, 80); }).filter(Boolean).slice(0, 4);
      if (options.length < 2) return null;
      const right = options[0];
      const order = root.DreamWorld.shuffle(options.slice(), random);
      return { q: cut(m[1], 240), options: order, answer: order.indexOf(right) };
    }).filter(Boolean);
  }

  /** Words, and the last world when changing one, into a world. */
  function world(words, before, explicitGenre) {
    const raw = String(words).slice(0, 6000), text = raw.toLowerCase(), did = [];
    if (!text.trim()) throw new Error("Say what you want first.");
    const spec = Object.assign({ cols: 15, rows: 11, items: 6, foes: 2, hard: 1, laps: 2, seconds: 40, dims: 3, title: "" }, before || { seed: cut(raw, 200) });
    spec.style = Object.assign({}, spec.style);
    let note = "";
    const typed = questions(raw, spec.seed);
    const sim = SIMS.find(function (row) { return row[1].test(text); });
    const wantsSim = /\b(simulat\w+|sim|model of|experiment)\b/.test(text);
    const reference = explicitGenre == null ? inspiration(text) : null;
    const requested = explicitGenre == null ? null : genreById(explicitGenre);
    if (explicitGenre != null && !requested) throw new Error("Unknown genre ID: " + explicitGenre);
    const genres = requested ? [requested] : genreMatches(text);
    const primary = genres[0] || null;
    const explicitKind = KINDS.find(function (row) { return row[1].test(text); });
    const specificUnsupported = /\b(chess|checkers|poker|solitaire|sudoku|crossword|tetris)\b/.test(text);
    const customRequired = Boolean(specificUnsupported || (primary && primary.status === "custom_required"));
    // Preserve explicit teaching and simulation requests; otherwise prefer the specific catalog entry.
    let kind = requested ? (requested.kind ? [requested.kind] : null) :
      reference || (explicitKind && ["code","detective","quiz"].includes(explicitKind[0]) && (!primary || ["code","detective","quiz"].includes(primary.kind)) ? explicitKind : primary && primary.kind ? [primary.kind] : explicitKind);
    const notes = [];
    if (typed.length) kind = ["quiz"];
    if (!before || (kind && /\b(make it|turn it into|change it to|now) an? \b/.test(text))) {
      if (requested && requested.kind) { spec.kind = requested.kind; if (requested.sim) spec.sim = requested.sim; if(requested.activity)spec.activity=requested.activity; }
      else if (primary && primary.activity && !reference) { spec.kind="tabletop";spec.activity=primary.activity; }
      else if (primary && primary.sim && !reference) { spec.kind = "simulation"; spec.sim = primary.sim; }
      else if (sim && (wantsSim || !kind)) { spec.kind = "simulation"; spec.sim = sim[0]; }
      else if (wantsSim && !kind) { spec.kind = "simulation"; spec.sim = "ecosystem"; note = "I have built-in simulations for wildlife, illness, orbits, throwing, shops, hustles and traffic. I started with wildlife. For a different subject, use \u201cHave a coding model build it\u201d."; }
      else if (kind) spec.kind = kind[0];
      else spec.kind = "collect";
      const odd = text.match(NOT_YET);
      if (odd && (specificUnsupported || spec.kind !== "tabletop" || /\b(multiplayer|online|mmo)\b/.test(text))) note = "I don't have built-in rules for " + odd[0] + ", so this is a local prototype only. For additional mechanics, use \u201cHave a coding model build it\u201d.";
      if (reference) note = [note, "Original " + LABELS[reference[0]].toLowerCase() + " inspired by the genre, not a recreation of an existing game. " + (reference[0] === "city" ? "This is a bounded city mission prototype, not a streamed open world." : reference[0] === "shooter" ? "This is a local third-person arena prototype, not a full campaign or online FPS." : "This is a local racing prototype, not a full automotive simulation.")].filter(Boolean).join(" ");
      if (!kind && !wantsSim && !odd) note = "I don't recognize that game concept yet. This is a collecting prototype; use the coding model for other mechanics, or describe the genre and goals.";
      did.push("Kind: " + LABELS[spec.kind] + (spec.kind === "tabletop" ? " (" + root.DreamWorld.BOARD_NAMES[spec.activity] + ")" : "") + (spec.sim && spec.kind === "simulation" ? " (" + root.DreamSims.LIST[spec.sim].label + ")" : ""));
    }
    if (primary) {
        if (primary.status === "custom_required") notes.push(primary.label + " requires custom implementation. Missing: " + primary.missing.join(", ") + ".");
        else if (primary.status === "local_prototype") notes.push(primary.label + " — local playable slice only. Remaining: " + primary.missing.join(", ") + ".");
        if (genres.length > 1) notes.push("Additional genre requests: " + genres.slice(1).map(function (g) { return g.label; }).join(", ") + ". Combined mechanics are not automatically implemented.");
      }
    if (spec.kind !== "tabletop" && /\b(4d|four.?d|fourth dimension|4.?dimension\w*|hyper)\b/.test(text)) { spec.dims = 4; did.push("4D: on"); } else if (spec.kind !== "tabletop" && /\b(3d|no 4d|without 4d)\b/.test(text)) { spec.dims = 3; did.push("3D"); }
    if (spec.kind === "tabletop") {
      if (/\b(?:3d|4d|fourth dimension)\b/.test(text)) notes.push("The available rules preview is 2D; spatial 3D/4D for this genre needs a custom build.");
      spec.dims=2;did.push("2D rules game: "+root.DreamWorld.BOARD_NAMES[spec.activity]);
      if (spec.activity === "rhythm") { const bpm = text.match(/\b(\d+(?:\.\d+)?)\s*bpm\b/); if (bpm) { spec.bpm=Math.max(60,Math.min(180,Math.round(Number(bpm[1]))));did.push("Tempo: "+spec.bpm+" BPM"); } }
    } else if (spec.dims === 2 || /\b2d\b/.test(text)) {if(spec.dims===2)spec.dims=3;notes.push("This spatial preview is not a true 2D engine.");}
    const theme = Object.keys(THEMES).find(function (name) { return THEMES[name][0].test(text); });
    if (theme && (!before || /\b(theme|world|make it|turn it|set in|in a|in the|in space|look)\b/.test(text))) { spec.theme = theme; spec.style = Object.assign({}, THEMES[theme][1]); did.push("Look: " + theme); }
    else if (!before) { spec.theme = spec.kind === "city" ? "city" : spec.sim === "orbit" ? "space" : "day"; spec.style = Object.assign({}, THEMES[spec.theme][1]); }
    if (/\b(huge|giant|massive|open world)\b/.test(text)) { spec.cols = 23; spec.rows = 17; did.push("Size: huge"); } else if (/\b(bigger|big|large)\b/.test(text)) { spec.cols = before ? spec.cols + 4 : 19; spec.rows = before ? spec.rows + 2 : 13; did.push("Size: bigger"); } else if (/\b(smaller|small|tiny)\b/.test(text)) { spec.cols = Math.max(9, spec.cols - 4); spec.rows = Math.max(7, spec.rows - 2); did.push("Size: smaller"); }
    if (/\b(harder|hard|difficult|expert)\b/.test(text)) { spec.hard = before && /harder/.test(text) ? Math.min(2, spec.hard + 1) : 2; did.push("Hard"); } else if (/\b(easier|easy|simple|kids?|toddlers?|beginner)\b/.test(text)) { spec.hard = before && /easier/.test(text) ? Math.max(0, spec.hard - 1) : 0; did.push("Easy"); }
    const more = function (key, noun, most, label) { const n = count(text, noun); if (n === null) return; const add = new RegExp("\\b(add|more|extra)\\b").test(text) && before; spec[key] = Math.min(most, add ? (spec[key] || 0) + n : n); did.push(label + ": " + spec[key]); };
    const motionSpeed = text.match(/\b(?:movement|move|player) speed\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)\b/);
    if (motionSpeed) { spec.moveSpeed = Math.max(3, Math.min(10, Math.round(Number(motionSpeed[1])))); did.push("Movement speed: " + spec.moveSpeed); }
    more("items", ITEMS, 30, spec.kind === "city" ? "Missions" : spec.kind === "puzzle" ? "Switches" : "Things to collect");
    more("foes", FOES, 16, spec.kind === "race" ? "Other cars" : spec.kind === "city" ? "Pedestrians" : spec.kind === "target" ? "Targets" : "Enemies");
    more("laps", "laps?", 9, "Laps");
    const time = text.match(new RegExp("\\b" + NUMBER + "[ -]?(seconds?|minutes?)\\b"));
    if (time) { spec.seconds = value(time[1]) * (/^min/.test(time[2]) ? 60 : 1); did.push("Time: " + Math.min(180, spec.seconds) + " seconds"); }
    if (!before && ["shooter", "survival", "target"].indexOf(spec.kind) !== -1 && count(text, FOES) === null) spec.foes = 5;
    if (/\b(no|without|remove) (?:the |any |more )?(?:enemies|monsters)\b/.test(text)) { spec.foes = 0; did.push("Enemies: 0"); }
    if (/\bno maze\b/.test(text)) spec.maze = false; else if (/\b(maze|labyrinth|dungeon|castle)\b/.test(text)) { spec.maze = true; did.push("Maze: on"); }
    const names = Object.keys(PARTS).join("|"), shades = Object.keys(COLORS).join("|");
    for (const m of text.matchAll(new RegExp("\\b(" + names + ")(?: (?:to|be|is|are|color|in))* (" + shades + ")\\b", "g"))) { spec.style[PARTS[m[1]]] = COLORS[m[2]]; did.push(m[1] + ": " + m[2]); }
    for (const m of text.matchAll(new RegExp("\\b(" + shades + ") (" + names + ")\\b", "g"))) { spec.style[PARTS[m[2]]] = COLORS[m[1]]; did.push(m[2] + ": " + m[1]); }
    const title = raw.match(/\b(?:called|named|titled?|call it|name it)\s+["\u201c]?([^"\u201d.,!?\n]{1,50})/i);
    if (title) { spec.title = title[1].trim(); did.push("Title: " + spec.title); } else if (!before) spec.title = up((spec.theme === "day" ? "" : spec.theme + " ") + (spec.sim ? root.DreamSims.LIST[spec.sim].label : LABELS[spec.kind]).toLowerCase());
    const win = raw.match(/\b(?:win (?:message|line)|when (?:you|i|they) win,? (?:say|show))\s*(?:is|to|:)?\s*["\u201c]?([^"\u201d\n]{1,100})/i);
    if (win) { spec.win = win[1].trim(); did.push("Win message: " + spec.win); }
    if (spec.kind === "quiz") {
      if (typed.length) { spec.questions = typed; did.push(typed.length + " of your questions"); }
      else if (!before || /\b(times|multipl|add|subtract|divi|questions?)\b/.test(text)) {
        spec.questions = sums(text, root.DreamWorld.randomFrom("sums" + spec.seed)); did.push(spec.questions.length + " math questions");
        if (!/\b(maths?|times|multipl\w*|add\w*|subtract\w*|divi\w*|plus|minus|sums?|numbers?)\b/.test(text)) note = "I only know how to write math questions myself. For any other subject, type your own, one on each line: Question? right answer | wrong answer | wrong answer";
      }
    }
    if (before && !did.length && !customRequired) return { spec: before, did: [], note: "I didn't understand that change. Try a color, a number of enemies or things, harder, easier, bigger, 4D, a look or a title." };
    return { spec: spec, did: did, note: [note].concat(notes).filter(Boolean).join(" "), genres: genres.map(function (g) { return g.id; }), customRequired: customRequired };
  }
  const LABELS = { tabletop: "2D rules game", puzzle: "Spatial switch puzzle", target: "Target sports game", city: "City mission game", collect: "Collecting game", race: "Racing game", shooter: "Shooter", survival: "Survival game", platform: "Jumping game", quiz: "Question game", code: "Coding game", detective: "Reverse-engineering game", simulation: "Simulation" };

  // ---- Movies and ads --------------------------------------------------------
  const PLACES = [["space", /\b(space|star|planet|rocket|moon|galaxy)/], ["ocean", /\b(ocean|sea|boat|beach|water|river|island|ship)/], ["desert", /\b(desert|sand|heat|canyon)/], ["forest", /\b(forest|woods|tree|park|garden|farm|field|country)/], ["tunnel", /\b(tunnel|cave|subway|train|underground|basement)/], ["rooftop", /\b(roof|sky|night|balcony|apartment)/], ["stage", /\b(stage|show|concert|sing|dance|crowd|mic|club|perform|church|school|class)/], ["city", /\b(city|street|town|shop|store|car|office|work|home|house|block)/]];
  const TONES = [["noir", /\b(noir|detective|black and white|mystery|crime)/], ["neon", /\b(neon|future|cyber|club|party|hype|loud)/], ["gold", /\b(gold|luxury|rich|premium|classy|awards?)/], ["ice", /\b(ice|cold|winter|clean|tech|fresh|cool)/], ["pastel", /\b(cute|kids?|soft|baby|candy|funny|comedy|love|sweet)/], ["forest", /\b(nature|green|organic|forest|farm|outdoors)/], ["sunset", /./]];
  const lookFor = function (text) { return TONES.find(function (row) { return row[1].test(text); })[0]; };
  const placeFor = function (text, i, used) { const hit = PLACES.find(function (row) { return row[1].test(text); }); return hit ? hit[0] : ["city", "rooftop", "stage", "forest", "tunnel", "ocean"][(i + used) % 6]; };

  function movieMood(text) { return /\b(scary|horror|haunt|creep|dark)\b/.test(text) ? "tense" : /\b(love|romance|kiss|heart)\b/.test(text) ? "romantic" : /\b(funny|comedy|silly|joke)\b/.test(text) ? "joyful" : /\b(sad|loss|goodbye|alone)\b/.test(text) ? "thoughtful" : "uplifting"; }

  /** One idea becomes a five-part script the person can rewrite. Each line of the script is a scene. */
  function script(idea) {
    const text = cut(idea, 600);
    const parts = String(idea).split(/\n+|(?<=[.!?])\s+/).map(function (s) { return cut(s, 260); }).filter(function (s) { return s.length > 2; });
    if (parts.length >= 3) return parts.slice(0, 14).join("\n");
    const about = cut(text.replace(/^(?:please )?(?:make|create|build)? ?(?:me )?(?:an?|the)? ?(?:short |funny |scary |sad |action |love |horror |sci-?fi )*(?:movie|film|story|cartoon|video)?\s*(?:about|where|of|called)?\s*/i, "").replace(/[.!?]+$/, ""), 160) || "someone with a dream";
    return ["This is a story about " + about + ".", "At first, nobody believed it could happen.", "Then everything went wrong at once.", "They had one chance left, and they took it.", "And that is how it really began."].join("\n");
  }

  function movie(options) {
    const lines = String(options.script).split(/\n+/).map(function (l) { return cut(l, 280); }).filter(Boolean).slice(0, 14);
    if (!lines.length) throw new Error("Write at least one line for your movie.");
    const all = lines.join(" ").toLowerCase();
    const style = options.look || lookFor(all);
    const scenes = lines.map(function (line, i) {
      const said = /^[^:]{1,24}:/.test(line);
      const media = options.media && options.media.length ? i % options.media.length : null;
      return { place: options.place || placeFor(line.toLowerCase(), i, 0), look: style, shot: ["wide", "side", "close", "side", "wide"][i % 5], act: /\b(danc|party|sing|celebrat)/i.test(line) ? "dance" : said ? "talk" : /\b(walk|ran|run|went|travel|left|journey|chase)/i.test(line) ? "walk" : "stand", people: /\b(they|together|friends?|we|family|couple|team)\b/i.test(line) || said ? 2 : 1, media: media, lines: line.length > 90 ? split(line) : [line], part: "scene " + (i + 1) };
    });
    const film = root.DreamMovie.timeMovie({ kind: "short movie", title: cut(options.title, 60) || "My movie", by: cut(options.by, 60), scenes: scenes, words: [], beats: [], bar: 2, seed: cut(options.title, 60) + "film", mood: movieMood(all) });
    return Object.assign(film, options.note ? { note: cut(options.note, 90) } : {});
  }
  function split(line) { const at = line.lastIndexOf(" ", 90); return [line.slice(0, at > 20 ? at : 90), cut(line.slice(at > 20 ? at : 90), 190)]; }

  /** An ad uses only what the owner typed. Buddy never invents reviews, prices or results. */
  function adBrief(words) {
    const raw = cut(words, 1200);
    const text = raw.replace(/^(?:please )?(?:(?:make|create|build|write) )?(?:me )?(?:(?:an?|the) )?(?:\w+ )?(?:ads?|advert(?:isement)?|commercial|promo)\b\s*(?:for|about)?\s*/i, "");
    const bits = text.split(/[,;\n]+|(?<=[.!?])\s+/).map(function (b) { return cut(b.replace(/[.]+$/, ""), 120); }).filter(Boolean);
    const call = bits.findIndex(function (b, i) { return i > 0 && /\b(call|text|visit|order|book|dm|message|come in|come see|shop now|sign up|click|download|https?|www|\.com|@)\b|\d{3}[-. ]\d{4}/i.test(b); });
    const action = call > 0 ? bits.splice(call, 1)[0] : "";
    return { name: up(bits[0] || "Your business"), points: bits.slice(1, 5).map(up), action: up(action) };
  }
  function ad(options) {
    const name = cut(options.name, 60);
    if (!name) throw new Error("Say who or what the ad is for.");
    const points = (options.points || []).map(function (p) { return cut(p, 120); }).filter(Boolean).slice(0, 5);
    const action = cut(options.action, 90);
    const lines = [cut(options.hook, 120) || "Meet " + name + "."].concat(points, action ? [action] : []);
    const made = movie({ script: lines.join("\n"), title: name, look: options.look, place: options.place, media: options.media, note: options.note });
    return Object.assign(made, { kind: "ad", ending: action || name });
  }

  // ---- Hustles ---------------------------------------------------------------
  // Starting numbers are only examples to edit. They are not market prices.
  const HUSTLES = [
    ["Lawn and yard care", /\b(lawn|mow|yard|grass|leaves|landscap)/, 45, 6, 1.5, 6, 350, ["Mower", "Trimmer", "Gas or batteries", "Gloves and eye protection"], "homeowners on nearby streets"],
    ["Cleaning", /\b(clean|maid|housekeep|pressure wash|window|gutter)/, 90, 10, 3, 4, 150, ["Cleaning supplies", "Vacuum", "Gloves", "Rags"], "busy families, landlords and small offices"],
    ["Mobile car wash and detailing", /\b(car wash|detail|auto)/, 70, 9, 2, 5, 250, ["Bucket and hose", "Soap and wax", "Vacuum", "Towels"], "drivers at offices and apartment buildings"],
    ["Hair and beauty", /\b(hair|braid|barber|nails?|lashes|makeup|beauty)/, 60, 10, 2, 7, 300, ["Tools", "Products", "Chair and mirror", "Cape and cleaning spray"], "people nearby who want appointments"],
    ["Home cooking and baking", /\b(food|cook|bak(e|ing)|cake|cookies|meals?|cater|bbq|plates)/, 25, 9, 1, 12, 200, ["Ingredients", "Containers", "Labels", "Thermometer"], "neighbors, offices and events"],
    ["Beats and music", /\b(beats?|music|produc|song|studio|mix)/, 40, 1, 2, 4, 50, ["DreamCo music maker", "Headphones", "A page to sell from"], "rappers, singers and video creators"],
    ["Video and content", /\b(video|content|edit|youtube|tiktok|social|photograph|photos?)/, 80, 3, 3, 3, 100, ["Phone or camera", "Light", "DreamCo movie maker"], "local shops and creators"],
    ["Prints and custom items", /\b(shirt|t-?shirt|print|merch|sticker|mug|custom|craft|candle|jewel)/, 25, 11, 0.5, 10, 250, ["Blank items", "Press or cutter", "Packaging"], "teams, events and online shoppers"],
    ["Reselling", /\b(resell|flip|thrift|sneakers?|ebay|furniture)/, 35, 15, 1, 8, 200, ["Money for first items", "Scale and boxes", "Phone for photos"], "online shoppers"],
    ["Tutoring and teaching", /\b(tutor|teach|lesson|homework|coach|course)/, 30, 1, 1, 6, 30, ["Quiet place or video calls", "Practice sheets", "DreamCo lesson maker"], "parents and students"],
    ["Pet care", /\b(dogs?|pets?|cats?|walk)/, 20, 2, 0.75, 12, 60, ["Leashes and bags", "Treats", "Lockbox for keys"], "pet owners who work long days"],
    ["Moving and delivery", /\b(mov(e|ing)|deliver|haul|junk|errand|truck)/, 100, 25, 3, 4, 200, ["Vehicle", "Straps and blankets", "Hand truck"], "renters, and people buying large items"],
    ["Apps and websites", /\b(apps?|websites?|coding|software|automation|ai)\b/, 300, 10, 10, 1, 50, ["DreamCo app builder", "A web address", "Two sample sites"], "local businesses with no website"]
  ];
  function hustle(words) {
    const text = String(words).toLowerCase();
    const hit = HUSTLES.find(function (row) { return row[1].test(text); });
    const row = hit || [up(cut(words, 60).replace(/[.!?]+$/, "")) || "My hustle", null, 30, 8, 1, 6, 150, ["What you need to do the first job"], "people who already pay for something like this"];
    const said = text.match(/\$\s?(\d+(?:\.\d+)?)/);
    return { schema: "dreamco.hustle.v1", name: row[0], idea: cut(words, 400), who: row[8], price: said ? Number(said[1]) : row[2], cost: row[3], hours: row[4], jobs: row[5], start: row[6], ads: 10, items: row[7].slice(), known: Boolean(hit) };
  }
  function sumsOf(h) {
    const each = h.price - h.cost;
    const week = each * h.jobs - h.ads;
    return { each: each, week: week, hourly: h.hours > 0 ? Math.round(each / h.hours * 100) / 100 : null, back: each > 0 ? Math.ceil(h.start / each) : null, weeks: week > 0 ? Math.ceil(h.start / week) : null };
  }
  function hustlePlan(h) {
    const m = sumsOf(h);
    const money = function (n) { return (n < 0 ? "-$" : "$") + Math.abs(Math.round(n * 100) / 100); };
    return ["# " + h.name, "", h.idea, "", "Who pays: " + h.who + ".", "", "## The numbers you entered", "",
      "- One customer pays " + money(h.price) + ". It costs you " + money(h.cost) + ". You keep " + money(m.each) + ".",
      m.hourly === null ? "" : "- That is " + money(m.hourly) + " for each hour of work, before taxes.",
      m.back === null ? "- At these numbers you lose money on every job. Raise the price or lower the cost." : "- You need " + m.back + " jobs to earn back the " + money(h.start) + " you spend to start.",
      m.weeks === null ? "- At this pace you don't earn it back." : "- With " + h.jobs + " customers a week, that takes about " + m.weeks + (m.weeks === 1 ? " week." : " weeks."), "", "## What you need", ""].concat(h.items.map(function (i) { return "- " + i; }), ["", "## Your first week", "",
      "1. Ask five people you know what they pay for this now. Change your price to match what you learn.", "2. Do one job for someone you trust. Time it, and write down what it cost.", "3. Take your own photos, with permission.", "4. Make a short ad and a simple booking page here.", "5. Tell twenty people. Write down who says yes, no and maybe.", "6. Do the paid jobs. Ask each customer for one more name.", "7. Put your real numbers in here and look again.", "",
      "## Check before you start", "", "Rules differ by place. Ask your city or state about licenses, permits, insurance and taxes. Food, hair, childcare and driving often need them.", "", "These numbers are the ones you typed or examples to replace. They are not a promise of income."]).filter(function (line, i, all) { return line !== "" || all[i - 1] !== ""; }).join("\n");
  }

  /** Summarize bounded, authorized synthetic/user-owned motion samples; never infer a specific game. */
  function telemetry(frames) {
    if (!Array.isArray(frames) || frames.length < 2 || frames.length > 2000) throw new Error("Use 2–2000 telemetry frames.");
    const number = function (v) { return typeof v === "number" && Number.isFinite(v) && Math.abs(v) <= 1e6; };
    const vector = function (v) { return Array.isArray(v) && v.length === 3 && v.every(number); };
    const kinds = new Set(["player", "npc", "vehicle", "rigid_body", "sensor"]);
    let last = null, previous = new Map(), speeds = [], accel = [], roles = new Set();
    for (const frame of frames) {
      if (!frame || !number(frame.t) || frame.t < 0 || (last !== null && frame.t <= last) || !Array.isArray(frame.entities) || frame.entities.length > 128) throw new Error("Invalid telemetry frame or time.");
      const now = new Map();
      for (const entity of frame.entities) {
        if (!entity || typeof entity.id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(entity.id) || now.has(entity.id) || !kinds.has(entity.type) || !vector(entity.pos) || !vector(entity.vel)) throw new Error("Invalid or duplicate telemetry entity.");
        now.set(entity.id, entity);
        roles.add(entity.type);
        speeds.push(Math.hypot(entity.vel[0], entity.vel[2]));
        const old = previous.get(entity.id);
        if (old) {
          if (old.type !== entity.type) throw new Error("Telemetry entity type changed.");
          const value = (entity.vel[1] - old.vel[1]) / (frame.t - last);
          if (!number(value)) throw new Error("Telemetry acceleration is out of bounds.");
          accel.push(value);
        }
      }
      last = frame.t; previous = now;
    }
    if (!accel.length) throw new Error("No repeated entities for motion analysis.");
    const round = function (v) { return Math.round(v * 1000) / 1000; };
    // This is observed acceleration, not necessarily gravity (collisions and input may contribute).
    return { frameCount: frames.length, motionSamples: accel.length, maxObservedHorizontalSpeed: round(speeds.reduce(function (a,b) { return Math.max(a,b); }, 0)), meanObservedVerticalAcceleration: round(accel.reduce(function (a,b) { return a+b; }, 0) / accel.length), roles: Array.from(roles).sort(), limitation: "Observed samples only; no gravity, control law, or original level reconstruction is proven." };
  }

  /** Generic starter from observed roles; never recover a source game's identity or layout. */
  function telemetryPrompt(report) {
    const genre = report.roles.includes("vehicle") ? "city sandbox game" : "exploration collecting game";
    const speed = Math.max(3, Math.min(10, Math.round(report.maxObservedHorizontalSpeed)));
    return "Original " + genre + " with move speed " + speed;
  }
  /** Which maker do these words need? */
  function wants(words) {
    const t = String(words).toLowerCase();
    if (inspiration(t) && /\b(game|build|make|create|design|vibe.?code)\b/.test(t)) return "game";
    if (/\b(game)\b/.test(t) && !/\b(ad|ads|advert\w*|commercial|promo|lesson|course|class|teach)\b/.test(t)) return "game";
    if (/\b(ad|ads|advert\w*|commercial|promo)\b/.test(t)) return "ad";
    if (/\b(invent\w*|prototype|gadget|device|machine that|blueprint|robot that|drone)\b/.test(t)) return "invention";
    if (/\b(lesson|course|class|teach)\b/.test(t)) return "lesson";
    if (/\b(simulat\w+)\b/.test(t)) return "simulation";
    if (/\bgame\b/.test(t)) return "game";
    if (/\b(song|beat|music|track|instrumental)\b/.test(t)) return "song";
    if (/\b(movie|film|cartoon|short story|scene)\b/.test(t)) return "movie";
    if (/\b(hustle|side job|business idea|make money|gig)\b/.test(t)) return "hustle";
    return null;
  }

  function song(words, before) {
    const B = root.DreamBeats;
    const text = String(words);
    const first = before || B.recipe({ seed: cut(text, 120) + Math.random().toString(36).slice(2, 7), genre: B.genreIn(text) || undefined, seconds: 45 });
    const made = B.adjust(first, text);
    const time = text.toLowerCase().match(new RegExp("\\b" + NUMBER + "[ -]?(seconds?|minutes?)\\b"));
    if (time) made.recipe = Object.assign({}, made.recipe, { seconds: Math.max(10, Math.min(240, value(time[1]) * (/^min/.test(time[2]) ? 60 : 1))) });
    return made;
  }

  root.DreamWords = { wantsGameParts: wantsGameParts, gamePartSuggestions: gamePartSuggestions, planGameParts: planGameParts, genreCatalog: genreCatalog, genreMatches: genreMatches, genreById: genreById, telemetryPrompt: telemetryPrompt, telemetry: telemetry, inspiration: inspiration, THEMES: THEMES, LABELS: LABELS, world: world, questions: questions, script: script, movie: movie, movieMood: movieMood, adBrief: adBrief, ad: ad, hustle: hustle, hustleSums: sumsOf, hustlePlan: hustlePlan, song: song, wants: wants };
})(typeof globalThis !== "undefined" ? globalThis : this);
