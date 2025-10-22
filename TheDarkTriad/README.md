# THE DARK TRIAD

Application de bureau immersive construite en Python pur (PySide6 + OpenCV + Pillow) qui reproduit l'ambiance de la vidéo de référence : glyphes mouvants, halo doré, glitchs, fond vidéo et interactions riches.

## 🚀 Installation

1. **Prérequis**
   - Python 3.11 ou plus récent.
   - `pip` fonctionnel pour installer les dépendances locales.

2. **Créer l'environnement** (optionnel mais recommandé)
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows : .venv\Scripts\activate
   ```

3. **Installer les dépendances**
   ```bash
   pip install -r requirements.txt
   ```
   Si vous préférez installer manuellement :
   ```bash
   pip install PySide6 opencv-python pillow
   ```

## 🌀 Lancer l'application

```bash
python main.py
```

La fenêtre principale s'ouvre en 1280×720. Appuyez sur **F11** pour passer en plein écran. Cliquez sur le titre "THE DARK TRIAD" pour faire défiler les fonds.

## 📁 Structure

```
TheDarkTriad/
├─ main.py               # Entrée principale PySide6
├─ glyphs.json           # Définitions des glyphes et du texte réel
├─ config.json           # Paramètres de vitesse, fonds, glitch, overlays
├─ media/
│  ├─ hero1.txt          # Instructions pour remplacer par votre première vidéo (hero1.mp4)
│  ├─ hero2.txt          # Instructions pour remplacer par votre deuxième vidéo (hero2.mp4)
│  ├─ hero3.txt          # Instructions pour remplacer par votre image statique (hero3.jpg)
│  └─ logo-triangle.txt  # Instructions pour ajouter votre logo triangulaire (remplacez par logo-triangle.png)
├─ styles/
│  └─ theme_dark.qss     # Thème sombre et doré pour l'UI Qt
├─ assets/
│  └─ fonts/             # (optionnel) polices locales si besoin
└─ build/
   ├─ .gitkeep
   └─ pyinstaller_command.txt
```

> ℹ️ Les fichiers `hero1.txt`, `hero2.txt` et `hero3.txt` expliquent comment remplacer les fonds par vos propres médias. Placez vos vidéos/images dans `media/`, renommez-les en `hero1.mp4`, `hero2.mp4` et `hero3.jpg` (ou ajustez `config.json`), puis supprimez les fichiers texte.

## ⚙️ Paramètres clefs (config.json)

- `glyph_rate_ms` : délai en millisecondes entre deux glyphes aléatoires (par bouton).
- `reveal_rate_ms` : vitesse de révélation du texte réel au survol.
- `backgrounds` : liste ordonnée des vidéos/images affichées en fond.
- `current_bg` : index de départ dans la liste.
- `scanline_alpha` & `grain_alpha` : intensité des overlays CRT.
- `glitch_interval_ms` & `glitch_duration_ms` : fréquence/durée du glitch du titre.

## ✨ Fonctionnalités

- Glyphes qui mutent en continu (thread dédié par bouton via `QThread`).
- Révélation du texte réel lettre par lettre au survol.
- Glitch pseudo-aléatoire sur le titre + halo doré pulsé.
- Fond vidéo (OpenCV) ou image avec fondu entre les scènes.
- Overlay de scanlines + bruit animé pour l'effet rétro.
- Logo triangulaire configurable : remplacez `media/logo-triangle.txt` par un fichier `logo-triangle.png` (idéalement PNG transparent).
- Navigation plein écran via F11.

## 🛠️ Export Windows (.exe)

Le dossier `build/pyinstaller_command.txt` contient la commande prête à l'emploi :
```bash
pyinstaller --noconsole --onefile \
  --name "TheDarkTriad" \
  --add-data "media/*;media/" \
  --add-data "styles/*;styles/" \
  --add-data "glyphs.json;." \
  --add-data "config.json;." \
  main.py
```
Le binaire apparaîtra dans `dist/TheDarkTriad.exe`.

## 🧪 Développement

- Les glyphes sont stockés dans `glyphs.json` (facilement extensible).
- Le style global est géré par `styles/theme_dark.qss`.
- Les assets vidéo/image peuvent être changés à chaud : l'app détecte les échecs de lecture vidéo et utilise l'image de secours.

Bon rituel 🔺
