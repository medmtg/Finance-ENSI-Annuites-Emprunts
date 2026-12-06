# Finance ENSI — Annuités & Emprunts Indivis

Application desktop Windows (`.exe`) de **mathématiques financières** développée en Python dans le cadre du module *Introduction aux Systèmes Financiers & Gestion Bancaire* (1ère année Génie Informatique, **ENSI — Université de la Manouba**).

> Réalisé par **Mohamed Aziz Maatoug**, II1-B — 2026/2027.

---

## Fonctionnalités principales

### Onglet 1 — Calculateur d'Annuités & Convertisseur de Taux
- **Annuités constantes** (fin ou début de période) : calcul exact de $V_n$, $V_0$, $a$, $n$ ou $i$ (solveur numérique Brent), avec gestion automatique du cas $i = 0$, de la capitalisation décalée ($+d$ périodes), du différé ($d$ périodes) et de la décomposition automatique d'un nombre de périodes $n$ non entier ($n_0$, reliquat $R_0$, complément $X$ et versement ultérieur $Y$).
- **Annuités variables** : saisie dynamique de flux $(k, A_k)$ avec calcul de $V_0$, $V_n$, total des versements et intérêts de capitalisation.
- **Convertisseur de taux & intérêts composés** : conversion bidirectionnelle annuel $\leftrightarrow$ périodique (annuel, semestriel, trimestriel, mensuel, biennal) selon les conventions **taux équivalent** et **taux proportionnel**, plus calcul de capitalisation/actualisation simple.
- **Exemples du TD préchargés (1 clic)** : TD04 Ex 1, Ex 2 (proportionnel et équivalent), Ex 3, Ex 6 et Ex 7.

### Onglet 2 — Emprunts Indivis & Tableaux d'Amortissement
- Prise en charge complète des **6 modes d'amortissement** du cours :
  1. Remboursement *In Fine*
  2. Annuités constantes (`anc`)
  3. Amortissements constants (`amo`)
  4. Annuités en progression géométrique ($a_{p+1} = a_p (1 + t)$) avec détection d'amortissement négatif temporaire
  5. Amortissements en progression géométrique ($m_{p+1} = m_p (1 + k)$)
  6. Emprunt à taux variables par paliers (taux effectif unique $i_{\text{eff}}$ par défaut, ou application des taux par palier ligne par ligne)
- Tableau d'amortissement fluide (`ttk.Treeview`, 360+ mensualités) avec colonnes officielles (`p`, `Cₚ₋₁ (CRD début)`, `Iₚ`, `mₚ`, `aₚ`) et ligne **Total** vérifiée.
- **Filtre de périodes** (ex. `1, 18, 19, 24` ou `1-5`), **Inspecteur de période $p$** ($R_p$ et $C_0 - R_p$), et **exemples préchargés** (TD05 Ex 1, Ex 3, Ex 4 Org 1/2, Ex 5, CH04 Géom.).
- **Exports directs** en **Excel (`.xlsx`)** stylisé (`openpyxl`) et **PDF (`.pdf`)** multi-pages sécurisé Latin-1 (`fpdf2`).

### Onglet 3 — Outils d'Aide à la Décision
- **Comparateur multi-offres** (jusqu'à 3 organismes sur un même capital $C_0$, preset TD05 Ex 4).
- **Simulateur de remboursement par anticipation & refinancement** : calcul de $a_p$, $C_p$, $S_p = a_p + C_p$, tableau du nouvel emprunt, économie nette et verdict d'opportunité (preset TD05 Ex 5 + exports Excel/PDF).
- **Comparateur Achat vs Location** : mensualité réelle nette, valeur de revente d'équilibre $V_r^*$ et verdict (preset TD04 Ex 8 avec *début de période* par défaut).

### Onglet 4 — Graphiques & Panneau Pédagogique
- Graphiques **Matplotlib** intégrés (`TkAgg`) synchronisés automatiquement : barres empilées $I_p$ vs $m_p$, courbe décroissante du capital restant dû $C_{p-1}$, vue combinée et comparaison visuelle de scénarios (export PNG inclus).
- **Formules rendues en LaTeX** (STIX MathText : vraies fractions, indices, puissances, sommes et produits) directement dans les onglets et le panneau pédagogique.
- Interface **Clair / Sombre**, devises **`DT`** (3 décimales par défaut), **`EUR`**, **`USD`**, et barre latérale rétractable (`Ctrl+B`).

---

## Couverture Cours & TD (ENSI)

| Support | Cas couverts et validés par tests unitaires |
| --- | --- |
| **CH03 & TD04** | Ex 1 ($V_n$), Ex 2 (taux trimestriel proportionnel & équivalent), Ex 3 ($V_0$), Ex 6 ($n$ non entier, $X$ et $Y$), Ex 7 (capitalisation décalée $+4$ ans), Ex 8 (Achat vs Location en début de période) |
| **CH04 & TD05** | Exemple CH04 (amortissements géométriques), Ex 1 (annuités géométriques), Ex 3 (taux variables par paliers & $i_{\text{eff}}$), Ex 4 (comparaison annuel vs biennal), Ex 5 (remboursement anticipé & refinancement) |

---

## Architecture du projet

```text
Projet_Finance_ENSI/
├── PROJECT_SPEC_FINANCE.md     # Spécification mathématique et fonctionnelle complète
├── README.md                   # Documentation du projet
├── .gitignore
└── finance_app/
    ├── main.py                 # Point d'entrée (init Matplotlib TkAgg + lancement GUI)
    ├── requirements.txt        # Dépendances Python
    ├── build_exe.bat           # Script de compilation PyInstaller (--onefile --windowed)
    ├── core/
    │   ├── models.py           # Dataclasses typées et énumérations
    │   ├── validators.py       # Parsing tolérant (virgule/point/espaces) et formatage monétaire
    │   ├── annuity_engine.py   # Intérêts composés, conversion de taux, annuités constantes/variables
    │   ├── loan_engine.py      # 6 modes d'emprunts indivis, comparateur, refinancement, achat/location
    │   └── exporter.py         # Export Excel (.xlsx) et PDF (.pdf)
    ├── ui/
    │   ├── __init__.py         # Thème Clair/Sombre, Treeview, cartes KPI et rendu LaTeX STIX
    │   ├── app_window.py       # Fenêtre principale, barre latérale rétractable et état partagé
    │   ├── tab_annuities.py    # Onglet 1 : Annuités, Convertisseur de taux & Presets TD04
    │   ├── tab_loans.py        # Onglet 2 : Emprunts indivis, Treeview, Filtre, Exports & Presets TD05
    │   ├── tab_decision.py     # Onglet 3 : Comparateur, Anticipation & Achat vs Location
    │   └── tab_charts.py       # Onglet 4 : Graphiques Matplotlib & Panneau Pédagogique
    └── tests/
        └── test_engines.py     # 31 tests pytest (benchmarks TD04/CH04/TD05 + cas limites)
```

---

## Installation et exécution depuis les sources

### Prérequis
- **Python 3.9+** (testé sous Python 3.9.13 sur Windows).

### 1. Créer l'environnement virtuel et installer les dépendances
```powershell
python -m venv finance_app\.venv
finance_app\.venv\Scripts\pip install -r finance_app\requirements.txt
```

### 2. Lancer l'application desktop
```powershell
finance_app\.venv\Scripts\python.exe finance_app\main.py
```

---

## Lancer la suite de tests (`pytest`)

```powershell
finance_app\.venv\Scripts\python.exe -m pytest finance_app\tests\test_engines.py -v
```

Tous les **31 tests** (les 12 benchmarks corrigés des TD/cours + le comparateur Achat/Location TD04 Ex 8 + les cas limites $i=0$, $t=i$, $t=0$, $k=0$, amortissement négatif et validateurs) doivent passer.

---

## Compiler l'exécutable Windows (`.exe`)

Exécuter simplement le script fourni (utilise `finance_app\.venv\Scripts\pyinstaller.exe`) :

```powershell
finance_app\build_exe.bat
```

L'exécutable autonome est généré dans :
```text
finance_app\dist\Finance_ENSI_Annuites_Emprunts.exe
```
