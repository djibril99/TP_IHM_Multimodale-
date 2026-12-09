import time
from enum import Enum
from config import FUSION_TIMEOUT, DEFAULT_COLOR


class EtatAutomate(Enum):
    IDLE = "IDLE (En attente)"
    ATTENTE_PARAMETRES = "COLLECTE_PARAMETRES"
    ATTENTE_POINTAGE_REF = "ATTENTE_DESIGNATION_REF"
    ATTENTE_POINTAGE_DEST = "ATTENTE_DESIGNATION_DEST"
    PRET = "COMMANDE_PRETE"


class StructureFusion:
    def __init__(self):
        self.reinitialiser()

    def reinitialiser(self):
        self.etat_automate = EtatAutomate.IDLE
        self.action = None
        self.forme = None
        self.couleur = None
        self.position_destination = None
        self.position_reference = None
        self.objet_reference_id = None

        self.besoin_clic_destination = False
        self.besoin_clic_couleur = False
        self.besoin_clic_objet = False

        self.modalites_utilisees = set()
        self.dernier_timestamp = None

    def verifier_expiration(self):
        if self.dernier_timestamp is not None:
            if (time.time() - self.dernier_timestamp) > FUSION_TIMEOUT:
                self.reinitialiser()
                return True
        return False

    def toucher(self, modalite):
        self.dernier_timestamp = time.time()
        self.modalites_utilisees.add(modalite)

    def est_multimodal(self):
        return len(self.modalites_utilisees) >= 2

    def mettre_a_jour_etat_automate(self):
        if self.est_pret():
            self.etat_automate = EtatAutomate.PRET
        elif (self.besoin_clic_objet or self.besoin_clic_couleur) and self.position_reference is None:
            self.etat_automate = EtatAutomate.ATTENTE_POINTAGE_REF
        elif self.besoin_clic_destination and self.position_destination is None:
            self.etat_automate = EtatAutomate.ATTENTE_POINTAGE_DEST
        elif self.action is not None or self.forme is not None or self.couleur is not None:
            self.etat_automate = EtatAutomate.ATTENTE_PARAMETRES
        else:
            self.etat_automate = EtatAutomate.IDLE

    def est_pret(self):
        if not self.est_multimodal():
            return False

        if self.action == "creer":
            if self.forme is None:
                return False
            if self.besoin_clic_destination and self.position_destination is None:
                return False
            if self.besoin_clic_couleur and (self.position_reference is None or self.couleur is None):
                return False
            return True

        if self.action == "deplacer":
            if self.position_reference is None or self.position_destination is None:
                return False
            return True

        return False

    def construire_commande(self):
        couleur_finale = self.couleur if self.couleur is not None else DEFAULT_COLOR
        return {
            "action": self.action,
            "forme": self.forme,
            "couleur": couleur_finale,
            "position": self.position_destination,
            "position_reference": self.position_reference,
            "objet_reference_id": self.objet_reference_id,
            "modalites": sorted(list(self.modalites_utilisees))
        }
