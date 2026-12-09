from state import StructureFusion


class MoteurFusion:
    def __init__(self, on_commande_prete=None, on_demande_reference=None, on_etat_change=None):
        self.structure = StructureFusion()
        self.on_commande_prete = on_commande_prete
        self.on_demande_reference = on_demande_reference
        self.on_etat_change = on_etat_change

    def _notifier_etat(self):
        self.structure.mettre_a_jour_etat_automate()
        if self.on_etat_change:
            self.on_etat_change(self.structure)

    def traiter_concepts_vocaux(self, concepts, curseur_info=None):
        """
        Traite les concepts vocaux et résout immédiatement les déictiques
        ('ici', 'cetobjet', 'decettecouleur') avec la position courante du curseur souris.
        curseur_info : dict {"pos": (x, y) | None, "objet": dict | None}
        """
        self.structure.verifier_expiration()
        if not concepts:
            return None

        self.structure.toucher("parole")

        pos_souris = curseur_info.get("pos") if curseur_info else None
        obj_souris = curseur_info.get("objet") if curseur_info else None

        for c in concepts:
            if c in ("creer", "deplacer"):
                self.structure.action = c
                if c == "deplacer":
                    self.structure.besoin_clic_objet = True
                    self.structure.besoin_clic_destination = True
            elif c in ("rectangle", "cercle", "triangle", "losange"):
                self.structure.forme = c
            elif c in ("rouge", "vert", "bleu"):
                self.structure.couleur = c
                self.structure.besoin_clic_couleur = False
            elif c == "cetobjet":
                self.structure.besoin_clic_objet = True
                if pos_souris is not None:
                    self.structure.toucher("pointage")
                    self.structure.position_reference = (float(pos_souris[0]), float(pos_souris[1]))
                    if obj_souris is not None:
                        self.structure.objet_reference_id = obj_souris["id"]
                        if self.structure.forme is None:
                            self.structure.forme = obj_souris["forme"]
            elif c == "decettecouleur":
                self.structure.besoin_clic_couleur = True
                if pos_souris is not None and obj_souris is not None:
                    self.structure.toucher("pointage")
                    self.structure.position_reference = (float(pos_souris[0]), float(pos_souris[1]))
                    self.structure.couleur = obj_souris["couleur"]
            elif c == "ici":
                self.structure.besoin_clic_destination = True
                if pos_souris is not None:
                    self.structure.toucher("pointage")
                    # Si on déplace et qu'aucun objet source n'a encore été pointé,
                    # mais que la souris survole un objet maintenant, on le prend comme source.
                    if (self.structure.action == "deplacer"
                            and self.structure.position_reference is None
                            and obj_souris is not None):
                        self.structure.position_reference = (float(pos_souris[0]), float(pos_souris[1]))
                        self.structure.objet_reference_id = obj_souris["id"]
                    else:
                        self.structure.position_destination = (float(pos_souris[0]), float(pos_souris[1]))

        # Cas implicite : déplacement dit pendant qu'on survole un objet sans dire "cet objet"
        if (self.structure.action == "deplacer"
                and self.structure.position_reference is None
                and "cetobjet" not in concepts
                and "ici" not in concepts
                and obj_souris is not None
                and pos_souris is not None):
            self.structure.toucher("pointage")
            self.structure.position_reference = (float(pos_souris[0]), float(pos_souris[1]))
            self.structure.objet_reference_id = obj_souris["id"]

        self._notifier_etat()
        return self._verifier_et_declencher()

    def traiter_geste(self, nom_geste):
        self.structure.verifier_expiration()
        g = nom_geste.lower().strip()
        self.structure.toucher("geste")

        if g in ("rectangle", "cercle", "triangle", "losange"):
            self.structure.forme = g
        elif g in ("move", "deplacer", "déplacer"):
            self.structure.action = "deplacer"
            self.structure.besoin_clic_objet = True
            self.structure.besoin_clic_destination = True
        elif g in ("create", "creer", "créer"):
            self.structure.action = "creer"

        self._notifier_etat()
        return self._verifier_et_declencher()

    def traiter_clic_palette(self, x, y, objet_sous_curseur=None):
        self.structure.verifier_expiration()
        self.structure.toucher("pointage")
        coord = (float(x), float(y))

        if self.structure.besoin_clic_couleur and self.structure.couleur is None:
            self.structure.position_reference = coord
            if objet_sous_curseur is not None:
                self.structure.couleur = objet_sous_curseur["couleur"]
            elif self.on_demande_reference:
                self.on_demande_reference("couleur", coord)
        elif self.structure.besoin_clic_objet and self.structure.position_reference is None:
            self.structure.position_reference = coord
            if objet_sous_curseur is not None:
                self.structure.objet_reference_id = objet_sous_curseur["id"]
        else:
            self.structure.position_destination = coord

        self._notifier_etat()
        return self._verifier_et_declencher()

    def resoudre_couleur_externe(self, couleur):
        if self.structure.besoin_clic_couleur:
            self.structure.couleur = couleur
            self._notifier_etat()
            return self._verifier_et_declencher()
        return None

    def _verifier_et_declencher(self):
        if self.structure.est_pret():
            commande = self.structure.construire_commande()
            if self.on_commande_prete:
                self.on_commande_prete(commande)
            self.structure.reinitialiser()
            self._notifier_etat()
            return commande
        return None
