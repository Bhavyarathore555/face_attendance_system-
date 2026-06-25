"""
FaceAttend - Main Application Window
Entry point; hosts the sidebar navigation and all page panels.
"""

import logging
import os
import shutil
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from PIL import Image, ImageTk

import database as db
from face_engine import FaceEngine, encode_photo
from theme import DARK, LIGHT, FONTS, NAV_ITEMS, SIDEBAR_WIDTH, status_colors
import reports_gen

logger = logging.getLogger(__name__)

PHOTOS_DIR = Path(__file__).parent / "photos"
PHOTOS_DIR.mkdir(exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  UTILITY WIDGETS
# ═══════════════════════════════════════════════════════════════════════════════


class Card(ctk.CTkFrame):
    """Rounded card container."""

    def __init__(self, master, theme, **kwargs):
        kwargs.setdefault("corner_radius", 12)
        kwargs.setdefault("fg_color", theme["card"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", theme["border"])
        super().__init__(master, **kwargs)


class SectionLabel(ctk.CTkLabel):
    def __init__(self, master, text, theme, **kwargs):
        super().__init__(
            master,
            text=text,
            text_color=theme["text_muted"],
            font=FONTS["small_bold"],
            **kwargs,
        )


class PrimaryButton(ctk.CTkButton):
    def __init__(self, master, theme, **kwargs):
        kwargs.setdefault("corner_radius", 8)
        kwargs.setdefault("fg_color", theme["accent"])
        kwargs.setdefault("hover_color", theme["accent_hover"])
        kwargs.setdefault("font", FONTS["body_bold"])
        kwargs.setdefault("height", 38)
        super().__init__(master, **kwargs)


class DangerButton(ctk.CTkButton):
    def __init__(self, master, theme, **kwargs):
        kwargs.setdefault("corner_radius", 8)
        kwargs.setdefault("fg_color", theme["danger"])
        kwargs.setdefault("hover_color", "#FF2040")
        kwargs.setdefault("font", FONTS["body_bold"])
        kwargs.setdefault("height", 38)
        super().__init__(master, **kwargs)


class StyledEntry(ctk.CTkEntry):
    def __init__(self, master, theme, **kwargs):
        kwargs.setdefault("corner_radius", 6)
        kwargs.setdefault("fg_color", theme["input_bg"])
        kwargs.setdefault("border_color", theme["input_border"])
        kwargs.setdefault("text_color", theme["text"])
        kwargs.setdefault("font", FONTS["body"])
        kwargs.setdefault("height", 38)
        super().__init__(master, **kwargs)


class StatusBadge(ctk.CTkLabel):
    def __init__(self, master, status: str, theme, **kwargs):
        bg, fg = status_colors(status, theme)
        super().__init__(
            master,
            text=f"  {status}  ",
            fg_color=bg,
            text_color=fg,
            corner_radius=10,
            font=FONTS["badge"],
            **kwargs,
        )


# ═══════════════════════════════════════════════════════════════════════════════
#  TOAST NOTIFICATION
# ═══════════════════════════════════════════════════════════════════════════════


class Toast:
    """Temporary overlay notification."""

    def __init__(self, root, message: str, kind: str = "success", duration: int = 3000):
        colors_map = {
            "success": ("#00C07F", "#FFFFFF"),
            "error": ("#FF4D6A", "#FFFFFF"),
            "warning": ("#FFB23F", "#1A2540"),
            "info": ("#3B7CFF", "#FFFFFF"),
        }
        bg, fg = colors_map.get(kind, colors_map["info"])

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=bg)

        # Position bottom-right
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = 340, 56
        self.win.geometry(f"{w}x{h}+{sw - w - 20}+{sh - h - 60}")

        tk.Label(
            self.win, text=message, bg=bg, fg=fg, font=("Segoe UI", 11, "bold"), padx=20
        ).pack(expand=True, fill="both")

        root.after(duration, self.win.destroy)


# ═══════════════════════════════════════════════════════════════════════════════
#  ATTENDANCE TABLE (shared component)
# ═══════════════════════════════════════════════════════════════════════════════


class AttendanceTable(ctk.CTkFrame):
    """Treeview-based attendance table with status badge colouring."""

    COLUMNS = ("roll_no", "name", "department", "year", "time", "status")
    COL_HEADS = ("Roll No", "Name", "Department", "Year", "Time", "Status")
    COL_WIDTHS = (90, 170, 140, 70, 130, 90)

    def __init__(self, master, theme, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self._build()

    def _build(self):
        style = ttk.Style()
        style.theme_use("clam")

        bg = self.theme["card"]
        fg = self.theme["text"]
        muted = self.theme["text_muted"]
        border = self.theme["border"]
        row1 = self.theme["table_row"]
        row2 = self.theme["table_alt"]
        sel = self.theme["accent"]

        style.configure(
            "FA.Treeview",
            background=row1,
            foreground=fg,
            fieldbackground=row1,
            bordercolor=border,
            rowheight=34,
            font=("Segoe UI", 11),
        )
        style.configure(
            "FA.Treeview.Heading",
            background=self.theme["sidebar"] if "sidebar" in self.theme else "#1E3A5F",
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )
        style.map(
            "FA.Treeview",
            background=[("selected", sel)],
            foreground=[("selected", "#FFFFFF")],
        )

        self.tree = ttk.Treeview(
            self,
            columns=self.COLUMNS,
            show="headings",
            style="FA.Treeview",
            selectmode="browse",
        )

        for col, head, width in zip(self.COLUMNS, self.COL_HEADS, self.COL_WIDTHS):
            self.tree.heading(col, text=head)
            self.tree.column(col, width=width, anchor="center")

        self.tree.tag_configure(
            "present",
            background=self.theme["present"],
            foreground=self.theme["present_text"],
        )
        self.tree.tag_configure(
            "absent",
            background=self.theme["absent"],
            foreground=self.theme["absent_text"],
        )
        self.tree.tag_configure(
            "late", background=self.theme["late"], foreground=self.theme["late_text"]
        )
        self.tree.tag_configure("alt", background=row2)

        scroll_y = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll_y.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")

    def clear(self):
        self.tree.delete(*self.tree.get_children())

    def load_records(self, records: list):
        self.clear()
        for i, rec in enumerate(records):
            ts = rec.get("timestamp", "")
            time_str = ts[11:19] if len(ts) > 10 else ts
            status = rec.get("status", "")
            tag = (
                status.lower()
                if status.lower() in ("present", "absent", "late")
                else ("alt" if i % 2 else "")
            )
            self.tree.insert(
                "",
                "end",
                values=(
                    rec.get("roll_no", ""),
                    rec.get("name", ""),
                    rec.get("department", ""),
                    rec.get("year", ""),
                    time_str,
                    status,
                ),
                tags=(tag,),
            )

    def prepend_record(self, rec: dict):
        """Insert a new record at the top (for live view)."""
        ts = rec.get("timestamp", "")
        time_str = ts[11:19] if len(ts) > 10 else ts
        status = rec.get("status", "")
        tag = status.lower() if status.lower() in ("present", "absent", "late") else ""
        self.tree.insert(
            "",
            0,
            values=(
                rec.get("roll_no", ""),
                rec.get("name", ""),
                rec.get("department", ""),
                rec.get("year", ""),
                time_str,
                status,
            ),
            tags=(tag,),
        )


# ═══════════════════════════════════════════════════════════════════════════════
#  DASHBOARD PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class DashboardPage(ctk.CTkFrame):
    def __init__(self, master, theme, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self._build()

    def _build(self):
        t = self.theme

        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(24, 16))
        ctk.CTkLabel(
            hdr, text="Dashboard", font=FONTS["display"], text_color=t["text"]
        ).pack(side="left")
        ctk.CTkLabel(
            hdr,
            text=datetime.now().strftime("%A, %d %B %Y"),
            font=FONTS["body"],
            text_color=t["text_muted"],
        ).pack(side="right")

        # Stat cards row
        self.stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.stats_frame.pack(fill="x", padx=24, pady=(0, 20))

        self.stat_vars = {}
        stat_defs = [
            ("total_students", "Total Students", "⊞", t["accent"]),
            ("today_present", "Today Present", "✓", t["success"]),
            ("active_lectures", "Active Lectures", "▶", t["warning"]),
            ("total_lectures", "Total Lectures", "☑", t["accent2"]),
        ]
        for i, (key, label, icon, color) in enumerate(stat_defs):
            card = Card(self.stats_frame, t, width=200, height=110)
            card.grid(row=0, column=i, padx=8, pady=4, sticky="ew")
            self.stats_frame.grid_columnconfigure(i, weight=1)
            card.grid_propagate(False)

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(expand=True, padx=18, pady=14, fill="both")

            top = ctk.CTkFrame(inner, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(
                top, text=label, font=FONTS["small_bold"], text_color=t["text_muted"]
            ).pack(side="left")
            ctk.CTkLabel(top, text=icon, font=("Segoe UI", 16), text_color=color).pack(
                side="right"
            )

            var = ctk.StringVar(value="—")
            self.stat_vars[key] = var
            ctk.CTkLabel(
                inner, textvariable=var, font=FONTS["stat_num"], text_color=color
            ).pack(anchor="w", pady=(4, 0))

        # Recent lectures
        ctk.CTkLabel(
            self, text="Recent Lectures", font=FONTS["subheading"], text_color=t["text"]
        ).pack(anchor="w", padx=24, pady=(4, 8))

        tbl_card = Card(self, t)
        tbl_card.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        style = ttk.Style()
        style.configure(
            "Dash.Treeview",
            background=t["card"],
            foreground=t["text"],
            fieldbackground=t["card"],
            rowheight=32,
            font=("Segoe UI", 11),
        )
        style.configure(
            "Dash.Treeview.Heading",
            background=t.get("sidebar", "#1E3A5F"),
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )
        style.map("Dash.Treeview", background=[("selected", t["accent"])])

        cols = ("subject", "faculty", "start_time", "status", "present", "absent")
        self.lec_tree = ttk.Treeview(
            tbl_card, columns=cols, show="headings", style="Dash.Treeview"
        )
        heads = ("Subject", "Faculty", "Start Time", "Status", "Present", "Absent")
        widths = (200, 160, 140, 90, 80, 80)
        for c, h, w in zip(cols, heads, widths):
            self.lec_tree.heading(c, text=h)
            self.lec_tree.column(c, width=w, anchor="center")

        sy = ttk.Scrollbar(tbl_card, orient="vertical", command=self.lec_tree.yview)
        self.lec_tree.configure(yscrollcommand=sy.set)
        self.lec_tree.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        sy.pack(side="right", fill="y")

        self.refresh()

    def refresh(self):
        stats = db.get_dashboard_stats()
        for key, var in self.stat_vars.items():
            var.set(str(stats.get(key, 0)))

        self.lec_tree.delete(*self.lec_tree.get_children())
        for lec in db.get_all_lectures()[:20]:
            stats_l = db.get_attendance_stats(lec["lecture_id"])
            self.lec_tree.insert(
                "",
                "end",
                values=(
                    lec["subject"],
                    lec["faculty"],
                    lec["start_time"][:16],
                    lec["status"].capitalize(),
                    stats_l["present"],
                    stats_l["absent"],
                ),
            )


# ═══════════════════════════════════════════════════════════════════════════════
#  REGISTER STUDENT PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class RegisterPage(ctk.CTkFrame):
    def __init__(self, master, theme, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self._photo_path = None
        self._build()
        self._load_students()

    def _build(self):
        t = self.theme
        ctk.CTkLabel(
            self, text="Register Student", font=FONTS["display"], text_color=t["text"]
        ).pack(anchor="w", padx=24, pady=(24, 16))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=0)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=2)

        # ── Form card ──────────────────────────────────────────────────────
        form_card = Card(body, t)
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=4)

        ctk.CTkLabel(
            form_card,
            text="Student Details",
            font=FONTS["subheading"],
            text_color=t["text"],
        ).pack(anchor="w", padx=20, pady=(18, 12))

        fields = [
            ("Name *", "name"),
            ("Roll Number *", "roll_no"),
            ("Department *", "dept"),
            ("Year *", "year"),
        ]
        self.entries = {}
        for label, key in fields:
            SectionLabel(form_card, label, t).pack(anchor="w", padx=20, pady=(4, 2))
            e = StyledEntry(form_card, t)
            e.pack(fill="x", padx=20, pady=(0, 6))
            self.entries[key] = e

        # Photo upload
        btn_row = ctk.CTkFrame(form_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 6))

        PrimaryButton(
            btn_row,
            t,
            text="Browse Photo",
            command=self._browse_photo,
            width=140,
        ).pack(side="left", padx=(0, 10))

        PrimaryButton(
            btn_row,
            t,
            text="Capture Face",
            command=self._capture_face,
            width=140,
        ).pack(side="left")

        # Photo filename label
        self.photo_label = ctk.CTkLabel(
            form_card,
            text="No photo selected",
            font=FONTS["small"],
            text_color=t["text_muted"],
        )
        self.photo_label.pack(anchor="w", padx=20, pady=(2, 4))

        # Photo preview
        self.photo_preview = ctk.CTkLabel(
            form_card,
            text="",
            width=120,
            height=120,
            fg_color=t["input_bg"],
            corner_radius=8,
        )
        self.photo_preview.pack(padx=20, pady=(0, 12))

        ctk.CTkFrame(form_card, height=1, fg_color=t["border"]).pack(
            fill="x", padx=20, pady=4
        )

        btn_row2 = ctk.CTkFrame(form_card, fg_color="transparent")
        btn_row2.pack(fill="x", padx=20, pady=(8, 18))
        PrimaryButton(
            btn_row2,
            t,
            text="✦  Register Student",
            command=self.register_user,
            height=42,
        ).pack(fill="x")

        # ── Student list ───────────────────────────────────────────────────
        list_card = Card(body, t)
        list_card.grid(row=0, column=1, sticky="nsew", pady=4)

        list_head = ctk.CTkFrame(list_card, fg_color="transparent")
        list_head.pack(fill="x", padx=20, pady=(16, 8))
        ctk.CTkLabel(
            list_head,
            text="Registered Students",
            font=FONTS["subheading"],
            text_color=t["text"],
        ).pack(side="left")

        self.search_var = ctk.StringVar()
        self.search_var.trace("w", lambda *_: self._load_students())
        se = StyledEntry(
            list_card,
            t,
            textvariable=self.search_var,
            placeholder_text="Search…",
            width=180,
        )
        se.pack(anchor="e", padx=20, pady=(0, 8))

        # Treeview
        style = ttk.Style()
        style.configure(
            "Reg.Treeview",
            background=t["card"],
            foreground=t["text"],
            fieldbackground=t["card"],
            rowheight=32,
            font=("Segoe UI", 11),
        )
        style.configure(
            "Reg.Treeview.Heading",
            background=t.get("sidebar", "#1E3A5F"),
            foreground="#FFF",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )
        style.map("Reg.Treeview", background=[("selected", t["accent"])])

        cols = ("roll_no", "name", "department", "year", "has_photo")
        self.student_tree = ttk.Treeview(
            list_card, columns=cols, show="headings", style="Reg.Treeview"
        )
        heads = ("Roll No", "Name", "Department", "Year", "Photo")
        widths = (90, 160, 130, 70, 70)
        for c, h, w in zip(cols, heads, widths):
            self.student_tree.heading(c, text=h)
            self.student_tree.column(c, width=w, anchor="center")

        sy = ttk.Scrollbar(
            list_card, orient="vertical", command=self.student_tree.yview
        )
        self.student_tree.configure(yscrollcommand=sy.set)
        self.student_tree.pack(
            side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8)
        )
        sy.pack(side="right", fill="y", pady=(0, 8), padx=(0, 8))

        DangerButton(
            list_card,
            t,
            text="Delete Selected",
            command=self._delete_selected,
            width=160,
        ).pack(pady=(0, 16))

    def _browse_photo(self):
        path = filedialog.askopenfilename(
            filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp *.webp")]
        )
        if path:
            self._photo_path = path
            self.photo_label.configure(text=Path(path).name)
            try:
                img = Image.open(path).resize((110, 110))
                ctk_img = ctk.CTkImage(img, size=(110, 110))
                self.photo_preview.configure(image=ctk_img, text="")
                self.photo_preview._ctk_image = ctk_img
            except Exception:
                pass

    def _capture_face(self):
        """Capture a face photo from the webcam and use it as the student photo.

        Uses CAP_DSHOW backend on Windows to avoid the MSMF grabFrame error
        (-1072873821 / MF_E_HW_MFT_FAILED_START_STREAMING).
        Falls back to the default backend if DSHOW is unavailable.
        """
        import cv2

        # --- Open camera: try DSHOW first (avoids MSMF grabFrame errors on Windows) ---
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(0)  # fallback to default backend
        if not cap.isOpened():
            messagebox.showerror("Camera Error", "Could not open webcam.")
            return

        # Explicit resolution + warm-up to prevent MSMF frame-grab failures
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        time.sleep(0.5)  # let the camera initialise

        # Open a simple capture window
        capture_win = tk.Toplevel(self.winfo_toplevel())
        capture_win.title("Capture Face — press Space to capture, Esc to cancel")
        capture_win.resizable(False, False)

        status_lbl = tk.Label(
            capture_win,
            text="Initialising camera…",
            font=("Segoe UI", 10),
            fg="#888888",
        )
        status_lbl.pack(pady=(6, 0))
        cam_lbl = tk.Label(capture_win)
        cam_lbl.pack(padx=8, pady=8)

        captured = [None]  # mutable container for latest good frame
        miss_count = [0]  # consecutive missed frames counter

        def _update():
            if not capture_win.winfo_exists():
                return
            ret, frame = cap.read()
            if ret:
                miss_count[0] = 0
                captured[0] = frame
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(frame_rgb)
                imgtk = ImageTk.PhotoImage(image=img)
                cam_lbl.imgtk = imgtk
                cam_lbl.configure(image=imgtk)
                status_lbl.configure(text="Press Space to capture  |  Esc to cancel")
            else:
                miss_count[0] += 1
                if miss_count[0] == 1:
                    # First miss: update status but keep trying
                    status_lbl.configure(text="Waiting for camera frame…")
                elif miss_count[0] > 60:
                    # ~3 seconds of consecutive failures → give up
                    status_lbl.configure(text="Camera not responding. Close and retry.")
                    return  # stop polling
            capture_win.after(50, _update)  # ~20 fps; gentler on the camera

        def _on_key(event):
            if event.keysym == "space" and captured[0] is not None:
                _save_capture(captured[0])
            elif event.keysym == "Escape":
                _close()

        def _save_capture(frame):
            cap.release()
            tmp_path = PHOTOS_DIR / f"_capture_tmp_{int(time.time())}.jpg"
            cv2.imwrite(str(tmp_path), frame)
            self._photo_path = str(tmp_path)
            self.photo_label.configure(text=tmp_path.name)
            try:
                img = Image.open(str(tmp_path)).resize((110, 110))
                ctk_img = ctk.CTkImage(img, size=(110, 110))
                self.photo_preview.configure(image=ctk_img, text="")
                self.photo_preview._ctk_image = ctk_img
            except Exception:
                pass
            capture_win.destroy()

        def _close():
            cap.release()
            if capture_win.winfo_exists():
                capture_win.destroy()

        capture_win.bind("<Key>", _on_key)
        capture_win.protocol("WM_DELETE_WINDOW", _close)
        capture_win.after(100, _update)  # slight delay before first poll

    def register_user(self):
        name = self.entries["name"].get().strip()
        roll = self.entries["roll_no"].get().strip()
        dept = self.entries["dept"].get().strip()
        year = self.entries["year"].get().strip()

        if not all([name, roll, dept, year]):
            messagebox.showerror("Validation", "All fields marked * are required.")
            return
        if db.get_student_by_roll(roll):
            messagebox.showerror("Duplicate", f"Roll No '{roll}' already exists.")
            return

        # Copy photo
        dest_path = ""
        encoding = None
        if self._photo_path:
            ext = Path(self._photo_path).suffix
            dest = PHOTOS_DIR / f"{roll}{ext}"
            shutil.copy2(self._photo_path, dest)
            dest_path = str(dest)
            encoding = encode_photo(dest_path)

        try:
            db.add_student(roll, name, dept, year, dest_path, encoding)
            Toast(
                self.winfo_toplevel(), f"✓ {name} registered successfully!", "success"
            )
            self._clear_form()
            self._load_students()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clear_form(self):
        for e in self.entries.values():
            e.delete(0, "end")
        self._photo_path = None
        self.photo_label.configure(text="No photo selected")
        self.photo_preview.configure(image=None, text="")

    def _load_students(self):
        query = self.search_var.get().lower() if hasattr(self, "search_var") else ""
        self.student_tree.delete(*self.student_tree.get_children())
        for s in db.get_all_students():
            if (
                query
                and query not in s["name"].lower()
                and query not in s["roll_no"].lower()
            ):
                continue
            self.student_tree.insert(
                "",
                "end",
                iid=str(s["student_id"]),
                values=(
                    s["roll_no"],
                    s["name"],
                    s["department"],
                    s["year"],
                    "Yes" if s["photo_path"] else "No",
                ),
            )

    def _delete_selected(self):
        sel = self.student_tree.selection()
        if not sel:
            return
        if messagebox.askyesno("Confirm", "Delete selected student?"):
            db.delete_student(int(sel[0]))
            self._load_students()
            Toast(self.winfo_toplevel(), "Student deleted.", "warning")


# ═══════════════════════════════════════════════════════════════════════════════
#  LECTURE / LIVE ATTENDANCE PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class LecturePage(ctk.CTkFrame):
    WINDOW_SECONDS = 15 * 60  # 15 minutes

    def __init__(self, master, theme, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self.engine = FaceEngine()
        self._lecture_id = None
        self._lecture_start = None
        self._window_secs = self.WINDOW_SECONDS
        self._timer_job = None
        self._recently_marked = set()  # student_ids marked this session
        self._build()

    def _build(self):
        t = self.theme

        ctk.CTkLabel(
            self, text="Start Lecture", font=FONTS["display"], text_color=t["text"]
        ).pack(anchor="w", padx=24, pady=(24, 16))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=0)
        body.grid_columnconfigure(0, weight=2)
        body.grid_columnconfigure(1, weight=3)

        # ── Setup card ────────────────────────────────────────────────────
        setup = Card(body, t)
        setup.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=4)
        ctk.CTkLabel(
            setup,
            text="Lecture Details",
            font=FONTS["subheading"],
            text_color=t["text"],
        ).pack(anchor="w", padx=20, pady=(18, 8))

        fields = [
            ("Subject *", "subject"),
            ("Faculty Name *", "faculty"),
            ("Start Time", "start_time"),
            ("Duration (min)", "duration"),
        ]
        self.lec_entries = {}
        for label, key in fields:
            SectionLabel(setup, label, t).pack(anchor="w", padx=20, pady=(4, 2))
            e = StyledEntry(setup, t)
            if key == "start_time":
                e.insert(0, datetime.now().strftime("%H:%M"))
            elif key == "duration":
                e.insert(0, "60")
            e.pack(fill="x", padx=20, pady=(0, 6))
            self.lec_entries[key] = e

        SectionLabel(setup, "Attendance Window (min)", t).pack(
            anchor="w", padx=20, pady=(4, 2)
        )
        self.window_var = ctk.StringVar(value="15")
        ctk.CTkOptionMenu(
            setup,
            values=["5", "10", "15", "20", "30"],
            variable=self.window_var,
            fg_color=t["input_bg"],
            button_color=t["accent"],
            text_color=t["text"],
            font=FONTS["body"],
            dropdown_fg_color=t["card"],
        ).pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkFrame(setup, height=1, fg_color=t["border"]).pack(
            fill="x", padx=20, pady=4
        )

        self.start_btn = PrimaryButton(
            setup, t, text="▶  Start Attendance", command=self._start_lecture, height=44
        )
        self.start_btn.pack(fill="x", padx=20, pady=(8, 6))
        self.stop_btn = DangerButton(
            setup,
            t,
            text="■  End Lecture",
            command=self._end_lecture,
            height=44,
            state="disabled",
        )
        self.stop_btn.pack(fill="x", padx=20, pady=(0, 18))

        # Live stats
        stats_frame = ctk.CTkFrame(setup, fg_color="transparent")
        stats_frame.pack(fill="x", padx=20, pady=(0, 16))
        for i, (key, label, color) in enumerate(
            [
                ("present_count", "Present", t["success"]),
                ("absent_count", "Absent", t["danger"]),
            ]
        ):
            sf = Card(stats_frame, t, height=70)
            sf.grid(row=0, column=i, padx=4, sticky="ew")
            stats_frame.grid_columnconfigure(i, weight=1)
            sf.grid_propagate(False)
            var = ctk.StringVar(value="0")
            setattr(self, f"_{key}_var", var)
            ctk.CTkLabel(
                sf, textvariable=var, font=FONTS["heading"], text_color=color
            ).pack(pady=(10, 0))
            ctk.CTkLabel(
                sf, text=label, font=FONTS["small"], text_color=t["text_muted"]
            ).pack()

        # Timer
        self.timer_var = ctk.StringVar(value="15:00")
        timer_card = Card(setup, t, height=70)
        timer_card.pack(fill="x", padx=20, pady=(0, 16))
        timer_card.pack_propagate(False)
        ctk.CTkLabel(
            timer_card,
            textvariable=self.timer_var,
            font=FONTS["timer"],
            text_color=t["accent"],
        ).pack(expand=True)

        # ── Right panel: webcam + table ───────────────────────────────────
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", pady=4)
        right.grid_rowconfigure(1, weight=1)

        # Webcam placeholder
        cam_card = Card(right, t, height=260)
        cam_card.pack(fill="x", pady=(0, 12))
        cam_card.pack_propagate(False)

        self.cam_label = ctk.CTkLabel(
            cam_card,
            text="📷  Webcam Inactive",
            font=FONTS["body"],
            text_color=t["text_muted"],
        )
        self.cam_label.pack(expand=True)

        # Live table
        tbl_card = Card(right, t)
        tbl_card.pack(fill="both", expand=True)
        ctk.CTkLabel(
            tbl_card,
            text="Live Attendance",
            font=FONTS["subheading"],
            text_color=t["text"],
        ).pack(anchor="w", padx=16, pady=(12, 6))
        self.live_table = AttendanceTable(tbl_card, t)
        self.live_table.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    # ── Lecture control ───────────────────────────────────────────────────

    def _start_lecture(self):
        subject = self.lec_entries["subject"].get().strip()
        faculty = self.lec_entries["faculty"].get().strip()
        start = self.lec_entries["start_time"].get().strip()
        dur_str = self.lec_entries["duration"].get().strip()

        if not subject or not faculty:
            messagebox.showerror("Validation", "Subject and Faculty are required.")
            return

        try:
            duration = int(dur_str)
            window = int(self.window_var.get())
        except ValueError:
            messagebox.showerror("Validation", "Duration must be a number.")
            return

        start_dt = datetime.now().strftime("%Y-%m-%d ") + (
            start or datetime.now().strftime("%H:%M")
        )
        self._lecture_id = db.create_lecture(
            subject, faculty, start_dt, duration, window
        )
        self._lecture_start = time.time()
        self._window_secs = window * 60
        self._recently_marked.clear()
        self.live_table.clear()

        # Load encodings
        encodings = db.get_all_encodings()
        self.engine.load_encodings(encodings)
        self.engine.lecture_start_time = self._lecture_start
        self.engine.on_frame = self._on_frame
        self.engine.on_recognized = self._on_recognized
        self.engine.on_unknown = self._on_unknown
        self.engine.start()

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._update_stats()
        self._tick()
        Toast(self.winfo_toplevel(), f"Lecture started: {subject}", "success")

    def _end_lecture(self):
        self._close_lecture()

    def _close_lecture(self):
        if not self._lecture_id:
            return
        self.engine.stop()
        if self._timer_job:
            self.after_cancel(self._timer_job)

        absent_count = db.mark_absent_for_lecture(self._lecture_id)
        db.close_lecture(self._lecture_id)
        self._update_stats()

        lid = self._lecture_id
        self._lecture_id = None
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.cam_label.configure(image=None, text="📷  Webcam Inactive")
        self.timer_var.set("00:00")
        Toast(
            self.winfo_toplevel(),
            f"Lecture ended. {absent_count} students marked absent.",
            "info",
            4000,
        )

    def _tick(self):
        if not self._lecture_id:
            return
        elapsed = time.time() - self._lecture_start
        remaining = max(0, self._window_secs - elapsed)
        m, s = divmod(int(remaining), 60)
        self.timer_var.set(f"{m:02d}:{s:02d}")
        if remaining <= 0:
            self._close_lecture()
            return
        self._timer_job = self.after(1000, self._tick)

    # ── Face engine callbacks ─────────────────────────────────────────────

    def _on_frame(self, jpeg_bytes: bytes):
        try:
            from PIL import Image as PILImage
            import io

            img = PILImage.open(io.BytesIO(jpeg_bytes))
            img = img.resize((560, 300))
            ctk_img = ctk.CTkImage(img, size=(560, 300))
            self.cam_label.configure(image=ctk_img, text="")
            self.cam_label._ctk_image = ctk_img
        except Exception:
            pass

    def _on_recognized(self, student_id: int, status: str):
        if not self._lecture_id:
            return
        if student_id in self._recently_marked:
            return

        marked = db.mark_attendance(self._lecture_id, student_id, status)
        if marked:
            self._recently_marked.add(student_id)
            student = db.get_student_by_id(student_id)
            if student:
                rec = {
                    "roll_no": student["roll_no"],
                    "name": student["name"],
                    "department": student["department"],
                    "year": student["year"],
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "status": status,
                }
                self.after(0, lambda r=rec: self.live_table.prepend_record(r))
                self.after(0, self._update_stats)
                self.after(
                    0,
                    lambda n=student["name"]: Toast(
                        self.winfo_toplevel(),
                        f"✓ {n} — Attendance Marked ({status})",
                        "success",
                        2500,
                    ),
                )

    def _on_unknown(self):
        self.after(
            0,
            lambda: Toast(
                self.winfo_toplevel(), "⚠ Student Not Registered", "warning", 2000
            ),
        )

    def _update_stats(self):
        if not self._lecture_id:
            self._present_count_var.set("0")
            self._absent_count_var.set(str(db.get_dashboard_stats()["total_students"]))
            return
        stats = db.get_attendance_stats(self._lecture_id)
        self._present_count_var.set(str(stats["present"] + stats["late"]))
        self._absent_count_var.set(
            str(stats["total"] - stats["present"] - stats["late"])
        )

    def on_hide(self):
        """Called when page is hidden."""
        pass

    def on_show(self):
        """Called when page is shown."""
        pass


# ═══════════════════════════════════════════════════════════════════════════════
#  ATTENDANCE RECORDS PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class RecordsPage(ctk.CTkFrame):
    def __init__(self, master, theme, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self._all_records = []
        self._build()

    def _build(self):
        t = self.theme
        ctk.CTkLabel(
            self, text="Attendance Records", font=FONTS["display"], text_color=t["text"]
        ).pack(anchor="w", padx=24, pady=(24, 12))

        # Filter bar
        fbar = Card(self, t)
        fbar.pack(fill="x", padx=24, pady=(0, 12))
        inner = ctk.CTkFrame(fbar, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=10)

        ctk.CTkLabel(
            inner, text="Lecture:", font=FONTS["body"], text_color=t["text"]
        ).pack(side="left")

        self.lec_var = ctk.StringVar(value="All Lectures")
        self.lec_menu = ctk.CTkOptionMenu(
            inner,
            variable=self.lec_var,
            values=["All Lectures"],
            command=self._filter,
            fg_color=t["input_bg"],
            button_color=t["accent"],
            text_color=t["text"],
            font=FONTS["body"],
            dropdown_fg_color=t["card"],
            width=240,
        )
        self.lec_menu.pack(side="left", padx=(8, 20))

        ctk.CTkLabel(
            inner, text="Status:", font=FONTS["body"], text_color=t["text"]
        ).pack(side="left")
        self.status_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(
            inner,
            variable=self.status_var,
            values=["All", "Present", "Absent", "Late"],
            command=self._filter,
            fg_color=t["input_bg"],
            button_color=t["accent"],
            text_color=t["text"],
            font=FONTS["body"],
            dropdown_fg_color=t["card"],
            width=120,
        ).pack(side="left", padx=(8, 20))

        self.search_var = ctk.StringVar()
        self.search_var.trace("w", lambda *_: self._filter())
        StyledEntry(
            self,
            t,
            textvariable=self.search_var,
            placeholder_text="Search name / roll…",
            width=200,
        ).pack(anchor="e", padx=24, pady=(0, 8))

        PrimaryButton(inner, t, text="⟳ Refresh", command=self._load, width=100).pack(
            side="right"
        )

        # Table
        tbl_card = Card(self, t)
        tbl_card.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.table = AttendanceTable(tbl_card, t)
        self.table.pack(fill="both", expand=True, padx=8, pady=8)

        self._load()

    def _load(self):
        lectures = db.get_all_lectures()
        lec_labels = ["All Lectures"] + [
            f"{l['subject']} – {l['start_time'][:16]}" for l in lectures
        ]
        self._lectures = lectures
        self.lec_menu.configure(values=lec_labels)

        self._all_records = []
        for lec in lectures:
            recs = db.get_attendance_for_lecture(lec["lecture_id"])
            for r in recs:
                r["subject"] = lec["subject"]
            self._all_records.extend(recs)
        self._filter()

    def _filter(self, *_):
        q = self.search_var.get().lower() if hasattr(self, "search_var") else ""
        status = self.status_var.get() if hasattr(self, "status_var") else "All"
        lec_sel = self.lec_var.get() if hasattr(self, "lec_var") else "All Lectures"

        filtered = self._all_records
        if status != "All":
            filtered = [r for r in filtered if r.get("status") == status]
        if lec_sel != "All Lectures":
            idx = (self.lec_menu.cget("values") or ["All Lectures"]).index(lec_sel) - 1
            if 0 <= idx < len(self._lectures):
                lid = self._lectures[idx]["lecture_id"]
                filtered = [r for r in filtered if r.get("lecture_id") == lid]
        if q:
            filtered = [
                r
                for r in filtered
                if q in r.get("name", "").lower() or q in r.get("roll_no", "").lower()
            ]

        self.table.load_records(filtered)

    def on_show(self):
        self._load()


# ═══════════════════════════════════════════════════════════════════════════════
#  REPORTS PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class ReportsPage(ctk.CTkFrame):
    def __init__(self, master, theme, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self._build()

    def _build(self):
        t = self.theme
        ctk.CTkLabel(
            self, text="Reports", font=FONTS["display"], text_color=t["text"]
        ).pack(anchor="w", padx=24, pady=(24, 16))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=2)

        # ── Export options ────────────────────────────────────────────────
        opt_card = Card(body, t)
        opt_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=4)
        ctk.CTkLabel(
            opt_card,
            text="Export Options",
            font=FONTS["subheading"],
            text_color=t["text"],
        ).pack(anchor="w", padx=20, pady=(18, 12))

        SectionLabel(opt_card, "Select Lecture", t).pack(
            anchor="w", padx=20, pady=(4, 2)
        )
        self.exp_lec_var = ctk.StringVar(value="All Lectures")
        self.exp_lec_menu = ctk.CTkOptionMenu(
            opt_card,
            variable=self.exp_lec_var,
            values=["All Lectures"],
            fg_color=t["input_bg"],
            button_color=t["accent"],
            text_color=t["text"],
            font=FONTS["body"],
            dropdown_fg_color=t["card"],
        )
        self.exp_lec_menu.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkFrame(opt_card, height=1, fg_color=t["border"]).pack(
            fill="x", padx=20, pady=4
        )

        exports = [
            ("Export CSV", "success", self._export_csv),
            ("Export Excel", "accent2", self._export_excel),
            ("Export PDF", "danger", self._export_pdf),
        ]
        for label, color_key, cmd in exports:
            btn = ctk.CTkButton(
                opt_card,
                text=label,
                command=cmd,
                corner_radius=8,
                height=40,
                fg_color=t[color_key],
                hover_color=t.get("accent_hover", t[color_key]),
                font=FONTS["body_bold"],
            )
            btn.pack(fill="x", padx=20, pady=5)

        ctk.CTkFrame(opt_card, height=1, fg_color=t["border"]).pack(
            fill="x", padx=20, pady=8
        )
        ctk.CTkLabel(
            opt_card,
            text="Reports saved to /reports/ folder",
            font=FONTS["small"],
            text_color=t["text_muted"],
        ).pack(padx=20, pady=(0, 16))

        # ── Preview table ──────────────────────────────────────────────────
        prev_card = Card(body, t)
        prev_card.grid(row=0, column=1, sticky="nsew", pady=4)
        ctk.CTkLabel(
            prev_card, text="Preview", font=FONTS["subheading"], text_color=t["text"]
        ).pack(anchor="w", padx=16, pady=(14, 6))
        self.preview_table = AttendanceTable(prev_card, t)
        self.preview_table.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self._load_lectures()

    def _load_lectures(self):
        self._lectures = db.get_all_lectures()
        vals = ["All Lectures"] + [
            f"{l['subject']} – {l['start_time'][:16]}" for l in self._lectures
        ]
        self.exp_lec_menu.configure(values=vals)
        self.exp_lec_var.trace("w", lambda *_: self._refresh_preview())
        self._refresh_preview()

    def _get_records(self):
        sel = self.exp_lec_var.get()
        if sel == "All Lectures":
            recs = []
            for lec in self._lectures:
                rs = db.get_attendance_for_lecture(lec["lecture_id"])
                for r in rs:
                    r["subject"] = lec["subject"]
                recs.extend(rs)
            return recs
        vals = self.exp_lec_menu.cget("values") or []
        try:
            idx = list(vals).index(sel) - 1
            if 0 <= idx < len(self._lectures):
                lec = self._lectures[idx]
                recs = db.get_attendance_for_lecture(lec["lecture_id"])
                for r in recs:
                    r["subject"] = lec["subject"]
                return recs
        except ValueError:
            pass
        return []

    def _refresh_preview(self, *_):
        recs = self._get_records()
        self.preview_table.load_records(recs)

    def _build_export_records(self):
        recs = self._get_records()
        return [
            {
                "Roll No": r.get("roll_no", ""),
                "Name": r.get("name", ""),
                "Department": r.get("department", ""),
                "Year": r.get("year", ""),
                "Subject": r.get("subject", ""),
                "Time": (r.get("timestamp", "") or "")[:19],
                "Status": r.get("status", ""),
            }
            for r in recs
        ]

    def _export_csv(self):
        records = self._build_export_records()
        path = reports_gen.export_csv(records)
        Toast(self.winfo_toplevel(), f"CSV saved: {Path(path).name}", "success")

    def _export_excel(self):
        records = self._build_export_records()
        path = reports_gen.export_excel(records, title="Attendance Report")
        Toast(self.winfo_toplevel(), f"Excel saved: {Path(path).name}", "success")

    def _export_pdf(self):
        records = self._build_export_records()
        sel = self.exp_lec_var.get()
        path = reports_gen.export_pdf(records, title="Attendance Report", subtitle=sel)
        if path:
            Toast(self.winfo_toplevel(), f"PDF saved: {Path(path).name}", "success")
        else:
            Toast(
                self.winfo_toplevel(), "PDF export failed (reportlab missing?)", "error"
            )

    def on_show(self):
        self._load_lectures()


# ═══════════════════════════════════════════════════════════════════════════════
#  SETTINGS PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, theme, app_ref, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self.app = app_ref
        self._build()

    def _build(self):
        t = self.theme
        ctk.CTkLabel(
            self, text="Settings", font=FONTS["display"], text_color=t["text"]
        ).pack(anchor="w", padx=24, pady=(24, 16))

        card = Card(self, t, width=500)
        card.pack(anchor="nw", padx=24, pady=4)

        # Theme toggle
        ctk.CTkLabel(
            card, text="Appearance", font=FONTS["subheading"], text_color=t["text"]
        ).pack(anchor="w", padx=20, pady=(18, 10))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 8))
        ctk.CTkLabel(
            row, text="Dark Mode", font=FONTS["body"], text_color=t["text"]
        ).pack(side="left")
        self.dark_sw = ctk.CTkSwitch(
            row,
            text="",
            command=self._toggle_theme,
            fg_color=t["border"],
            progress_color=t["accent"],
        )
        self.dark_sw.pack(side="right")
        if self.app.dark_mode:
            self.dark_sw.select()

        ctk.CTkFrame(card, height=1, fg_color=t["border"]).pack(
            fill="x", padx=20, pady=8
        )

        # Camera index
        ctk.CTkLabel(
            card, text="Camera", font=FONTS["subheading"], text_color=t["text"]
        ).pack(anchor="w", padx=20, pady=(4, 8))
        row2 = ctk.CTkFrame(card, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=(0, 12))
        ctk.CTkLabel(
            row2, text="Camera Index:", font=FONTS["body"], text_color=t["text"]
        ).pack(side="left")
        self.cam_var = ctk.StringVar(value=str(self.app.camera_index))
        ctk.CTkOptionMenu(
            row2,
            values=["0", "1", "2", "3"],
            variable=self.cam_var,
            command=lambda v: setattr(self.app, "camera_index", int(v)),
            fg_color=t["input_bg"],
            button_color=t["accent"],
            text_color=t["text"],
            width=80,
        ).pack(side="right")

        ctk.CTkFrame(card, height=1, fg_color=t["border"]).pack(
            fill="x", padx=20, pady=8
        )

        # About
        ctk.CTkLabel(
            card,
            text="About FaceAttend",
            font=FONTS["subheading"],
            text_color=t["text"],
        ).pack(anchor="w", padx=20, pady=(4, 6))
        ctk.CTkLabel(
            card,
            text="Version 1.0.0\nFace Recognition Attendance Management System\n"
            "Built with Python, CustomTkinter, OpenCV & face_recognition",
            font=FONTS["body"],
            text_color=t["text_muted"],
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 20))

    def _toggle_theme(self):
        self.app.toggle_theme()


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION WINDOW
# ═══════════════════════════════════════════════════════════════════════════════


class FaceAttendApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("FaceAttend – Attendance Management System")
        self.geometry("1280x800")
        self.minsize(1100, 700)

        self.dark_mode = True
        self.camera_index = 0
        self._theme = DARK

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        db.initialize_database()
        self._build()

    # ── Layout ────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.configure(fg_color=self._theme["bg"])

        # Sidebar
        self._sidebar = ctk.CTkFrame(
            self, width=SIDEBAR_WIDTH, fg_color=self._theme["sidebar"], corner_radius=0
        )
        self._sidebar.grid(row=0, column=0, sticky="nsew")
        self._sidebar.grid_propagate(False)
        self._build_sidebar()

        # Main content
        self._content = ctk.CTkFrame(self, fg_color=self._theme["bg"], corner_radius=0)
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_rowconfigure(0, weight=1)
        self._content.grid_columnconfigure(0, weight=1)

        # Create all pages
        self._pages = {}
        self._active_page = None

        self._pages["dashboard"] = DashboardPage(self._content, self._theme)
        self._pages["register"] = RegisterPage(self._content, self._theme)
        self._pages["lecture"] = LecturePage(self._content, self._theme)
        self._pages["attendance"] = RecordsPage(self._content, self._theme)
        self._pages["reports"] = ReportsPage(self._content, self._theme)
        self._pages["settings"] = SettingsPage(self._content, self._theme, app_ref=self)

        for page in self._pages.values():
            page.grid(row=0, column=0, sticky="nsew")

        self._show_page("dashboard")

    def _build_sidebar(self):
        t = self._theme

        # Logo area
        logo = ctk.CTkFrame(self._sidebar, fg_color="transparent")
        logo.pack(fill="x", padx=20, pady=(24, 20))
        ctk.CTkLabel(
            logo,
            text="✦ FaceAttend",
            font=("Segoe UI", 17, "bold"),
            text_color="#FFFFFF",
        ).pack(anchor="w")
        ctk.CTkLabel(
            logo,
            text="Attendance Management",
            font=FONTS["caption"],
            text_color="#8090B0",
        ).pack(anchor="w")

        ctk.CTkFrame(self._sidebar, height=1, fg_color="#2A3A5F").pack(
            fill="x", padx=16, pady=(0, 12)
        )

        # Nav buttons
        self._nav_btns = {}
        for page_id, icon, label in NAV_ITEMS:
            btn = ctk.CTkButton(
                self._sidebar,
                text=f"  {icon}   {label}",
                anchor="w",
                font=FONTS["nav"],
                height=42,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#1E2F4A",
                text_color="#B0C0D8",
                command=lambda pid=page_id: self._show_page(pid),
            )
            btn.pack(fill="x", padx=12, pady=2)
            self._nav_btns[page_id] = btn

        # Bottom
        ctk.CTkFrame(self._sidebar, height=1, fg_color="#2A3A5F").pack(
            fill="x", padx=16, pady=(12, 8), side="bottom"
        )
        ctk.CTkLabel(
            self._sidebar,
            text="© 2025 FaceAttend",
            font=FONTS["caption"],
            text_color="#4A5870",
        ).pack(side="bottom", pady=(0, 12))

    # ── Navigation ────────────────────────────────────────────────────────

    def _show_page(self, page_id: str):
        if self._active_page and hasattr(self._pages.get(self._active_page), "on_hide"):
            self._pages[self._active_page].on_hide()

        self._active_page = page_id
        self._pages[page_id].tkraise()

        if hasattr(self._pages[page_id], "on_show"):
            self._pages[page_id].on_show()

        # Update nav highlight
        for pid, btn in self._nav_btns.items():
            if pid == page_id:
                btn.configure(fg_color="#1E3F70", text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", text_color="#B0C0D8")

    # ── Theme toggle ──────────────────────────────────────────────────────

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self._theme = DARK if self.dark_mode else LIGHT
        ctk.set_appearance_mode("dark" if self.dark_mode else "light")
        # Rebuild UI with new theme
        for widget in self._content.winfo_children():
            widget.destroy()
        self._sidebar.destroy()
        self._build()


# ═══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════


def setup_logging():
    logs_dir = Path(__file__).parent / "logs"
    logs_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(logs_dir / "faceattend.log"),
            logging.StreamHandler(),
        ],
    )


if __name__ == "__main__":
    setup_logging()
    app = FaceAttendApp()
    app.mainloop()
