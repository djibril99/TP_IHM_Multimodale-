import xml.etree.ElementTree as ET


class Grammaire:
    def __init__(self, fichier):
        self.fichier = fichier
        self.regles = []
        self._charger()

    def _nom(self, element):
        return element.tag.split("}")[-1].lower()

    def _charger(self):
        arbre = ET.parse(self.fichier)
        racine = arbre.getroot()
        for item in racine.iter():
            if self._nom(item) != "item":
                continue
            texte = self._texte_item(item)
            concept = self._concept_item(item)
            if texte and concept:
                self.regles.append({
                    "texte": self._normaliser(texte),
                    "concept": concept
                })
        self.regles.sort(key=lambda r: len(r["texte"]), reverse=True)

    def _texte_item(self, item):
        morceaux = []
        for element in item.iter():
            if self._nom(element) == "tag":
                continue
            if element.text:
                morceaux.append(element.text)
            if element.tail:
                morceaux.append(element.tail)
        return " ".join(" ".join(morceaux).split())

    def _concept_item(self, item):
        for element in item.iter():
            if self._nom(element) != "tag":
                continue
            contenu = "".join(element.itertext()).strip()
            if "out.concept" in contenu and "=" in contenu:
                return contenu.split("=", 1)[1].strip().rstrip(";").strip().strip('"').strip("'")
        return None

    def _normaliser(self, texte):
        texte = texte.lower()
        remplacements = {
            "é": "e", "è": "e", "ê": "e", "ë": "e",
            "à": "a", "â": "a", "ä": "a",
            "î": "i", "ï": "i",
            "ô": "o", "ö": "o",
            "ù": "u", "û": "u", "ü": "u",
            "ç": "c", "'": " "
        }
        for k, v in remplacements.items():
            texte = texte.replace(k, v)
        return " ".join(texte.strip().split())

    def extraire_concepts(self, phrase):
        texte = self._normaliser(phrase)
        concepts_trouves = []
        i = 0
        mots = texte.split()
        while i < len(mots):
            matched = False
            for regle in self.regles:
                regle_mots = regle["texte"].split()
                n = len(regle_mots)
                if mots[i:i + n] == regle_mots:
                    concepts_trouves.append(regle["concept"])
                    i += n
                    matched = True
                    break
            if not matched:
                for regle in self.regles:
                    if mots[i] == regle["concept"]:
                        concepts_trouves.append(regle["concept"])
                        break
                i += 1
        return concepts_trouves
