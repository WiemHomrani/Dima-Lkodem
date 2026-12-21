from PySide6.QtCore import QObject, Signal

from teacher_portal.core.i18n import Translator


class AppContext(QObject):
    data_changed = Signal()
    language_changed = Signal()

    def __init__(self, repo, settings, data_dir):
        super().__init__()
        self.repo, self.settings, self.data_dir = repo, settings, data_dir
        self.media_root = data_dir / "media"
        self.translator = Translator(settings.language)

    def tr(self, key, **kw):
        return self.translator(key, **kw)

    def set_language(self, lang):
        self.settings.language = lang
        self.translator.set_language(lang)
        self.language_changed.emit()

    def notify(self):
        self.data_changed.emit()
