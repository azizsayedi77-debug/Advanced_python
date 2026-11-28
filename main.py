"""Parking Intelligent - Interface Tkinter."""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import cv2
from PIL import Image, ImageTk

import database as db
from detector import PlateReader

LARGEUR, HAUTEUR = 420, 280


class CameraPanel(ttk.LabelFrame):
    """Un panneau caméra (entrée ou sortie) avec capture, analyse et pointage."""

    def __init__(self, master, app, titre, source, texte_pointer, action):
        super().__init__(master, text=titre, padding=6)
        self.app, self.source, self.action = app, source, action
        self.cap = None
        self.derniere_frame = None
        self.gele = False
        self.plaque = tk.StringVar()

        self.ecran = ttk.Label(self, anchor="center", background="#222")
        self.ecran.grid(row=0, column=0, columnspan=4, sticky="nsew")

        ttk.Button(self, text="▶ Démarrer", command=self.demarrer).grid(row=1, column=0, pady=4, sticky="ew")
        ttk.Button(self, text="📷 Capturer", command=self.capturer).grid(row=1, column=1, pady=4, sticky="ew")
        ttk.Button(self, text="🖼 Image…", command=self.ouvrir_image).grid(row=1, column=2, pady=4, sticky="ew")
        ttk.Button(self, text=texte_pointer, command=self.pointer).grid(row=1, column=3, pady=4, sticky="ew")

        ttk.Label(self, text="Plaque :").grid(row=2, column=0, sticky="e")
        ttk.Entry(self, textvariable=self.plaque, font=("Segoe UI", 12, "bold")).grid(
            row=2, column=1, columnspan=3, sticky="ew", pady=2
        )
        self.statut = ttk.Label(self, text="Caméra arrêtée", foreground="gray")
        self.statut.grid(row=3, column=0, columnspan=4, sticky="w")

    # ----- caméra -----
    def demarrer(self):
        self.gele = False
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(self.source)
            if not self.cap.isOpened():
                messagebox.showerror("Caméra", f"Impossible d'ouvrir la caméra {self.source}.")
                self.cap = None
                return
            self._boucle()
        self.statut.config(text="En direct", foreground="green")

    def _boucle(self):
        if self.cap is not None and self.cap.isOpened():
            ok, frame = self.cap.read()
            if ok:
                self.derniere_frame = frame
                if not self.gele:
                    self.afficher(frame)
            self.after(30, self._boucle)

    def afficher(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        img.thumbnail((LARGEUR, HAUTEUR))
        photo = ImageTk.PhotoImage(img)
        self.ecran.configure(image=photo)
        self.ecran.image = photo

    def arreter(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    # ----- analyse -----
    def ouvrir_image(self):
        chemin = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp")])
        if chemin:
            frame = cv2.imread(chemin)
            if frame is not None:
                self.analyser(frame)

    def capturer(self):
        if self.derniere_frame is None:
            messagebox.showwarning("Capture", "Démarrez d'abord la caméra.")
            return
        self.analyser(self.derniere_frame.copy())

    def analyser(self, frame):
        self.gele = True
        self.statut.config(text="Analyse en cours…", foreground="orange")
        self.update_idletasks()
        try:
            annotee, texte, voiture = self.app.lecteur().analyser(frame)
        except Exception as e:  # modèles absents, etc.
            messagebox.showerror("Analyse", str(e))
            return
        self.afficher(annotee)
        if not voiture:
            self.plaque.set("")
            self.statut.config(text="Aucune voiture détectée", foreground="red")
        else:
            self.plaque.set(texte)
            self.statut.config(
                text=f"Plaque détectée : {texte}" if texte else "Voiture détectée, plaque illisible (corrigez à la main)",
                foreground="green" if texte else "orange",
            )

    # ----- pointage -----
    def pointer(self):
        plaque = self.plaque.get().strip()
        if not plaque:
            messagebox.showwarning("Pointage", "Aucune plaque à enregistrer.")
            return
        ok, msg = self.action(plaque)
        (messagebox.showinfo if ok else messagebox.showwarning)("Pointage", msg)
        self.app.rafraichir()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Parking Intelligent – Monitoring / Gestion du Parking")
        self.geometry("1100x760")
        self._lecteur = None
        db.init_db()

        # Panneaux caméras
        haut = ttk.Frame(self, padding=8)
        haut.pack(fill="x")
        self.cam_entree = CameraPanel(haut, self, "Caméra Entrée", 0, "➜ Pointer Entrée", db.pointer_entree)
        self.cam_sortie = CameraPanel(haut, self, "Caméra Sortie", 1, "⏏ Pointer Sortie", db.pointer_sortie)
        self.cam_entree.pack(side="left", padx=4)
        self.cam_sortie.pack(side="left", padx=4)

        # Résumé
        resume = ttk.LabelFrame(haut, text="Résumé du Parking", padding=10)
        resume.pack(side="left", fill="y", padx=4)
        self.lbl_in = ttk.Label(resume, font=("Segoe UI", 12))
        self.lbl_out = ttk.Label(resume, font=("Segoe UI", 12))
        self.lbl_places = ttk.Label(resume, font=("Segoe UI", 14, "bold"))
        self.barre = ttk.Progressbar(resume, maximum=db.CAPACITE, length=160)
        for w in (self.lbl_in, self.lbl_out, self.lbl_places, self.barre):
            w.pack(anchor="w", pady=8)

        # Historique
        bas = ttk.LabelFrame(self, text="Historique des Pointages", padding=8)
        bas.pack(fill="both", expand=True, padx=8, pady=8)
        barre = ttk.Frame(bas)
        barre.pack(fill="x")
        ttk.Label(barre, text="🔍 Rechercher une plaque :").pack(side="left")
        self.recherche = tk.StringVar()
        self.recherche.trace_add("write", lambda *_: self.rafraichir())
        ttk.Entry(barre, textvariable=self.recherche, width=25).pack(side="left", padx=6)

        cols = ("n", "date", "plaque", "entree", "sortie", "duree", "statut")
        titres = ("#", "Date", "Immatriculation", "Entrée", "Sortie", "Durée", "Statut")
        self.tree = ttk.Treeview(bas, columns=cols, show="headings", height=10)
        for c, t in zip(cols, titres):
            self.tree.heading(c, text=t)
            self.tree.column(c, anchor="center", width=60 if c == "n" else 130)
        self.tree.tag_configure("fini", background="#d6f5dc")
        self.tree.tag_configure("encours", background="#fff1c2")
        self.tree.pack(fill="both", expand=True, pady=6)

        self.rafraichir()
        self.protocol("WM_DELETE_WINDOW", self.quitter)

    def lecteur(self):
        if self._lecteur is None:
            self.config(cursor="watch")
            self.update_idletasks()
            self._lecteur = PlateReader()  # charge YOLO + EasyOCR (1ère fois : lent)
            self.config(cursor="")
        return self._lecteur

    def rafraichir(self):
        s = db.stats()
        self.lbl_in.config(text=f"🚗 Entrées (aujourd'hui) : {s['entrees']}")
        self.lbl_out.config(text=f"🚙 Sorties (aujourd'hui) : {s['sorties']}")
        libres = db.CAPACITE - s["presents"]
        self.lbl_places.config(text=f"Places disponibles : {libres} / {db.CAPACITE}")
        self.barre["value"] = libres

        self.tree.delete(*self.tree.get_children())
        for id_, plaque, entree, sortie, duree in db.historique(self.recherche.get().strip()):
            date, h_in = entree.split(" ")
            h_out = sortie.split(" ")[1] if sortie else "—"
            statut = "Terminé" if sortie else "En cours"
            self.tree.insert(
                "", "end",
                values=(id_, date, plaque, h_in, h_out, db.formater_duree(duree), statut),
                tags=("fini" if sortie else "encours",),
            )

    def quitter(self):
        self.cam_entree.arreter()
        self.cam_sortie.arreter()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
