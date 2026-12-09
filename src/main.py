import ctypes
import math
import random

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, Ellipse, Line, Mesh, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.widget import Widget

from config import GRAMMAR_PATH
from grammaire import Grammaire
from fusion import MoteurFusion
from ivy_bus import GestionnaireIvy
from microphone import ReconnaissanceVocaleMicro

Window.size = (1300, 840)
Window.minimum_width = 1024
Window.minimum_height = 680
Window.clearcolor = (0.94, 0.95, 0.97, 1.0)

PALETTE_COULEURS = {
    "rouge": (0.91, 0.22, 0.25, 1.0),
    "vert":  (0.16, 0.68, 0.37, 1.0),
    "bleu":  (0.18, 0.45, 0.92, 1.0),
}


class StyledCard(BoxLayout):
    def __init__(self, bg_color=(1, 1, 1, 1), border_color=(0.82, 0.85, 0.90, 1), **kwargs):
        super().__init__(**kwargs)
        self.bg_color = bg_color
        self.border_color = border_color
        with self.canvas.before:
            Color(*self.bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            Color(*self.border_color)
            self._border = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(10)), width=1.2)
        self.bind(pos=self._update_graphics, size=self._update_graphics)

    def _update_graphics(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(10))


class ModernButton(Button):
    def __init__(self, bg_color=(0.24, 0.32, 0.71, 1.0), text_color=(1, 1, 1, 1), **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = text_color
        self.bold = True
        self.font_size = dp(13)
        self._bg = bg_color
        with self.canvas.before:
            self._col_instr = Color(*self._bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(7)])
        self.bind(pos=self._upd, size=self._upd, state=self._upd_state)

    def _upd(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size

    def _upd_state(self, *args):
        if self.state == "down":
            self._col_instr.rgba = (self._bg[0] * 0.8, self._bg[1] * 0.8, self._bg[2] * 0.8, 1.0)
        else:
            self._col_instr.rgba = self._bg


class Recognizer2DSimple:
    @staticmethod
    def reconnaitre(points):
        if len(points) < 8:
            return None
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        w = max(xs) - min(xs)
        h = max(ys) - min(ys)
        if w < 25 and h < 25:
            return None

        longueur = sum(
            math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])
            for i in range(len(points) - 1)
        )
        dist_fermeture = math.hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1])

        if dist_fermeture > 0.45 * longueur:
            return "deplacer"

        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        rayons = [math.hypot(p[0] - cx, p[1] - cy) for p in points]
        r_min, r_max = min(rayons), max(rayons)
        ratio_rayon = r_min / r_max if r_max > 0 else 0

        if ratio_rayon > 0.72:
            return "cercle"

        proche_axes = sum(
            1 for p in points
            if abs(p[0] - cx) < 0.18 * w or abs(p[1] - cy) < 0.18 * h
        )
        if proche_axes / len(points) > 0.42:
            return "losange"

        y_mid = min(ys) + 0.5 * h
        haut_xs = [p[0] for p in points if p[1] > y_mid]
        bas_xs = [p[0] for p in points if p[1] <= y_mid]
        w_haut = (max(haut_xs) - min(haut_xs)) if haut_xs else w
        w_bas = (max(bas_xs) - min(bas_xs)) if bas_xs else w

        if w_bas > 0 and (w_haut / w_bas) < 0.58:
            return "triangle"

        return "rectangle"


class PaletteCanvas(Widget):
    def __init__(self, on_clic_palette=None, on_geste_trace=None, on_survol_change=None, **kwargs):
        super().__init__(**kwargs)
        self.on_clic_palette = on_clic_palette
        self.on_geste_trace = on_geste_trace
        self.on_survol_change = on_survol_change
        self.objets = []
        self.mode_geste = False
        self.trace_courant = []
        self.dernier_clic_marqueur = None

        # Suivi temps réel du curseur souris (pour déictiques vocaux sans clic)
        self.curseur_local = None
        self.objet_survole = None
        Window.bind(mouse_pos=self._on_mouse_pos)

        with self.canvas.before:
            Color(0.99, 0.995, 1.0, 1.0)
            self.fond = Rectangle(pos=self.pos, size=self.size)

        self.bind(pos=self._maj_fond, size=self._maj_fond)

    def _on_mouse_pos(self, window, pos):
        wx, wy = pos
        if self.collide_point(wx, wy):
            lx = wx - self.x
            ly = wy - self.y
            self.curseur_local = (lx, ly)
            ancien_obj = self.objet_survole
            self.objet_survole = self.trouver_objet_au_point(lx, ly)
            if self.objet_survole != ancien_obj:
                self.redessiner()
            if self.on_survol_change:
                self.on_survol_change(self.curseur_local, self.objet_survole)
        else:
            if self.curseur_local is not None:
                self.curseur_local = None
                self.objet_survole = None
                self.redessiner()
                if self.on_survol_change:
                    self.on_survol_change(None, None)

    def get_curseur_info(self):
        return {
            "pos": self.curseur_local,
            "objet": self.objet_survole
        }

    def _maj_fond(self, *args):
        self.fond.pos = self.pos
        self.fond.size = self.size
        self.redessiner()

    def on_touch_down(self, touch):
        if not self.collide_point(touch.x, touch.y):
            return super().on_touch_down(touch)

        local_x = touch.x - self.x
        local_y = touch.y - self.y
        self.curseur_local = (local_x, local_y)

        if self.mode_geste:
            self.trace_courant = [(local_x, local_y)]
            with self.canvas.after:
                Color(0.15, 0.15, 0.25, 0.8)
                touch.ud["ligne_geste"] = Line(points=[touch.x, touch.y], width=2.5)
            return True

        self.dernier_clic_marqueur = (local_x, local_y)
        objet_touche = self.trouver_objet_au_point(local_x, local_y)
        self.redessiner()

        if self.on_clic_palette:
            self.on_clic_palette(local_x, local_y, objet_touche)
        return True

    def on_touch_move(self, touch):
        if self.mode_geste and "ligne_geste" in touch.ud:
            local_x = touch.x - self.x
            local_y = touch.y - self.y
            self.trace_courant.append((local_x, local_y))
            touch.ud["ligne_geste"].points += [touch.x, touch.y]
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if self.mode_geste and "ligne_geste" in touch.ud:
            geste = Recognizer2DSimple.reconnaitre(self.trace_courant)
            self.trace_courant = []
            self.redessiner()
            if geste and self.on_geste_trace:
                self.on_geste_trace(geste)
            return True
        return super().on_touch_up(touch)

    def creer_forme(self, forme, couleur, x=None, y=None):
        if x is None or y is None:
            x = random.uniform(dp(100), max(dp(150), self.width - dp(100)))
            y = random.uniform(dp(100), max(dp(150), self.height - dp(100)))

        obj = {
            "id": len(self.objets) + 1,
            "forme": forme,
            "couleur": couleur,
            "x": float(x),
            "y": float(y)
        }
        self.objets.append(obj)
        self.dernier_clic_marqueur = None
        if self.curseur_local:
            self.objet_survole = self.trouver_objet_au_point(*self.curseur_local)
        self.redessiner()
        return obj

    def deplacer_forme(self, pos_source, pos_dest, forme_filtre=None, couleur_filtre=None, objet_id=None):
        sx, sy = pos_source
        dx, dy = pos_dest
        cible = None

        if objet_id is not None:
            for obj in self.objets:
                if obj["id"] == objet_id:
                    cible = obj
                    break

        if cible is None:
            cible = self.trouver_objet_au_point(sx, sy, forme_filtre=forme_filtre, couleur_filtre=couleur_filtre)
        if cible is None:
            cible = self.trouver_objet_au_point(sx, sy)

        if cible is not None:
            cible["x"] = float(dx)
            cible["y"] = float(dy)
            self.dernier_clic_marqueur = None
            if self.curseur_local:
                self.objet_survole = self.trouver_objet_au_point(*self.curseur_local)
            self.redessiner()
            return cible
        return None

    def vider(self):
        self.objets.clear()
        self.objet_survole = None
        self.dernier_clic_marqueur = None
        self.redessiner()

    def trouver_objet_au_point(self, x, y, forme_filtre=None, couleur_filtre=None):
        for obj in reversed(self.objets):
            if forme_filtre and obj["forme"] != forme_filtre:
                continue
            if couleur_filtre and obj["couleur"] != couleur_filtre:
                continue
            if self._point_dans_forme(obj, x, y):
                return obj
        return None

    def _point_dans_forme(self, obj, x, y):
        cx, cy = obj["x"], obj["y"]
        forme = obj["forme"]
        if forme == "rectangle":
            return abs(x - cx) <= dp(65) and abs(y - cy) <= dp(40)
        elif forme == "cercle":
            return math.hypot(x - cx, y - cy) <= dp(48)
        elif forme == "triangle":
            return abs(x - cx) <= dp(58) and abs(y - cy) <= dp(48)
        elif forme == "losange":
            return (abs(x - cx) / dp(62) + abs(y - cy) / dp(48)) <= 1.0
        return False

    def redessiner(self):
        self.canvas.after.clear()
        with self.canvas.after:
            Color(0.91, 0.93, 0.96, 1.0)
            pas = int(dp(40))
            for gx in range(int(self.x), int(self.right), pas):
                Line(points=[gx, self.y, gx, self.top], width=1)
            for gy in range(int(self.y), int(self.top), pas):
                Line(points=[self.x, gy, self.right, gy], width=1)

            for obj in self.objets:
                self._dessiner_objet(obj, surligner=(obj == self.objet_survole))

            if self.dernier_clic_marqueur is not None:
                mx = self.x + self.dernier_clic_marqueur[0]
                my = self.y + self.dernier_clic_marqueur[1]
                Color(0.95, 0.35, 0.10, 0.95)
                Line(circle=(mx, my, dp(10)), width=2)
                Line(points=[mx - dp(14), my, mx + dp(14), my], width=1.5)
                Line(points=[mx, my - dp(14), mx, my + dp(14)], width=1.5)

    def _dessiner_objet(self, obj, surligner=False):
        cx = self.x + obj["x"]
        cy = self.y + obj["y"]
        rgba = PALETTE_COULEURS.get(obj["couleur"], (0.3, 0.4, 0.8, 1.0))
        forme = obj["forme"]
        border_col = (0.05, 0.75, 0.35, 1.0) if surligner else (0.1, 0.12, 0.18, 0.85)
        border_w = 3.0 if surligner else 1.8

        Color(*rgba)
        if forme == "rectangle":
            w, h = dp(130), dp(80)
            Rectangle(pos=(cx - w / 2, cy - h / 2), size=(w, h))
            Color(*border_col)
            Line(rectangle=(cx - w / 2, cy - h / 2, w, h), width=border_w)

        elif forme == "cercle":
            r = dp(48)
            Ellipse(pos=(cx - r, cy - r), size=(2 * r, 2 * r))
            Color(*border_col)
            Line(circle=(cx, cy, r), width=border_w)

        elif forme == "triangle":
            w, h = dp(116), dp(96)
            p1 = (cx, cy + h / 2)
            p2 = (cx - w / 2, cy - h / 2)
            p3 = (cx + w / 2, cy - h / 2)
            Mesh(vertices=[p1[0], p1[1], 0, 0, p2[0], p2[1], 0, 0, p3[0], p3[1], 0, 0],
                 indices=[0, 1, 2], mode="triangles")
            Color(*border_col)
            Line(points=[p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p1[0], p1[1]], width=border_w)

        elif forme == "losange":
            w, h = dp(124), dp(96)
            p1 = (cx, cy + h / 2)
            p2 = (cx + w / 2, cy)
            p3 = (cx, cy - h / 2)
            p4 = (cx - w / 2, cy)
            Mesh(vertices=[p1[0], p1[1], 0, 0, p2[0], p2[1], 0, 0, p3[0], p3[1], 0, 0, p4[0], p4[1], 0, 0],
                 indices=[0, 1, 2, 0, 2, 3], mode="triangles")
            Color(*border_col)
            Line(points=[p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p4[0], p4[1], p1[0], p1[1]], width=border_w)


class StudioMultimodalApp(App):

    def _make_label(self, text, size=14, bold=False, color=(0.12, 0.15, 0.22, 1), halign="left", **kwargs):
        lbl = Label(text=text, font_size=dp(size), bold=bold, color=color, halign=halign, valign="middle", **kwargs)
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        return lbl

    def build(self):
        self.title = "Studio Multimodal - Fusion IHM (UPSSITECH 5A SRI)"

        self.grammaire = Grammaire(GRAMMAR_PATH)
        self.moteur = MoteurFusion(
            on_commande_prete=self._executer_commande_multimodale,
            on_etat_change=self._rafraichir_vue_fusion
        )
        self.ivy = GestionnaireIvy(
            on_parole=lambda msg: Clock.schedule_once(lambda dt: self._recevoir_parole_ivy(msg)),
            on_geste=lambda msg: Clock.schedule_once(lambda dt: self._recevoir_geste_ivy(msg)),
            on_couleur_ref=lambda c: Clock.schedule_once(lambda dt: self.moteur.resoudre_couleur_externe(c))
        )
        self.micro = ReconnaissanceVocaleMicro(
            on_phrase_reconnue=lambda txt: Clock.schedule_once(lambda dt: self._sur_parole_micro(txt)),
            on_statut=lambda st: Clock.schedule_once(lambda dt: self._maj_statut_micro(st))
        )

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))

        header = StyledCard(bg_color=(0.15, 0.22, 0.45, 1), size_hint_y=None, height=dp(56), padding=[dp(16), dp(8)])
        header.add_widget(self._make_label(
            "STUDIO DE FUSION MULTIMODALE  |  Put That There (Curseur + Voix)",
            size=18, bold=True, color=(1, 1, 1, 1)
        ))
        self.lbl_ivy_status = self._make_label(
            "Bus Ivy : Initialisation...", size=13, color=(0.82, 0.90, 1, 1), halign="right", size_hint_x=0.42
        )
        header.add_widget(self.lbl_ivy_status)
        root.add_widget(header)

        corps = BoxLayout(orientation="horizontal", spacing=dp(12))

        # --- COLONNE GAUCHE : PALETTE ---
        col_gauche = StyledCard(orientation="vertical", padding=dp(10), spacing=dp(8), size_hint_x=0.60)

        barre_palette = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        self.lbl_curseur = self._make_label(
            "PALETTE (Survol souris = 'ici' / 'cet objet' sans cliquer)", size=13, bold=True
        )
        barre_palette.add_widget(self.lbl_curseur)

        self.btn_mode_geste = ToggleButton(
            text="Mode Tracé : OFF",
            size_hint_x=None,
            width=dp(145),
            font_size=dp(13),
            bold=True
        )
        self.btn_mode_geste.bind(state=self._basculer_mode_geste)
        barre_palette.add_widget(self.btn_mode_geste)

        btn_reset_canvas = ModernButton(
            text="Effacer tout",
            bg_color=(0.85, 0.28, 0.30, 1),
            size_hint_x=None,
            width=dp(105),
            on_release=lambda *a: self.palette.vider()
        )
        barre_palette.add_widget(btn_reset_canvas)
        col_gauche.add_widget(barre_palette)

        self.palette = PaletteCanvas(
            on_clic_palette=self._sur_clic_palette,
            on_geste_trace=self._sur_geste_palette,
            on_survol_change=self._sur_survol_palette
        )
        col_gauche.add_widget(self.palette)
        corps.add_widget(col_gauche)

        # --- COLONNE DROITE : PANNEAU MULTIMODAL ---
        col_droite = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_x=0.40)

        carte_etat = StyledCard(orientation="vertical", padding=dp(12), spacing=dp(6), size_hint_y=0.36)
        carte_etat.add_widget(self._make_label("MACHINE A ETATS & STRUCTURE DE FUSION", size=14, bold=True))

        self.lbl_automate = self._make_label(
            "État : IDLE (En attente)", size=14, bold=True, color=(0.16, 0.35, 0.78, 1)
        )
        self.lbl_slots = self._make_label(
            "Action : —   |   Forme : —\nCouleur : —   |   Destination : —\nRéférence pointée : —", size=13
        )
        self.lbl_modalites = self._make_label(
            "Modalités fusionnées : aucune (min. 2 requises)", size=12, color=(0.35, 0.40, 0.48, 1)
        )
        self.lbl_feedback = self._make_label(
            "Placez la souris sur la palette et dites : 'créer un cercle rouge ici'.",
            size=12, color=(0.20, 0.45, 0.30, 1)
        )

        btn_reset_fusion = ModernButton(
            text="Réinitialiser la fusion en cours",
            bg_color=(0.45, 0.50, 0.58, 1),
            size_hint_y=None,
            height=dp(30),
            on_release=lambda *a: self._reinitialiser_fusion()
        )
        carte_etat.add_widget(self.lbl_automate)
        carte_etat.add_widget(self.lbl_slots)
        carte_etat.add_widget(self.lbl_modalites)
        carte_etat.add_widget(self.lbl_feedback)
        carte_etat.add_widget(btn_reset_fusion)
        col_droite.add_widget(carte_etat)

        carte_voix = StyledCard(orientation="vertical", padding=dp(12), spacing=dp(6), size_hint_y=0.42)

        barre_micro = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(34), spacing=dp(8))
        barre_micro.add_widget(self._make_label("PAROLE (Micro + Agent sra5)", size=14, bold=True))

        self.btn_micro = ToggleButton(
            text="Micro : OFF",
            size_hint_x=None,
            width=dp(120),
            font_size=dp(12),
            bold=True
        )
        self.btn_micro.bind(state=self._basculer_micro)
        barre_micro.add_widget(self.btn_micro)
        carte_voix.add_widget(barre_micro)

        self.lbl_micro_status = self._make_label(
            "Micro : Inactif (activez 'Micro : OFF' pour commander à la voix + souris)",
            size=11, color=(0.40, 0.45, 0.52, 1), size_hint_y=None, height=dp(20)
        )
        carte_voix.add_widget(self.lbl_micro_status)

        grille_voix = GridLayout(cols=3, spacing=dp(6))
        commandes_vocales = [
            ("Créer", "creer", (0.20, 0.42, 0.78, 1)),
            ("Déplacer", "deplacer", (0.20, 0.42, 0.78, 1)),
            ("Ici", "ici", (0.15, 0.55, 0.55, 1)),
            ("Rectangle", "rectangle", (0.32, 0.38, 0.48, 1)),
            ("Cercle", "cercle", (0.32, 0.38, 0.48, 1)),
            ("Triangle", "triangle", (0.32, 0.38, 0.48, 1)),
            ("Losange", "losange", (0.32, 0.38, 0.48, 1)),
            ("Rouge", "rouge", (0.82, 0.22, 0.25, 1)),
            ("Vert", "vert", (0.16, 0.62, 0.34, 1)),
            ("Bleu", "bleu", (0.18, 0.45, 0.88, 1)),
            ("Cet objet", "cetobjet", (0.55, 0.35, 0.68, 1)),
            ("Cette couleur", "decettecouleur", (0.55, 0.35, 0.68, 1))
        ]
        for label_btn, concept, col_btn in commandes_vocales:
            btn = ModernButton(
                text=label_btn,
                bg_color=col_btn,
                on_release=lambda instance, c=concept: self._simuler_parole(c)
            )
            grille_voix.add_widget(btn)

        carte_voix.add_widget(grille_voix)
        col_droite.add_widget(carte_voix)

        carte_geste = StyledCard(orientation="vertical", padding=dp(12), spacing=dp(6), size_hint_y=0.22)
        carte_geste.add_widget(self._make_label("GESTES 2D ($1_Recognizer / OneDollarIvy)", size=14, bold=True))

        grille_gestes = GridLayout(cols=3, spacing=dp(6))
        gestes_2d = [
            ("Geste Rectangle", "rectangle"),
            ("Geste Cercle", "cercle"),
            ("Geste Triangle", "triangle"),
            ("Geste Losange", "losange"),
            ("Geste Déplacer", "deplacer"),
        ]
        for label_g, tpl in gestes_2d:
            btn = ModernButton(
                text=label_g,
                bg_color=(0.18, 0.50, 0.42, 1),
                on_release=lambda instance, g=tpl: self._simuler_geste(g)
            )
            grille_gestes.add_widget(btn)

        carte_geste.add_widget(grille_gestes)
        col_droite.add_widget(carte_geste)

        corps.add_widget(col_droite)
        root.add_widget(corps)

        try:
            self.ivy.demarrer()
            self.lbl_ivy_status.text = "Bus Ivy : CONNECTE (127.255.255.255:2010)"
        except Exception as e:
            self.lbl_ivy_status.text = f"Bus Ivy : Mode local ({e})"

        return root

    def _sur_survol_palette(self, pos, obj):
        if pos is None:
            self.lbl_curseur.text = "PALETTE (Placez la souris ici pour désigner à la voix)"
        elif obj is not None:
            self.lbl_curseur.text = f"PALETTE | Curseur ({int(pos[0])}, {int(pos[1])}) sur {obj['forme']} {obj['couleur']}"
        else:
            self.lbl_curseur.text = f"PALETTE | Curseur ({int(pos[0])}, {int(pos[1])})"

    def _basculer_micro(self, instance, state):
        if state == "down":
            instance.text = "Micro : ON"
            self.micro.demarrer()
        else:
            instance.text = "Micro : OFF"
            self.micro.arreter()
            self.lbl_micro_status.text = "Micro : Désactivé"

    def _maj_statut_micro(self, statut):
        self.lbl_micro_status.text = statut

    def _sur_parole_micro(self, phrase):
        concepts = self.grammaire.extraire_concepts(phrase)
        curseur = self.palette.get_curseur_info()
        if concepts:
            for c in concepts:
                self.ivy.emettre_sra5_simule(c)
            pos_txt = f" | curseur=({int(curseur['pos'][0])},{int(curseur['pos'][1])})" if curseur["pos"] else ""
            self.lbl_feedback.text = f"[Micro] '{phrase}' -> {concepts}{pos_txt}"
            self.moteur.traiter_concepts_vocaux(concepts, curseur_info=curseur)
        else:
            self.lbl_feedback.text = f"[Micro] '{phrase}' (aucun mot-clé reconnu)"

    def _basculer_mode_geste(self, instance, state):
        actif = (state == "down")
        self.palette.mode_geste = actif
        instance.text = "Mode Tracé : ON" if actif else "Mode Tracé : OFF"
        self.lbl_feedback.text = (
            "Mode Tracé 2D actif : dessinez une forme ou un trait de déplacement sur la palette."
            if actif else
            "Mode Pointage / Survol actif : survolez ou cliquez sur la palette."
        )

    def _simuler_parole(self, concept):
        self.ivy.emettre_sra5_simule(concept)
        self._recevoir_parole_ivy(concept)

    def _simuler_geste(self, template):
        self.ivy.emettre_geste_simule(template)
        self._recevoir_geste_ivy(template)

    def _recevoir_parole_ivy(self, texte):
        concepts = self.grammaire.extraire_concepts(texte)
        curseur = self.palette.get_curseur_info()
        self.lbl_feedback.text = f"[Parole sra5] '{texte}' -> concepts={concepts}"
        self.moteur.traiter_concepts_vocaux(concepts, curseur_info=curseur)

    def _recevoir_geste_ivy(self, geste):
        self.lbl_feedback.text = f"[Geste 2D] '{geste}' reconnu"
        self.moteur.traiter_geste(geste)

    def _sur_geste_palette(self, geste):
        self.ivy.emettre_geste_simule(geste)
        self._recevoir_geste_ivy(geste)

    def _sur_clic_palette(self, x, y, objet_touche):
        info_obj = f"{objet_touche['forme']} {objet_touche['couleur']}" if objet_touche else "zone vide"
        self.lbl_feedback.text = f"[Pointage] ({int(x)}, {int(y)}) sur {info_obj}"
        self.moteur.traiter_clic_palette(x, y, objet_sous_curseur=objet_touche)

    def _reinitialiser_fusion(self):
        self.moteur.structure.reinitialiser()
        self._rafraichir_vue_fusion(self.moteur.structure)
        self.lbl_feedback.text = "Structure de fusion réinitialisée."

    def _rafraichir_vue_fusion(self, s):
        self.lbl_automate.text = f"État : {s.etat_automate.value}"
        pos_dest = f"({int(s.position_destination[0])}, {int(s.position_destination[1])})" if s.position_destination else "—"
        pos_ref = f"({int(s.position_reference[0])}, {int(s.position_reference[1])})" if s.position_reference else "—"
        self.lbl_slots.text = (
            f"Action : {s.action or '—'}   |   Forme : {s.forme or '—'}\n"
            f"Couleur : {s.couleur or '—'}   |   Destination : {pos_dest}\n"
            f"Référence pointée : {pos_ref}"
        )
        mods = ", ".join(sorted(s.modalites_utilisees)) if s.modalites_utilisees else "aucune"
        self.lbl_modalites.text = f"Modalités fusionnées : {mods}"

    def _executer_commande_multimodale(self, cmd):
        action = cmd["action"]
        if action == "creer":
            x, y = cmd["position"] if cmd["position"] else (None, None)
            obj = self.palette.creer_forme(cmd["forme"], cmd["couleur"], x, y)
            msg_vocal = f"Création d'un {obj['forme']} {obj['couleur']}"
            self.lbl_feedback.text = f"SUCCES : {msg_vocal} (via {', '.join(cmd['modalites'])})"
            self.ivy.envoyer_vers_palette_processing(cmd)
            self.ivy.parler_ppilot5(msg_vocal)

        elif action == "deplacer":
            obj = self.palette.deplacer_forme(
                cmd["position_reference"],
                cmd["position"],
                forme_filtre=cmd["forme"],
                couleur_filtre=cmd["couleur"] if "parole" in cmd["modalites"] else None,
                objet_id=cmd.get("objet_reference_id")
            )
            if obj:
                msg_vocal = f"Déplacement du {obj['forme']} {obj['couleur']}"
                self.lbl_feedback.text = f"SUCCES : {msg_vocal}"
                self.ivy.envoyer_vers_palette_processing(cmd)
                self.ivy.parler_ppilot5(msg_vocal)
            else:
                self.lbl_feedback.text = "ECHEC déplacement : aucun objet trouvé au point de départ."

    def on_stop(self):
        self.micro.arreter()
        self.ivy.arreter()


if __name__ == "__main__":
    StudioMultimodalApp().run()
