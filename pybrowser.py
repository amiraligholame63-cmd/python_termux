
import curses
import requests
import json
import os
from pathlib import Path
from urllib.parse import urljoin, quote
from bs4 import BeautifulSoup

VERSION = "0.4"

BASE = Path.home() / "PyBrowser"
BASE.mkdir(exist_ok=True)

DOWNLOADS = Path.home() / "storage" / "downloads"
if not DOWNLOADS.exists():
    DOWNLOADS = BASE / "downloads"
DOWNLOADS.mkdir(exist_ok=True)

HISTORY_FILE = BASE / "history.json"
BOOKMARK_FILE = BASE / "bookmarks.json"

HOME = "pyweb://home"

session = requests.Session()
session.headers.update({
    "User-Agent": "PyBrowser-Retro/0.4"
})

current_url = HOME
page_title = "PyBrowser Retro"
page_lines = []
links = []
history = []
bookmarks = []
history_index = -1
scroll = 0
status = "Welcome to RetroWeb!"


def load_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


history = load_json(HISTORY_FILE)
bookmarks = load_json(BOOKMARK_FILE)


def normalize_url(value):
    value = value.strip()

    if not value:
        return None

    if "://" not in value:
        if " " in value or "." not in value:
            return (
                "https://html.duckduckgo.com/html/?q="
                + quote(value)
            )
        value = "https://" + value

    return value


def add_history(url):
    global history, history_index

    if history_index < len(history) - 1:
        history = history[:history_index + 1]

    if not history or history[-1] != url:
        history.append(url)

    history_index = len(history) - 1
    save_json(HISTORY_FILE, history)


def home_page():
    global current_url, page_title, page_lines, links, scroll

    current_url = HOME
    page_title = "PyBrowser Retro"

    page_lines = [
        "",
        "       P Y B R O W S E R",
        "       =================",
        "",
        "       WELCOME TO RETROWEB",
        "",
        "       A TEXT ONLY BROWSER",
        "",
        "       FEATURES:",
        "       - Text websites",
        "       - Keyboard navigation",
        "       - Link selector",
        "       - Bookmarks",
        "       - History",
        "       - Downloads",
        "",
        "       KEYBOARD:",
        "       O  Open URL",
        "       /  Search",
        "       L  Select links",
        "       B  Back",
        "       F  Forward",
        "       R  Reload",
        "       S  Bookmark",
        "       M  Bookmarks",
        "       H  History",
        "       D  Download",
        "       G  Home",
        "       Q  Quit",
        "",
        "       Enjoy the Retro Internet!",
    ]

    links = []
    scroll = 0


def fetch(url, add_to_history=True):
    global current_url, page_title
    global page_lines, links, scroll, status

    if url == HOME:
        home_page()
        status = "Home loaded"

        if add_to_history:
            add_history(HOME)

        return

    url = normalize_url(url)

    if not url:
        status = "Invalid URL"
        return

    if not url.startswith(("http://", "https://")):
        status = "Only HTTP and HTTPS are supported"
        return

    try:
        response = session.get(url, timeout=15)
        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "html" not in content_type and "text" not in content_type:
            status = "Unsupported content type"
            return

        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup([
            "script", "style", "noscript",
            "svg", "iframe", "canvas"
        ]):
            tag.decompose()

        title_tag = soup.find("title")

        page_title = (
            title_tag.get_text(" ", strip=True)
            if title_tag else response.url
        )

        links = []

        for a in soup.find_all("a", href=True):
            label = a.get_text(" ", strip=True)
            target = urljoin(response.url, a["href"])

            if not label:
                label = target

            if target.startswith(("http://", "https://")):
                links.append((label, target))

        raw = soup.get_text("\n", strip=True)

        page_lines = []

        for line in raw.splitlines():
            line = " ".join(line.split())

            if line:
                page_lines.append(line)

        page_lines.extend(["", "----- LINKS -----", ""])

        for i, (label, target) in enumerate(links, 1):
            page_lines.append(f"[{i}] {label}")

        current_url = response.url
        scroll = 0

        if add_to_history:
            globals()["add_history"](current_url)

        status = f"HTTP {response.status_code} | Loaded"

    except requests.RequestException as error:
        page_title = "Connection Error"
        page_lines = [
            "Could not load the page.",
            "",
            str(error),
            "",
            "Check your internet connection."
        ]
        links = []
        status = "Connection error"


def safe_add(stdscr, y, x, text, attr=0):
    height, width = stdscr.getmaxyx()

    if y < 0 or y >= height or x < 0 or x >= width:
        return

    available = width - x - 1

    if available <= 0:
        return

    try:
        stdscr.addnstr(
            y, x, str(text), available, attr
        )
    except curses.error:
        pass


def prompt(stdscr, message):
    height, width = stdscr.getmaxyx()

    if height < 3 or width < 10:
        return ""

    row = height - 2

    try:
        stdscr.move(row, 0)
        stdscr.clrtoeol()
        stdscr.addnstr(row, 0, message, width - 1)
        stdscr.refresh()
    except curses.error:
        return ""

    curses.echo()

    try:
        start = min(len(message), width - 2)
        max_bytes = max(1, width - start - 2)

        value = stdscr.getstr(
            row, start, max_bytes
        )

        result = value.decode(
            "utf-8", errors="replace"
        ).strip()

    except curses.error:
        result = ""

    finally:
        curses.noecho()

    return result


def select_list(stdscr, title, items):
    if not items:
        return None

    selected = 0
    top = 0

    while True:
        stdscr.erase()
        height, width = stdscr.getmaxyx()

        safe_add(stdscr, 0, 0, title, curses.A_BOLD)

        visible = max(1, height - 4)

        if selected < top:
            top = selected

        if selected >= top + visible:
            top = selected - visible + 1

        for row, index in enumerate(
            range(top, min(len(items), top + visible)), 2
        ):
            prefix = " > " if index == selected else "   "
            safe_add(
                stdscr,
                row,
                0,
                prefix + str(items[index]),
                curses.A_REVERSE if index == selected else 0
            )

        safe_add(
            stdscr,
            height - 1,
            0,
            "UP/DOWN: Select | ENTER: Open | ESC: Back",
            curses.A_DIM
        )

        stdscr.refresh()
        key = stdscr.getch()

        if key == curses.KEY_UP:
            selected = (selected - 1) % len(items)

        elif key == curses.KEY_DOWN:
            selected = (selected + 1) % len(items)

        elif key in (10, 13, curses.KEY_ENTER):
            return selected

        elif key == 27:
            return None


def select_link(stdscr):
    global status

    if not links:
        status = "No links on this page"
        return None

    items = [
        f"[{i+1}] {label}"
        for i, (label, target) in enumerate(links)
    ]

    index = select_list(
        stdscr, "=== RETRO LINK SELECTOR ===", items
    )

    if index is None:
        return None

    return links[index][1]


def open_bookmarks(stdscr):
    global status

    if not bookmarks:
        status = "No bookmarks saved"
        return

    index = select_list(
        stdscr, "=== BOOKMARKS ===", bookmarks
    )

    if index is not None:
        fetch(bookmarks[index])


def open_history(stdscr):
    global status

    if not history:
        status = "History is empty"
        return

    items = history[-100:]

    index = select_list(
        stdscr, "=== HISTORY ===", items
    )

    if index is not None:
        fetch(items[index])


def go_back():
    global history_index

    if history_index > 0:
        history_index -= 1
        fetch(history[history_index], False)


def go_forward():
    global history_index

    if history_index < len(history) - 1:
        history_index += 1
        fetch(history[history_index], False)


def download_file(stdscr):
    global status

    if current_url == HOME:
        status = "Nothing to download"
        return

    try:
        response = session.get(
            current_url, timeout=20, stream=True
        )
        response.raise_for_status()

        name = current_url.split("/")[-1].split("?")[0]

        if not name or "." not in name:
            name = "webpage.html"

        name = "".join(
            c for c in name
            if c.isalnum() or c in "._-"
        )

        if not name:
            name = "webpage.html"

        path = DOWNLOADS / name

        counter = 1
        while path.exists():
            path = DOWNLOADS / f"{counter}_{name}"
            counter += 1

        with open(path, "wb") as file:
            for chunk in response.iter_content(8192):
                if chunk:
                    file.write(chunk)

        status = f"Downloaded: {path.name}"

    except Exception as error:
        status = "Download error: " + str(error)[:50]


def draw(stdscr):
    stdscr.erase()
    height, width = stdscr.getmaxyx()

    if height < 6 or width < 20:
        safe_add(stdscr, 0, 0, "Terminal too small!")
        stdscr.refresh()
        return

    safe_add(
        stdscr, 0, 0,
        f" PYBROWSER RETRO v{VERSION} ".ljust(width - 1, "="),
        curses.A_BOLD
    )

    safe_add(stdscr, 1, 0, "URL: " + current_url)
    safe_add(stdscr, 2, 0, "-" * (width - 1))

    safe_add(stdscr, 3, 2, page_title, curses.A_BOLD)

    safe_add(stdscr, 4, 0, "-" * (width - 1))

    available = height - 8

    for i in range(available):
        index = scroll + i

        if index >= len(page_lines):
            break

        safe_add(stdscr, i + 5, 2, page_lines[index])

    safe_add(
        stdscr, height - 2, 0,
        status[:width - 1], curses.A_DIM
    )

    safe_add(
        stdscr, height - 1, 0,
        "O:Open /:Search L:Links B:Back F:Forward Q:Quit",
        curses.A_BOLD
    )

    stdscr.refresh()


def main(stdscr):
    global scroll, status, history_index

    curses.curs_set(0)
    stdscr.keypad(True)

    if history:
        history_index = len(history) - 1
        fetch(history[-1], False)
    else:
        home_page()
        add_history(HOME)

    while True:
        draw(stdscr)
        key = stdscr.getch()

        if key in (ord("q"), ord("Q")):
            break

        elif key in (curses.KEY_DOWN,):
            scroll = min(
                scroll + 1,
                max(0, len(page_lines) - 1)
            )

        elif key == curses.KEY_UP:
            scroll = max(0, scroll - 1)

        elif key == curses.KEY_NPAGE:
            scroll += 10

        elif key == curses.KEY_PPAGE:
            scroll = max(0, scroll - 10)

        elif key in (ord("o"), ord("O")):
            address = prompt(stdscr, "Open URL: ")

            if address:
                fetch(address)

        elif key == ord("/"):
            query = prompt(stdscr, "Search: ")

            if query:
                fetch(
                    "https://html.duckduckgo.com/html/?q="
                    + quote(query)
                )

        elif key in (ord("l"), ord("L")):
            target = select_link(stdscr)

            if target:
                fetch(target)

        elif key in (
            ord("b"), ord("B"),
            curses.KEY_BACKSPACE, 127
        ):
            go_back()

        elif key in (ord("f"), ord("F")):
            go_forward()

        elif key in (ord("r"), ord("R")):
            fetch(current_url, False)

        elif key in (ord("g"), ord("G")):
            fetch(HOME)

        elif key in (ord("s"), ord("S")):
            if current_url != HOME:
                if current_url not in bookmarks:
                    bookmarks.append(current_url)
                    save_json(BOOKMARK_FILE, bookmarks)
                    status = "Bookmark saved!"
                else:
                    status = "Already bookmarked"

        elif key in (ord("m"), ord("M")):
            open_bookmarks(stdscr)

        elif key in (ord("h"), ord("H")):
            open_history(stdscr)

        elif key in (ord("d"), ord("D")):
            download_file(stdscr)

        elif key == curses.KEY_HOME:
            scroll = 0


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        print("\nPyBrowser closed.")
