"""Détection de voiture (YOLOv8), localisation de la plaque (OpenCV) et OCR (EasyOCR)."""
import cv2
import numpy as np

VERT = (0, 200, 0)
BLEU = (255, 120, 0)


class PlateReader:
    def __init__(self):
        # Chargement paresseux : le premier appel est plus lent (téléchargement des modèles)
        from ultralytics import YOLO
        import easyocr

        self.model = YOLO("yolov8n.pt")  # classe COCO 2 = car
        self.ocr = easyocr.Reader(["en"], gpu=False)

    # ---------- Fonctionnalité 1 : détection de la voiture ----------
    def detecter_voiture(self, frame):
        """Retourne (x1, y1, x2, y2) de la plus grande voiture, ou None."""
        res = self.model(frame, verbose=False)[0]
        voitures = []
        for b in res.boxes:
            if int(b.cls[0]) in (2, 7) and float(b.conf[0]) > 0.4:  # car, truck
                x1, y1, x2, y2 = map(int, b.xyxy[0])
                voitures.append((x1, y1, x2, y2))
        if not voitures:
            return None
        return max(voitures, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))

    # ---------- Fonctionnalité 2 : lecture de la plaque ----------
    @staticmethod
    def localiser_plaque(voiture_img):
        """Cherche un contour rectangulaire (ratio largeur/hauteur de 2 à 6)
        dans la moitié basse de la voiture. Retourne (x, y, w, h) relatif à l'image."""
        h, w = voiture_img.shape[:2]
        gris = cv2.cvtColor(voiture_img, cv2.COLOR_BGR2GRAY)
        gris = cv2.bilateralFilter(gris, 11, 17, 17)
        bords = cv2.dilate(cv2.Canny(gris, 30, 200), None, iterations=1)
        contours, _ = cv2.findContours(bords, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        candidats = []
        for c in contours:
            x, y, cw, ch = cv2.boundingRect(c)
            if ch == 0:
                continue
            ratio = cw / ch
            if 2.0 <= ratio <= 6.0 and 0.10 * w < cw < 0.60 * w and y > 0.45 * h:
                candidats.append((cw * ch, (x, y, cw, ch)))
        if candidats:
            return max(candidats)[1]
        # Repli : zone centrale basse du véhicule
        return (int(0.25 * w), int(0.60 * h), int(0.50 * w), int(0.20 * h))

    @staticmethod
    def ameliorer(plaque_img):
        """Agrandissement + niveaux de gris + CLAHE + débruitage."""
        plaque_img = cv2.resize(plaque_img, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        gris = cv2.cvtColor(plaque_img, cv2.COLOR_BGR2GRAY)
        gris = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gris)
        return cv2.fastNlMeansDenoising(gris, None, 10, 7, 21)

    def lire_plaque(self, plaque_img):
        """OCR sur les chiffres. Une plaque tunisienne est de la forme
        « 123 تونس 4567 » : on garde le groupe de chiffres de gauche et de droite."""
        img = self.ameliorer(plaque_img)
        resultats = self.ocr.readtext(img, allowlist="0123456789", detail=1)
        resultats.sort(key=lambda r: r[0][0][0])  # tri gauche -> droite
        groupes = [r[1] for r in resultats if r[1].isdigit()]
        if len(groupes) >= 2:
            return f"{groupes[0]} تونس {groupes[-1]}"
        if len(groupes) == 1:  # chiffres collés : on tente de séparer 3 + reste
            g = groupes[0]
            if len(g) >= 5:
                return f"{g[:3]} تونس {g[3:]}"
            return g
        return ""

    # ---------- Pipeline complet ----------
    def analyser(self, frame):
        """Retourne (image annotée, texte de la plaque, voiture détectée ?)."""
        annotee = frame.copy()
        box = self.detecter_voiture(frame)
        if box is None:
            return annotee, "", False
        x1, y1, x2, y2 = box
        cv2.rectangle(annotee, (x1, y1), (x2, y2), VERT, 3)
        voiture = frame[max(y1, 0):y2, max(x1, 0):x2]
        px, py, pw, ph = self.localiser_plaque(voiture)
        plaque_img = voiture[py:py + ph, px:px + pw]
        cv2.rectangle(annotee, (x1 + px, y1 + py), (x1 + px + pw, y1 + py + ph), BLEU, 2)
        texte = self.lire_plaque(plaque_img) if plaque_img.size else ""
        return annotee, texte, True
