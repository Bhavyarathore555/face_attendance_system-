"""
FaceAttend - UI Theme & Style Constants
Centralised design tokens for the CustomTkinter interface.
"""

# ─── Color Palettes ──────────────────────────────────────────────────────────

DARK = {
    "bg":           "#0F1623",
    "sidebar":      "#141D2E",
    "card":         "#1A2539",
    "card_hover":   "#1F2D44",
    "border":       "#263350",
    "accent":       "#3B7CFF",
    "accent_hover": "#5A94FF",
    "accent2":      "#00D4AA",
    "danger":       "#FF4D6A",
    "warning":      "#FFB23F",
    "success":      "#00C07F",
    "text":         "#E8EDF5",
    "text_muted":   "#7A8BA8",
    "text_dim":     "#4A5870",
    "present":      "#0D3D2A",
    "present_text": "#00E59A",
    "absent":       "#3D0D1A",
    "absent_text":  "#FF7088",
    "late":         "#3D2D00",
    "late_text":    "#FFD166",
    "input_bg":     "#111825",
    "input_border": "#2A3A55",
    "table_row":    "#14203A",
    "table_alt":    "#111825",
}

LIGHT = {
    "bg":           "#F0F4FA",
    "sidebar":      "#1E3A5F",
    "card":         "#FFFFFF",
    "card_hover":   "#F7F9FC",
    "border":       "#D8E2EF",
    "accent":       "#2B6CB0",
    "accent_hover": "#3182CE",
    "accent2":      "#00A693",
    "danger":       "#E53E3E",
    "warning":      "#DD6B20",
    "success":      "#276749",
    "text":         "#1A2540",
    "text_muted":   "#4A5568",
    "text_dim":     "#718096",
    "present":      "#C6F6D5",
    "present_text": "#22543D",
    "absent":       "#FED7D7",
    "absent_text":  "#742A2A",
    "late":         "#FEEBC8",
    "late_text":    "#7B341E",
    "input_bg":     "#FFFFFF",
    "input_border": "#BDC9DB",
    "table_row":    "#FFFFFF",
    "table_alt":    "#F7FAFC",
}

# ─── Typography ──────────────────────────────────────────────────────────────

FONT_FAMILY = "Segoe UI"   # Falls back to system sans on Linux/Mac

FONTS = {
    "display":      (FONT_FAMILY, 26, "bold"),
    "heading":      (FONT_FAMILY, 18, "bold"),
    "subheading":   (FONT_FAMILY, 14, "bold"),
    "body":         (FONT_FAMILY, 12),
    "body_bold":    (FONT_FAMILY, 12, "bold"),
    "small":        (FONT_FAMILY, 10),
    "small_bold":   (FONT_FAMILY, 10, "bold"),
    "caption":      (FONT_FAMILY, 9),
    "mono":         ("Consolas", 11),
    "nav":          (FONT_FAMILY, 13),
    "stat_num":     (FONT_FAMILY, 32, "bold"),
    "stat_label":   (FONT_FAMILY, 11),
    "badge":        (FONT_FAMILY, 10, "bold"),
    "timer":        ("Consolas", 28, "bold"),
}

# ─── Sizing ──────────────────────────────────────────────────────────────────

SIDEBAR_WIDTH   = 230
HEADER_HEIGHT   = 64
CARD_RADIUS     = 12
BTN_RADIUS      = 8
INPUT_RADIUS    = 6
PADDING         = 20
PADDING_SM      = 12

# ─── Nav Items ───────────────────────────────────────────────────────────────

NAV_ITEMS = [
    ("dashboard",   "⊞",  "Dashboard"),
    ("register",    "✦",  "Register Student"),
    ("lecture",     "▶",  "Start Lecture"),
    ("attendance",  "☑",  "Attendance Records"),
    ("reports",     "⎙",  "Reports"),
    ("settings",    "⚙",  "Settings"),
]

# ─── Status helpers ──────────────────────────────────────────────────────────

def status_colors(status: str, theme: dict) -> tuple:
    """Return (bg, fg) for a given status string."""
    s = status.lower()
    if s == "present":
        return theme["present"], theme["present_text"]
    if s == "absent":
        return theme["absent"],  theme["absent_text"]
    if s == "late":
        return theme["late"],    theme["late_text"]
    return theme["card"], theme["text_muted"]
