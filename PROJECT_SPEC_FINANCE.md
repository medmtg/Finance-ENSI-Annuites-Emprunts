# Spécification Complète du Projet : Application Desktop de Mathématiques Financières (`.exe`)

> **Usage** : Ce document est entièrement autonome. Il remplace les 4 supports de cours/TD (`CH03-Finance.pdf`, `TD04_sol.pdf`, `CH04-Finance.pdf`, `TD05_sol.pdf`) du module *Introduction aux Systèmes Financiers & Gestion Bancaire* (1ère année Génie Informatique, ENSI — Université de la Manouba).

## 1. Rôle, Objectif et Périmètre

### Rôle

Tu es un développeur Python senior spécialisé en applications desktop (GUI) et un expert en mathématiques financières.

### Objectif

Concevoir et développer une application desktop complète en Python, compilable en exécutable Windows (`.exe`), portant sur : **Les annuités et leurs applications aux emprunts indivis**.

### Périmètre strict

* **Inclus** :

  * Capitalisation et actualisation à intérêts composés.

  * Suites d'annuités certaines temporaires (constantes et variables, fin et début de période, différées, multi-phases).

  * Emprunts indivis (tous les modes d'amortissement du cours et des TD).

* **Exclus** : Les *emprunts obligataires* (obligations, coupons, tirages au sort) sont hors sujet et ne doivent pas être implémentés.

## 2. Conventions Générales & Notations Officielles du Cours

### 2.1 Devise, Précision et Arrondis

* **Devise par défaut** : Dinar Tunisien (`DT`), avec affichage systématique à **3 décimales** (millimes), configurable par l'utilisateur (`DT`, `EUR`, `USD`).

* **Précision de calcul** : Tous les calculs internes se font en double précision (`float`), sans arrondir les taux intermédiaires.

* **Ajustement de fin de tableau** : Sur la dernière ligne d'un tableau d'amortissement, garantir $C_{n-1} = m_n$ et $\sum_{p=1}^{n} m_p = C_0$ au millime près.

### 2.2 Conversion des Taux d'Intérêt

Soit $t$ (ou $i$) le taux annuel et $k$ le nombre de périodes par an ($k=2$ semestriel, $k=4$ trimestriel, $k=12$ mensuel) :

* **Taux équivalent (par défaut dans le cours)** :

$$
t_k = (1 + t)^{1/k} - 1
$$

* **Taux pluriannuel équivalent** (ex. versement tous les $m$ ans, comme $m=2$) :

$$
t^{(m)} = (1 + t)^m - 1
$$

* **Taux proportionnel (option sélectionnable par l'utilisateur)** :

$$
i_k = \frac{i}{k}
$$

### 2.3 Notations Officielles

| Symbole | Signification | 
| ----- | ----- | 
| $V_0$ | Valeur actuelle d'un flux ou d'une suite d'annuités (CH03) | 
| $V_n$ | Valeur acquise (future) à la date $n$ (CH03) | 
| $A_0, A_1, \dots, A_n$ | Termes d'une suite d'annuités variables ($A_k$ versé en début de $(k+1)$-ième période) | 
| $a$ | Terme d'une annuité constante | 
| $i$ ou $t$ | Taux d'intérêt par période | 
| $n$ | Nombre de périodes | 
| $C_0$ | Capital emprunté (emprunt indivis, CH04) | 
| $p$ | Indice de la période courante ($p \in \{1, \dots, n\}$) | 
| $C_{p-1}$ | Capital restant dû au **début** de la $p$-ième période | 
| $I_p$ | Intérêt de la $p$-ième période ($I_p = C_{p-1} \times i$) | 
| $m_p$ | Amortissement du capital de la $p$-ième période | 
| $a_p$ | Annuité de fin de période ($a_p = I_p + m_p$) | 
| $R_p$ | Dette amortie après le paiement de la $p$-ième annuité ($R_p = \sum_{k=1}^{p} m_k$) | 
| $C_0 - R_p$ | Dette non amortie (capital restant dû après la $p$-ième annuité, soit $C_p$) | 

> **Note d'interface importante** : Dans les tableaux d'amortissement générés par l'application, utiliser explicitement l'en-tête `C_(p-1) (CRD début)` pour la colonne du capital restant dû en début de période, et réserver `R_p (Dette amortie)` aux indicateurs de synthèse afin d'éviter toute confusion.

## 3. Formules Mathématiques Exactes & Cas Limites

### 3.1 Principes Fondamentaux (Intérêts Composés)

* **Capitalisation** : $V_n = V_0 (1 + i)^n$

* **Actualisation** : $V_0 = V_n (1 + i)^{-n}$

### 3.2 Suites d'Annuités Variables (Certaines Temporaires)

Pour des flux $A_0, A_1, \dots, A_n$ placés aux dates $0, 1, \dots, n$ :

* **Valeur acquise à la date** $n$ :

$$
V_n = \sum_{k=0}^{n} (1 + i)^{n-k} A_k
$$

* **Valeur actuelle à la date** $0$ :

$$
V_0 = \sum_{k=0}^{n} (1 + i)^{-k} A_k
$$

### 3.3 Suites d'Annuités Constantes (Terme $a$, $n$ versements)

#### A. Annuités de fin de période (terme échu : $A_0 = 0, A_1 = \dots = A_n = a$)

* **Valeur acquise** (à la date du dernier versement) :

$$
V_n = a \frac{(1 + i)^n - 1}{i}
$$

* **Valeur actuelle** (une période avant le premier versement) :

$$
V_0 = a \frac{1 - (1 + i)^{-n}}{i}
$$

* **Annuité** $a$ :

$$
a = V_n \frac{i}{(1 + i)^n - 1} \quad \text{ou} \quad a = V_0 \frac{i}{1 - (1 + i)^{-n}}
$$

* **Nombre de périodes** $n$ :

$$
n = \frac{\ln\left(1 + \frac{V_n \cdot i}{a}\right)}{\ln(1 + i)} \quad \text{ou} \quad n = -\frac{\ln\left(1 - \frac{V_0 \cdot i}{a}\right)}{\ln(1 + i)}
$$

#### B. Annuités de début de période (terme à échoir : $A_0 = \dots = A_{n-1} = a, A_n = 0$)

* **Valeur acquise** (une période après le dernier versement) :

$$
V_n = a (1 + i) \frac{(1 + i)^n - 1}{i}
$$

* **Valeur actuelle** (à la date du premier versement) :

$$
V_0 = a (1 + i) \frac{1 - (1 + i)^{-n}}{i}
$$

* **Annuité** $a$ : diviser le résultat de fin de période par $(1 + i)$.

* **Nombre de périodes** $n$ : utiliser les formules de fin de période en remplaçant $a$ par $a(1 + i)$.

#### C. Cas particuliers & Gardes mathématiques (Obligatoires)

* **Taux nul (**$i = 0$**)** : Éviter toute division par zéro : $V_n = V_0 = n \cdot a$, $a = V_0 / n$, $n = V_0 / a$.

* **Condition d'existence de** $n$ **à partir de** $V_0$ : Exiger strictement $a > V_0 \cdot i$ (fin de période) ou $a(1+i) > V_0 \cdot i$ (début de période). Sinon, lever une `ValueError` explicite en français (« L'annuité est insuffisante pour couvrir les intérêts »).

* **Évaluation décalée** :

  * $d$ périodes après le dernier versement : $V_{n+d} = V_n (1 + i)^d$.

  * Annuité différée de $d$ périodes : $V_0^{\text{diff}} = V_0 (1 + i)^{-d}$.

* **Nombre de périodes** $n$ **non entier** (ex. $n = 18.9093$, TD04 Ex 6) :
  Soit $n_0 = \lfloor n \rfloor$ le nombre entier de versements complets de montant $a$ :

  * Valeur actuelle du reliquat : $R_0 = V_0 - a \frac{1 - (1 + i)^{-n_0}}{i}$.

  * **Versement additionnel** $X$ ajouté au $n_0$-ième versement : $X = R_0 (1 + i)^{n_0}$.

  * **Versement** $Y$ effectué une période après le $n_0$-ième versement : $Y = X (1 + i)$.

* **Recherche du taux** $i$ : Résolution numérique robuste (méthode de bissection ou Brent sur $i \in ]10^{-9}, 10[$) avec vérification préalable que $V_n > n \cdot a$ (ou $V_0 < n \cdot a$).

### 3.4 Emprunts Indivis (CH04 Section 1 & TD05 Ex. 1–5)

#### Relations générales (tout emprunt indivis)

$$
I_p = C_{p-1} \cdot i \quad ; \quad a_p = I_p + m_p \quad ; \quad C_p = C_{p-1} - m_p
$$

$$
\sum_{p=1}^{n} m_p = C_0 \quad ; \quad C_{n-1} = m_n \quad ; \quad a_{p+1} - a_p = m_{p+1} - m_p (1 + i)
$$

#### Mode 1 : Remboursement *In Fine*

* $I_p = C_0 \cdot i$ pour tout $p \in \{1, \dots, n\}$.

* $m_1 = \dots = m_{n-1} = 0$, $m_n = C_0$.

* $a_1 = \dots = a_{n-1} = C_0 \cdot i$, $a_n = C_0 + C_0 \cdot i$.

#### Mode 2 : Remboursement par Annuités Constantes (`anc`)

* $a = C_0 \frac{i}{1 - (1 + i)^{-n}}$ (ou $C_0 / n$ si $i = 0$).

* **Loi de succession des amortissements** : $m_{p+1} = m_p (1 + i)$.

* **Premier amortissement** : $m_1 = C_0 \frac{i}{(1 + i)^n - 1}$, et $a = m_n (1 + i) = m_1 (1 + i)^n$.

* **Dette amortie après** $p$ **annuités** : $R_p = C_0 \frac{(1 + i)^p - 1}{(1 + i)^n - 1}$ ; **Dette non amortie** : $C_p = C_0 - R_p$.

#### Mode 3 : Remboursement par Amortissements Constants (`amo`)

* $m_p = m = \frac{C_0}{n}$ pour tout $p$, et $C_{p-1} = C_0 - (p - 1) m$.

* **Loi de succession des annuités** : $a_{p+1} = a_p - \frac{C_0}{n} i$.

#### Mode 4 : Annuités en Progression Géométrique (TD05 Ex. 1)

Les annuités croissent au taux $t$ par période : $a_{p+1} = a_p (1 + t)$.

* Si $t = 0$ : se ramène au Mode 2 (`anc`).

* Si $t = i$ : $a_1 = \frac{C_0 (1 + i)}{n}$.

* Si $t \neq i$ :

$$
a_1 = \frac{C_0}{(1 + i)^{-1} \frac{\left(\frac{1 + t}{1 + i}\right)^n - 1}{\frac{1 + t}{1 + i} - 1}}
$$

* Relation entre amortissements : $m_{p+1} - (1 + i) m_p = t \cdot a_p$.

#### Mode 5 : Amortissements en Progression Géométrique (CH04 Exemple)

Les amortissements croissent au taux $k$ : $m_{p+1} = m_p (1 + k)$.

* Si $k = 0$ : se ramène au Mode 3 (`amo`).

* Si $k \neq 0$ : $m_1 = C_0 \frac{k}{(1 + k)^n - 1}$, puis $m_p = m_1 (1 + k)^{p-1}$, $C_{p-1} = C_0 - \sum_{j=1}^{p-1} m_j$, $I_p = C_{p-1} \cdot i$, $a_p = I_p + m_p$.

#### Mode 6 : Emprunt à Taux Variables par Paliers (TD05 Ex. 3)

Pour $M$ paliers de durées $n_1, \dots, n_M$ et de taux $i_1, \dots, i_M$ ($\sum n_j = n$), avec annuité constante $a$ :

$$
C_0 = a \sum_{j=1}^{M} \left[ \left( \prod_{r=1}^{j-1} (1 + i_r)^{-n_r} \right) \frac{1 - (1 + i_j)^{-n_j}}{i_j} \right]
$$

*(Si un palier a $i_j = 0$, remplacer la fraction $\frac{1 - (1+i_j)^{-n_j}}{i_j}$ par $n_j$.)*

* **Taux effectif annuel** $i_{\text{eff}}$ : racine positive unique de $C_0 = a \frac{1 - (1 + i_{\text{eff}})^{-n}}{i_{\text{eff}}}$.

* **Tableau d'amortissement** : Par défaut (conforme au corrigé du TD05 Ex 3), dresser le tableau d'amortissement au **taux effectif unique** $i_{\text{eff}}$. Proposer également une case à cocher optionnelle *« Appliquer les taux par palier ligne par ligne »* pour afficher la variante avec $I_p = C_{p-1} \cdot i_{\text{palier}(p)}$.

#### Remboursement par Anticipation & Refinancement (TD05 Ex. 5)

À la date $p$ ($1 \le p < n$) :

* **Montant total à verser à la date** $p$ : $S_p = a_p + C_p$ (l'annuité échue + le capital restant dû).

* **Refinancement** : nouvel emprunt de capital $C_p$ sur $n - p$ périodes au nouveau taux $i'$ (mode sélectionnable : `amo` ou `anc`).

* **Critère d'opportunité** : comparer le total des décaissements futurs restants de l'emprunt initial ($\sum_{k=p+1}^{n} a_k$) au total remboursé du nouvel emprunt ($\sum_{k=1}^{n-p} a'_k$). Si le nouvel emprunt coûte moins cher, le refinancement est opportun (afficher l'économie nette).

## 4. Fonctionnalités Attendues de l'Application

### Onglet 1 — Calculateur d'Annuités & Convertisseur de Taux

* **Annuités constantes** (fin ou début de période) : résolution de $V_n$, $V_0$, $a$, $n$ ou $i$.

* **Gestion automatique de** $n$ **non entier** : affiche $n_0$, $X$ (complément au dernier versement) et $Y$ (versement une période après).

* **Options temporelles** : capitalisation décalée ($+d$ périodes) et différé.

* **Annuités variables** : saisie dynamique d'un tableau $(k, A_k)$ calculant $V_0$, $V_n$ et le total des intérêts.

* **Convertisseur de taux intégré** : annuel, semestriel, trimestriel, mensuel, biennal (équivalent et proportionnel).

* **Exemples préchargés (Soutenance)** : menu déroulant *« Charger un exemple du TD »* (ex. TD04 Ex 1, Ex 2, Ex 6) pour pré-remplir les champs en 1 clic.

### Onglet 2 — Emprunts Indivis & Tableaux d'Amortissement

* Sélecteur parmi les **6 modes** (Section 3.4) + périodicité (annuelle, semestrielle, trimestrielle, mensuelle, biennale) + convention de taux (équivalent / proportionnel).

* **Exemples préchargés (Soutenance)** : menu déroulant *« Charger un exemple du TD »* (ex. TD05 Ex 1, Ex 3, Ex 4, CH04 Géom.).

* **Tableau d'amortissement performant** : utiliser `ttk.Treeview` (stylisé pour les modes clair/sombre) afin de rester fluide même sur 360 mensualités. Colonnes : `p`, `C_(p-1) (CRD début)`, `I_p`, `m_p`, `a_p` + ligne **Total** vérifiée.

* **Filtre de lignes optionnel** (ex. `1, 18, 19, 24`) pour reproduire les extraits de TD.

* **Inspecteur de période** $p$ : affiche $R_p$ (dette amortie) et $C_0 - R_p$ (dette non amortie).

* **Boutons d'export directs** (`Exporter Excel`, `Exporter PDF`) accessibles directement depuis cet onglet, et synchronisation automatique du scénario actif vers l'Onglet 4 (Graphiques).

### Onglet 3 — Outils d'Aide à la Décision

1. **Comparateur d'offres d'emprunt** (jusqu'à 3 organismes sur un même $C_0$ avec modalités/périodicités différentes).

2. **Simulateur de remboursement anticipé & refinancement** : montant à verser à la date $p$, tableau du nouvel emprunt, économie nette et verdict d'opportunité (avec preset TD05 Ex 5).

3. **Comparateur Achat (emprunt + valeur de revente) vs Location** : calcul de la mensualité réelle nette et de la valeur de revente d'équilibre (avec preset TD04 Ex 8).

### Onglet 4 — Graphiques & Panneau Pédagogique

* **Graphiques Matplotlib intégrés** (`FigureCanvasTkAgg`) mis à jour automatiquement avec le dernier calcul effectué :

  * Barres empilées Intérêts $I_p$ vs Amortissement $m_p$ par période.

  * Courbe décroissante du Capital Restant Dû $C_{p-1}$.

  * Comparaison visuelle du coût total entre scénarios (lorsqu'une comparaison est active).

* **Panneau pédagogique** : affiche la formule exacte du cours utilisée et les paramètres clés du calcul courant.

## 5. Benchmarks de Tests Unitaires Obligatoires (`pytest`)

Créer `tests/test_engines.py` pour valider automatiquement le moteur financier sur les cas corrigés des TD (tolérance `0.01` DT, `0.001` DT pour les formules directes) :

| Référence | Entrées | Résultats attendus | 
| ----- | ----- | ----- | 
| **TD04 Ex 1** | $a = 500$, $n = 5$, $i = 12\%$, fin de période | $V_n = 3176.424$ | 
| **TD04 Ex 2 (prop.)** | $V_n = 5000$, $n = 12$ trim., $i_{\text{annuel}} = 8\%$ proportionnel ($2\%$) | $a = 372.798$ | 
| **TD04 Ex 2 (équiv.)** | $V_n = 5000$, $n = 12$ trim., $i_{\text{annuel}} = 8\%$ équivalent | $a \approx 373.924$ (exact ; `374.002` si $i_4$ arrondi à `1.94%`) | 
| **TD04 Ex 3** | $a = 750$, $n = 5$, $i = 10\%$, fin de période | $V_0 = 2843.090$ | 
| **TD04 Ex 6** | $V_0 = 90000$, $a = 5000$, $t_{\text{annuel}} = 1.0025\%$ semestriel équiv. ($0.5\%$) | $n = 18.9093$, $X = 4524.665$, $Y = 4547.288$ | 
| **TD04 Ex 7** | $a = 1000$, $n = 16$, $i = 10\%$, puis $+4$ ans sans versement | $V_{16} = 35949.730$, $V_{20} = 52633.999$ | 
| **CH04 Ex. Géom.** | $C_0 = 2442040$, $n = 5$, $i = 5\%$, $k = 10\%$ (amort. géom.) | $m_1 = 400000$, $I_2 = 102102$, $I_4 = 55902$ | 
| **TD05 Ex 1** | $C_0 = 70442.910$, $n = 24$, $i = 3\%$, $t = 5\%$ (annuités géom.) | $a_1 = 2402.000$, $m_{19} = 4720.152$, $\sum I_p = 36450.892$ | 
| **TD05 Ex 3** | $C_0 = 110410$, paliers $(4, 8\%), (4, 9\%), (4, 10\%)$ | $a = 15034.021$, $i_{\text{eff}} \approx 8.502\%$, $\sum I_p = 69998.252$ | 
| **TD05 Ex 4 (Org 1)** | $C_0 = 60000$, $n = 8$, $i = 8\%$, `anc` annuel | $a = 10440.886$, $\sum I_p = 23527.085$ | 
| **TD05 Ex 4 (Org 2)** | $C_0 = 60000$, $n = 4$ (biennal), $i_{\text{annuel}} = 8\%$ ($i^{(2)} = 16.64\%$) | $b = 21717.042$, $\sum I_p = 26868.168$ | 
| **TD05 Ex 5** | $C_0 = 100000$, $n = 12$, $i = 13.2\%$ (`anc`), anticipation à $p = 4$, refinancement sur $8$ ans à $11\%$ (`amo`) | $a = 17051.220$, $S_4 = 98318.901$, $C_4 = 81267.681$, total refinancé $= 121495.183$ (opportun) | 

## 6. Architecture Technique & Packaging `.exe`

### Stack Technique

* **Langage** : Python 3.10+.

* **Interface graphique** : `CustomTkinter` + `ttk.Treeview` (pour les tableaux longs).

* **Graphiques** : `matplotlib` (configurer `matplotlib.use("TkAgg")` dès `main.py`).

* **Exports** : `openpyxl` (`.xlsx`) et `fpdf2` (`.pdf`).

  * *Sécurité Unicode PDF* : utiliser uniquement des codes devises texte (`DT`, `EUR`, `USD`) et des libellés compatibles `latin-1` (ou charger une police TTF système si disponible) afin d'éviter toute erreur `FPDFUnicodeEncodingException`.

* **Tests** : `pytest`.

### Arborescence Modulaire (Découplée & Typée)

```
finance_app/
├── main.py                     # Point d'entrée (init matplotlib TkAgg + lancement UI)
├── requirements.txt            # Dépendances exactes (customtkinter, matplotlib, openpyxl, fpdf2, pytest, pyinstaller)
├── build_exe.bat               # Script de compilation PyInstaller
├── core/
│   ├── __init__.py
│   ├── models.py               # Dataclasses typées (AmortizationRow, LoanSchedule, AnnuityResult...)
│   ├── validators.py           # Parsing virgule/point/espaces, bornes, formatage monétaire
│   ├── annuity_engine.py       # Annuités constantes/variables, taux, solveurs
│   ├── loan_engine.py          # 6 modes d'emprunts indivis, anticipation, comparateur
│   └── exporter.py             # Export Excel (.xlsx) et PDF (.pdf) depuis LoanSchedule
├── ui/
│   ├── __init__.py
│   ├── app_window.py           # Fenêtre principale, barre latérale, état partagé (active_schedule)
│   ├── tab_annuities.py        # Onglet 1 : Annuités, Taux & Presets TD04
│   ├── tab_loans.py            # Onglet 2 : Emprunts Indivis, Treeview, Exports & Presets TD05
│   ├── tab_decision.py         # Onglet 3 : Comparateur, Anticipation, Achat/Location
│   └── tab_charts.py           # Onglet 4 : Graphiques Matplotlib & Formules
└── tests/
    └── test_engines.py         # Suite pytest basée sur la Section 5 + tests de cas limites (i=0, etc.)
```

### Packaging `.exe` (PyInstaller)

* Gérer les chemins de ressources via `sys._MEIPASS` pour la compatibilité `--onefile`.

* Fournir un script `build_exe.bat` exécutant :

  ```bat
  pyinstaller --noconfirm --clean --onefile --windowed ^
    --name "FinanceENSI_Annuites_Emprunts" ^
    --collect-all customtkinter ^
    --hidden-import=matplotlib.backends.backend_tkagg ^
    main.py
  ```

## 7. Protocole d'Exécution (Obligatoire)

Procède strictement en **2 phases** :

1. **Phase 1 (Validation)** : Confirme la compréhension des formules, des cas limites et de l'arborescence, puis signale toute éventuelle ambiguïté. **Attends ma validation avant d'écrire du code.**

2. **Phase 2 (Développement & Build)** : Génère les fichiers complets un par un, vérifie que tous les tests de `tests/test_engines.py` passent, puis donne la procédure finale pour compiler le `.exe`.