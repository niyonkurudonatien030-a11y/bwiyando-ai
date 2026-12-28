"""
Urubuga - a real desktop web browser in one Python file.

INSTALL (once):   pip install PyQt6 PyQt6-WebEngine
RUN:              python browser.py
OPEN A PAGE:      python browser.py https://www.ur.ac.rw

How it works
    PyQt6            draws the window: tabs, buttons, address bar, menus.
    Qt WebEngine     is Chromium packaged for apps. It downloads each page and
                     runs its HTML, CSS and JavaScript.
    SQLite and JSON  keep your history, bookmarks and settings on disk.

To rename the browser or change its colours, edit the constants below.
"""

import html
import ipaddress
import json
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

try:
    from PyQt6.QtCore import (
        QEvent, QLockFile, QObject, QStandardPaths, QStringListModel, Qt, QTimer,
        QUrl)
    from PyQt6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence
    from PyQt6.QtWebEngineCore import (
        QWebEngineDownloadRequest, QWebEnginePage, QWebEngineProfile,
        QWebEngineSettings, QWebEngineUrlRequestInterceptor)
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWidgets import (
        QApplication, QCompleter, QDialog, QFileDialog, QHBoxLayout, QLabel,
        QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
        QMessageBox, QProgressBar, QPushButton, QScrollArea, QTabWidget,
        QToolBar, QToolButton, QVBoxLayout, QWidget)
except ImportError as error:
    sys.exit(f"A library is missing ({error}).\n"
             "Install it with:  pip install PyQt6 PyQt6-WebEngine")


# ------------------------------------------------------------ constants

APP_NAME = "Urubuga"

BLUE, GOLD, GREEN, RED, ORANGE = (
    "#12407A", "#F2B705", "#1E8449", "#C0392B", "#E67E22")

# name: (address, name of the search parameter)
SEARCH_ENGINES = {
    "DuckDuckGo": ("https://duckduckgo.com/", "q"),
    "Google": ("https://www.google.com/search", "q"),
    "Bing": ("https://www.bing.com/search", "q"),
    "Wikipedia": ("https://en.wikipedia.org/w/index.php", "search"),
}

# Requests to these domains (and their subdomains) are blocked.
TRACKERS = {
    "doubleclick.net", "googlesyndication.com", "googleadservices.com",
    "google-analytics.com", "googletagservices.com", "adnxs.com",
    "scorecardresearch.com", "taboola.com", "outbrain.com", "criteo.com",
    "criteo.net", "hotjar.com", "amazon-adsystem.com", "pubmatic.com",
    "rubiconproject.com", "quantserve.com", "adsrvr.org", "moatads.com",
}

DEFAULT_SETTINGS = {
    "engine": "DuckDuckGo",
    "block_trackers": True,
    "dark_pages": False,
    "restore_session": True,
    "session": [],
    "wipe_on_start": False,
}

DEFAULT_BOOKMARKS = [
    ("https://www.wikipedia.org/", "Wikipedia"),
    ("https://www.youtube.com/", "YouTube"),
    ("https://github.com/", "GitHub"),
    ("https://developer.mozilla.org/", "MDN Web Docs"),
]


# ------------------------------------------------------------ plain logic

def search_url(text, engine):
    address, parameter = SEARCH_ENGINES.get(
        engine, SEARCH_ENGINES["DuckDuckGo"])
    return f"{address}?{parameter}={quote_plus(text)}"


def address_to_url(text, engine):
    """Turn what was typed in the address bar into a URL or a web search."""
    text = text.strip()
    if not text:
        return ""
    if re.match(r"^(https?|file)://", text, re.I) or text == "about:blank":
        return text
    if re.search(r"\s", text):
        return search_url(text, engine)

    # Split "host:port/path" to see whether the host looks like a website.
    match = re.match(r"^(\[[0-9a-fA-F:]+\]|[^/:?#]+)(:\d+)?([/?#].*)?$", text)
    if not match:
        return search_url(text, engine)
    host = match.group(1)
    if host.lower() == "localhost":
        return "http://" + text
    try:
        ipaddress.ip_address(host.strip("[]"))
        return "http://" + text
    except ValueError:
        pass
    last_part = host.rstrip(".").rsplit(".", 1)[-1]
    is_domain = ("." in host.strip(".") and ".." not in host
                 and "@" not in host
                 and (re.fullmatch(r"[^\W\d_]{2,}", last_part)
                      or last_part.lower().startswith("xn--")))
    return "https://" + text if is_domain else search_url(text, engine)


def is_tracker(host):
    parts = host.lower().split(".")
    return any(".".join(parts[i:]) in TRACKERS for i in range(len(parts)))


def readable_size(number):
    for unit in ("B", "KB", "MB", "GB"):
        if number < 1024 or unit == "GB":
            return f"{number:.0f} {unit}" if unit == "B" else f"{number:.1f} {unit}"
        number /= 1024


def home_html(bookmarks, engine):
    """The page shown in a new tab."""
    address, parameter = SEARCH_ENGINES.get(
        engine, SEARCH_ENGINES["DuckDuckGo"])
    colours = [BLUE, GREEN, RED, ORANGE, GOLD]
    tiles = "".join(
        f'<a href="{html.escape(url)}" style="--c:{colours[i % 5]}">'
        f'{html.escape(title)}</a>'
        for i, (url, title) in enumerate(bookmarks[:12]))
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>New tab</title>
<meta name="viewport" content="width=device-width">
<style>
*{{box-sizing:border-box}}
body{{margin:0;min-height:100vh;background:#fff;color:#1b2430;
     font:16px/1.5 "Segoe UI",Roboto,"Noto Sans",Arial,sans-serif}}
.band{{height:20px;background:repeating-linear-gradient(135deg,
     {BLUE} 0 20px,{GOLD} 20px 40px,{GREEN} 40px 60px,
     {RED} 60px 80px,{ORANGE} 80px 100px)}}
main{{max-width:720px;margin:0 auto;padding:13vh 24px 40px}}
h1{{margin:0 0 20px;font-size:44px;line-height:1.1;color:{BLUE}}}
form{{display:flex;gap:8px}}
input{{flex:1;min-width:0;padding:14px 16px;font:inherit;
      border:2px solid {BLUE};border-radius:8px}}
button{{padding:0 24px;font:inherit;font-weight:600;color:#fff;
       background:{BLUE};border:0;border-radius:8px;cursor:pointer}}
:focus-visible{{outline:3px solid {GOLD};outline-offset:2px}}
nav{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));
    gap:12px;margin-top:36px}}
nav a{{padding:14px;color:inherit;text-decoration:none;background:#f3f5f8;
      border-bottom:4px solid var(--c);border-radius:6px;
      overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
nav a:hover{{background:#e6ebf2}}
</style>
<div class="band"></div>
<main><h1>{APP_NAME}</h1>
<form action="{address}"><input name="{parameter}" autofocus required
 aria-label="Search the web" placeholder="Search with {html.escape(engine)}">
<button>Search</button></form>
<nav>{tiles}</nav></main></html>"""


class Store:
    """History, bookmarks and settings, saved in one folder."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "browser.db")
        is_new = not self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='bookmarks'").fetchone()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS history(
                url TEXT PRIMARY KEY, title TEXT, visits INTEGER, last REAL);
            CREATE TABLE IF NOT EXISTS bookmarks(
                url TEXT PRIMARY KEY, title TEXT, added REAL);
        """)
        if is_new:
            for url, title in DEFAULT_BOOKMARKS:
                self.add_bookmark(url, title)
        self.settings = dict(DEFAULT_SETTINGS)
        try:
            saved = json.loads(
                (self.folder / "settings.json").read_text("utf-8"))
            self.settings.update(
                {k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
        except (OSError, ValueError, AttributeError):
            pass    # first run, or a damaged file: use the defaults
        if self.settings["engine"] not in SEARCH_ENGINES:
            self.settings["engine"] = DEFAULT_SETTINGS["engine"]

    def save_settings(self):
        (self.folder / "settings.json").write_text(
            json.dumps(self.settings, indent=2), "utf-8")

    def add_visit(self, url, title):
        with self.db:
            self.db.execute(
                """INSERT INTO history VALUES(?,?,1,?)
                   ON CONFLICT(url) DO UPDATE SET title=excluded.title,
                   visits=visits+1, last=excluded.last""",
                (url, title or url, time.time()))

    def history(self, words="", limit=500):
        return self._find("history", "last DESC", words, limit)

    def bookmarks(self, words="", limit=500):
        return self._find("bookmarks", "added", words, limit)

    def suggest(self, words):
        return [url for url, _ in
                self._find("history", "visits DESC, last DESC", words, 8)]

    def _find(self, table, order, words, limit):
        # instr() is a plain text search, so % and _ need no special care.
        return self.db.execute(
            f"""SELECT url, title FROM {table}
                WHERE instr(lower(url), lower(?1))
                   OR instr(lower(title), lower(?1))
                ORDER BY {order} LIMIT ?2""", (words, limit)).fetchall()

    def add_bookmark(self, url, title):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO bookmarks VALUES(?,?,?)",
                            (url, title or url, time.time()))

    def is_bookmarked(self, url):
        return self.db.execute("SELECT 1 FROM bookmarks WHERE url=?",
                               (url,)).fetchone() is not None

    def remove(self, table, url):
        assert table in ("history", "bookmarks")
        with self.db:
            self.db.execute(f"DELETE FROM {table} WHERE url=?", (url,))

    def clear_history(self):
        with self.db:
            self.db.execute("DELETE FROM history")


# ------------------------------------------------------------ web engine

class TrackerBlocker(QWebEngineUrlRequestInterceptor):
    """Chromium asks this object about every request before sending it."""

    def __init__(self, store, parent):
        super().__init__(parent)
        self.store = store

    def interceptRequest(self, info):
        if (self.store.settings["block_trackers"]
                and is_tracker(info.requestUrl().host())
                and not is_tracker(info.firstPartyUrl().host())):
            info.block(True)


class WebView(QWebEngineView):
    """One web page. Each tab holds one of these."""

    def __init__(self, window):
        super().__init__(window)
        self.window_ref = window
        self.setPage(QWebEnginePage(window.profile, self))

    def createWindow(self, kind):
        # Called when a page opens a link in a new tab or window.
        background = (
            kind == QWebEnginePage.WebWindowType.WebBrowserBackgroundTab)
        return self.window_ref.new_tab(load=False, background=background)


class AddressBar(QLineEdit):
    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)


# ------------------------------------------------------------ dialogs

class ListDialog(QDialog):
    """Searchable list, used for both History and Bookmarks."""

    def __init__(self, window, table):
        super().__init__(window)
        self.window_ref, self.table = window, table
        self.store = window.browser.store
        self.setWindowTitle(table.capitalize())
        self.resize(640, 480)

        self.filter = QLineEdit(placeholderText=f"Search {table}")
        self.filter.textChanged.connect(self.refresh)
        self.list = QListWidget()
        self.list.itemActivated.connect(self.open_item)
        open_button = QPushButton("Open")
        open_button.clicked.connect(
            lambda: self.open_item(self.list.currentItem()))
        delete_button = QPushButton("Delete")
        delete_button.clicked.connect(self.delete_item)

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(delete_button)
        buttons.addWidget(open_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.filter)
        layout.addWidget(self.list)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self):
        self.list.clear()
        for url, title in getattr(self.store, self.table)(self.filter.text()):
            item = QListWidgetItem(f"{title}\n{url}")
            item.setData(Qt.ItemDataRole.UserRole, url)
            self.list.addItem(item)

    def open_item(self, item):
        if item:
            self.window_ref.new_tab(item.data(Qt.ItemDataRole.UserRole))
            self.accept()

    def delete_item(self):
        item = self.list.currentItem()
        if item:
            self.store.remove(self.table, item.data(Qt.ItemDataRole.UserRole))
            self.refresh()
            self.window_ref.browser.bookmarks_changed()


class DownloadRow(QWidget):
    def __init__(self, request):
        super().__init__()
        self.request = request
        self.path = Path(request.downloadDirectory()) / request.downloadFileName()
        self.finished = False
        self.completed = False
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.bar = QProgressBar()
        self.button = QPushButton("Cancel")
        self.button.clicked.connect(self.press)
        side = QVBoxLayout()
        side.addWidget(self.label)
        side.addWidget(self.bar)
        layout = QHBoxLayout(self)
        layout.addLayout(side, 1)
        layout.addWidget(self.button)
        request.receivedBytesChanged.connect(self.progress)
        request.stateChanged.connect(self.state_changed)
        self.progress()

    def progress(self):
        if self.finished:
            return
        done, total = self.request.receivedBytes(), self.request.totalBytes()
        if total > 0:
            self.bar.setRange(0, 100)
            self.bar.setValue(int(done * 100 / total))
            size = f"{readable_size(done)} of {readable_size(total)}"
        else:
            self.bar.setRange(0, 0)     # size unknown: moving bar
            size = readable_size(done)
        self.label.setText(f"{self.path.name}  ({size})")

    def state_changed(self, state):
        states = QWebEngineDownloadRequest.DownloadState
        if state == states.DownloadCompleted:
            self.completed, note = True, "finished"
        elif state == states.DownloadCancelled:
            note = "cancelled"
        elif state == states.DownloadInterrupted:
            note = "failed: " + self.request.interruptReasonString()
        else:
            return
        self.finished = True
        self.label.setText(f"{self.path.name}  ({note})")
        self.bar.setRange(0, 100)
        self.bar.setValue(100 if self.completed else 0)
        self.button.setText("Show folder")

    def press(self):
        if self.finished:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path.parent)))
        else:
            self.request.cancel()


class DownloadsWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Downloads - {APP_NAME}")
        self.resize(560, 360)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.rows = []
        inside = QWidget()
        self.column = QVBoxLayout(inside)
        self.empty = QLabel("Files you download will be listed here.")
        self.column.addWidget(self.empty)
        self.column.addStretch()
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inside)
        QVBoxLayout(self).addWidget(area)

    def add(self, request):
        self.empty.hide()
        row = DownloadRow(request)
        self.rows.append(row)
        self.column.insertWidget(0, row)
        self.present()

    def active(self):
        return [row for row in self.rows if not row.finished]

    def present(self):
        self.show()
        self.raise_()
        self.activateWindow()


# ------------------------------------------------------------ main window

class BrowserWindow(QMainWindow):
    def __init__(self, browser, profile, private=False):
        super().__init__()
        self.browser, self.profile, self.private = browser, profile, private
        self.store = browser.store
        self.closed_tabs = []
        self.dev_windows = []
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(1200, 780)
        self.setStyleSheet(self.style_text())
        self.build_tabs()
        self.build_toolbar()
        self.build_bookmark_bar()
        self.build_actions()
        self.statusBar().setSizeGripEnabled(False)

    # ---- building the window

    def style_text(self):
        bar = "#2B2B33" if self.private else BLUE
        return f"""
            QMainWindow {{ background: #ffffff; }}
            QToolBar#main {{ background: {bar}; border: 0; padding: 6px;
                             spacing: 4px; }}
            QToolBar#main QToolButton {{ color: white; font-size: 18px;
                border: 0; border-radius: 6px; padding: 4px 10px; }}
            QToolBar#main QToolButton:hover {{ background: {GREEN}; }}
            QToolBar#main QToolButton:disabled {{ color: #8fa3bd; }}
            QToolBar#main QToolButton::menu-indicator {{ image: none; }}
            QToolBar#main QLabel {{ color: white; font-weight: 600;
                                    padding: 0 6px; }}
            QToolBar#main QLineEdit {{ background: white; color: #1b2430;
                border: 2px solid white; border-radius: 8px;
                padding: 6px 12px; font-size: 14px; }}
            QToolBar#main QLineEdit:focus {{ border-color: {GOLD}; }}
            QToolBar#bookmarks {{ background: #f3f5f8; border: 0;
                                  padding: 2px 6px; }}
            QToolBar#bookmarks QToolButton {{ color: #1b2430; border: 0;
                border-radius: 4px; padding: 4px 8px; }}
            QToolBar#bookmarks QToolButton:hover {{ background: #dbe3ee; }}
            QTabWidget::pane {{ border: 0; }}
            QTabBar {{ background: #e3e8ef; }}
            QTabBar::tab {{ background: #e3e8ef; color: #1b2430;
                padding: 8px 12px; width: 190px;
                border-top: 3px solid transparent; }}
            QTabBar::tab:selected {{ background: white;
                                     border-top-color: {GOLD}; }}
            QStatusBar {{ background: #f3f5f8; color: #1b2430; }}
            QProgressBar#loading {{ border: 0; background: #e3e8ef; }}
            QProgressBar#loading::chunk {{ background: {ORANGE}; }}
        """

    def build_tabs(self):
        self.tabs = QTabWidget(
            documentMode=True, tabsClosable=True, movable=True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(lambda _: self.sync())
        self.tabs.tabBarDoubleClicked.connect(
            lambda index: self.new_tab() if index < 0 else None)

        self.loading = QProgressBar(objectName="loading", textVisible=False)
        self.loading.setFixedHeight(3)

        # Find-in-page bar, hidden until Ctrl+F.
        self.find_bar = QWidget()
        self.find_text = QLineEdit(placeholderText="Find in page")
        self.find_text.textChanged.connect(lambda _: self.find())
        self.find_text.returnPressed.connect(self.find)
        self.find_count = QLabel()
        row = QHBoxLayout(self.find_bar)
        row.setContentsMargins(8, 4, 8, 4)
        row.addWidget(self.find_text)
        row.addWidget(self.find_count)
        for text, action in (("Previous", lambda: self.find(backward=True)),
                             ("Next", lambda: self.find()),
                             ("Close", self.hide_find)):
            button = QPushButton(text)
            button.clicked.connect(lambda _, run=action: run())
            row.addWidget(button)
        row.addStretch()
        self.find_bar.hide()

        centre = QWidget()
        layout = QVBoxLayout(centre)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.loading)
        layout.addWidget(self.tabs)
        layout.addWidget(self.find_bar)
        self.setCentralWidget(centre)

    def build_toolbar(self):
        self.toolbar = QToolBar(objectName="main", movable=False)
        self.toolbar.setContextMenuPolicy(
            Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(self.toolbar)

        def button(text, tip, run):
            action = QAction(text, self)
            action.setToolTip(tip)
            action.triggered.connect(lambda _: run())
            self.toolbar.addAction(action)
            return action

        self.back = button("←", "Back (Alt+Left)", lambda: self.view().back())
        self.forward = button("→", "Forward (Alt+Right)",
                              lambda: self.view().forward())
        self.reload = button("⟳", "Reload (F5)", self.reload_or_stop)
        button("⌂", "Home (Alt+Home)", self.go_home)

        self.security = QLabel()
        self.toolbar.addWidget(self.security)
        self.address = AddressBar(
            placeholderText="Search or type a web address")
        self.address.returnPressed.connect(
            lambda: self.navigate(self.address.text()))
        self.suggestions = QStringListModel(self)
        completer = QCompleter(self.suggestions, self)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.activated[str].connect(self.navigate)
        self.address.setCompleter(completer)
        self.address.textEdited.connect(
            lambda text: self.suggestions.setStringList(
                self.store.suggest(text) if text.strip() else []))
        self.toolbar.addWidget(self.address)

        self.star = button("☆", "Bookmark this page (Ctrl+D)",
                           self.toggle_bookmark)
        button("+", "New tab (Ctrl+T)", self.new_tab)
        if self.private:
            self.toolbar.addWidget(QLabel("Private"))
        self.menu_button = QToolButton(text="☰", toolTip="Menu")
        self.menu_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup)
        self.toolbar.addWidget(self.menu_button)

    def build_bookmark_bar(self):
        self.addToolBarBreak()
        self.bookmark_bar = QToolBar(objectName="bookmarks", movable=False)
        self.bookmark_bar.setContextMenuPolicy(
            Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(self.bookmark_bar)
        self.refresh_bookmarks()

    def refresh_bookmarks(self):
        self.bookmark_bar.clear()
        for url, title in self.store.bookmarks(limit=20):
            short = title if len(title) <= 22 else title[:21] + "…"
            # In button text "&" marks a shortcut letter, so double it.
            action = QAction(short.replace("&", "&&"), self.bookmark_bar)
            action.setToolTip(url)
            action.triggered.connect(lambda _, u=url: self.load(u))
            self.bookmark_bar.addAction(action)

    def build_actions(self):
        menu = QMenu(self)

        def add(text, keys, run, target=menu):
            """Create a command. target=None means keyboard only."""
            action = QAction(text, self)
            action.setShortcuts([QKeySequence(key) for key in keys])
            action.triggered.connect(lambda _: run())
            self.addAction(action)      # makes the shortcut work everywhere
            if target is not None:
                target.addAction(action)
            return action

        def toggle(text, key):
            action = QAction(text, self, checkable=True)
            action.setChecked(self.store.settings[key])
            action.toggled.connect(
                lambda on: self.browser.change_setting(key, on))
            menu.addAction(action)

        add("New tab", ["Ctrl+T"], self.new_tab)
        add("New window", ["Ctrl+N"], self.browser.new_window)
        add("New private window", ["Ctrl+Shift+N"],
            lambda: self.browser.new_window(private=True))
        add("Reopen closed tab", ["Ctrl+Shift+T"], self.reopen_tab)
        menu.addSeparator()
        add("History", ["Ctrl+H"], lambda: ListDialog(self, "history").exec())
        add("Bookmarks", ["Ctrl+Shift+O"],
            lambda: ListDialog(self, "bookmarks").exec())
        add("Downloads", ["Ctrl+J"], self.browser.downloads.present)
        menu.addSeparator()
        add("Find in page", ["Ctrl+F"], self.show_find)
        add("Zoom in", ["Ctrl++", "Ctrl+="], lambda: self.zoom(0.1))
        add("Zoom out", ["Ctrl+-"], lambda: self.zoom(-0.1))
        add("Normal size", ["Ctrl+0"], lambda: self.zoom(None))
        add("Full screen", ["F11"], self.toggle_fullscreen)
        menu.addSeparator()
        add("Open file…", ["Ctrl+O"], self.open_file)
        add("Save page as PDF…", ["Ctrl+P"], self.save_pdf)
        add("View page source", ["Ctrl+U"], lambda: self.view()
            .triggerPageAction(QWebEnginePage.WebAction.ViewSource))
        add("Developer tools", ["F12", "Ctrl+Shift+I"], self.open_devtools)
        menu.addSeparator()

        engines = menu.addMenu("Search engine")
        group = QActionGroup(self)
        for name in SEARCH_ENGINES:
            action = QAction(name, self, checkable=True)
            action.setChecked(name == self.store.settings["engine"])
            action.triggered.connect(
                lambda _, n=name: self.browser.change_setting("engine", n))
            group.addAction(action)
            engines.addAction(action)
        toggle("Block common trackers", "block_trackers")
        toggle("Dark web pages", "dark_pages")
        toggle("Reopen tabs at start", "restore_session")
        add("Clear browsing data…", ["Ctrl+Shift+Del"], self.clear_data)
        menu.addSeparator()
        add("Quit", ["Ctrl+Q"], QApplication.closeAllWindows)

        # Keyboard-only commands
        add("Close tab", ["Ctrl+W"],
            lambda: self.close_tab(self.tabs.currentIndex()), None)
        add("Next tab", ["Ctrl+Tab"], lambda: self.step_tab(1), None)
        add("Previous tab", ["Ctrl+Shift+Tab"],
            lambda: self.step_tab(-1), None)
        add("Address", ["Ctrl+L", "Alt+D"], self.address.setFocus, None)
        add("Bookmark", ["Ctrl+D"], self.toggle_bookmark, None)
        add("Reload", ["F5", "Ctrl+R"], lambda: self.view().reload(), None)
        add("Back", ["Alt+Left"], lambda: self.view().back(), None)
        add("Forward", ["Alt+Right"], lambda: self.view().forward(), None)
        add("Home", ["Alt+Home"], self.go_home, None)
        # Only on in full screen; otherwise web pages must receive Esc.
        self.leave_fullscreen = add("Escape", ["Esc"], self.escape, None)
        self.leave_fullscreen.setEnabled(False)
        for number in range(1, 9):
            add(f"Tab {number}", [f"Ctrl+{number}"],
                lambda i=number - 1: self.tabs.setCurrentIndex(i)
                if i < self.tabs.count() else None, None)
        self.menu_button.setMenu(menu)

    # ---- tabs

    def view(self):
        return self.tabs.currentWidget()

    def new_tab(self, url=None, load=True, background=False):
        view = WebView(self)
        page = view.page()
        view.titleChanged.connect(lambda title: self.title_changed(view, title))
        view.iconChanged.connect(lambda icon: self.tabs.setTabIcon(
            self.tabs.indexOf(view), icon))
        view.urlChanged.connect(lambda _: self.sync(view))
        view.loadStarted.connect(lambda: self.set_loading(view, 0))
        view.loadProgress.connect(lambda n: self.set_loading(view, n))
        view.loadFinished.connect(lambda ok: self.load_finished(view, ok))
        view.renderProcessTerminated.connect(
            lambda status, code: self.page_crashed(view, status))
        page.linkHovered.connect(self.statusBar().showMessage)
        page.fullScreenRequested.connect(self.page_fullscreen)
        page.pdfPrintingFinished.connect(self.pdf_finished)
        page.findTextFinished.connect(self.find_finished)
        if hasattr(page, "permissionRequested"):        # Qt 6.8 and newer
            page.permissionRequested.connect(self.ask_permission)
        else:
            page.featurePermissionRequested.connect(
                lambda origin, feature: self.ask_old_permission(
                    page, origin, feature))
        view.progress = 100

        index = self.tabs.addTab(view, "New tab")
        if not background:
            self.tabs.setCurrentIndex(index)
        if load:
            view.load(QUrl(url) if url else self.browser.home_url())
            if not url and not background:
                self.address.setFocus()
        return view

    def close_tab(self, index):
        view = self.tabs.widget(index)
        if view is None:
            return
        url = view.url()
        if not self.browser.is_home(url) and not url.isEmpty():
            self.closed_tabs.append(url.toString())
        if self.tabs.count() == 1:
            self.close()
            return
        self.tabs.removeTab(index)
        view.deleteLater()

    def reopen_tab(self):
        if self.closed_tabs:
            self.new_tab(self.closed_tabs.pop())

    def step_tab(self, step):
        self.tabs.setCurrentIndex(
            (self.tabs.currentIndex() + step) % self.tabs.count())

    # ---- navigation

    def load(self, url):
        self.view().load(QUrl(url))
        self.view().setFocus()

    def navigate(self, text):
        url = address_to_url(text, self.store.settings["engine"])
        if url:
            self.address.setModified(False)
            self.load(url)

    def go_home(self):
        self.view().load(self.browser.home_url())

    def reload_or_stop(self):
        view = self.view()
        view.stop() if view.progress < 100 else view.reload()

    def set_loading(self, view, percent):
        view.progress = percent
        if view is self.view():
            self.show_progress(view)

    def show_progress(self, view):
        busy = view.progress < 100
        self.loading.setValue(view.progress if busy else 0)
        self.reload.setText("✕" if busy else "⟳")
        self.reload.setToolTip("Stop" if busy else "Reload (F5)")

    def load_finished(self, view, ok):
        view.progress = 100
        url = view.url()
        if ok and not self.private and url.scheme() in ("http", "https"):
            self.store.add_visit(url.toString(), view.title())
        self.sync(view)

    def title_changed(self, view, title):
        index = self.tabs.indexOf(view)
        if index >= 0:
            self.tabs.setTabText(
                index, (title or "New tab").replace("&", "&&"))
            self.tabs.setTabToolTip(index, html.escape(title))
        if view is self.view():
            self.setWindowTitle(f"{title or 'New tab'} - {APP_NAME}")

    def sync(self, view=None):
        """Make the toolbar match the tab that is showing."""
        current = self.view()
        if current is None or (view is not None and view is not current):
            return
        url = current.url()
        home = self.browser.is_home(url)
        typing = self.address.hasFocus() and self.address.isModified()
        if view is None or not typing:
            self.address.setText("" if home else url.toString())
            self.address.setCursorPosition(0)
        self.back.setEnabled(current.history().canGoBack())
        self.forward.setEnabled(current.history().canGoForward())
        self.security.setText(
            {"https": "HTTPS", "http": "Not secure"}.get(url.scheme(), ""))
        colour = GREEN if url.scheme() == "https" else RED
        self.security.setStyleSheet(
            f"background: {colour}; border-radius: 6px; padding: 5px 8px;"
            if self.security.text() else "")
        saved = self.store.is_bookmarked(url.toString())
        self.star.setText("★" if saved else "☆")
        self.setWindowTitle(f"{current.title() or 'New tab'} - {APP_NAME}")
        self.show_progress(current)

    def page_crashed(self, view, status):
        normal = QWebEnginePage.RenderProcessTerminationStatus
        if status != normal.NormalTerminationStatus:
            index = self.tabs.indexOf(view)
            if index >= 0:
                self.tabs.setTabText(index, "Page crashed")
                self.statusBar().showMessage(
                    "This page stopped working. Press F5 to reload it.", 8000)

    # ---- commands

    def toggle_bookmark(self):
        url = self.view().url()
        if url.scheme() not in ("http", "https"):
            return
        address = url.toString()
        if self.store.is_bookmarked(address):
            self.store.remove("bookmarks", address)
        else:
            self.store.add_bookmark(address, self.view().title())
        self.browser.bookmarks_changed()

    def show_find(self):
        self.find_bar.show()
        self.find_text.setFocus()
        self.find_text.selectAll()

    def hide_find(self):
        self.find_bar.hide()
        self.view().findText("")
        self.view().setFocus()

    def find(self, backward=False):
        if backward:
            self.view().findText(self.find_text.text(),
                                 QWebEnginePage.FindFlag.FindBackward)
        else:
            self.view().findText(self.find_text.text())

    def find_finished(self, result):
        if self.find_text.text():
            self.find_count.setText(
                f"{result.activeMatch()} of {result.numberOfMatches()}")
        else:
            self.find_count.clear()

    def zoom(self, step):
        view = self.view()
        factor = 1.0 if step is None else view.zoomFactor() + step
        view.setZoomFactor(max(0.3, min(5.0, factor)))
        self.statusBar().showMessage(
            f"Zoom {round(view.zoomFactor() * 100)}%", 2000)

    def set_fullscreen(self, on):
        parts = (self.toolbar, self.bookmark_bar, self.tabs.tabBar(),
                 self.statusBar(), self.loading)
        for part in parts:
            part.setVisible(not on)
        self.leave_fullscreen.setEnabled(on)
        if on:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()
        elif getattr(self, "was_maximized", False):
            self.showMaximized()
        else:
            self.showNormal()

    def toggle_fullscreen(self):
        self.set_fullscreen(not self.isFullScreen())

    def page_fullscreen(self, request):
        # For example, the full-screen button on a video.
        request.accept()
        self.set_fullscreen(request.toggleOn())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.escape()
        else:
            super().keyPressEvent(event)

    def escape(self):
        if self.isFullScreen():
            self.view().triggerPageAction(
                QWebEnginePage.WebAction.ExitFullScreen)
            self.set_fullscreen(False)
        elif self.find_bar.isVisible():
            self.hide_find()
        elif self.address.hasFocus():
            self.address.setModified(False)
            self.sync()
            self.view().setFocus()
        else:
            self.view().stop()

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open file", "",
            "Web files (*.html *.htm *.pdf *.svg *.png *.jpg *.jpeg *.gif "
            "*.webp *.txt);;All files (*)")
        if path:
            self.view().load(QUrl.fromLocalFile(path))

    def save_pdf(self):
        name = re.sub(r'[\\/:*?"<>|]+', " ", self.view().title()).strip()
        path, _ = QFileDialog.getSaveFileName(
            self, "Save page as PDF",
            str(self.browser.download_folder / f"{name[:80] or 'page'}.pdf"),
            "PDF (*.pdf)")
        if path:
            self.view().page().printToPdf(path)

    def pdf_finished(self, path, ok):
        self.statusBar().showMessage(
            f"Saved {path}" if ok else f"Could not save {path}", 8000)

    def open_devtools(self):
        page = self.view().page()
        tools = QWebEngineView()
        tools.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        tools.setPage(QWebEnginePage(self.profile, tools))
        tools.page().setInspectedPage(page)
        tools.setWindowTitle(f"Developer tools - {self.view().title()}")
        tools.resize(1000, 640)
        # Close the tools when their page goes away.
        page.destroyed.connect(tools.close)
        self.dev_windows.append(tools)
        tools.show()

    def ask_permission(self, permission):
        name = self.permission_name(permission.permissionType())
        if self.confirm_permission(permission.origin(), name):
            permission.grant()
        else:
            permission.deny()

    def ask_old_permission(self, page, origin, feature):
        policy = QWebEnginePage.PermissionPolicy
        allowed = self.confirm_permission(origin, self.permission_name(feature))
        page.setFeaturePermission(
            origin, feature, policy.PermissionGrantedByUser if allowed
            else policy.PermissionDeniedByUser)

    @staticmethod
    def permission_name(kind):
        # "MediaAudioCapture" -> "media audio capture"
        return re.sub(r"(?<!^)(?=[A-Z])", " ", kind.name).lower()

    def confirm_permission(self, origin, name):
        answer = QMessageBox.question(
            self, "Permission", f"{origin.host() or 'This page'} asks for: "
            f"{name}.\n\nAllow it?")
        return answer == QMessageBox.StandardButton.Yes

    def clear_data(self):
        answer = QMessageBox.question(
            self, "Clear browsing data",
            "Delete history, cookies and cached files? You will be signed "
            "out of websites. Bookmarks are kept.\n\n"
            "Other data stored by websites is deleted the next time the "
            "browser starts.")
        if answer == QMessageBox.StandardButton.Yes:
            self.browser.clear_data()
            self.statusBar().showMessage("Browsing data cleared", 4000)

    def closeEvent(self, event):
        last = len(self.browser.windows) == 1
        if last and self.browser.downloads.active():
            answer = QMessageBox.question(
                self, "Downloads in progress",
                "Closing now cancels the downloads that are running. Close?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if not self.private:
            urls = [self.tabs.widget(i).url()
                    for i in range(self.tabs.count())]
            self.store.settings["session"] = [
                u.toString() for u in urls
                if u.scheme() in ("http", "https", "file")
                and not self.browser.is_home(u)]
            self.store.save_settings()
        for tools in self.dev_windows:
            tools.close()
            tools.deleteLater()
        self.dev_windows.clear()
        self.browser.window_closed(self)
        event.accept()


# ------------------------------------------------------------ application

class Browser(QObject):
    """Owns the things that every window shares."""

    def __init__(self, app, folder):
        super().__init__(app)
        self.store = Store(folder)
        self.windows = []
        self.download_folder = Path(
            QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DownloadLocation)
            or Path.home())
        self.home_file = self.store.folder / "home.html"
        self.write_home()

        web_data = self.store.folder / "web"
        if self.store.settings["wipe_on_start"]:
            shutil.rmtree(web_data, ignore_errors=True)
            self.store.settings["wipe_on_start"] = False
            self.store.save_settings()

        self.downloads = DownloadsWindow()
        # A named profile keeps cookies, so you stay signed in to websites.
        self.profile = QWebEngineProfile(APP_NAME, self)
        self.profile.setPersistentStoragePath(str(web_data / "storage"))
        self.profile.setCachePath(str(web_data / "cache"))
        self.private_profile = None
        self.prepare(self.profile)

    def prepare(self, profile):
        profile.blocker = TrackerBlocker(self.store, profile)
        profile.setUrlRequestInterceptor(profile.blocker)
        profile.downloadRequested.connect(self.start_download)
        settings, names = profile.settings(), QWebEngineSettings.WebAttribute
        settings.setAttribute(names.FullScreenSupportEnabled, True)
        settings.setAttribute(names.PluginsEnabled, True)       # PDF viewer
        settings.setAttribute(names.ScrollAnimatorEnabled, True)
        # Pages may open a window only after a click: a pop-up blocker.
        settings.setAttribute(names.JavascriptCanOpenWindows, False)
        self.apply_dark(profile)

    def apply_dark(self, profile):
        names = QWebEngineSettings.WebAttribute
        if hasattr(names, "ForceDarkMode"):     # Qt 6.7 and newer
            profile.settings().setAttribute(
                names.ForceDarkMode, self.store.settings["dark_pages"])

    def new_window(self, private=False, urls=()):
        if private and self.private_profile is None:
            # A profile without a name stays in memory only.
            self.private_profile = QWebEngineProfile(self)
            self.prepare(self.private_profile)
        window = BrowserWindow(
            self, self.private_profile if private else self.profile, private)
        self.windows.append(window)
        window.show()
        for url in urls or [None]:
            window.new_tab(url)
        return window

    def window_closed(self, window):
        if window in self.windows:
            self.windows.remove(window)
        if window.private and not any(w.private for w in self.windows):
            # Forget private cookies, once the window's pages are deleted.
            profile, self.private_profile = self.private_profile, None
            window.destroyed.connect(
                lambda: QTimer.singleShot(0, profile.deleteLater))

    def home_url(self):
        return QUrl.fromLocalFile(str(self.home_file))

    def is_home(self, url):
        return url == self.home_url()

    def write_home(self):
        self.home_file.write_text(
            home_html(self.store.bookmarks(), self.store.settings["engine"]),
            "utf-8")

    def bookmarks_changed(self):
        self.write_home()
        for window in self.windows:
            window.refresh_bookmarks()
            window.sync()

    def change_setting(self, key, value):
        self.store.settings[key] = value
        self.store.save_settings()
        if key == "engine":
            self.write_home()
        elif key == "dark_pages":
            for profile in (self.profile, self.private_profile):
                if profile is not None:
                    self.apply_dark(profile)

    def start_download(self, request):
        request.setDownloadDirectory(str(self.download_folder))
        request.accept()
        self.downloads.add(request)

    def clear_data(self):
        self.store.clear_history()
        self.profile.cookieStore().deleteAllCookies()
        self.profile.clearHttpCache()
        self.profile.clearAllVisitedLinks()
        self.change_setting("wipe_on_start", True)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    folder = Path(QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppDataLocation))
    folder.mkdir(parents=True, exist_ok=True)

    # Two copies writing to the same profile would damage it.
    lock = QLockFile(str(folder / "running.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(200):
        QMessageBox.information(
            None, APP_NAME, f"{APP_NAME} is already open. "
            "Press Ctrl+N in it to get another window.")
        return 0

    browser = Browser(app, folder)
    settings = browser.store.settings
    urls = [address_to_url(text, settings["engine"])
            for text in app.arguments()[1:] if not text.startswith("-")]
    if not urls and settings["restore_session"]:
        urls = settings["session"]
    browser.new_window(urls=urls)
    code = app.exec()
    # Delete the closed windows now, before the profile they were using.
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
