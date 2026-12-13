"""Moved to scripts/longform/kinetic.py (shared long-video toolkit); this shim keeps long-video-1 scripts working."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from longform.kinetic import *          # noqa: F401,F403
from longform.kinetic import font, glyph, text_layer, composite, contrast_report, colorize, draw_line, step_card, title_card, question  # noqa: F401
