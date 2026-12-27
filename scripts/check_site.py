"""Check what only the ExeWiz website needs, in the website that BuildWiz built in SITE.

A run that publishes also checks that the release files are public. Nothing else uses the network.
"""

import os
import re
import sys
import tomllib
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
SITE = Path(os.environ["SITE"]).resolve()
VERSION = tomllib.loads((ROOT / "Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
PUBLIC_URL = "https://batchrouter.github.io/ExeWiz/"
SOURCE_URL = "https://github.com/BatchRouter/ExeWiz"
RELEASE_URL = f"{SOURCE_URL}/releases/download/v{VERSION}/"
REQUIRED_LINKS = {
    f"{RELEASE_URL}ExeWiz-{VERSION}-{name}"
    for name in (
        "windows-x64-setup.exe", "windows-arm64-setup.exe",
        "macos-arm64.dmg", "macos-x64.dmg",
        "linux-x64.deb", "linux-arm64.deb", "linux-x64.rpm", "linux-arm64.rpm",
    )
} | {
    f"{SOURCE_URL}/releases/tag/v{VERSION}",
    f"{RELEASE_URL}SHA256SUMS",
    f"{RELEASE_URL}ExeWiz-Manual.html",
    f"{SOURCE_URL}/blob/main/README.md",
}
REQUIRED_ASSETS = {
    "assets/exewiz.svg",
    "assets/Inter-LICENSE.txt",
    "assets/launcher.png",
    "assets/site.css",
    "assets/social-card.png",
    "assets/wiz-analytics.css",
    "assets/wiz-analytics.js",
    "assets/wiz-shell.css",
    "assets/wiz-inter.woff2",
    "sitemap.xml",
}
CSS_URL = re.compile(r"url\(\s*['\"]?([^)'\"\s]+)['\"]?\s*\)")
SITEMAP_NS = {"sitemap": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = Counter()
        self.links = set()
        self.references = set()
        self.canonicals = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if identifier := attributes.get("id"):
            self.ids[identifier] += 1
        if tag == "a" and (href := attributes.get("href")):
            self.links.add(href)
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonicals.append(attributes.get("href"))
        if tag == "meta" and attributes.get("property") == "og:image":
            self.references.add(attributes.get("content", ""))
        for attribute in ("href", "src"):
            if url := attributes.get(attribute):
                self.references.add(url)


def local_target(reference, parent):
    # The missing page links from the main folder, since it can show at any depth.
    for root in (PUBLIC_URL, urlsplit(PUBLIC_URL).path):
        if reference.startswith(root):
            reference, parent = reference.removeprefix(root), SITE
    url = urlsplit(reference)
    if url.scheme or url.netloc:
        return None
    target = (parent / unquote(url.path)).resolve() if url.path else parent / "index.html"
    if target.is_dir():
        target = target / "index.html"
    if not target.is_relative_to(SITE):
        raise ValueError(f"reference leaves the site: {reference}")
    return target, unquote(url.fragment)


def check_downloads():
    errors = []
    for link in sorted(link for link in REQUIRED_LINKS if link.startswith(RELEASE_URL)):
        try:
            urllib.request.urlopen(urllib.request.Request(link, method="HEAD"), timeout=30).close()
        except OSError as error:
            errors.append(f"{link} is not public: {error}")
    return errors


def check_site():
    index = SITE / "index.html"
    pages = {path: Page(path) for path in SITE.rglob("*.html")}
    if index not in pages:
        raise ValueError("missing site/index.html")
    homepage = pages[index]
    errors = []
    for link in sorted(REQUIRED_LINKS - homepage.links):
        errors.append(f"index.html: missing required link {link}")
    release_links = {link for link in homepage.links if link.startswith(f"{SOURCE_URL}/releases/download/")}
    for link in sorted(release_links - REQUIRED_LINKS):
        errors.append(f"index.html: unexpected release asset {link}")
    if homepage.canonicals != [PUBLIC_URL]:
        errors.append(f"index.html: canonical URL must be {PUBLIC_URL}")

    for path in sorted(REQUIRED_ASSETS):
        asset = SITE / path
        if not asset.is_file() or asset.stat().st_size == 0:
            errors.append(f"missing or empty asset {path}")

    references = {path: page.references for path, page in pages.items()}
    for path in SITE.rglob("*.css"):
        references[path] = set(CSS_URL.findall(path.read_text(encoding="utf-8")))
    for path, urls in sorted(references.items()):
        for url in sorted(urls):
            if result := local_target(url, path.parent):
                target, fragment = result
                if not target.is_file():
                    errors.append(f"{path.relative_to(SITE)}: broken local reference {url}")
                elif fragment and target in pages and fragment not in pages[target].ids:
                    errors.append(f"{path.relative_to(SITE)}: missing anchor {url}")

    for path, page in pages.items():
        for identifier, count in sorted(page.ids.items()):
            if count > 1:
                errors.append(f"{path.relative_to(SITE)}: duplicate ID {identifier}")

    sitemap = ElementTree.parse(SITE / "sitemap.xml")
    entries = sitemap.findall("sitemap:url/sitemap:loc", SITEMAP_NS)
    if [entry.text for entry in entries] != [PUBLIC_URL]:
        errors.append(f"sitemap.xml: expected one canonical URL {PUBLIC_URL}")
    return errors


if __name__ == "__main__":
    try:
        errors = check_site()
        if os.environ.get("PUBLISH") == "true":
            errors += check_downloads()
    except (OSError, ValueError, ElementTree.ParseError) as error:
        errors = [str(error)]
    if errors:
        sys.exit("\n".join(errors))
    print("ExeWiz Pages site links, local assets, anchors and sitemap verified.")
