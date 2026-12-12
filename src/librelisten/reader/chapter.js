"use strict";

const epoch = Number(document.documentElement.dataset.epoch);
const anchors = new Map();
const sentences = new Map();
const paragraphs = new Map();
for (const node of document.querySelectorAll("[data-s]")) {
  if (!anchors.has(node.dataset.s)) {
    anchors.set(node.dataset.s, node);
    sentences.set(node.dataset.s, []);
    node.tabIndex = 0;
  }
  if (!paragraphs.has(node.dataset.b)) paragraphs.set(node.dataset.b, []);
  sentences.get(node.dataset.s).push(node);
  paragraphs.get(node.dataset.b).push(node);
}

let bridge;
let active = [];
let found = [];
let moving = false;
let manual = false;
let reportScroll;
let normalizedSentence;

window.readerWord = (sentence, start, end, expected) => {
  CSS.highlights.delete("spoken-word");
  if (start < 0 || end <= start || !expected) return true;
  if (normalizedSentence?.sentence !== sentence) {
    const characters = [];
    const locations = [];
    for (const span of sentences.get(String(sentence)) ?? []) {
      const walker = document.createTreeWalker(span, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node = walker.currentNode;
        let offset = 0;
        for (const character of node.data) {
          const next = offset + character.length;
          const separator = /^[\x09-\x0d\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]$/u.test(character);
          if (!separator || (characters.length && characters.at(-1) !== " ")) {
            characters.push(separator ? " " : character);
            locations.push([node, offset, next]);
          }
          offset = next;
        }
      }
    }
    if (characters.at(-1) === " ") {
      characters.pop();
      locations.pop();
    }
    normalizedSentence = {sentence, text: characters.join(""), locations};
  }
  const first = normalizedSentence.locations[start];
  const last = normalizedSentence.locations[end - 1];
  if (normalizedSentence.text !== expected || !first || !last) {
    window.readerPosition(sentence, "sentence", false, false);
    return;
  }
  const range = new Range();
  range.setStart(first[0], first[1]);
  range.setEnd(last[0], last[2]);
  CSS.highlights.set("spoken-word", new Highlight(range));
};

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
  found = sentences.get(String(sentence)) ?? [];
  for (const node of found) node.classList.add("found");
};

window.readerPosition = (sentence, highlight, follow, force, scrollSentence = sentence) => {
  for (const node of active) node.classList.remove("spoken");
  active = [];
  const target = anchors.get(String(sentence));
  if (target && highlight === "paragraph") {
    active = paragraphs.get(target.dataset.b);
  } else if (target && highlight === "sentence") {
    active = sentences.get(target.dataset.s);
  }
  for (const node of active) node.classList.add("spoken");
  if (force) manual = false;
  const scrollTarget = anchors.get(String(scrollSentence));
  if (!scrollTarget) return;
  const rect = scrollTarget.getBoundingClientRect();
  if (force || (follow && !manual && (rect.top < 46 || rect.bottom > innerHeight - 46))) {
    moveTo(scrollTarget);
  }
};

document.addEventListener("click", event => {
  if (getSelection().isCollapsed) activate(event.target.closest("[data-s]"));
});
document.addEventListener("keydown", event => {
  if (event.key === "F6" && bridge) {
    event.preventDefault();
    bridge.key(epoch, "focusRegion");
    return;
  }
  if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === "f" && bridge) {
    event.preventDefault();
    bridge.key(epoch, "find");
    return;
  }
  if (["PageDown", "PageUp", "ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) noteManual();
  const shortcut = { " ": "toggle", ArrowLeft: "rewind", ArrowRight: "forward" }[event.key];
  if (shortcut && bridge && getSelection().isCollapsed && !event.ctrlKey && !event.metaKey && !event.altKey) {
    event.preventDefault();
    bridge.key(epoch, shortcut);
  }
  if (event.altKey && ["ArrowLeft", "ArrowRight"].includes(event.key) && bridge) {
    event.preventDefault();
    bridge.key(epoch, event.key === "ArrowLeft" ? "previousSentence" : "nextSentence");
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
