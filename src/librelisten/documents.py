"""Convert imported publications into chapters and stable, displayable sentences."""

from bisect import bisect_right
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from itertools import groupby
from io import BytesIO
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote, urlsplit
from zipfile import BadZipFile, ZipFile

from bs4 import BeautifulSoup
from bs4.element import Comment, NavigableString, Tag
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from markdown_it import MarkdownIt


MAX_SOURCE = 32 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_PASTE = 500_000
BLOCKS = frozenset("article aside blockquote caption dd div dt figcaption h1 h2 h3 h4 h5 h6 li p pre section td th".split())
MARKUP = BLOCKS | frozenset(
    "abbr b br cite code del dl em figure hr i img kbd ol q rp rt ruby s samp small span strong sub sup table tbody thead tfoot tr u ul var".split()
)
DISCARD = frozenset("applet audio base canvas embed form iframe link meta noscript object script style svg template video".split())
IMAGE_TYPES = {".gif": "image/gif", ".jpeg": "image/jpeg", ".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
BOUNDARY = re.compile(r'[.!?…](?:["”’\)\]]+)?(?=\s+\S)|[。！？]+(?:[」』）]+)?(?=\s*\S)')
ABBREVIATION = re.compile(r"(?:\b(?:mr|mrs|ms|dr|prof|st|sr|jr|vs|e\.g|i\.e|a\.m|p\.m)|\b[A-Z])\.$", re.I)
MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")


@dataclass
class Chapter:
    title: str
    html: str
    sentences: list[str]


@dataclass
class Book:
    title: str
    author: str
    format: str
    revision: str
    chapters: list[Chapter]
    assets: dict[str, tuple[str, bytes]]
    cover: str = ""
    notice: str = ""


def find_passages(chapters: list[Chapter], query: str, limit: int = 100) -> dict:
    needle = " ".join(query.casefold().split())
    matches = []
    if not needle:
        return {"matches": matches, "truncated": False}
    for chapter_index, chapter in enumerate(chapters):
        sentences = [text.casefold() for text in chapter.sentences]
        text = " ".join(sentences)
        position = text.find(needle)
        if position == -1:
            continue
        offsets = []
        offset = 0
        for sentence in sentences:
            offsets.append(offset)
            offset += len(sentence) + 1
        while position != -1:
            sentence_index = bisect_right(offsets, position) - 1
            if len(matches) >= limit:
                return {"matches": matches, "truncated": True}
            end = bisect_right(offsets, position + len(needle) - 1)
            matches.append({"chapter": chapter_index, "title": chapter.title, "sentence": sentence_index,
                            "excerpt": " ".join(chapter.sentences[sentence_index:end])})
            # A passage is a navigation destination, even if it contains several matches.
            next_offset = offsets[sentence_index + 1] if sentence_index + 1 < len(offsets) else len(text)
            position = text.find(needle, next_offset)
    return {"matches": matches, "truncated": False}


def sentence_ranges(text: str) -> list[tuple[int, int]]:
    """Keep ranges in original code points so markup and original text stay aligned."""
    edges = [0]
    for match in BOUNDARY.finditer(text):
        before = text[max(0, match.end() - 15):match.end()]
        if not ABBREVIATION.search(before):
            edges.append(match.end())
    edges.append(len(text))
    ranges = []
    for start, end in zip(edges, edges[1:]):
        while end - start > 380:
            cut = start + 380
            # Prefer a word boundary when a single sentence exceeds the provider budget.
            match = re.search(r"\s\S*$", text[start + 190:cut])
            if match:
                cut = start + 190 + match.start() + 1
            if text[start:cut].strip():
                ranges.append((start, cut))
            start = cut
        if text[start:end].strip():
            ranges.append((start, end))
    return ranges


def chapter_from_html(title: str, markup: str, image_path=None) -> tuple[Chapter, bool]:
    soup = BeautifulSoup(markup, "html.parser")
    body = soup.body or soup
    omitted = False
    for comment in body.find_all(string=lambda item: isinstance(item, Comment)):
        comment.extract()
    for tag in list(body.find_all(True)):
        if tag.name is None:
            continue
        name = tag.name
        if name in DISCARD:
            omitted |= name in {"audio", "canvas", "embed", "iframe", "object", "svg", "video"}
            tag.decompose()
            continue
        if name not in MARKUP:
            tag.unwrap()
            continue
        original = tag.attrs
        tag.attrs = {}
        if name == "img":
            alt = str(original.get("alt", ""))
            src = image_path(str(original.get("src", ""))) if image_path else ""
            if not src:
                omitted = True
                tag.replace_with(NavigableString(alt))
                continue
            tag.attrs.update(src="/asset/" + src, alt=alt)
        if name == "ol" and str(original.get("start", "")).lstrip("-").isdigit():
            tag["start"] = original["start"]
        if name in {"td", "th"}:
            for key in ("colspan", "rowspan"):
                if str(original.get(key, "")).isdigit():
                    tag[key] = original[key]

    def block_of(node):
        return id(next((parent for parent in node.parents if parent.name in BLOCKS), body))

    sentences = []
    for block_id, (_, iterator) in enumerate(groupby(body.find_all(string=True), block_of)):
        nodes = list(iterator)
        nodes_text = "".join(str(node) for node in nodes)
        ranges = sentence_ranges(nodes_text)
        if not ranges:
            continue
        first = len(sentences)
        sentences.extend(" ".join(nodes_text[start:end].split()) for start, end in ranges)

        offset = 0
        range_index = 0
        for node in nodes:
            original = str(node)
            end = offset + len(original)
            parts = []
            position = offset
            while position < end:
                while range_index < len(ranges) and ranges[range_index][1] <= position:
                    range_index += 1
                if range_index == len(ranges) or ranges[range_index][0] >= end:
                    parts.append(NavigableString(original[position - offset:]))
                    break
                left, right = ranges[range_index]
                if position < left:
                    parts.append(NavigableString(original[position - offset:left - offset]))
                    position = left
                fragment_end = min(right, end)
                span = soup.new_tag("span", attrs={"data-s": str(first + range_index), "data-b": str(block_id)})
                span.string = original[position - offset:fragment_end - offset]
                parts.append(span)
                position = fragment_end
            if parts:
                node.replace_with(*parts)
            offset = end

    return Chapter(title, body.decode_contents(), sentences), bool(omitted)


def plain_book(text: str, title: str = "", source_format: str = "Text") -> Book:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    if not normalized.strip():
        raise ValueError("Enter some text to read.")
    if source_format == "Pasted text" and len(normalized) > MAX_PASTE:
        raise ValueError(f"Paste up to {MAX_PASTE:,} characters at a time.")
    if len(title) > 200:
        raise ValueError("Use a title of 200 characters or fewer.")
    title = title.strip() or normalized.strip().splitlines()[0][:80]
    paragraphs = re.split(r"\n[ \t]*\n+", normalized.strip())
    markup = "".join(f"<p>{escape(paragraph)}</p>" for paragraph in paragraphs)
    chapter, _ = chapter_from_html(title, markup)
    identity = [source_format, normalized]
    if source_format == "Pasted text":
        identity.append(title)
    source_hash = sha256("\0".join(identity).encode()).hexdigest()
    return Book(title, "", source_format, source_hash, [chapter], {})


def _from_markdown(text: str, title: str, data: bytes, folder: Path) -> Book:
    assets = {}

    def local_image(href):
        try:
            url = urlsplit(href)
            path = (folder / unquote(url.path)).resolve()
            if url.scheme or url.netloc or not path.is_relative_to(folder) or not path.is_file():
                return ""
            mime = IMAGE_TYPES.get(path.suffix.lower())
            if not mime or path.stat().st_size > 12 * 1024 * 1024:
                return ""
            content = path.read_bytes()
            key = sha256(content).hexdigest()
            if key not in assets and sum(len(raw) for _, raw in assets.values()) + len(content) > MAX_EXPANDED:
                return ""
            assets[key] = (mime, content)
            return key
        except (OSError, ValueError):
            return ""

    tree = BeautifulSoup(MARKDOWN.render(text), "html.parser")
    chapters = []
    content = []
    label = title
    omitted = False
    for node in tree.contents:
        if isinstance(node, Tag) and node.name in {"h1", "h2"}:
            if any(isinstance(item, Tag) for item in content):
                chapters.append((label, content))
                content = []
            label = node.get_text(" ", strip=True) or title
        content.append(node)
    chapters.append((label, content))
    rendered = []
    for label, nodes in chapters:
        chapter, missing = chapter_from_html(label, "".join(map(str, nodes)), local_image)
        if chapter.sentences or "<img " in chapter.html:
            rendered.append(chapter)
        omitted |= missing
    if not rendered:
        raise ValueError("The Markdown file is empty.")
    # An edited local image is a new reading revision even if the Markdown itself matches.
    digest = sha256(data + "".join(sorted(assets)).encode()).hexdigest()
    notice = "Some images could not be loaded from the document folder." if omitted else ""
    return Book(title, "", "Markdown", digest, rendered, assets, notice=notice)


def _member(base: str, href: str) -> str:
    url = urlsplit(href)
    decoded = unquote(url.path)
    if url.scheme or url.netloc or not decoded or "\\" in decoded or decoded.startswith("/"):
        return ""
    candidate = posixpath.normpath(posixpath.join(base, decoded))
    return "" if candidate in {".", ".."} or candidate.startswith("../") else candidate


def _from_epub(data: bytes, fallback_title: str) -> Book:
    with ZipFile(BytesIO(data)) as archive:
        items = archive.infolist()
        if len(items) > 10_000 or sum(item.file_size for item in items) > MAX_EXPANDED:
            raise ValueError("This EPUB expands beyond LibreListen’s import limit.")
        if len({item.filename for item in items}) != len(items):
            raise ValueError("This EPUB contains duplicate archive entries.")
        if any(item.flag_bits & 1 for item in items):
            raise ValueError("This EPUB contains encrypted files.")
        container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
        rootfile = container.find(".//{*}rootfile")
        if rootfile is None:
            raise ValueError("This EPUB has no package document.")
        package_path = _member("", rootfile.attrib.get("full-path", ""))
        package = ElementTree.fromstring(archive.read(package_path))
        root = posixpath.dirname(package_path)
        title = package.findtext(".//{*}metadata/{*}title") or fallback_title
        author = package.findtext(".//{*}metadata/{*}creator") or ""
        manifest = {item.attrib["id"]: item for item in package.findall("./{*}manifest/{*}item")}
        assets = {}
        names = set(archive.namelist())

        def image(base, href):
            path = _member(base, href)
            mime = IMAGE_TYPES.get(Path(path).suffix.lower())
            if not mime or path not in names or archive.getinfo(path).file_size > 12 * 1024 * 1024:
                return ""
            raw = archive.read(path)
            digest = sha256(raw).hexdigest()
            assets[digest] = mime, raw
            return digest

        cover_id = next((item.attrib.get("content", "") for item in package.findall("./{*}metadata/{*}meta")
                         if item.attrib.get("name") == "cover"), "")
        cover = ""
        toc = {}
        for key, item in manifest.items():
            properties = item.attrib.get("properties", "").split()
            href = item.attrib.get("href", "")
            if key == cover_id or "cover-image" in properties:
                cover = image(root, href) or cover
            if "nav" in properties:
                path = _member(root, href)
                if path not in names:
                    continue
                nav_html = BeautifulSoup(archive.read(path), "html.parser")
                nav = next((tag for tag in nav_html.find_all("nav") if "toc" in str(tag.get("epub:type", "")).split()), None)
                if nav:
                    for link in nav.find_all("a", href=True):
                        target = _member(posixpath.dirname(path), str(link["href"]))
                        toc.setdefault(target, link.get_text(" ", strip=True))
            if item.attrib.get("media-type") == "application/x-dtbncx+xml":
                path = _member(root, href)
                if path not in names:
                    continue
                ncx = ElementTree.fromstring(archive.read(path))
                for point in ncx.findall(".//{*}navPoint"):
                    content = point.find("./{*}content")
                    label = point.findtext("./{*}navLabel/{*}text")
                    if content is not None and label:
                        target = _member(posixpath.dirname(path), content.attrib.get("src", ""))
                        toc.setdefault(target, label)

        omitted = False
        chapters = []
        for reference in package.findall("./{*}spine/{*}itemref"):
            item = manifest.get(reference.attrib.get("idref", ""))
            if item is None or item.attrib.get("media-type") not in {"application/xhtml+xml", "text/html"}:
                omitted = True
                continue
            path = _member(root, item.attrib.get("href", ""))
            if path not in names:
                omitted = True
                continue
            document = BeautifulSoup(archive.read(path), "html.parser")
            heading = document.find(["h1", "h2", "title"])
            label = toc.get(path) or (heading.get_text(" ", strip=True) if heading else "") or f"Chapter {len(chapters) + 1}"
            body = document.body or document
            chapter, missing = chapter_from_html(label, body.decode_contents(),
                                                lambda href: image(posixpath.dirname(path), href))
            if chapter.sentences or "<img " in chapter.html:
                chapters.append(chapter)
            omitted |= missing

        if not chapters:
            raise ValueError("This EPUB has no readable chapters. It may use DRM or an unsupported layout.")
        fixed_layout = any(item.text == "pre-paginated" for item in package.findall("./{*}metadata/{*}meta")
                           if item.attrib.get("property") == "rendition:layout")
        notice = "This EPUB contains fixed-layout pages. LibreListen shows their readable content in a reflowable view." if fixed_layout else ""
        if omitted:
            notice += (" " if notice else "") + "Some embedded media or unavailable images could not be displayed."
        return Book(title.strip() or fallback_title, author.strip(), "EPUB", sha256(data).hexdigest(), chapters, assets, cover, notice)


def read_book(path: Path) -> Book:
    with path.open("rb") as stream:
        data = stream.read(MAX_SOURCE + 1)
    if len(data) > MAX_SOURCE:
        raise ValueError("Choose a document under 32 MiB.")
    extension = path.suffix.lower()
    if extension == ".epub":
        try:
            return _from_epub(data, path.stem)
        except (BadZipFile, KeyError, RuntimeError, DefusedXmlException, ElementTree.ParseError) as exc:
            raise ValueError("The EPUB is damaged, encrypted, or missing its publication metadata.") from exc
    if extension not in {".txt", ".md", ".markdown"}:
        raise ValueError("Choose an EPUB, TXT, or Markdown file.")
    try:
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = data.decode(encoding)
    except UnicodeError as exc:
        raise ValueError("Save this text document as UTF-8 or UTF-16 with a byte order mark and try again.") from exc
    if extension == ".txt":
        return plain_book(text, path.stem)
    return _from_markdown(text, path.stem, data, path.resolve().parent)
