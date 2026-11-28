"""Gestion des pointages dans SQLite."""
import sqlite3
from datetime import datetime

DB_FILE = "parking.db"
CAPACITE = 30
FMT = "%Y-%m-%d %H:%M:%S"


def _conn():
    return sqlite3.connect(DB_FILE)


def init_db():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS pointages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plaque TEXT NOT NULL,
                entree TEXT NOT NULL,
                sortie TEXT,
                duree_sec INTEGER
            )"""
        )


def formater_duree(sec):
    if sec is None:
        return "—"
    h, reste = divmod(int(sec), 3600)
    m = reste // 60
    return f"{h}h {m:02d}min" if h else f"{m} min"


def est_present(plaque):
    """Vrai si la plaque a une entrée sans sortie (déjà dans le parking)."""
    with _conn() as c:
        r = c.execute(
            "SELECT id FROM pointages WHERE plaque=? AND sortie IS NULL", (plaque,)
        ).fetchone()
    return r is not None


def pointer_entree(plaque):
    if est_present(plaque):
        return False, f"Le véhicule {plaque} est déjà enregistré dans le parking."
    if stats()["presents"] >= CAPACITE:
        return False, "Parking complet."
    with _conn() as c:
        c.execute(
            "INSERT INTO pointages (plaque, entree) VALUES (?, ?)",
            (plaque, datetime.now().strftime(FMT)),
        )
    return True, f"Entrée enregistrée pour {plaque}."


def pointer_sortie(plaque):
    with _conn() as c:
        r = c.execute(
            "SELECT id, entree FROM pointages WHERE plaque=? AND sortie IS NULL "
            "ORDER BY id DESC LIMIT 1",
            (plaque,),
        ).fetchone()
        if r is None:
            return False, f"Aucune entrée en cours trouvée pour {plaque}."
        maintenant = datetime.now()
        duree = int((maintenant - datetime.strptime(r[1], FMT)).total_seconds())
        c.execute(
            "UPDATE pointages SET sortie=?, duree_sec=? WHERE id=?",
            (maintenant.strftime(FMT), duree, r[0]),
        )
    return True, f"Sortie enregistrée pour {plaque}. Durée : {formater_duree(duree)}."


def historique(filtre=""):
    with _conn() as c:
        rows = c.execute(
            "SELECT id, plaque, entree, sortie, duree_sec FROM pointages "
            "WHERE plaque LIKE ? ORDER BY id DESC",
            (f"%{filtre}%",),
        ).fetchall()
    return rows


def stats():
    aujourdhui = datetime.now().strftime("%Y-%m-%d") + "%"
    with _conn() as c:
        entrees = c.execute(
            "SELECT COUNT(*) FROM pointages WHERE entree LIKE ?", (aujourdhui,)
        ).fetchone()[0]
        sorties = c.execute(
            "SELECT COUNT(*) FROM pointages WHERE sortie LIKE ?", (aujourdhui,)
        ).fetchone()[0]
        presents = c.execute(
            "SELECT COUNT(*) FROM pointages WHERE sortie IS NULL"
        ).fetchone()[0]
    return {"entrees": entrees, "sorties": sorties, "presents": presents}
