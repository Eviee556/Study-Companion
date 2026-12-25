"""The reading surface: shows text, highlights the spoken word, click a word to jump there."""
from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, QEasingCurve, Qt, Signal
from PySide6.QtGui import QColor, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QTextEdit

from .text import Token, token_at, tokenize


class ReaderView(QTextEdit):
    wordClicked = Signal(int)
    textEdited = Signal()
    sideChanged = Signal(int)   # side margin of the text column, so the title above can line up

    def __init__(self):
        super().__init__()
        self.setObjectName("Reader")
        self.setReadOnly(True)
        self.setAcceptRichText(False)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.viewport().setCursor(Qt.PointingHandCursor)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.tokens: list[Token] = []
        self.current = -1
        self.editing = False
        self.dim_spoken = True
        self.measure = 72          # max characters per line
        self.line_height = 165     # percent
        self.colors = {"mark": QColor("#f1cf4a"), "spoken": QColor("#888"), "text": QColor("#222"),
                       "on_mark": QColor("#1d1b18")}
        self._press_pos = None
        self._scroll_anim = QPropertyAnimation(self.verticalScrollBar(), b"value", self)
        self._scroll_anim.setDuration(380)
        self._scroll_anim.setEasingCurve(QEasingCurve.OutCubic)
        self.document().setDocumentMargin(4)
        self.textChanged.connect(self._on_changed)
        self.set_font("Georgia", 18)

    # ---------------------------------------------------------------- content
    def set_reading_text(self, text: str):
        self.blockSignals(True)
        self.setPlainText(text)
        self.blockSignals(False)
        self._apply_block_format()
        self.tokens = tokenize(self.toPlainText())
        self.current = -1
        self.setExtraSelections([])
        self.verticalScrollBar().setValue(0)

    def reading_text(self) -> str:
        return self.toPlainText()

    def set_editing(self, on: bool):
        self.editing = on
        self.setReadOnly(not on)
        self.setTextInteractionFlags(Qt.TextEditorInteraction if on else Qt.TextSelectableByMouse)
        self.viewport().setCursor(Qt.IBeamCursor if on else Qt.PointingHandCursor)
        self.setProperty("editing", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        if on:
            self.setExtraSelections([])
            self.setFocus()
            c = self.textCursor()
            c.movePosition(QTextCursor.End)
            self.setTextCursor(c)
        else:
            self.tokens = tokenize(self.toPlainText())
            self._apply_block_format()
            self.highlight(min(self.current, len(self.tokens) - 1))

    def _on_changed(self):
        if self.editing:
            self.textEdited.emit()

    # ---------------------------------------------------------------- appearance
    def set_font(self, family: str, size: int):
        f = QFont(family)
        f.setPointSizeF(size)
        f.setStyleStrategy(QFont.PreferAntialias)
        # a widget-level style sheet wins over the app-wide one, so theme changes keep this font
        self.setStyleSheet(f"#Reader {{ font-family: '{family}'; font-size: {size}pt; }}")
        self.setFont(f)
        self.document().setDefaultFont(f)
        self._apply_block_format()
        self._update_margins()

    def set_line_height(self, pct: int):
        self.line_height = pct
        self._apply_block_format()

    def set_measure(self, chars: int):
        self.measure = chars
        self._update_margins()

    def set_colors(self, text: str, muted: str, mark: str, on_mark: str):
        self.colors = {"mark": QColor(mark), "spoken": QColor(muted), "text": QColor(text), "on_mark": QColor(on_mark)}
        self.highlight(self.current)

    def _apply_block_format(self):
        cur = QTextCursor(self.document())
        cur.select(QTextCursor.Document)
        fmt = QTextBlockFormat()
        fmt.setLineHeight(float(self.line_height), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        fmt.setBottomMargin(0)
        cur.mergeBlockFormat(fmt)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._update_margins()

    def _update_margins(self):
        avg = self.fontMetrics().averageCharWidth() or 9
        target = int(avg * self.measure)
        side = max(16, (self.width() - target) // 2)
        self.setViewportMargins(side, 18, side, 18)
        self.document().setTextWidth(self.viewport().width())   # the margins changed after the wrap width was set
        self.sideChanged.emit(side)

    # ---------------------------------------------------------------- highlighting
    def highlight(self, index: int):
        self.current = index
        if self.editing or index < 0 or index >= len(self.tokens):
            self.setExtraSelections([])
            return
        tok = self.tokens[index]
        sels = []
        if self.dim_spoken and tok.start > 0:
            s = QTextEdit.ExtraSelection()
            c = QTextCursor(self.document())
            c.setPosition(0)
            c.setPosition(tok.start, QTextCursor.KeepAnchor)
            s.cursor = c
            f = QTextCharFormat()
            f.setForeground(self.colors["spoken"])
            s.format = f
            sels.append(s)
        s = QTextEdit.ExtraSelection()
        c = QTextCursor(self.document())
        c.setPosition(tok.start)
        c.setPosition(tok.end, QTextCursor.KeepAnchor)
        s.cursor = c
        f = QTextCharFormat()
        f.setBackground(self.colors["mark"])
        f.setForeground(self.colors["on_mark"])
        f.setProperty(QTextFormat.FullWidthSelection, False)
        s.format = f
        sels.append(s)
        self.setExtraSelections(sels)
        self._follow(tok.start)

    def _follow(self, pos: int):
        c = QTextCursor(self.document())
        c.setPosition(pos)
        rect = self.cursorRect(c)
        vh = self.viewport().height()
        if rect.top() < vh * 0.18 or rect.bottom() > vh * 0.72:
            sb = self.verticalScrollBar()
            target = max(0, min(sb.maximum(), sb.value() + rect.top() - int(vh * 0.35)))
            if abs(target - sb.value()) > 2:
                self._scroll_anim.stop()
                self._scroll_anim.setStartValue(sb.value())
                self._scroll_anim.setEndValue(target)
                self._scroll_anim.start()

    # ---------------------------------------------------------------- click to jump
    def mousePressEvent(self, e):
        self._press_pos = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self.editing or self._press_pos is None or e.button() != Qt.LeftButton:
            return
        if (e.position().toPoint() - self._press_pos).manhattanLength() > 4 or self.textCursor().hasSelection():
            return  # it was a drag-select
        pos = self.cursorForPosition(e.position().toPoint()).position()
        if self.tokens:
            self.wordClicked.emit(token_at(self.tokens, pos))
