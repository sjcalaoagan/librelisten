const icons = {
  brand: '<path d="M3 5c4-1 7 0 9 3 2-3 5-4 9-3v13c-4-1-7 0-9 2-2-2-5-3-9-2Z"/><path d="M12 8v12m4-10v4m2-5v6"/>',
  home: '<path d="m3 10 9-7 9 7v10h-6v-6H9v6H3z"/>',
  library: '<path d="M4 5h4v15H4zm5 0h4v15H9zm6 1 4-1 4 14-4 1z"/>',
  voice: '<rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6"/>',
  activity: '<path d="M4 19V5m0 14h17M8 15l4-5 4 2 5-6"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="m8 3 1 2h6l1-2 3 2-1 3 3 2v4l-3 2 1 3-3 2-1-2H9l-1 2-3-2 1-3-3-2v-4l3-2-1-3Z"/>',
  up: '<path d="M12 15V3M7 8l5-5 5 5M4 15v5h16v-5"/>',
  play: '<path fill="currentColor" stroke="none" d="M8 4.5 20 12 8 19.5Z"/>',
  pause: '<path stroke-width="3" d="M9 5v14m6-14v14"/>',
  back: '<path d="m10 6-6 6 6 6M4 12h16"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  sound: '<path d="M3 10v4m4-8v12m5-15v18m5-15v12m4-8v4"/>',
  search: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
  grid: '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.1M4 12h.1M4 18h.1"/>',
  moon: '<path d="M21 13a9 9 0 0 1-10-10 9 9 0 1 0 10 10Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2"/>',
  offline: '<path d="M5 6a12 12 0 0 1 14 1M8 10a7 7 0 0 1 8 0m-6 4a3 3 0 0 1 4 0m-2 5h.1M3 3l18 18"/>',
  laptop: '<rect x="5" y="4" width="14" height="13" rx="2"/><path d="M2 20h20"/>',
  link: '<path d="m9 14 6-6M8 16l-1 1a4 4 0 0 1-6-6l5-5a4 4 0 0 1 6 0m0 12a4 4 0 0 0 6 0l5-5a4 4 0 0 0-6-6l-1 1" transform="translate(1 0) scale(.92)"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  type: '<path d="M2 19 8 5l6 14M5 14h6m5-2c2-2 5-1 5 1v6m0-4h-3a2 2 0 0 0 0 4h1l2-1"/>',
  bookmark: '<path d="M6 3h12v18l-6-4-6 4z"/>',
  expand: '<path d="M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5"/>',
  previous: '<path d="M5 5v14m13-14-9 7 9 7Z"/>',
  next: '<path d="M19 5v14M6 5l9 7-9 7Z"/>',
  rewind: '<path d="M4 9a8 8 0 1 1 0 6M4 4v5h5"/><path d="M10 10h1v5m3-5h2v5h-2z" stroke-width="1.15"/>',
  forward: '<path d="M20 9a8 8 0 1 0 0 6m0-11v5h-5"/><path d="M9 10h1v5m3-5h2v5h-2z" stroke-width="1.15"/>',
  volume: '<path d="M4 9h4l5-4v14l-5-4H4zM16 9a4 4 0 0 1 0 6m2-8a7 7 0 0 1 0 10"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6l3 2"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  flag: '<path d="M5 21V4h14l-3 4 3 4H5"/>',
  replay: '<path d="M4 7v5h5m-5 0a8 8 0 1 1 2 6"/>',
}
const icon = name => `<svg class="icon" aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">${icons[name]}</svg>`
const button = (label, name, action, style = "", pressed) =>
  `<button class="button ${style}" type="button" data-action="${action}" ${pressed === undefined ? "" : `aria-pressed="${pressed}"`}>${name ? icon(name) : ""}${label}</button>`
const iconButton = (label, name, action, pressed) =>
  `<button class="icon-button" type="button" aria-label="${label}" title="${label}" data-action="${action}" ${pressed === undefined ? "" : `aria-pressed="${pressed}"`}>${icon(name)}</button>`
const link = (label, name, address, style = "") =>
  `<a class="button ${style}" href="#${address}">${name ? icon(name) : ""}${label}</a>`
const esc = str => String(str).replace(/[&<>"']/g, char => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[char]))
const books = [
  {id: "tide", title: "Where the Pines End", author: "Mira Vale", cover: 0, type: "EPUB", progress: 42, collection: "Fiction"},
  {id: "harbor", title: "A Map of Small Harbors", author: "Ellis Rowe", cover: 1, type: "EPUB", progress: 19, collection: "Fiction"},
  {id: "moss", title: "The Moss Index", author: "June Arden", cover: 2, type: "MD", progress: 0, collection: "Field Notes"},
  {id: "orbit", title: "Notes from the Quiet Orbit", author: "Ira Bell", cover: 3, type: "TXT", progress: 100, collection: "Field Notes"},
]
const chapters = ["A river that remembers", "The way inland", "A light across the water", "The shape of the shore", "Winter correspondence", "Homeward"]
const prose = [
  [
    "We left before the town had properly woken.",
    "From the narrow road above the harbor, the roofs looked like loose pages scattered across the hill.",
    "A little farther on, we could no longer hear the sea.",
  ],
  [
    "The road climbed between pines, past the last houses and into a stillness that seemed to have a weight of its own.",
    "The morning opened slowly, as though the trees were deciding how much of it to let through.",
    "I could smell resin and cold water.",
  ],
  [
    "At the bend, the valley came into view all at once.",
    "The lake lay under a fine skin of mist, with the far shore only just visible.",
    "It was the first place I could remember wanting to stay without knowing why.",
  ],
  [
    "Mara set down her bag and waited.",
    "Somewhere across the water a branch cracked, and the sound reached us a little later than I expected.",
    "We listened for a second sound, but the valley had gone still again.",
  ],
  [
    "By the time we reached the path, the last of the mist had lifted.",
    "Small stones flashed silver in the shallows.",
    "I slipped one into my coat pocket and kept walking.",
  ],
]
const voices = [
  {id:"af_heart", name:"Heart", desc:"English (US) · Warm and even"},
  {id:"af_bella", name:"Bella", desc:"English (US) · Clear and lyrical"},
  {id:"bm_george", name:"George", desc:"English (UK) · Low and measured"},
]
const prefs = {theme:"light", paper:"match", font:"book", size:20, width:680, leading:1.85, weight:400, spacing:0,
  highlight:"rose", precision:"sentence", reduced:false, contrast:false, follow:true, speed:"1", volume:80, buffer:45,
  device:"CPU", limit:"2 GB", voice:"af_heart", activity:false}
const remembered = (() => { try { return JSON.parse(localStorage.getItem("librelisten-mockup") || "{}") } catch { return {} } })()
Object.assign(prefs, remembered)
const query = new URLSearchParams(location.search)
if (["light", "dark"].includes(query.get("theme"))) prefs.theme = query.get("theme")
if (query.get("paper") === "sepia") prefs.paper = "sepia"
const state = {layout:"grid", search:"", format:"All books", sort:"Recently opened", collection:"", onboarding:0,
  chapter:2, sentence:4, position:74, playing:false, following:prefs.follow, mode:"read",
  chapters:true, bookmark:false, installed:true, provider:false, remoteDraft:null, sleep:0}
const settingsItems = ["Appearance", "Reading", "Playback", "AI and narration", "Hardware acceleration", "Storage and caching", "Accessibility", "Advanced", "About"]
const screenNames = {home:"Home", library:"Library", voices:"Voice Studio", activity:"Activity", settings:"Settings"}
const app = document.getElementById("app")
const dialog = document.getElementById("dialog")
let toastTimer
let modalOpener

function route() {
  const [screen = "home", id] = (location.hash.slice(1) || query.get("screen") || "home").split("/")
  return {screen: [...Object.keys(screenNames), "reader", "onboarding"].includes(screen) ? screen : "home", id}
}
function theme() {
  const root = document.documentElement
  root.dataset.theme = prefs.theme
  root.dataset.paper = prefs.paper
  root.dataset.highlight = prefs.highlight
  root.dataset.contrast = prefs.contrast ? "high" : "normal"
  root.dataset.motion = prefs.reduced ? "reduced" : "normal"
  root.style.setProperty("--reading-font", prefs.font === "book" ? "var(--font-book)" : prefs.font === "legible" ? "Verdana, var(--font-ui)" : "var(--font-ui)")
  root.style.setProperty("--reading-size", `${prefs.size}px`)
  root.style.setProperty("--measure", `${prefs.width}px`)
  root.style.setProperty("--leading", prefs.leading)
  root.style.setProperty("--reading-weight", prefs.weight)
  root.style.setProperty("--reading-spacing", `${prefs.spacing}em`)
}
function save() {
  theme()
  try { localStorage.setItem("librelisten-mockup", JSON.stringify(prefs)) } catch { /* File previews may disable storage. */ }
}
function notify(message) {
  const status = document.getElementById("status")
  status.hidden = false
  status.textContent = message
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { status.hidden = true }, 3300)
}
const cover = book => `<div class="cover" aria-hidden="true"><img src="assets/covers-${book.cover}.webp" alt=""><span class="cover-title">${esc(book.title)}</span><span class="cover-author">${esc(book.author)}</span></div>`
const progress = (number, label) => `<div class="progress" role="progressbar" aria-label="${label}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${number}"><span style="width:${number}%"></span></div>`
const brand = () => `<a class="brand" href="#home"><span class="brand-mark">${icon("brand")}</span><span class="brand-name">LibreListen</span></a>`
const nav = (id, label, current, name = id) => `<a class="nav-link" href="#${id}" ${current === id ? 'aria-current="page"' : ""}>${icon(name)}<span class="nav-label">${label}</span></a>`
const pageHead = (title, desc, extra = "") => `<header class="page-head row spread"><div><h1>${title}</h1><p>${desc}</p></div>${extra}</header>`
const selectedVoice = () => voices.find(voice => voice.id === prefs.voice) || voices[0]

function shell(screen, body) {
  return `<div class="shell"><aside class="rail" aria-label="LibreListen navigation">${brand()}
    <nav aria-label="Main navigation">
      ${nav("home", "Home", screen)}${nav("library", "Library", screen)}${nav("voices", "Voice Studio", screen, "voice")}
      ${nav("activity", "Activity", screen)}${nav("settings", "Settings", screen)}
    </nav>
    <div class="rail-foot">
      ${nav("onboarding", "First launch", screen, "flag")}
      <button class="nav-link" type="button" aria-label="Switch to ${prefs.theme === "dark" ? "light" : "dark"} theme" data-action="toggle-theme">${icon(prefs.theme === "dark" ? "sun" : "moon")}<span class="nav-label">${prefs.theme === "dark" ? "Light theme" : "Dark theme"}</span></button>
      <p class="preview-note">Design preview · Sample library</p>
    </div>
  </aside><main class="body" data-screen="${screen}" id="main" tabindex="-1">${body}</main></div>`
}
function bookCard(book, direct = false) {
  const reading = book.progress === 100 ? "Finished" : book.progress ? `${book.progress}% read` : "Unread"
  return `<article class="book-card"><a href="#${direct ? "reader" : "library"}/${book.id}" aria-label="${esc(book.title)} by ${esc(book.author)}, ${reading}">
    ${cover(book)}<div class="book-info"><h3>${esc(book.title)}</h3><small class="muted">${esc(book.author)} · ${book.type}</small>
    <small>${reading}</small>${progress(book.progress, "Book progress")}</div></a></article>`
}
function home() {
  const book = books[0]
  return `${pageHead("Your reading room", "Pick up a book or settle in with a familiar voice.", `<div class="row">${button("Paste text", "type", "paste", "outline")}${button("Import books", "up", "import", "primary")}</div>`)}
    <div class="home-grid">
      <section class="hero" aria-labelledby="continue-title">${cover(book)}
        <div><p class="label">Continue reading</p><h2 id="continue-title">${book.title}</h2><p class="meta">${book.author} · Chapter 3 of 6</p>
        ${progress(book.progress, "Book progress")}<div class="row spread progress-info"><span>42% read</span><span>18 min left in chapter</span></div>
        ${link("Resume reading", "play", "reader/tide", "primary")}</div>
      </section>
      <section class="voice-feature"><span class="sound-mark">${icon("sound")}</span>
        <div><p class="label">Default narrator</p><h2>${selectedVoice().name}</h2><p>English · Kokoro on this device</p></div>
        ${link("Voice Studio", "arrow", "voices")}
      </section>
    </div>
    <section aria-labelledby="recent-title"><div class="section-head row spread"><h2 id="recent-title">Recently opened</h2>${link("View library", "arrow", "library", "text")}</div>
    <div class="book-grid">${books.slice(0, 4).map(book => bookCard(book, true)).join("")}</div></section>`
}
function matchingBooks() {
  const filtered = books.filter(book => `${book.title} ${book.author}`.toLowerCase().includes(state.search.toLowerCase())
    && (state.format === "All books" || state.format === book.type || (state.format === "In progress" && book.progress > 0 && book.progress < 100) || (state.format === "Finished" && book.progress === 100))
    && (!state.collection || book.collection === state.collection))
  if (state.sort === "Title") filtered.sort((a, b) => a.title.localeCompare(b.title))
  if (state.sort === "Author") filtered.sort((a, b) => a.author.localeCompare(b.author))
  if (state.sort === "Date added") filtered.reverse()
  if (state.sort === "Progress") filtered.sort((a, b) => b.progress - a.progress)
  return filtered
}
function libraryResults() {
  const filtered = matchingBooks()
  return `<p class="small muted" style="margin-bottom:10px" aria-live="polite">${filtered.length} ${filtered.length === 1 ? "book" : "books"}</p>
    ${filtered.length ? `<div class="book-grid ${state.layout === "list" ? "book-list" : ""}">${filtered.map(book => bookCard(book)).join("")}</div>`
      : '<div class="empty card"><h2>No books found</h2><p>Clear a filter or try another title or author.</p></div>'}`
}
function library() {
  return `${pageHead("Library", "Find and organize the books on this device.", `<div class="row">${button("Paste text", "type", "paste", "outline")}${button("Import books", "up", "import", "primary")}</div>`)}
    <div class="list-controls row"><label class="search">${icon("search")}<input type="search" id="search" aria-label="Search by title or author" placeholder="Search title or author" value="${esc(state.search)}"></label>
    ${select("sort", "Sort books", ["Recently opened", "Title", "Author", "Date added", "Progress"], state.sort)}
    <div class="seg" aria-label="Library layout" role="group">${iconButton("Grid view", "grid", "layout:grid", state.layout === "grid")}${iconButton("List view", "list", "layout:list", state.layout === "list")}</div></div>
    <div class="filter-controls row" aria-label="Library filters" role="group">
      ${["All books", "EPUB", "TXT", "MD", "In progress", "Finished"].map(format => `<button type="button" class="chip" data-action="filter:${format}" aria-pressed="${format === state.format}">${format}</button>`).join("")}
      ${select("collection", "Collection", [["", "All collections"], ...[...collections]], state.collection)}
      ${button("New collection", "plus", "new-collection", "text")}
    </div>
    <div id="library-results">${libraryResults()}</div>`
}
function select(name, label, choices, selected) {
  return `<select data-choice="${name}" aria-label="${label}">${choices.map(choice => {
    const [value, text] = Array.isArray(choice) ? choice : [choice, choice]
    return `<option value="${esc(value)}" ${String(selected) === String(value) ? "selected" : ""}>${esc(text)}</option>`
  }).join("")}</select>`
}
function studio() {
  return `${pageHead("Voice Studio", "Manage the voices and engines that read to you.")}
    <div class="engines">
      <section class="card engine local" aria-labelledby="kokoro"><div class="row spread"><span class="sound-mark">${icon("sound")}</span><span class="pill sage">${icon(state.installed ? "check" : "laptop")}${state.installed ? "Installed · On device" : "Available · On device"}</span></div>
      <h2 id="kokoro">Kokoro‑82M</h2><p>Natural narration that runs on this computer. Once installed, it works offline.</p>
      <details><summary>Model and hardware details</summary><p>English preview · CPU available in this mockup · Model size shown before download.</p></details>
      ${button(state.installed ? "Manage model" : "Install model", "settings", "model", "outline")}</section>
      <section class="card engine" aria-labelledby="custom-api"><div class="row spread"><span class="sound-mark">${icon("link")}</span><span class="pill">${state.provider ? "Configured" : "Optional · Server"}</span></div>
      <h2 id="custom-api">Custom speech endpoint</h2><p>Connect a self-hosted or cloud service using an OpenAI-compatible speech API.</p>
      <p class="muted small">Narrated text is sent only with your permission.</p>
      ${button(state.provider ? "Edit connection" : "Add connection", "plus", "remote", "outline")}</section>
    </div>
    <div class="section-head row spread"><h2>Local voices</h2><span class="muted small">${state.installed ? "English · Kokoro‑82M" : "Install Kokoro to enable voice previews"}</span></div>
    ${state.installed ? `<div class="voice-list">${voices.map(voice => `<div class="voice-row"><div class="row"><span class="avatar">${icon("sound")}</span><div><h3>${voice.name}</h3><p class="muted small">${voice.desc}</p></div></div>
    <div class="row">${selectedVoice().id === voice.id ? '<span class="pill sage">Default narrator</span>' : button("Set as default", "", `voice:${voice.id}`, "text")}${iconButton(`Preview ${voice.name}`, "play", `preview:${voice.id}`)}</div></div>`).join("")}</div>`
    : '<div class="empty card"><p>Install a local model to choose and preview its voices.</p></div>'}`
}
const row = (label, desc, control) => `<div class="setting-row"><div><h3>${label}</h3><p class="muted small">${desc}</p></div>${control}</div>`
const toggle = (key, label) => `<label class="switch-control"><input type="checkbox" role="switch" aria-label="${label}" data-pref="${key}" ${prefs[key] ? "checked" : ""}></label>`
const prefSelect = (key, label, values) => select(`pref:${key}`, label, values, prefs[key])
const slider = (key, label, min, max, step = 1) => `<label class="field"><span>${label} <output data-meter="${key}">${prefs[key]}</output></span><input type="range" min="${min}" max="${max}" step="${step}" value="${prefs[key]}" data-pref="${key}"></label>`
const highlightChoices = [["sentence","Sentence"],["paragraph","Paragraph"],["word","Word (timed voices)"],["combined","Word and sentence (timed voices)"],["off","Off"]]

function readingSettings() {
  return `<div class="settings-group">
    ${row("Reading font", "Choose a typeface for longer reading sessions.", prefSelect("font", "Reading font", [["book","Serif"],["sans","Sans serif"],["legible","Wide sans serif"]]))}
    ${row("Text size", "Set the size of the document text.", slider("size", "Size", 14, 34))}
    ${row("Reading width", "Adjust the length of each line.", slider("width", "Width", 420, 860, 20))}
    ${row("Line spacing", "Set the distance between lines.", slider("leading", "Line height", 1.3, 2.2, .05))}
    ${row("Font weight", "Adjust the body text weight.", prefSelect("weight", "Font weight", [400, 500, 600]))}
    ${row("Letter spacing", "Add space between letters.", slider("spacing", "Letter spacing", 0, .12, .02))}
    ${row("Highlight", "Word highlighting depends on timing availability.", prefSelect("precision", "Highlight precision", highlightChoices))}
    ${row("Highlight color", "Color for the spoken passage.", prefSelect("highlight", "Highlight color", [["rose","Dusty rose"],["sage","Sage"],["amber","Amber"]]))}
    ${row("Follow narration", "Keep the spoken passage in view until you scroll away.", toggle("follow", "Follow narration"))}
  </div>`
}
function paperPreview() {
  const name = prefs.paper === "sepia" ? "Sepia" : prefs.theme === "dark" ? "Dark" : "Light"
  return `<div class="paper-preview"><span class="label" data-paper-preview aria-live="polite">${name} reading preview</span><p>The morning opened slowly, as though the trees were deciding how much of it to let through.</p></div>`
}
function settings(id) {
  const section = settingsItems[Number(id) || 0] || settingsItems[0]
  const content = {
    Appearance: `<div class="theme-pickers" role="group" aria-label="Appearance presets">
      ${["Light","Dark","Sepia"].map(name => `<button class="theme-choice" type="button" data-action="appearance:${name.toLowerCase()}" aria-pressed="${prefs.paper === "sepia" ? name === "Sepia" : name.toLowerCase() === prefs.theme}"><span class="theme-thumb ${name.toLowerCase()}" aria-hidden="true"><i></i><b></b></span>${name}</button>`).join("")}
    </div>${paperPreview()}<div class="settings-group">${row("High contrast", "Strengthen control edges and focus rings.", toggle("contrast", "High contrast"))}
    ${row("Reduced motion", "Keep interface changes still and immediate.", toggle("reduced", "Reduced motion"))}</div>`,
    Reading: readingSettings(),
    Playback: `<div class="settings-group">${row("Playback speed", "Change speed without regenerating audio.", speedSelect())}
      ${row("Volume", "Set the starting playback volume.", slider("volume", "Volume", 0, 100))}
      ${row("Generation buffer", "Generate ahead while you listen.", slider("buffer", "Seconds to buffer", 15, 120, 15))}</div>`,
    "AI and narration": `<div class="settings-group">${row("Default narrator", "Use this voice when a book starts.", prefSelect("voice", "Default narrator", voices.map(voice => [voice.id, voice.name])))}
      ${row("Narration engines", "Manage local models and speech endpoints.", link("Voice Studio", "arrow", "voices"))}</div>`,
    "Hardware acceleration": `<div class="settings-group">${row("Local inference device", "Kokoro uses the CPU by default. GPU options appear after detection and a successful test.", prefSelect("device", "Inference device", ["CPU"]))}</div>`,
    "Storage and caching": `<div class="settings-group">${row("Audio cache", "124 MB used in the sample library.", button("Clear unused", "", "cache", "outline"))}
      ${row("Cache location", "System cache directory", button("Choose folder", "", "cache-location", "outline"))}
      ${row("Cache limit", "Unpinned audio is removed first.", prefSelect("limit", "Cache limit", ["1 GB","2 GB","5 GB","10 GB"]))}</div>`,
    Accessibility: `<div class="settings-group">${row("High contrast", "Strengthen control edges and focus rings.", toggle("contrast", "High contrast"))}
      ${row("Reduced motion", "Keep interface changes still and immediate.", toggle("reduced", "Reduced motion"))}
      ${row("Reading typeface", "Choose a wide sans serif to increase letter distinction.", prefSelect("font", "Reading typeface", [["book","Serif"],["sans","Sans serif"],["legible","Wide sans serif"]]))}
      ${row("Keyboard shortcuts", "Review reader and playback shortcuts.", button("View shortcuts", "", "shortcuts", "outline"))}</div>`,
    Advanced: `<div class="settings-group">${row("Reading activity", "Save listening and reading totals on this device.", toggle("activity", "Save reading activity"))}
      ${row("First-launch flow", "Review the setup steps.", link("View first launch", "flag", "onboarding"))}</div>`,
    About: '<div class="empty card"><h3>LibreListen</h3><p>Local-first reading and listening. This Phase 0 design preview uses fictional books and simulated narration.</p></div>',
  }
  return `${pageHead("Settings", "Make LibreListen comfortable for the way you read.")}
    <div class="settings"><nav class="settings-nav" aria-label="Settings categories">
      ${settingsItems.map((item, index) => `<a class="nav-link" href="#settings/${index}" ${item === section ? 'aria-current="page"' : ""}>${item}</a>`).join("")}
    </nav><section class="settings-content"><h2>${section}</h2>${content[section]}</section></div>`
}
function activity() {
  return `${pageHead("Activity", "Your reading and listening history stays on this device.")}
    <section class="activity-top"><div class="row spread"><h2>This week</h2><span class="pill sage">Sample activity</span></div>
    <div class="activity-times"><div><strong>2 h 14 m</strong>Listening</div><div><strong>48 m</strong>Reading</div><div><strong>1</strong>Book finished</div></div></section>
    <div class="section-head row spread"><h2>Recent sessions</h2>${link("Manage activity", "settings", "settings/7", "text")}</div>
    <div class="history">${books.slice(0, 3).map((book, index) => `<div class="history-row"><div><h3>${book.title}</h3><p class="muted small">${["Today · Listening", "Yesterday · Reading", "Tuesday · Reading"][index]}</p></div><span>${[32,19,24][index]} min</span></div>`).join("")}</div>`
}
const onboardingSteps = [
  {title:"Make time for a good book.", description:"Bring your own books and choose how to read or listen.", bullets:[["library","Open EPUB, text, and Markdown files"],["offline","Read offline from the first launch"],["voice","Add a narrator whenever you’re ready"]], primary:"Get started"},
  {title:"Choose a narrator.", description:"Kokoro runs on this computer after a one-time model download. You can also set up a speech server later in Voice Studio.", bullets:[["laptop","Use your CPU by default"],["offline","Listen offline after installation"]], primary:"Install Kokoro"},
  {title:"Bring your first book.", description:"Choose an EPUB, TXT, or Markdown file from this device. LibreListen remembers where you stop.", bullets:[["library","Your library stays on this device"],["bookmark","Pick up where you left off"]], primary:"Choose a file"},
]
function onboarding() {
  const info = onboardingSteps[state.onboarding]
  return `<div class="onboarding"><header class="onboarding-head row spread">${brand()}<div class="row">
    ${iconButton("Switch color theme", prefs.theme === "dark" ? "sun" : "moon", "toggle-theme")}${link("Exit setup", "", "home", "text")}</div></header>
    <main class="onboarding-main" id="main" tabindex="-1"><div class="onboarding-art">${cover(books[0])}<p>Your books. Your voices. Your pace.</p></div>
      <section class="onboarding-copy"><p class="label muted">Step ${state.onboarding + 1} of 3 · Design preview</p>
      <h1>${info.title}</h1><p class="muted">${info.description}</p>
      <ul>${info.bullets.map(([name, label]) => `<li>${icon(name)}${label}</li>`).join("")}</ul>
      <div class="row">${button(info.primary, state.onboarding === 2 ? "up" : "arrow", "onward", "primary")}
      ${state.onboarding ? button("Back", "", "onboarding-back", "text") : ""}
      ${state.onboarding === 1 ? button("Set up later", "", "onboarding-skip", "text") : ""}
      ${state.onboarding === 2 ? link("Open library", "", "library", "text") : ""}</div></section></main></div>`
}
const currentBook = () => books.find(book => book.id === route().id) || books[0]
const chapterName = () => currentBook().id === "tide" ? chapters[state.chapter] : currentBook().pasted ? currentBook().title : "Design preview excerpt"
const speedSelect = () => prefSelect("speed", "Playback speed", [["0.75","0.75×"],["1","1×"],["1.25","1.25×"],["1.5","1.5×"],["2","2×"]])
const passageText = () => currentBook().pasted || prose.slice(state.chapter % prose.length).concat(prose.slice(0, state.chapter % prose.length))
const sentenceCount = () => passageText().reduce((count, group) => count + group.length, 0)
const duration = () => currentBook().pasted ? Math.max(5, sentenceCount() * 7) : 243
const sentenceLength = () => duration() / sentenceCount()
function clock(time) {
  return `${Math.floor(time / 60)}:${String(Math.floor(time % 60)).padStart(2, "0")}`
}
function passage() {
  let index = 0
  return `<article class="passage" aria-label="Chapter text">
    <div class="label">${currentBook().id === "tide" ? `Chapter ${state.chapter + 1}` : "Sample text"}</div><h1>${chapterName()}</h1>
    ${passageText().map(group => `<p>${group.map(line =>
      `<span class="sentence" role="button" tabindex="0" data-action="sentence:${index++}">${esc(line)}</span>`).join(" ")}</p>`).join("")}
    ${currentBook().id === "tide" ? `<blockquote>For a while, we let the silence choose the pace.</blockquote>${button("Next chapter", "arrow", "chapter-next", "text")}` : ""}</article>`
}
function player() {
  const narrator = selectedVoice()
  return `<footer class="player" aria-label="Playback controls">
    <div class="player-info"><strong>${chapterName()}</strong><small class="muted" id="play-status">${state.playing ? "Playing preview" : "Paused"} · ${narrator.name} · Sample playback</small></div>
    <div><div class="row controls">
      ${iconButton("Previous sentence", "previous", "sentence-back")}${iconButton("Rewind 10 seconds", "rewind", "rewind")}
      <button class="button primary play" type="button" aria-label="${state.playing ? "Pause" : "Play preview"}" data-action="play">${icon(state.playing ? "pause" : "play")}</button>
      ${iconButton("Forward 10 seconds", "forward", "forward")}${iconButton("Next sentence", "next", "sentence-next")}
    </div><div class="seek"><span id="elapsed">${clock(state.position)}</span>
    <input type="range" aria-label="Chapter playback position" data-choice="seek" min="0" max="${duration()}" step="1" value="${Math.floor(state.position)}"><span>${clock(duration())}</span></div></div>
    <div class="row extras">${button(narrator.name, "", "narrator", "text")}${speedSelect()}${iconButton("Sleep timer", "clock", "timer")}${iconButton("Volume", "volume", "volume")}</div>
  </footer>`
}
function reader() {
  const book = currentBook()
  const showChapters = state.chapters && state.mode !== "focus"
  return `<div class="reader-shell ${state.mode === "focus" ? "focus" : ""}">
    <header class="reader-top"><div class="row">${link("Library", "back", "library", "text")}${iconButton("Toggle chapters", "list", "chapters", showChapters)}</div><strong>${esc(book.title)}</strong>
    <div class="row reader-tools"><div class="seg" aria-label="Reading mode" role="group">
    ${[["read","Read & listen"],["listen","Listen only"],["focus","Focus"]].map(([name, label]) => button(label, "", `mode:${name}`, "", state.mode === name)).join("")}
    </div>${iconButton("Reading appearance", "type", "reader-settings")}${iconButton("Bookmark passage", "bookmark", "bookmark", state.bookmark)}${iconButton("Fullscreen", "expand", "fullscreen")}</div></header>
    <div class="reader-area ${showChapters ? "" : "no-chapters"}">${showChapters ? `<nav class="chapters" aria-label="Chapters"><p class="label muted">Chapters</p>
    <ol>${(book.id === "tide" ? chapters : [chapterName()]).map((title, index) => `<li><button type="button" data-action="chapter:${index}" ${index === state.chapter ? 'aria-current="true"' : ""}><small>${String(index + 1).padStart(2, "0")}</small>${title}</button></li>`).join("")}</ol>
    <div class="book-position"><p class="small muted">Book progress</p>${progress(book.progress, "Book progress")}<p class="small">${book.progress}% complete</p></div></nav>` : ""}
    <main class="reading-viewport" id="main" tabindex="-1">
    ${state.mode === "listen" ? `<section class="listen">${cover(book)}<h1>${esc(book.title)}</h1><p>${chapterName()} · ${esc(book.author)}</p></section>`
      : `<div class="follow" ${state.following ? "hidden" : ""}>${button("Return to narration", "replay", "follow", "primary")}</div>${passage()}`}</main></div>
    ${player()}</div>`
}
function updateHighlight(reveal = false) {
  const viewport = document.querySelector(".reading-viewport")
  if (!viewport) return
  for (const old of viewport.querySelectorAll(".spoken, [data-spoken-paragraph], .word")) {
    old.classList.remove("spoken")
    old.removeAttribute("data-spoken-paragraph")
    if (old.classList.contains("word")) old.replaceWith(old.textContent)
  }
  const active = viewport.querySelector(`[data-action="sentence:${state.sentence}"]`)
  if (!active) return
  if (["sentence", "combined"].includes(prefs.precision)) active.classList.add("spoken")
  if (prefs.precision === "paragraph") active.parentElement.dataset.spokenParagraph = "true"
  if (["word", "combined"].includes(prefs.precision)) {
    const words = active.textContent.split(" ")
    const fraction = (state.position / sentenceLength()) % 1
    const wordIndex = Math.min(Math.floor(fraction * words.length), words.length - 1)
    active.innerHTML = words.map((word, i) => i === wordIndex ? `<mark class="word">${esc(word)}</mark>` : esc(word)).join(" ")
  }
  if (reveal && state.following) {
    const bounds = viewport.getBoundingClientRect(), target = active.getBoundingClientRect()
    if (target.top < bounds.top + 38 || target.bottom > bounds.bottom - 45)
      active.scrollIntoView({block:"center", behavior:"instant"})
  }
}
function render({focusMain = false, keepScroll = false} = {}) {
  const {screen, id} = route()
  const old = document.activeElement
  const action = old?.dataset.action
  const previousScroll = document.querySelector(".reading-viewport")?.scrollTop || 0
  theme()
  let content
  switch (screen) {
    case "reader": content = reader(); break
    case "onboarding": content = onboarding(); break
    case "library": content = shell(screen, library()); break
    case "voices": content = shell(screen, studio()); break
    case "settings": content = shell(screen, settings(id)); break
    case "activity": content = shell(screen, activity()); break
    default: content = shell(screen, home())
  }
  app.innerHTML = content
  if (screen === "reader") {
    if (keepScroll) document.querySelector(".reading-viewport").scrollTop = previousScroll
    updateHighlight()
  }
  if (focusMain) document.getElementById("main")?.focus({preventScroll:true})
  else if (action) [...app.querySelectorAll("[data-action]")].find(element => element.dataset.action === action)?.focus({preventScroll:true})
  if (screen === "library" && id) {
    const book = books.find(item => item.id === id)
    if (book) details(book)
  }
}
function openDialog(title, content) {
  modalOpener = document.activeElement
  dialog.innerHTML = `<h2 id="dialog-title">${title}</h2>${content}`
  if (!dialog.open) dialog.showModal()
  dialog.querySelector("[autofocus]")?.focus()
}
const actions = (submit = "") => `<div class="row actions">${button("Close", "", "close", "text")}${submit ? `<button class="button primary" type="submit">${submit}</button>` : ""}</div>`
const field = (label, name, options = "") => `<label class="field"><span>${label}</span><input name="${name}" ${options}></label>`
function details(book) {
  openDialog("Book details", `<p><strong>${esc(book.title)}</strong> · ${esc(book.author)}</p><p class="small muted">${book.type} · ${book.progress}% read</p>
    <form data-form="book" data-id="${book.id}">${field("Title", "title", `required value="${esc(book.title)}"`)}
    ${field("Author", "author", `value="${esc(book.author)}"`)}${field("Collection", "collection", `value="${esc(book.collection)}"`)}
    <p class="small muted">Contents · ${book.id === "tide" ? chapters.join(" · ") : "Sample excerpt"}</p>
    <div class="row">${link("Open reader", "arrow", `reader/${book.id}`, "outline")}${button("Remove", "", `remove:${book.id}`, "text")}</div>${actions("Save details")}</form>`)
}
function remoteDialog() {
  const endpoint = state.remoteDraft || {}
  openDialog("Custom speech endpoint", `<p>When you choose this voice, LibreListen will ask before sending book text to your server. The connection test uses a preset sentence.</p>
    <form data-form="remote">
      ${field("Base URL", "url", `autocomplete="off" type="url" placeholder="https://example.com/v1" value="${esc(endpoint.url || "")}" required`)}
      ${field("Model identifier", "model", `value="${esc(endpoint.model || "")}" required`)}
      ${field("Voice identifier", "voice", `value="${esc(endpoint.voice || "")}" required`)}
      ${field("API key (optional in the app)", "key", 'type="password" disabled placeholder="Use a sample configuration in this preview"')}
      ${field("Request timeout in seconds", "timeout", `type="number" min="1" max="300" value="${endpoint.timeout || 30}" required`)}
      <label class="field"><span>Response format</span>${select("remote-format", "Response format", ["WAV","MP3","PCM"], endpoint.format || "WAV")}</label>
      <button class="button outline" type="submit" name="operation" value="test">Simulate connection test</button>
      <p class="small muted" id="connection-result" role="status">Design preview · Network requests are disabled.</p>
      ${actions("Save sample connection")}
    </form>`)
}
function setPosition(position) {
  state.position = Math.max(0, Math.min(position, duration()))
  state.sentence = Math.min(Math.floor(state.position / sentenceLength()), sentenceCount() - 1)
  const elapsed = document.getElementById("elapsed")
  if (!elapsed) return
  elapsed.textContent = clock(state.position)
  const track = app.querySelector('[data-choice="seek"]')
  track.value = Math.floor(state.position)
  track.setAttribute("aria-valuetext", `${clock(state.position)} of ${clock(duration())}`)
  updateHighlight(true)
}
function goChapter(index) {
  state.chapter = Math.min(Math.max(0, index), chapters.length - 1)
  state.position = 0
  state.sentence = 0
  state.following = prefs.follow
  render({focusMain:true})
}
function follow() {
  state.following = true
  const control = document.querySelector(".follow")
  if (control?.contains(document.activeElement)) document.getElementById("main").focus({preventScroll:true})
  if (control) control.hidden = true
  updateHighlight(true)
}
function setPlaying(value) {
  state.playing = value
  const control = app.querySelector('[data-action="play"]')
  if (!control) return
  control.innerHTML = icon(value ? "pause" : "play")
  control.setAttribute("aria-label", value ? "Pause" : "Play preview")
  document.getElementById("play-status").textContent = `${value ? "Playing preview" : "Paused"} · ${selectedVoice().name} · Sample playback`
}
const collections = new Set(["Fiction", "Field Notes"])
function act(action) {
  const split = action.indexOf(":")
  const verb = split < 0 ? action : action.slice(0, split)
  const value = split < 0 ? undefined : action.slice(split + 1)
  switch (verb) {
    case "import": document.getElementById("import-files").click(); break
    case "paste":
      openDialog("Paste text to read", `<p>Paste text from your clipboard. This preview keeps it in the open tab.</p>
        <form data-form="paste">${field("Title (optional)", "title", 'maxlength="200"')}
          <label class="field">Text<textarea name="text" rows="8" maxlength="500000" required autofocus></textarea></label>
          <p id="paste-error" role="alert"></p>${actions("Open in reader")}</form>`)
      break
    case "toggle-theme": prefs.theme = prefs.theme === "dark" ? "light" : "dark"; save(); render({keepScroll:true}); break
    case "appearance": if (value !== "sepia") prefs.theme = value; prefs.paper = value === "sepia" ? "sepia" : "match"; save(); render(); break
    case "layout": state.layout = value; render(); break
    case "filter": state.format = value; render(); break
    case "new-collection": openDialog("New collection", `<form data-form="collection">${field("Collection name", "name", "required autofocus")}${actions("Create")}</form>`); break
    case "remove": openDialog("Remove from library?", `<p>Your original file stays on this device.</p><form data-form="remove" data-id="${value}">${actions("Remove sample entry")}</form>`); break
    case "voice": prefs.voice = value; save(); render(); notify("Default narrator updated."); break
    case "preview": openDialog(`Preview ${voices.find(item => item.id === value).name}`, `<p>This preview illustrates the voice control. The desktop app plays a short example generated on this device.</p><p class="muted">“It was morning by the time the fog lifted from the lake.”</p>${actions()}`); break
    case "model": openDialog(state.installed ? "Manage Kokoro‑82M" : "Install Kokoro‑82M", `<p>${state.installed ? "Removing the model frees its installation space. Your books and saved position stay in the library." : "The desktop app shows the download size and progress before you can use this narrator offline."}</p>
      <div class="row actions">${button("Close", "", "close", "text")}${button(state.installed ? "Simulate removal" : "Simulate installation", "", "model-confirm", "primary")}</div>`); break
    case "model-confirm": state.installed = !state.installed; dialog.close(); render(); notify(state.installed ? "Sample model installed." : "Sample model removed."); break
    case "remote": remoteDialog(); break
    case "onward":
      if (state.onboarding === 2) document.getElementById("import-files").click()
      else if (state.onboarding === 1) openDialog("Download Kokoro?", `<p>Kokoro needs a one-time model and voice download. The preview simulates this step.</p><div class="row actions">${button("Close", "", "close", "text")}${button("Simulate download", "", "onboarding-install", "primary")}</div>`)
      else { state.onboarding++; render({focusMain:true}) }
      break
    case "onboarding-install": dialog.close(); state.installed = true; state.onboarding++; render({focusMain:true}); notify("Sample model ready."); break
    case "onboarding-skip": state.onboarding++; render({focusMain:true}); break
    case "onboarding-back": state.onboarding--; render({focusMain:true}); break
    case "mode": state.mode = value; render({keepScroll:true}); break
    case "chapters": state.chapters = !state.chapters; if (state.mode === "focus") state.mode = "read"; render({keepScroll:true}); break
    case "chapter": goChapter(Number(value)); break
    case "chapter-next": goChapter(state.chapter + 1); break
    case "chapter-back": goChapter(state.chapter - 1); break
    case "bookmark": state.bookmark = !state.bookmark; render({keepScroll:true}); notify(state.bookmark ? "Sample bookmark added." : "Sample bookmark removed."); break
    case "play": if (state.position === duration()) setPosition(0); setPlaying(!state.playing); break
    case "rewind": setPosition(state.position - 10); break
    case "forward": setPosition(state.position + 10); break
    case "sentence-back": setPosition((state.sentence - 1) * sentenceLength() + .01); break
    case "sentence-next": setPosition((state.sentence + 1) * sentenceLength() + .01); break
    case "sentence": state.following = prefs.follow; if (state.following) follow(); setPosition(Number(value) * sentenceLength() + .01); setPlaying(true); break
    case "follow": follow(); break
    case "reader-settings": openDialog("Reading appearance", `<div class="row" style="margin:12px 0">${["Light","Dark","Sepia"].map(name => button(name, "", `reader-paper:${name.toLowerCase()}`, "outline")).join("")}</div>${paperPreview()}${readingSettings()}${actions()}`); break
    case "reader-paper":
      if (value !== "sepia") prefs.theme = value
      prefs.paper = value === "sepia" ? "sepia" : "match"
      save()
      dialog.querySelector("[data-paper-preview]").textContent = `${value[0].toUpperCase() + value.slice(1)} reading preview`
      break
    case "narrator": openDialog("Choose a narrator", `<form data-form="narrator">${prefSelect("voice", "Narrator", voices.map(voice => [voice.id, voice.name]))}${actions("Done")}</form>`); break
    case "fullscreen": (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => notify("Fullscreen unavailable in this viewer.")); break
    case "timer": openDialog("Sleep timer", `<form data-form="timer">${select("timer", "Stop after", [["0","Off"],["5","5 minutes"],["15","15 minutes"],["30","30 minutes"],["60","1 hour"]], state.sleep)}${actions("Set timer")}</form>`); break
    case "volume": openDialog("Volume", `<div style="margin-top:12px">${slider("volume", "Volume", 0, 100)}</div>${actions()}`); break
    case "cache": openDialog("Clear unused audio?", `<p>Downloaded listening and active audio are kept by the desktop app.</p><div class="row actions">${button("Close", "", "close", "text")}${button("Simulate cleanup", "", "cache-confirm", "primary")}</div>`); break
    case "cache-confirm": dialog.close(); notify("Sample cache cleared."); break
    case "cache-location": openDialog("Choose cache location", `<p>The desktop app opens a folder picker and checks free space before moving cached audio. This preview uses a sample location.</p>${actions()}`); break
    case "shortcuts": openDialog("Reader shortcuts", `<p>Space · Play or pause<br>Left or Right arrow · Rewind or skip 10 seconds<br>Alt + Left or Right arrow · Previous or next chapter<br>Tab · Move focus</p>${actions()}`); break
    case "close": dialog.close(); break
  }
}
document.addEventListener("click", event => {
  if (event.target.closest(".skip")) {
    event.preventDefault()
    document.getElementById("main")?.focus()
    return
  }
  const target = event.target.closest("[data-action]")
  if (target) act(target.dataset.action)
  if (event.target.closest('dialog a[href^="#"]')) dialog.close()
})
document.addEventListener("keydown", event => {
  const target = event.target
  if (target.matches(".sentence") && [" ", "Enter"].includes(event.key)) {
    event.preventDefault()
    act(target.dataset.action)
    return
  }
  if (!dialog.open && target.closest(".reading-viewport") && ["PageUp", "PageDown", "Home", "End", "ArrowUp", "ArrowDown"].includes(event.key)) suspendFollow()
  if (dialog.open || route().screen !== "reader" || target.closest("input, select, button, a") || event.ctrlKey || event.metaKey) return
  const action = {" ":"play", ArrowLeft:event.altKey ? "chapter-back" : "rewind", ArrowRight:event.altKey ? "chapter-next" : "forward"}[event.key]
  if (action) { event.preventDefault(); act(action) }
})
function suspendFollow() {
  if (route().screen !== "reader" || !state.playing || !state.following) return
  state.following = false
  const followControl = document.querySelector(".follow")
  if (followControl) followControl.hidden = false
}
app.addEventListener("wheel", event => { if (event.target.closest(".reading-viewport")) suspendFollow() }, {passive:true})
app.addEventListener("touchmove", event => { if (event.target.closest(".reading-viewport")) suspendFollow() }, {passive:true})
app.addEventListener("pointerdown", event => {
  const viewport = event.target.closest(".reading-viewport")
  if (viewport && event.target === viewport) suspendFollow()
})
document.addEventListener("input", event => {
  const input = event.target
  if (input.id === "search") { state.search = input.value; document.getElementById("library-results").innerHTML = libraryResults() }
  if (input.dataset.choice === "seek") setPosition(Number(input.value))
  if (input.type === "range" && input.dataset.pref) {
    prefs[input.dataset.pref] = Number(input.value)
    document.querySelector(`[data-meter="${input.dataset.pref}"]`).textContent = input.value
    save()
  }
})
document.addEventListener("change", event => {
  const input = event.target
  if (input.dataset.choice?.startsWith("pref:")) {
    prefs[input.dataset.choice.slice(5)] = input.value
    save()
    updateHighlight()
  }
  if (input.type === "checkbox" && input.dataset.pref) {
    prefs[input.dataset.pref] = input.checked
    if (input.dataset.pref === "follow") {
      state.following = input.checked
      const control = document.querySelector(".follow")
      if (control) control.hidden = input.checked
    }
    save()
  }
  if (["sort","collection"].includes(input.dataset.choice)) {
    state[input.dataset.choice] = input.value
    document.getElementById("library-results").innerHTML = libraryResults()
  }
})
dialog.addEventListener("close", () => {
  if (route().screen === "library" && route().id) location.hash = "library"
  else if (modalOpener?.isConnected) modalOpener.focus()
})
dialog.addEventListener("submit", event => {
  event.preventDefault()
  const {form, id} = event.target.dataset
  const data = new FormData(event.target)
  if (form === "paste") {
    const text = data.get("text").trim()
    if (!text) {
      dialog.querySelector("#paste-error").textContent = "Paste some text to read."
      return
    }
    const title = data.get("title").trim() || text.split(/\r?\n/)[0].slice(0, 80)
    const id = `paste-${Date.now()}`
    const pasted = text.split(/\r?\n\s*\r?\n/).map(group => group.split(/(?<=[.!?])\s+/).filter(Boolean))
    books.push({id, title, pasted, author:"", cover:2, type:"Text", progress:0, collection:""})
    state.chapter = 0
    state.sentence = 0
    state.position = 0
    dialog.close()
    location.hash = `reader/${id}`
    return
  }
  if (form === "remote") {
    const url = new URL(data.get("url"))
    const message = dialog.querySelector("#connection-result")
    if (!["https:", "http:"].includes(url.protocol) || url.username || url.password || url.search || url.hash) {
      message.textContent = "Use an HTTP(S) base URL without embedded credentials, a query, or a fragment."
      return
    }
    if (event.submitter?.value === "test") {
      message.textContent = "Simulated success · No request or sample text was sent."
      return
    }
    state.provider = true
    state.remoteDraft = {url:url.href, model:data.get("model"), voice:data.get("voice"), timeout:data.get("timeout"), format:dialog.querySelector('[data-choice="remote-format"]').value}
  }
  if (form === "book") {
    const book = books.find(item => item.id === id)
    book.title = data.get("title").trim() || book.title
    book.author = data.get("author").trim() || "Unknown author"
    book.collection = data.get("collection").trim()
    if (book.collection) collections.add(book.collection)
  }
  if (form === "remove") {
    const index = books.findIndex(item => item.id === id)
    if (index > 0) books.splice(index, 1)
    else { notify("The featured sample is kept for the reader preview."); dialog.close(); return }
  }
  if (form === "collection") {
    const name = data.get("name").trim()
    if (!name) return
    collections.add(name)
    state.collection = name
  }
  if (form === "timer") {
    state.sleep = Number(dialog.querySelector('[data-choice="timer"]').value)
    state.sleepUntil = state.sleep ? Date.now() + 60_000 * state.sleep : 0
    notify(state.sleep ? `Sleep timer set to ${state.sleep} minutes.` : "Sleep timer off.")
  }
  dialog.close()
  if (route().screen !== "library" || !route().id) render({keepScroll:true})
})
document.getElementById("import-files").addEventListener("change", event => {
  let count = 0
  for (const file of event.target.files) {
    const match = file.name.match(/\.(epub|txt|md|markdown)$/i)
    if (!match) continue
    const type = match[1].toUpperCase()
    books.push({id:`import-${books.length}-${count++}`, title:file.name.slice(0, -match[0].length), author:"Unknown author", cover:2, type:type === "MARKDOWN" ? "MD" : type, progress:0, collection:""})
  }
  event.target.value = ""
  if (!count) { notify("Choose an EPUB, TXT, or Markdown file."); return }
  state.search = ""; state.collection = ""; state.format = "All books"
  if (route().screen === "library") render()
  else location.hash = "library"
  notify(`${count} file ${count === 1 ? "name" : "names"} added to the preview. File contents are left unread.`)
})
window.addEventListener("hashchange", () => {
  const previous = app.querySelector(".reader-shell")
  if (dialog.open) dialog.close()
  if (route().screen !== "reader") {
    state.playing = false
    if (previous) state.mode = "read"
  }
  if (route().screen === "onboarding") state.onboarding = 0
  render({focusMain:true})
  window.scrollTo(0, 0)
})
setInterval(() => {
  if (state.sleepUntil && Date.now() >= state.sleepUntil) {
    state.sleepUntil = 0
    state.sleep = 0
    setPlaying(false)
    notify("Playback paused by sleep timer.")
  }
  if (!state.playing) return
  setPosition(state.position + 0.25 * Number(prefs.speed))
  if (state.position >= duration()) setPlaying(false)
}, 250)
render()
