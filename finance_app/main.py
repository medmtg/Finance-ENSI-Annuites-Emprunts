"""Point d'entrée de l'application desktop Finance ENSI (Annuités & Emprunts Indivis)."""

from __future__ import annotations

import os
import sys
import tempfile

# Garantit que le répertoire finance_app est dans sys.path quel que soit le cwd
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Sécurité : fallback MPLCONFIGDIR si le dossier ~/.matplotlib n'est pas accessible en écriture
if not os.environ.get("MPLCONFIGDIR"):
    default_mpl = os.path.join(os.path.expanduser("~"), ".matplotlib")
    try:
        os.makedirs(default_mpl, exist_ok=True)
        test_file = os.path.join(default_mpl, ".write_test")
        with open(test_file, "w", encoding="utf-8") as fh:
            fh.write("")
        os.remove(test_file)
    except OSError:
        fallback_mpl = os.path.join(tempfile.gettempdir(), "finance_ensi_mpl")
        os.makedirs(fallback_mpl, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = fallback_mpl

# Configuration obligatoire du backend Matplotlib AVANT tout import pyplot / FigureCanvasTkAgg
import matplotlib  # noqa: E402

matplotlib.use("TkAgg")

import customtkinter as ctk  # noqa: E402

from ui.app_window import AppWindow  # noqa: E402


def resource_path(relative_path: str) -> str:
    """Résout le chemin d'une ressource en mode normal ou packagé PyInstaller (--onefile)."""
    return os.path.join(BASE_DIR, relative_path)


def main() -> None:
    """Initialise CustomTkinter et démarre la fenêtre principale."""
    ctk.set_appearance_mode("Light")
    ctk.set_default_color_theme("blue")

    app = AppWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
