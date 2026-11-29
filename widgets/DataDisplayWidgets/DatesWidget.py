"""The other dates of a record, listed in a popup (the card's date block opens it)."""
from qgis.PyQt.QtCore import QLocale, Qt
from qgis.PyQt.QtWidgets import QLabel, QWidget, QVBoxLayout, QHBoxLayout, QFrame

from ...utils.date_helpers import DateHelpers
from ...ui.window_state.popup_helpers import PopupHelpers


class DatesPopupWidget(QWidget):
    """Custom popup widget for displaying additional dates with proper theming."""

    def __init__(self, dates_list, parent=None):
        super().__init__(parent)
        self.dates_list = dates_list

        # Set popup properties
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)

        # Create a frame for the content with theming
        self.frame = QFrame(self)
        self.frame.setObjectName("DatesPopup")
        self.retheme()

        # Main layout on the frame
        layout = QVBoxLayout(self.frame)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # Add all dates
        locale = QLocale.system()
        for label_text, dt in self.dates_list:
            row_layout = QHBoxLayout()
            row_layout.setSpacing(8)

            label = QLabel(label_text)
            label.setObjectName("DateLabel")
            label.setFixedWidth(60)
            row_layout.addWidget(label)

            date_value = QLabel(DateHelpers.format_short_date(dt, locale))
            date_value.setObjectName("DateValue")
            date_value.setToolTip(DateHelpers.build_label(label_text.replace(":", ""), dt, locale))
            row_layout.addWidget(date_value)

            layout.addLayout(row_layout)

        # Set the frame as the central widget
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self.frame)

    def retheme(self):
        """Reapply theme styles when theme changes."""
        PopupHelpers.apply_popup_style(self.frame, "dates")
        # Force style refresh
        self.frame.style().unpolish(self.frame)
        self.frame.style().polish(self.frame)
