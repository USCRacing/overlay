from PyQt6.QtCore import QEvent, QObject, QStringListModel, Qt, pyqtSignal
from PyQt6.QtWidgets import QCompleter, QDoubleSpinBox, QSlider, QSpinBox

import utils.theme as T


def _normalize(text):
    return "".join(ch.lower() if ch.isalnum() else " " for ch in text).strip()


def _tokens(text):
    return [token for token in _normalize(text).split() if token]


def _is_subsequence(needle, haystack):
    pos = 0
    penalty = 0
    for char in needle:
        found = haystack.find(char, pos)
        if found < 0:
            return None
        penalty += found - pos
        pos = found + 1
    return penalty


def _channel_meta(name):
    tokens = _tokens(name)
    return {
        "name": name,
        "key": name.lower(),
        "tokens": tokens,
        "haystack": " ".join(tokens),
        "compact": "".join(tokens),
        "acronym": "".join(token[0] for token in tokens if token),
    }


def _score_channel_meta(meta, query_tokens):
    if not query_tokens:
        return 0

    total = 0
    for query_token in query_tokens:
        best = None
        if query_token in meta["tokens"]:
            best = 1200
        elif any(token.startswith(query_token) for token in meta["tokens"]):
            best = 1000
        elif query_token in meta["haystack"]:
            best = 800 - meta["haystack"].find(query_token)
        elif meta["acronym"].startswith(query_token) or query_token in meta["acronym"]:
            best = 700 - max(0, meta["acronym"].find(query_token))
        else:
            token_penalties = [
                penalty
                for token in meta["tokens"]
                if (penalty := _is_subsequence(query_token, token)) is not None
            ]
            compact_penalty = _is_subsequence(query_token, meta["compact"])
            if token_penalties:
                best = 560 - min(token_penalties)
            elif compact_penalty is not None:
                best = 420 - compact_penalty
        if best is None:
            return None
        total += best

    return total - len(meta["haystack"]) * 0.05


def fuzzy_channel_score(name, query):
    return _score_channel_meta(_channel_meta(name), _tokens(query))


def filter_channel_names(names, query, limit=None):
    metas = [_channel_meta(name) for name in names]
    return filter_channel_meta(metas, query, limit=limit)


def filter_channel_meta(metas, query, limit=None):
    query_tokens = _tokens(query)
    if not query_tokens:
        results = [meta["name"] for meta in metas]
        return results[:limit] if limit else results

    scored = []
    for meta in metas:
        score = _score_channel_meta(meta, query_tokens)
        if score is not None:
            scored.append((score, meta["key"], meta["name"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    results = [name for _score, _key, name in scored]
    return results[:limit] if limit else results


def _completer_popup_qss():
    return f"""
QListView {{
    background-color: {T.BG_SURFACE};
    border: 1px solid {T.BORDER_DEFAULT};
    color: {T.TEXT_PRIMARY};
    outline: none;
    padding: 2px;
}}
QListView::item {{
    background-color: {T.BG_SURFACE};
    padding: 5px 8px;
    min-height: 20px;
}}
QListView::item:hover {{
    background-color: {T.BG_HOVER};
}}
QListView::item:selected {{
    background-color: {T.ACCENT_MUTED};
    color: {T.TEXT_PRIMARY};
}}
"""


class ChannelCompleter(QObject):
    channel_selected = pyqtSignal(str)

    def __init__(self, line_edit, include_empty=True, max_results=80, parent=None):
        super().__init__(parent or line_edit)
        self.line_edit = line_edit
        self.include_empty = include_empty
        self.max_results = max_results
        self.channels = []
        self._channel_meta = []
        self._updating = False

        self.model = QStringListModel(self)
        self.completer = QCompleter(self.model, self)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer.setMaxVisibleItems(8)
        self.completer.popup().setStyleSheet(_completer_popup_qss())

        self.line_edit.setCompleter(self.completer)
        self.line_edit.setClearButtonEnabled(include_empty)
        self.line_edit.textEdited.connect(self._on_text_edited)
        self.line_edit.textChanged.connect(self._on_text_changed)
        self.line_edit.returnPressed.connect(self.commit_current_text)
        self.line_edit.installEventFilter(self)
        self.completer.activated[str].connect(self.set_current_channel)

    def set_channels(self, channels):
        self.channels = sorted(channels, key=lambda value: value.lower())
        self._channel_meta = [_channel_meta(name) for name in self.channels]
        self._set_model_items(self.channels[: self.max_results])
        current = self.line_edit.text().strip()
        if current and current not in self.channels:
            self.set_current_channel("" if self.include_empty else self._first_channel())
        elif not current and not self.include_empty:
            self.set_current_channel(self._first_channel())

    def set_current_channel(self, channel):
        channel = channel or ""
        if not channel and not self.include_empty:
            channel = self._first_channel()
        self._updating = True
        try:
            self.line_edit.setText(channel)
            self.line_edit.setCursorPosition(len(channel))
            self.completer.popup().hide()
        finally:
            self._updating = False
        self.channel_selected.emit(channel)

    def current_text(self):
        return self.line_edit.text().strip()

    def current_channel(self):
        text = self.current_text()
        return text if text else None

    def commit_current_text(self):
        text = self.current_text()
        if not text:
            if self.include_empty:
                self.set_current_channel("")
            return
        if text in self.channels:
            self.set_current_channel(text)
            return

        matches = filter_channel_meta(self._channel_meta, text, limit=1)
        if matches:
            self.set_current_channel(matches[0])

    def show_all(self):
        if not self.channels:
            return
        self._set_model_items(self.channels[: self.max_results])
        self.completer.setCompletionPrefix("")
        self.completer.complete()

    def _first_channel(self):
        return self.channels[0] if self.channels else ""

    def _on_text_edited(self, text):
        self._set_model_items(filter_channel_meta(self._channel_meta, text, self.max_results))
        self.completer.setCompletionPrefix("")
        if text.strip() or self.channels:
            self.completer.complete()

    def _on_text_changed(self, text):
        if self._updating:
            return
        if not text.strip() and self.include_empty:
            self.channel_selected.emit("")

    def _set_model_items(self, items):
        self.model.setStringList(items)

    def eventFilter(self, obj, event):
        if obj == self.line_edit and event.type() in (
            QEvent.Type.FocusIn,
            QEvent.Type.MouseButtonPress,
        ):
            if not self.line_edit.text().strip():
                self.show_all()
        return super().eventFilter(obj, event)


def attach_channel_completer(line_edit, channels=None, include_empty=True, max_results=80):
    completer = ChannelCompleter(
        line_edit,
        include_empty=include_empty,
        max_results=max_results,
        parent=line_edit,
    )
    if channels:
        completer.set_channels(channels)
    return completer


class NoWheelSlider(QSlider):
    def wheelEvent(self, event):
        event.ignore()


class NoWheelSpinBox(QSpinBox):
    def wheelEvent(self, event):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def wheelEvent(self, event):
        event.ignore()
