import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAMMAR_PATH = os.path.join(BASE_DIR, "grammar", "config.grxml")

IVY_BUS = "127.255.255.255:2010"
IVY_AGENT_ENGINE = "MoteurFusionMultimodale"
IVY_AGENT_UI = "StudioMultimodalPalette"

FUSION_TIMEOUT = 10.0
DEFAULT_COLOR = "bleu"
