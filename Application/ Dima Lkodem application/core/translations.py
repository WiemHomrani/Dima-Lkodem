# -*- coding: utf-8 -*-
"""
core.translations
=================
Centralized translation system for the Teacher Portal.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Dict

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

# ---------------------------------------------------------------------------
# Language keys
# ---------------------------------------------------------------------------
LANGUAGE_FR = "fr"
LANGUAGE_EN = "en"
LANGUAGE_AR = "ar"

SUPPORTED_LANGUAGES = [
    (LANGUAGE_FR, "Français"),
    (LANGUAGE_EN, "English"),
    (LANGUAGE_AR, "العربية"),
]

DEFAULT_LANGUAGE = LANGUAGE_FR
SETTINGS_ORG = "DimaL Kodem"
SETTINGS_APP = "TeacherPortal"
SETTINGS_KEY = "language"
TRANSLATIONS_FILE = Path(__file__).resolve().parent.parent / "translations.json"


def _build_translations() -> Dict[str, Dict[str, str]]:
    """Load translations from JSON, falling back to a built-in copy."""
    if TRANSLATIONS_FILE.exists():
        try:
            with open(TRANSLATIONS_FILE, encoding="utf-8") as fh:
                return json.load(fh)
        except (json.JSONDecodeError, OSError):
            pass
    return _DEFAULT_TRANSLATIONS()


def _DEFAULT_TRANSLATIONS() -> Dict[str, Dict[str, str]]:
    """Fallback translations used when translations.json is missing."""
    return {
        "fr": {
            "dashboard": "Tableau de bord",
            "students": "Élèves",
            "modules": "Modules",
            "exercises": "Exercices",
            "results": "Résultats",
            "connect_box": "Boîte Connectée",
            "settings": "Paramètres",
            "teacher_portal": "Portail enseignant",
            "welcome_back": "Bon retour, enseignant !",
            "dashboard.total_students": "Élèves total",
            "dashboard.total_modules": "Modules total",
            "dashboard.total_exercises": "Exercices total",
            "dashboard.total_activities": "Activités complétées",
            "settings_title": "Paramètres",
            "settings_subtitle": "Personnalisez votre portail enseignant.",
            "language_preferences": "Préférences de langue",
            "language_description": "Choisissez la langue utilisée dans l'application.",
            "application_language": "Langue de l'application",
            "save_settings": "Enregistrer les paramètres",
            "settings_saved": "Paramètres enregistrés avec succès !",
            "language": "Langue",
            "cancel": "Annuler",
            "save": "Enregistrer",
            "search_students": "Rechercher des élèves...",
            "search_modules": "Rechercher des modules...",
            "add_student": "+ Ajouter un élève",
            "delete_student": "Supprimer l'élève sélectionné",
            "add_new_student": "Ajouter un nouvel élève",
            "first_name": "Prénom :",
            "last_name": "Nom :",
            "grade": "Niveau :",
            "save_student": "Enregistrer l'élève",
            "missing_student_data": "Données manquantes",
            "student_required": "Veuillez saisir le prénom et le nom de l'élève.",
            "no_student_selected": "Aucun élève sélectionné",
            "select_student_first": "Veuillez sélectionner un élève d'abord.",
            "confirm_delete_student": "Êtes-vous sûr de vouloir supprimer cet élève ?",
            "search_modules_label": "Rechercher des modules...",
            "add_module": "+ Ajouter un module",
            "delete_module": "Supprimer le module sélectionné",
            "add_new_module": "Ajouter un nouveau module",
            "module_title": "Titre du module :",
            "module_subject": "Matière :",
            "module_description": "Description :",
            "save_module": "Enregistrer le module",
            "missing_module_data": "Informations manquantes",
            "module_required": "Veuillez saisir le titre du module.",
            "no_module_selected": "Aucun module sélectionné",
            "select_module_first": "Veuillez sélectionner un module d'abord.",
            "confirm_delete_module": "Êtes-vous sûr de vouloir supprimer ce module ?",
            "learning_modules": "Modules d'apprentissage",
            "explore_modules": "Explorez les modules et leurs exercices.",
            "back_to_modules": "< Retour aux modules",
            "exercises_for_grade": "Exercices pour le niveau {grade}",
            "no_exercises_available": "Aucun exercice disponible dans ce module pour le moment.",
            "connect_box_title": "Connecter la boîte éducative",
            "connect_box_subtitle": "Gérez la communication et la synchronisation avec la boîte Dima Lkodem.",
            "box_connection": "Connexion à la boîte",
            "disconnected": "Déconnecté",
            "usb_port": "Port USB : non détecté",
            "data_sync": "Synchronisation des données",
            "send_to_box": "Envoyer vers la boîte",
            "send_to_box_desc": "Transférez les modules et exercices depuis le portail enseignant vers la boîte.",
            "upload_learning": "Téléverser le contenu",
            "receive_from_box": "Recevoir de la boîte",
            "receive_from_box_desc": "Importez les réponses et résultats des élèves collectés par la boîte.",
            "import_student_results": "Importer les résultats",
            "sync_info": "Informations de synchronisation",
            "last_sync": "Dernière synchronisation : Jamais",
            "status_waiting": "Statut : En attente de l'intégration du matériel",
            "student_results": "Résultats des élèves",
            "results_track": "Suivez la performance et la progression des élèves.",
            "total_attempts": "Tentatives totales",
            "correct_answers": "Bonnes réponses",
            "success_rate": "Taux de réussite",
            "recent_results": "Résultats récents",
            "student": "Élève",
            "exercise": "Exercice",
            "subject": "Matière",
            "result": "Résultat",
            "score": "Score",
            "date": "Date",
            "status": "Statut",
            "completed": "Terminé",
            "no_results": "Aucune donnée disponible pour le moment. Les résultats apparaîtront ici après la complétion des exercices.",
        },
        "en": {
            "dashboard": "Dashboard",
            "students": "Students",
            "modules": "Modules",
            "exercises": "Exercises",
            "results": "Results",
            "connect_box": "Connect Box",
            "settings": "Settings",
            "teacher_portal": "Teacher Portal",
            "welcome_back": "Welcome back, Teacher!",
            "dashboard.total_students": "Total Students",
            "dashboard.total_modules": "Total Modules",
            "dashboard.total_exercises": "Total Exercises",
            "dashboard.total_activities": "Completed Activities",
            "settings_title": "Settings",
            "settings_subtitle": "Customize your Teacher Portal experience.",
            "language_preferences": "Language Preferences",
            "language_description": "Choose the language used throughout the application.",
            "application_language": "Application Language",
            "save_settings": "Save Settings",
            "settings_saved": "Settings saved successfully!",
            "language": "Language",
            "cancel": "Cancel",
            "save": "Save",
            "search_students": "Search students...",
            "search_modules": "Search modules...",
            "add_student": "+ Add Student",
            "delete_student": "Delete Selected Student",
            "add_new_student": "Add New Student",
            "first_name": "First Name:",
            "last_name": "Last Name:",
            "grade": "Grade:",
            "save_student": "Save Student",
            "missing_student_data": "Missing Information",
            "student_required": "Please enter the student's first and last name.",
            "no_student_selected": "No student selected",
            "select_student_first": "Please select a student first.",
            "confirm_delete_student": "Are you sure you want to delete this student?",
            "search_modules_label": "Search modules...",
            "add_module": "+ Add Module",
            "delete_module": "Delete Selected Module",
            "add_new_module": "Add New Module",
            "module_title": "Module Title:",
            "module_subject": "Subject:",
            "module_description": "Description:",
            "save_module": "Save Module",
            "missing_module_data": "Missing Information",
            "module_required": "Please enter the module title.",
            "no_module_selected": "No module selected",
            "select_module_first": "Please select a module first.",
            "confirm_delete_module": "Are you sure you want to delete this module?",
            "learning_modules": "Learning Modules",
            "explore_modules": "Explore educational modules and their exercises.",
            "back_to_modules": "< Back to Modules",
            "exercises_for_grade": "Exercises for {grade}",
            "no_exercises_available": "No exercises available in this module yet.",
            "connect_box_title": "Connect Educational Box",
            "connect_box_subtitle": "Manage communication and data synchronization with the Dima Lkodem learning box.",
            "box_connection": "Box Connection",
            "disconnected": "Disconnected",
            "usb_port": "USB Port: Not detected",
            "data_sync": "Data Synchronization",
            "send_to_box": "Send to Box",
            "send_to_box_desc": "Transfer learning modules and exercises from Teacher Portal to the educational box.",
            "upload_learning": "Upload Learning Content",
            "receive_from_box": "Receive from Box",
            "receive_from_box_desc": "Import student answers and exercise results collected by the educational box.",
            "import_student_results": "Import Student Results",
            "sync_info": "Synchronization Information",
            "last_sync": "Last synchronization: Never",
            "status_waiting": "Status: Waiting for hardware integration",
            "student_results": "Student Results",
            "results_track": "Track students' exercise performance and progress.",
            "total_attempts": "Total Attempts",
            "correct_answers": "Correct Answers",
            "success_rate": "Success Rate",
            "recent_results": "Recent Exercise Results",
            "student": "Student",
            "exercise": "Exercise",
            "subject": "Subject",
            "result": "Result",
            "score": "Score",
            "date": "Date",
            "status": "Status",
            "completed": "Completed",
            "no_results": "No results available yet. Results will appear here when students complete exercises.",
        },
        "ar": {
            "dashboard": "لوحة القيادة",
            "students": "الطلاب",
            "modules": "الوحدات",
            "exercises": "التمارين",
            "results": "النتائج",
            "connect_box": "ربط الصندوق",
            "settings": "الإعدادات",
            "teacher_portal": "بوابة المعلم",
            "welcome_back": "مرحباً، المعلم!",
            "dashboard.total_students": "إجمالي الطلاب",
            "dashboard.total_modules": "إجمالي الوحدات",
            "dashboard.total_exercises": "إجمالي التمارين",
            "dashboard.total_activities": "الأنشطة المكتملة",
            "settings_title": "الإعدادات",
            "settings_subtitle": "خصص تجربة بوابة المعلم.",
            "language_preferences": "تفضيلات اللغة",
            "language_description": "اختر اللغة المستخدمة في التطبيق.",
            "application_language": "لغة التطبيق",
            "save_settings": "حفظ الإعدادات",
            "settings_saved": "تم حفظ الإعدادات بنجاح!",
            "language": "اللغة",
            "cancel": "إلغاء",
            "save": "حفظ",
            "search_students": "بحث عن الطلاب...",
            "search_modules": "بحث عن الوحدات...",
            "add_student": "+ إضافة طالب",
            "delete_student": "حذف الطالب المحدد",
            "add_new_student": "إضافة طالب جديد",
            "first_name": "الاسم الأول:",
            "last_name": "اسم العائلة:",
            "grade": "المستوى:",
            "save_student": "حفظ الطالب",
            "missing_student_data": "معلومات ناقصة",
            "student_required": "يرجى إدخال اسم الطالب الكامل.",
            "no_student_selected": "لم يتم تحديد طالب",
            "select_student_first": "يرجى تحديد طالب أولاً.",
            "confirm_delete_student": "هل أنت متأكد أنك تريد حذف هذا الطالب؟",
            "search_modules_label": "بحث عن الوحدات...",
            "add_module": "+ إضافة وحدة",
            "delete_module": "حذف الوحدة المحددة",
            "add_new_module": "إضافة وحدة جديدة",
            "module_title": "عنوان الوحدة:",
            "module_subject": "المادة:",
            "module_description": "الوصف:",
            "save_module": "حفظ الوحدة",
            "missing_module_data": "معلومات ناقصة",
            "module_required": "يرجى إدخال عنوان الوحدة.",
            "no_module_selected": "لم يتم تحديد وحدة",
            "select_module_first": "يرجى تحديد وحدة أولاً.",
            "confirm_delete_module": "هل أنت متأكد أنك تريد حذف هذه الوحدة؟",
            "learning_modules": "وحدات التعلم",
            "explore_modules": "استكشف الوحدات التعليمية وتمارينها.",
            "back_to_modules": "< العودة إلى الوحدات",
            "exercises_for_grade": "تمارين المستوى {grade}",
            "no_exercises_available": "لا توجد تمارين متاحة في هذه الوحدة بعد.",
            "connect_box_title": "ربط صندوق التعلم",
            "connect_box_subtitle": "إدارة الاتصال والمزامنة مع صندوق ديمة لكودم التعليمي.",
            "box_connection": "اتصال الصندوق",
            "disconnected": "غير متصل",
            "usb_port": "منفذ USB: غير مكتشف",
            "data_sync": "مزامنة البيانات",
            "send_to_box": "إرسال إلى الصندوق",
            "send_to_box_desc": "نقل وحدات الدرس وتمارينه من بوابة المعلم إلى الصندوق التعليمي.",
            "upload_learning": "رفع المحتوى التعليمي",
            "receive_from_box": "استلام من الصندوق",
            "receive_from_box_desc": "استيراد إجابات الطلاب ونتائج التمارين التي جمعها الصندوق التعليمي.",
            "import_student_results": "استيراد نتائج الطلاب",
            "sync_info": "معلومات المزامنة",
            "last_sync": "آخر مزامنة: لم تتم بعد",
            "status_waiting": "الحالة: انتظار تكامل العتاد",
            "student_results": "نتائج الطلاب",
            "results_track": "تتبع أداء التلاميذ وتقدمهم.",
            "total_attempts": "إجمالي المحاولات",
            "correct_answers": "الإجابات الصحيحة",
            "success_rate": "معدل النجاح",
            "recent_results": "النتائج الأخيرة",
            "student": "الطالب",
            "exercise": "التمرين",
            "subject": "المادة",
            "result": "النتيجة",
            "score": "النقاط",
            "date": "التاريخ",
            "status": "الحالة",
            "completed": "مكتمل",
            "no_results": "لا توجد نتائج حتى الآن. ستظهر النتائج هنا عند إتمام التمارين من قبل الطلاب.",
        },
    }


class TranslationManager:
    """Central translation manager.

    Load, store, and apply translations.  Provide ``self.get(key)`` to
    translate any string from anywhere in the UI.
    """

    def __init__(self, *, auto_load: bool = True):
        self._translations = _build_translations()
        self._current_language = DEFAULT_LANGUAGE
        self._translation_func: Callable[[str], str] = lambda key: key
        self._handler: Callable[[], None] | None = None
        self._settings = QSettings(SETTINGS_ORG, SETTINGS_APP)

        if auto_load:
            self.load_language()

    def load_language(self, language: str | None = None) -> str:
        """Load selected language from QSettings. Returns activated code."""
        if language is None:
            language = self._settings.value(SETTINGS_KEY, DEFAULT_LANGUAGE, str)
        language = str(language)
        if language not in self._translations:
            language = DEFAULT_LANGUAGE
        self._current_language = language
        self._translation_func = self._translations[language].get
        return language

    def save_language(self, language: str) -> None:
        """Persist selected language to QSettings."""
        if language not in self._translations:
            language = DEFAULT_LANGUAGE
        self._settings.setValue(SETTINGS_KEY, language)
        self._settings.sync()
        self._current_language = language
        self._translation_func = self._translations[language].get

    def set_language(self, language: str) -> None:
        """Compatibility alias used by the UI when a language change is triggered."""
        self.save_language(language)

    def get(self, key: str, default: str | None = None) -> str:
        """Translate a single key."""
        value = self._translation_func(key)
        return value if value else (default if default is not None else key)

    def getf(self, key: str, *args, default: str | None = None) -> str:
        """Translate key and format it with positional arguments."""
        text = self.get(key, default)
        if not text:
            return key
        try:
            return text.format(*args)
        except (IndexError, KeyError, ValueError):
            return text

    def apply_to(self, app: QApplication) -> None:
        """Apply language direction to a QApplication instance."""
        app.setLayoutDirection(Qt.RightToLeft if self._current_language == LANGUAGE_AR else Qt.LeftToRight)

    def register_handler(self, handler: Callable[[], None]) -> None:
        self._handler = handler

    def notify_language_changed(self, language: str) -> None:
        if self._handler is not None:
            self._handler()

    def current_language(self) -> str:
        return self._current_language

    def supported_languages(self):
        return list(SUPPORTED_LANGUAGES)

    def available_translations(self) -> Dict[str, Dict[str, str]]:
        return dict(self._translations)


translator = TranslationManager()
