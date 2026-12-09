from ivy.std_api import IvyInit, IvyStart, IvyBindMsg, IvySendMsg, IvyStop
from config import IVY_BUS, IVY_AGENT_ENGINE


class GestionnaireIvy:
    def __init__(self, on_parole=None, on_geste=None, on_couleur_ref=None):
        self.on_parole = on_parole
        self.on_geste = on_geste
        self.on_couleur_ref = on_couleur_ref
        self.actif = False

    def demarrer(self):
        if self.actif:
            return
        IvyInit(IVY_AGENT_ENGINE, f"[{IVY_AGENT_ENGINE}] Pret", 0, lambda a, e: None, lambda a, d: None)
        IvyStart(IVY_BUS)
        self.actif = True

        IvyBindMsg(self._cb_sra5, r"^sra5 Parsed=(?:'([^']*)'|(\S+)).*$")
        IvyBindMsg(self._cb_gesture, r"^OneDollarIvy Template=(?:'([^']*)'|(\S+)).*$")
        IvyBindMsg(self._cb_gesture, r"^.*[Gg]esture.*=(?:'([^']*)'|(\S+)).*$")
        IvyBindMsg(self._cb_couleur_ref, r"^couleur_reference Couleur='([^']*)'$")

    def _cb_sra5(self, agent, g1, g2):
        texte = g1 if g1 else g2
        if texte and self.on_parole:
            self.on_parole(texte)

    def _cb_gesture(self, agent, g1, g2):
        geste = g1 if g1 else g2
        if geste and self.on_geste:
            self.on_geste(geste)

    def _cb_couleur_ref(self, agent, couleur):
        if self.on_couleur_ref:
            self.on_couleur_ref(couleur)

    def emettre_sra5_simule(self, concept):
        msg = f"sra5 Parsed='{concept}' Confidence=0,95 NP=1 Num_A=0"
        if self.actif:
            IvySendMsg(msg)
        return msg

    def emettre_geste_simule(self, template):
        msg = f"OneDollarIvy Template='{template}' Confidence=0.92"
        if self.actif:
            IvySendMsg(msg)
        return msg

    def envoyer_vers_palette_processing(self, commande):
        if not self.actif:
            return
        action = commande["action"]
        if action == "creer":
            x, y = commande["position"] if commande["position"] else (250, 250)
            IvySendMsg(f"Palette Create Shape={commande['forme']} Color={commande['couleur']} X={int(x)} Y={int(y)}")
        elif action == "deplacer":
            sx, sy = commande["position_reference"]
            dx, dy = commande["position"]
            IvySendMsg(f"Palette Move X={int(sx)} Y={int(sy)} ToX={int(dx)} ToY={int(dy)}")

    def parler_ppilot5(self, texte):
        if self.actif:
            IvySendMsg(f"ppilot5 Say={texte}")

    def arreter(self):
        if self.actif:
            IvyStop()
            self.actif = False
