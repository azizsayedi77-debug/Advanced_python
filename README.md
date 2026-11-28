# Parking Intelligent – Pointage par reconnaissance de plaques tunisiennes

Application Python/Tkinter : détection de voiture (YOLOv8), localisation de la plaque (OpenCV),
OCR (EasyOCR), pointage entrée/sortie et calcul de la durée (SQLite).

## Installation
```
python -m venv .venv
.venv\Scripts\activate        # Linux/Mac : source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Utilisation
1. **Démarrer** la caméra (entrée : index 0, sortie : index 1 – modifiable dans `main.py`).
2. **Capturer** (ou **Image…** pour tester avec une photo) : la voiture est encadrée en vert,
   la plaque en bleu, le numéro s'affiche (corrigeable à la main).
3. **Pointer Entrée / Sortie** : enregistrement dans `parking.db`, durée calculée à la sortie.

## Structure
- `database.py` : SQLite (entrée, sortie, durée, statistiques)
- `detector.py` : détection voiture, localisation plaque, amélioration d'image, OCR
- `main.py` : interface Tkinter
