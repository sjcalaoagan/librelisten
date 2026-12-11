"use strict";

const epoch = Number(document.documentElement.dataset.epoch);
const nodes = [...document.querySelectorAll("[data-s]")];
const anchors = new Map();
for (const node of nodes) {
  if (!anchors.has(node.dataset.s)) {
    anchors.set(node.dataset.s, node);
    node.tabIndex = 0;
  }
}

let bridge;
let active = [];
let found = [];
let moving = false;
let manual = false;
let reportScroll;

function moveTo(node) {
  moving = true;
  node.scrollIntoView({block: "center", behavior: "instant"});
  requestAnimationFrame(() => requestAnimationFrame(() => { moving = false; }));
}

function activate(node) {
  if (node && bridge) bridge.passage(epoch, Number(node.dataset.s));
}

window.readerStyle = properties => {
  for (const [name, value] of Object.entries(properties)) {
    document.documentElement.style.setProperty("--" + name, value);
  }
};

window.readerMatch = sentence => {
  for (const node of found) node.classList.remove("found");
  found = nodes.filter(node => node.dataset.s === String(sentence));
  for (const node of found) node.classList.add("found");
};

window.readerPosition = (sentence, highlight, follow, force) => {
  for (const node of active) node.classList.remove("spoken");
  active = [];
  const target = anchors.get(String(sentence));
  if (!target) return;
  if (highlight === "paragraph") {
    active = nodes.filter(node => node.dataset.b === target.dataset.b);
  } else if (highlight === "sentence") {
    active = nodes.filter(node => node.dataset.s === target.dataset.s);
  }
  for (const node of active) node.classList.add("spoken");
  if (force) manual = false;
  const rect = target.getBoundingClientRect();
  if (force || (follow && !manual && (rect.top < 46 || rect.bottom > innerHeight - 46))) {
    moveTo(target);
  }
};

document.addEventListener("click", event => {
  if (getSelection().isCollapsed) activate(event.target.closest("[data-s]"));
});
document.addEventListener("keydown", event => {
  if (["PageDown", "PageUp", "ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) noteManual();
  const shortcut = { " ": "toggle", ArrowLeft: "rewind", ArrowRight: "forward" }[event.key];
  if (shortcut && bridge && getSelection().isCollapsed && !event.ctrlKey && !event.metaKey && !event.altKey) {
    event.preventDefault();
    bridge.key(epoch, shortcut);
  }
  if (event.key === "Enter" && event.target.matches("[data-s]")) {
    event.preventDefault();
    activate(event.target);
  }
});
function noteManual() {
  if (!manual && bridge) bridge.manualScroll(epoch);
  manual = true;
}
window.addEventListener("wheel", noteManual, {passive: true});
window.addEventListener("touchmove", noteManual, {passive: true});
window.addEventListener("scroll", () => {
  if (moving || !bridge) return;
  noteManual();
  clearTimeout(reportScroll);
  reportScroll = setTimeout(() => {
    const candidates = [...anchors.values()];
    const first = candidates.find(node => node.getBoundingClientRect().bottom > 55);
    if (first) bridge.readPosition(epoch, Number(first.dataset.s));
  }, 150);
}, {passive: true});

new QWebChannel(qt.webChannelTransport, channel => {
  bridge = channel.objects.reader;
  bridge.ready(epoch);
});
