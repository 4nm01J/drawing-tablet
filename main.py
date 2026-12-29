import math
import os
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox


def hex_to_rgb01(hex_color):
    """Convert #RRGGBB (or basic color name fallback) to (r, g, b) in 0..1."""
    if not isinstance(hex_color, str):
        return (0.0, 0.0, 0.0)
    c = hex_color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        named = {
            "black": (0.0, 0.0, 0.0),
            "white": (1.0, 1.0, 1.0),
            "red": (1.0, 0.0, 0.0),
            "blue": (0.0, 0.0, 1.0),
            "green": (0.0, 0.5, 0.0),
        }
        return named.get(hex_color.lower(), (0.0, 0.0, 0.0))
    return (
        int(c[0:2], 16) / 255.0,
        int(c[2:4], 16) / 255.0,
        int(c[4:6], 16) / 255.0,
    )


def is_dark_color(hex_color):
    r, g, b = hex_to_rgb01(hex_color)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return luminance < 0.45


def compute_grid_colors(bg_hex):
    """Return (minor_line_hex, major_line_hex) with subtle contrast against bg."""
    r, g, b = hex_to_rgb01(bg_hex)
    if is_dark_color(bg_hex):
        minor = tuple(min(1.0, c + 0.09) for c in (r, g, b))
        major = tuple(min(1.0, c + 0.18) for c in (r, g, b))
    else:
        minor = tuple(max(0.0, c - 0.08) for c in (r, g, b))
        major = tuple(max(0.0, c - 0.16) for c in (r, g, b))

    def to_hex(rgb):
        return "#{:02x}{:02x}{:02x}".format(
            int(round(rgb[0] * 255)),
            int(round(rgb[1] * 255)),
            int(round(rgb[2] * 255)),
        )

    return to_hex(minor), to_hex(major)


def _pdf_escape(text):
    """Escape text for PDF literal string (Latin-1 safe)."""
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def export_to_vector_pdf(
    filepath,
    canvas_width,
    page_height_px,
    bg_color,
    bg_pattern,
    grid_spacing,
    strokes_data,
    texts_data,
):
    """Pure-Python vector PDF 1.4 exporter (zero third-party dependencies)."""
    a4_w = 595.28
    a4_h = 841.89
    scale = a4_w / float(canvas_width)

    # Determine how many pages have content (minimum 1)
    max_y = 0.0
    for seg in strokes_data:
        max_y = max(max_y, seg["y1"], seg["y2"])
    for tb in texts_data:
        if tb["text"]:
            lines = tb["text"].split("\n")
            approx_h = len(lines) * (tb["size"] * 1.35)
            max_y = max(max_y, tb["y"] + approx_h)

    num_pages = max(1, int(math.ceil(max_y / float(page_height_px))) if max_y > 0 else 1)

    bg_r, bg_g, bg_b = hex_to_rgb01(bg_color)
    minor_hex, major_hex = compute_grid_colors(bg_color)
    min_r, min_g, min_b = hex_to_rgb01(minor_hex)
    maj_r, maj_g, maj_b = hex_to_rgb01(major_hex)

    page_streams = []
    for p_idx in range(num_pages):
        y_top = p_idx * page_height_px
        y_bot = (p_idx + 1) * page_height_px
        cmds = []

        # 1. Background fill
        cmds.append(f"{bg_r:.3f} {bg_g:.3f} {bg_b:.3f} rg")
        cmds.append(f"0 0 {a4_w:.2f} {a4_h:.2f} re f")

        # 2. Background pattern
        step_pt = grid_spacing * scale
        if bg_pattern == "Grid":
            # Vertical lines
            col_i = 0
            x_px = 0
            while x_px <= canvas_width:
                x_pt = x_px * scale
                if col_i % 4 == 0:
                    cmds.append(f"{maj_r:.3f} {maj_g:.3f} {maj_b:.3f} RG 0.7 w")
                else:
                    cmds.append(f"{min_r:.3f} {min_g:.3f} {min_b:.3f} RG 0.4 w")
                cmds.append(f"{x_pt:.2f} 0 m {x_pt:.2f} {a4_h:.2f} l S")
                x_px += grid_spacing
                col_i += 1
            # Horizontal lines
            row_i = 0
            y_px = 0
            while y_px <= page_height_px:
                y_pt = a4_h - (y_px * scale)
                if row_i % 4 == 0:
                    cmds.append(f"{maj_r:.3f} {maj_g:.3f} {maj_b:.3f} RG 0.7 w")
                else:
                    cmds.append(f"{min_r:.3f} {min_g:.3f} {min_b:.3f} RG 0.4 w")
                cmds.append(f"0 {y_pt:.2f} m {a4_w:.2f} {y_pt:.2f} l S")
                y_px += grid_spacing
                row_i += 1

        elif bg_pattern == "Ruled":
            cmds.append(f"{maj_r:.3f} {maj_g:.3f} {maj_b:.3f} RG 0.55 w")
            y_px = grid_spacing
            while y_px <= page_height_px:
                y_pt = a4_h - (y_px * scale)
                cmds.append(f"0 {y_pt:.2f} m {a4_w:.2f} {y_pt:.2f} l S")
                y_px += grid_spacing

        elif bg_pattern == "Dots":
            cmds.append(f"{maj_r:.3f} {maj_g:.3f} {maj_b:.3f} rg")
            r_pt = 0.85
            y_px = grid_spacing
            while y_px < page_height_px:
                y_pt = a4_h - (y_px * scale)
                x_px = grid_spacing
                while x_px < canvas_width:
                    x_pt = x_px * scale
                    cmds.append(
                        f"{x_pt - r_pt:.2f} {y_pt - r_pt:.2f} {r_pt * 2:.2f} {r_pt * 2:.2f} re f"
                    )
                    x_px += grid_spacing
                y_px += grid_spacing

        # 3. Clip to page bounds and render strokes
        cmds.append("q")
        cmds.append(f"0 0 {a4_w:.2f} {a4_h:.2f} re W n")
        cmds.append("1 J 1 j")  # Round cap & join

        for seg in strokes_data:
            if max(seg["y1"], seg["y2"]) < y_top - 20 or min(seg["y1"], seg["y2"]) > y_bot + 20:
                continue
            sr, sg, sb = hex_to_rgb01(seg["color"])
            lw = max(0.5, seg["width"] * scale)
            x1_pt = seg["x1"] * scale
            y1_pt = a4_h - ((seg["y1"] - y_top) * scale)
            x2_pt = seg["x2"] * scale
            y2_pt = a4_h - ((seg["y2"] - y_top) * scale)
            cmds.append(
                f"{sr:.3f} {sg:.3f} {sb:.3f} RG {lw:.2f} w "
                f"{x1_pt:.2f} {y1_pt:.2f} m {x2_pt:.2f} {y2_pt:.2f} l S"
            )

        # 4. Render typed text blocks
        for tb in texts_data:
            if not tb["text"]:
                continue
            lines = tb["text"].split("\n")
            font_pt = max(6.0, tb["size"] * scale)
            line_h_px = tb["size"] * 1.38
            tr, tg, tb_col = hex_to_rgb01(tb["color"])

            for li, line in enumerate(lines):
                if not line:
                    continue
                line_y_px = tb["y"] + li * line_h_px + tb["size"] * 0.85
                if line_y_px < y_top - line_h_px or line_y_px > y_bot + line_h_px:
                    continue
                x_pt = tb["x"] * scale
                y_pt = a4_h - ((line_y_px - y_top) * scale)
                escaped = _pdf_escape(line)
                cmds.append(
                    f"BT /F1 {font_pt:.2f} Tf {tr:.3f} {tg:.3f} {tb_col:.3f} rg "
                    f"1 0 0 1 {x_pt:.2f} {y_pt:.2f} Tm ({escaped}) Tj ET"
                )

        cmds.append("Q")
        page_streams.append("\n".join(cmds).encode("latin-1"))

    # Assemble PDF objects
    # Obj 1: Catalog, Obj 2: Pages, Obj 3: Helvetica Font
    # For each page i: Obj (4 + 2*i) = Page, Obj (5 + 2*i) = Content Stream
    objects = []
    page_obj_ids = [4 + 2 * i for i in range(num_pages)]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")

    for i, stream_bytes in enumerate(page_streams):
        content_id = 5 + 2 * i
        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {a4_w:.2f} {a4_h:.2f}] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_obj = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        objects.append(page_dict)
        objects.append(content_obj)

    # Write final binary PDF with exact xref table
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, obj_body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj_body)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )

    with open(filepath, "wb") as f:
        f.write(out)

    return num_pages


class TrackpadTablet:
    CANVAS_WIDTH = 900
    PAGE_HEIGHT = 1272  # Exact A4 aspect ratio for 900px width (900 * 841.89 / 595.28)
    GRID_SPACING = 28

    BG_PRESETS = {
        "White": "#ffffff",
        "Cream": "#fdf8e8",
        "Dark": "#1e1e2e",
        "Slate": "#16202a",
        "Blueprint": "#0f2942",
    }

    def __init__(self, root):
        self.root = root
        self.root.title("Trackpad Drawing & Notes Tablet ✍️")
        self.root.geometry("1040x720")

        # Drawing & Tool State
        self.brush_color = "#111111"
        self.brush_size = 4
        self.font_size = 18
        self.eraser_on = False
        self.text_mode = False
        self.pen_down_toggle = False  # Trackpad hover-draw mode

        # Background State
        self.bg_color = "#ffffff"
        self.bg_pattern = "Grid"
        self.num_pages = 3
        self.canvas_height = self.PAGE_HEIGHT * self.num_pages

        # Pointer tracking (canvas coordinates)
        self.old_x = None
        self.old_y = None
        self.last_mouse_x = 80
        self.last_mouse_y = 80

        # Data stores (kept in sync with canvas items for clean undo & PDF export)
        self.stroke_segments = {}  # item_id -> {x1, y1, x2, y2, color, width}
        self.current_stroke_ids = []
        self.current_erase_batch = []

        self.text_blocks = {}  # item_id -> {id, x, y, text, color, size}
        self.active_text_id = None
        self.caret_visible = False
        self.caret_job = None

        # Unified undo stack: ("stroke", [seg_dicts]), ("erase", [seg_dicts]), ("text_add", id)
        self.undo_stack = []

        self._build_ui()
        self._bind_events()
        self.redraw_background()
        self.update_status()

    def _build_ui(self):
        # Row 1: Drawing & Typing Controls
        toolbar1 = tk.Frame(self.root, bg="#1e1e24", pady=6, padx=6)
        toolbar1.pack(side=tk.TOP, fill=tk.X)

        btn_style = {"bg": "#33333d", "fg": "white", "activebackground": "#4a4a58", "activeforeground": "white", "relief": tk.FLAT, "padx": 8, "pady": 4}

        self.color_btn = tk.Button(toolbar1, text="🎨 Ink", command=self.choose_color, **btn_style)
        self.color_btn.pack(side=tk.LEFT, padx=3)

        self.text_btn = tk.Button(toolbar1, text="⌨️ Type Mode: OFF", command=self.toggle_text_mode, **btn_style)
        self.text_btn.pack(side=tk.LEFT, padx=3)

        self.eraser_btn = tk.Button(toolbar1, text="🧽 Eraser: OFF", command=self.toggle_eraser, **btn_style)
        self.eraser_btn.pack(side=tk.LEFT, padx=3)

        tk.Label(toolbar1, text="Pen:", bg="#1e1e24", fg="#ccc").pack(side=tk.LEFT, padx=(8, 2))
        self.size_slider = tk.Scale(
            toolbar1, from_=1, to=30, orient=tk.HORIZONTAL, length=90,
            command=self.change_size, bg="#1e1e24", fg="white", highlightthickness=0, troughcolor="#33333d"
        )
        self.size_slider.set(self.brush_size)
        self.size_slider.pack(side=tk.LEFT, padx=2)

        tk.Label(toolbar1, text="Font:", bg="#1e1e24", fg="#ccc").pack(side=tk.LEFT, padx=(8, 2))
        self.font_spin = tk.Spinbox(
            toolbar1, from_=10, to=64, width=3, bg="#33333d", fg="white",
            insertbackground="white", relief=tk.FLAT, command=self.change_font_size
        )
        self.font_spin.delete(0, tk.END)
        self.font_spin.insert(0, str(self.font_size))
        self.font_spin.pack(side=tk.LEFT, padx=2)
        self.font_spin.bind("<Return>", lambda e: (self.change_font_size(), self.canvas.focus_set()))

        tk.Button(toolbar1, text="↩️ Undo", command=self.undo, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar1, text="🗑️ Clear", command=self.clear_canvas, bg="#a82828", fg="white", relief=tk.FLAT, padx=8, pady=4).pack(side=tk.LEFT, padx=3)

        # Export PDF button on right
        tk.Button(
            toolbar1, text="📄 Export PDF", command=self.export_pdf,
            bg="#1f7a4c", fg="white", activebackground="#26965d", activeforeground="white",
            relief=tk.FLAT, padx=10, pady=4, font=("Arial", 9, "bold")
        ).pack(side=tk.RIGHT, padx=4)

        # Row 2: Background, Pattern, Page & Status
        toolbar2 = tk.Frame(self.root, bg="#282832", pady=5, padx=6)
        toolbar2.pack(side=tk.TOP, fill=tk.X)

        tk.Label(toolbar2, text="BG Style:", bg="#282832", fg="#ccc").pack(side=tk.LEFT, padx=(4, 3))
        self.pattern_var = tk.StringVar(value=self.bg_pattern)
        pattern_menu = tk.OptionMenu(toolbar2, self.pattern_var, "Grid", "Dots", "Ruled", "Plain", command=self.change_pattern)
        pattern_menu.config(bg="#3a3a48", fg="white", highlightthickness=0, relief=tk.FLAT)
        pattern_menu["menu"].config(bg="#2b2b36", fg="white")
        pattern_menu.pack(side=tk.LEFT, padx=3)

        tk.Label(toolbar2, text="Theme:", bg="#282832", fg="#ccc").pack(side=tk.LEFT, padx=(8, 3))
        self.theme_var = tk.StringVar(value="White")
        theme_menu = tk.OptionMenu(toolbar2, self.theme_var, *self.BG_PRESETS.keys(), command=self.apply_bg_preset)
        theme_menu.config(bg="#3a3a48", fg="white", highlightthickness=0, relief=tk.FLAT)
        theme_menu["menu"].config(bg="#2b2b36", fg="white")
        theme_menu.pack(side=tk.LEFT, padx=3)

        tk.Button(toolbar2, text="🎨 Custom BG", command=self.choose_bg_color, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar2, text="➕ Add Page", command=self.add_page, **btn_style).pack(side=tk.LEFT, padx=4)

        self.status_label = tk.Label(
            toolbar2, text="", bg="#282832", fg="#ff6b6b", font=("Arial", 9, "bold")
        )
        self.status_label.pack(side=tk.RIGHT, padx=8)

        # Scrollable Canvas Container
        container = tk.Frame(self.root, bg="#141418")
        container.pack(fill=tk.BOTH, expand=True)

        self.v_scroll = tk.Scrollbar(container, orient=tk.VERTICAL)
        self.v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.h_scroll = tk.Scrollbar(container, orient=tk.HORIZONTAL)
        self.h_scroll.pack(side=tk.BOTTOM, fill=tk.X)

        self.canvas = tk.Canvas(
            container,
            bg=self.bg_color,
            cursor="crosshair",
            yscrollcommand=self.v_scroll.set,
            xscrollcommand=self.h_scroll.set,
            scrollregion=(0, 0, self.CANVAS_WIDTH, self.canvas_height),
            highlightthickness=0,
        )
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.v_scroll.config(command=self.canvas.yview)
        self.h_scroll.config(command=self.canvas.xview)
        self.canvas.focus_set()

    def _bind_events(self):
        # Mouse & Trackpad
        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<Motion>", self.on_mouse_move)
        self.canvas.bind("<Leave>", self.on_mouse_up)

        # Scroll (Windows/macOS + Linux)
        self.canvas.bind("<MouseWheel>", self.on_mousewheel)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))

        # Keyboard
        self.root.bind("<Key>", self.on_key_press)
        self.root.bind("<Control-z>", self.undo)
        self.root.bind("<Control-s>", lambda e: self.export_pdf())
        self.root.bind("<Control-t>", lambda e: self.toggle_text_mode())
        self.root.bind("<Escape>", self.finish_typing)

    # ---------------- Background & Pages ----------------

    def redraw_background(self):
        self.canvas.config(bg=self.bg_color)
        self.canvas.delete("bg_grid")

        w = self.CANVAS_WIDTH
        h = self.canvas_height
        step = self.GRID_SPACING
        minor_col, major_col = compute_grid_colors(self.bg_color)

        if self.bg_pattern == "Grid":
            for i, x in enumerate(range(0, w + 1, step)):
                col = major_col if i % 4 == 0 else minor_col
                self.canvas.create_line(x, 0, x, h, fill=col, width=1, tags="bg_grid")
            for i, y in enumerate(range(0, h + 1, step)):
                col = major_col if i % 4 == 0 else minor_col
                self.canvas.create_line(0, y, w, y, fill=col, width=1, tags="bg_grid")

        elif self.bg_pattern == "Ruled":
            for y in range(step, h, step):
                self.canvas.create_line(0, y, w, y, fill=major_col, width=1, tags="bg_grid")

        elif self.bg_pattern == "Dots":
            for y in range(step, h, step):
                for x in range(step, w, step):
                    self.canvas.create_oval(
                        x - 1, y - 1, x + 1, y + 1,
                        fill=major_col, outline="", tags="bg_grid"
                    )

        # Page boundary dashed guides (so user knows where each PDF page breaks)
        guide_col = "#5c6bc0" if is_dark_color(self.bg_color) else "#94a3b8"
        for p in range(1, self.num_pages):
            py = p * self.PAGE_HEIGHT
            self.canvas.create_line(0, py, w, py, fill=guide_col, dash=(6, 6), width=1, tags="bg_grid")
            self.canvas.create_text(
                w - 10, py - 8, text=f"Page {p} end", anchor=tk.SE,
                fill=guide_col, font=("Arial", 8), tags="bg_grid"
            )

        # Right edge border of A4 sheet
        self.canvas.create_line(w, 0, w, h, fill=guide_col, width=1, tags="bg_grid")

        self.canvas.tag_lower("bg_grid")
        self.canvas.config(scrollregion=(0, 0, w, h))

    def change_pattern(self, value):
        self.bg_pattern = value
        self.redraw_background()

    def apply_bg_preset(self, preset_name):
        new_bg = self.BG_PRESETS[preset_name]
        self._set_bg_color(new_bg)

    def choose_bg_color(self):
        color = colorchooser.askcolor(color=self.bg_color, title="Choose Background Color")[1]
        if color:
            self._set_bg_color(color)

    def _set_bg_color(self, new_bg):
        was_dark = is_dark_color(self.bg_color)
        now_dark = is_dark_color(new_bg)
        self.bg_color = new_bg

        # Auto-flip default black/white ink so user can immediately see strokes/text
        if now_dark and not was_dark and self.brush_color.lower() in ("black", "#000000", "#111111"):
            self.brush_color = "#f8fafc"
        elif not now_dark and was_dark and self.brush_color.lower() in ("white", "#ffffff", "#f8fafc"):
            self.brush_color = "#111111"

        self.redraw_background()
        self.update_status()

    def add_page(self):
        self.num_pages += 1
        self.canvas_height = self.PAGE_HEIGHT * self.num_pages
        self.redraw_background()
        self.update_status()

    def _maybe_auto_expand(self, cy):
        if cy > self.canvas_height - 250:
            self.add_page()

    # ---------------- Scroll ----------------

    def on_mousewheel(self, event):
        if event.delta:
            step = -1 if event.delta > 0 else 1
            self.canvas.yview_scroll(step * 3, "units")

    # ---------------- Mouse / Trackpad Drawing & Text Placement ----------------

    def _canvas_coords(self, event):
        return self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)

    def on_mouse_down(self, event):
        self.canvas.focus_set()
        cx, cy = self._canvas_coords(event)
        self.last_mouse_x, self.last_mouse_y = cx, cy
        self._maybe_auto_expand(cy)

        # Check if clicking an existing text block when in text mode
        if self.text_mode:
            clicked = self.canvas.find_overlapping(cx - 4, cy - 4, cx + 4, cy + 4)
            for item in reversed(clicked):
                if item in self.text_blocks:
                    self._activate_text_block(item)
                    return
            self._start_new_text_block(cx, cy)
            return

        # Leaving active text editing when starting a draw/erase stroke
        if self.active_text_id is not None:
            self.finish_typing()

        self.current_stroke_ids = []
        self.current_erase_batch = []
        self.old_x, self.old_y = cx, cy

        if self.eraser_on:
            self._erase_at(cx, cy)

    def on_mouse_move(self, event):
        cx, cy = self._canvas_coords(event)
        self.last_mouse_x, self.last_mouse_y = cx, cy
        if self.pen_down_toggle and not self.text_mode:
            if self.eraser_on:
                self._erase_at(cx, cy)
            else:
                self._draw_segment(cx, cy)

    def on_mouse_drag(self, event):
        if self.text_mode:
            return
        cx, cy = self._canvas_coords(event)
        self.last_mouse_x, self.last_mouse_y = cx, cy
        self._maybe_auto_expand(cy)

        if self.eraser_on:
            self._erase_at(cx, cy)
        else:
            self._draw_segment(cx, cy)

    def _draw_segment(self, cx, cy):
        if self.old_x is not None and self.old_y is not None:
            item_id = self.canvas.create_line(
                self.old_x, self.old_y, cx, cy,
                width=self.brush_size,
                fill=self.brush_color,
                capstyle=tk.ROUND,
                smooth=True,
                tags="stroke",
            )
            self.stroke_segments[item_id] = {
                "x1": self.old_x,
                "y1": self.old_y,
                "x2": cx,
                "y2": cy,
                "color": self.brush_color,
                "width": self.brush_size,
            }
            self.current_stroke_ids.append(item_id)
        self.old_x, self.old_y = cx, cy

    def _erase_at(self, cx, cy):
        r = max(8, self.brush_size * 1.6)
        hits = self.canvas.find_overlapping(cx - r, cy - r, cx + r, cy + r)
        for item_id in hits:
            if item_id in self.stroke_segments:
                seg = self.stroke_segments.pop(item_id)
                self.current_erase_batch.append(seg)
                self.canvas.delete(item_id)

    def on_mouse_up(self, event):
        if self.current_stroke_ids:
            self.undo_stack.append(("stroke", list(self.current_stroke_ids)))
            self.current_stroke_ids = []
        if self.current_erase_batch:
            self.undo_stack.append(("erase", list(self.current_erase_batch)))
            self.current_erase_batch = []
        self.old_x = None
        self.old_y = None

    # ---------------- Live Human-Like Typing on Canvas ----------------

    def _start_new_text_block(self, cx, cy):
        self.finish_typing()
        self.pen_down_toggle = False
        item_id = self.canvas.create_text(
            cx, cy,
            text="",
            fill=self.brush_color,
            font=("Helvetica", self.font_size),
            anchor=tk.NW,
            tags="user_text",
        )
        self.text_blocks[item_id] = {
            "id": item_id,
            "x": cx,
            "y": cy,
            "text": "",
            "color": self.brush_color,
            "size": self.font_size,
        }
        self.undo_stack.append(("text_add", item_id))
        self._activate_text_block(item_id)

    def _activate_text_block(self, item_id):
        self._stop_caret()
        self.active_text_id = item_id
        self.caret_visible = True
        self._render_active_text()
        self._blink_caret()
        self.update_status()

    def _render_active_text(self):
        if self.active_text_id is None or self.active_text_id not in self.text_blocks:
            return
        tb = self.text_blocks[self.active_text_id]
        display = tb["text"] + ("|" if self.caret_visible else "")
        self.canvas.itemconfig(self.active_text_id, text=display)

    def _blink_caret(self):
        if self.active_text_id is None:
            return
        self.caret_visible = not self.caret_visible
        self._render_active_text()
        self.caret_job = self.root.after(500, self._blink_caret)

    def _stop_caret(self):
        if self.caret_job is not None:
            self.root.after_cancel(self.caret_job)
            self.caret_job = None
        if self.active_text_id is not None and self.active_text_id in self.text_blocks:
            tb = self.text_blocks[self.active_text_id]
            self.canvas.itemconfig(self.active_text_id, text=tb["text"])

    def finish_typing(self, event=None):
        self._stop_caret()
        if self.active_text_id is not None and self.active_text_id in self.text_blocks:
            # Remove empty text block so it doesn't clutter the canvas
            if not self.text_blocks[self.active_text_id]["text"].strip():
                self.canvas.delete(self.active_text_id)
                del self.text_blocks[self.active_text_id]
        self.active_text_id = None
        self.update_status()

    def on_key_press(self, event):
        # Don't hijack typing inside toolbar Spinbox
        if event.widget == self.font_spin:
            return

        # Ignore Ctrl/Alt/Command shortcuts here (handled by dedicated bindings)
        if event.state & 0x4 or event.state & 0x8:
            return

        keysym = event.keysym

        # If NOT currently typing, Space toggles trackpad hover-draw
        if keysym == "space" and self.active_text_id is None and not self.text_mode:
            self.toggle_pen()
            return

        # Scroll with Up/Down/PageUp/PageDown when not typing
        if self.active_text_id is None:
            if keysym == "Down":
                self.canvas.yview_scroll(2, "units")
                return
            elif keysym == "Up":
                self.canvas.yview_scroll(-2, "units")
                return
            elif keysym == "Next":
                self.canvas.yview_scroll(1, "pages")
                return
            elif keysym == "Prior":
                self.canvas.yview_scroll(-1, "pages")
                return

        # Handle editing inside active text block
        if keysym == "BackSpace":
            if self.active_text_id is not None and self.active_text_id in self.text_blocks:
                tb = self.text_blocks[self.active_text_id]
                tb["text"] = tb["text"][:-1]
                self.caret_visible = True
                self._render_active_text()
            return

        if keysym == "Return":
            if self.active_text_id is not None and self.active_text_id in self.text_blocks:
                tb = self.text_blocks[self.active_text_id]
                tb["text"] += "\n"
                self.caret_visible = True
                self._render_active_text()
                self._maybe_auto_expand(tb["y"] + len(tb["text"].split("\n")) * tb["size"] * 1.4)
            return

        if keysym == "Tab":
            if self.active_text_id is not None and self.active_text_id in self.text_blocks:
                self.text_blocks[self.active_text_id]["text"] += "    "
                self.caret_visible = True
                self._render_active_text()
            return "break"

        # Any printable character -> instant human typing on canvas!
        if event.char and event.char.isprintable():
            if self.active_text_id is None:
                self._start_new_text_block(self.last_mouse_x, self.last_mouse_y)
            tb = self.text_blocks[self.active_text_id]
            tb["text"] += event.char
            self.caret_visible = True
            self._render_active_text()

    # ---------------- Toolbar Controls ----------------

    def toggle_pen(self, event=None):
        if self.text_mode:
            self.text_mode = False
            self.text_btn.config(text="⌨️ Type Mode: OFF", bg="#33333d")
            self.canvas.config(cursor="crosshair")
        self.pen_down_toggle = not self.pen_down_toggle
        if self.pen_down_toggle:
            self.current_stroke_ids = []
            self.current_erase_batch = []
            self.old_x = None
            self.old_y = None
        else:
            self.on_mouse_up(None)
        self.update_status()

    def toggle_text_mode(self):
        self.text_mode = not self.text_mode
        if self.text_mode:
            self.pen_down_toggle = False
            self.eraser_on = False
            self.eraser_btn.config(text="🧽 Eraser: OFF", bg="#33333d")
            self.text_btn.config(text="⌨️ Type Mode: ON", bg="#007acc")
            self.canvas.config(cursor="xterm")
        else:
            self.finish_typing()
            self.text_btn.config(text="⌨️ Type Mode: OFF", bg="#33333d")
            self.canvas.config(cursor="crosshair")
        self.update_status()

    def choose_color(self):
        color = colorchooser.askcolor(color=self.brush_color, title="Choose Ink / Text Color")[1]
        if color:
            self.brush_color = color
            self.eraser_on = False
            self.eraser_btn.config(text="🧽 Eraser: OFF", bg="#33333d")
            if self.active_text_id is not None and self.active_text_id in self.text_blocks:
                self.text_blocks[self.active_text_id]["color"] = color
                self.canvas.itemconfig(self.active_text_id, fill=color)

    def toggle_eraser(self):
        self.eraser_on = not self.eraser_on
        if self.eraser_on:
            self.text_mode = False
            self.finish_typing()
            self.text_btn.config(text="⌨️ Type Mode: OFF", bg="#33333d")
            self.eraser_btn.config(text="🧽 Eraser: ON", bg="#007acc")
            self.canvas.config(cursor="circle")
        else:
            self.eraser_btn.config(text="🧽 Eraser: OFF", bg="#33333d")
            self.canvas.config(cursor="crosshair")
        self.update_status()

    def change_size(self, val):
        self.brush_size = int(val)

    def change_font_size(self):
        try:
            self.font_size = max(10, min(64, int(self.font_spin.get())))
        except ValueError:
            self.font_size = 18
        if self.active_text_id is not None and self.active_text_id in self.text_blocks:
            self.text_blocks[self.active_text_id]["size"] = self.font_size
            self.canvas.itemconfig(self.active_text_id, font=("Helvetica", self.font_size))

    def undo(self, event=None):
        if not self.undo_stack:
            return
        action, payload = self.undo_stack.pop()
        if action == "stroke":
            for item_id in payload:
                self.stroke_segments.pop(item_id, None)
                self.canvas.delete(item_id)
        elif action == "erase":
            for seg in payload:
                item_id = self.canvas.create_line(
                    seg["x1"], seg["y1"], seg["x2"], seg["y2"],
                    width=seg["width"], fill=seg["color"],
                    capstyle=tk.ROUND, smooth=True, tags="stroke"
                )
                self.stroke_segments[item_id] = seg
        elif action == "text_add":
            if self.active_text_id == payload:
                self._stop_caret()
                self.active_text_id = None
            self.text_blocks.pop(payload, None)
            self.canvas.delete(payload)
        self.update_status()

    def clear_canvas(self):
        self.finish_typing()
        self.canvas.delete("stroke")
        self.canvas.delete("user_text")
        self.stroke_segments.clear()
        self.text_blocks.clear()
        self.undo_stack.clear()
        self.current_stroke_ids.clear()
        self.current_erase_batch.clear()

    def update_status(self):
        if self.active_text_id is not None:
            self.status_label.config(text="TYPING... (Press ESC when done) ⌨️", fg="#38bdf8")
        elif self.text_mode:
            self.status_label.config(text="TYPE MODE: Click anywhere & type ⌨️", fg="#38bdf8")
        elif self.pen_down_toggle:
            self.status_label.config(text="PEN DOWN (Slide on Trackpad!) ✍️", fg="#4cd137")
        else:
            self.status_label.config(
                text=f"PEN UP | SPACE: Hover-Draw | Just type anytime | Pages: {self.num_pages}",
                fg="#f59e0b",
            )

    # ---------------- PDF Export ----------------

    def export_pdf(self):
        self.finish_typing()
        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile="tablet_notes.pdf",
            title="Export Canvas as PDF",
        )
        if not filepath:
            return
        try:
            pages = export_to_vector_pdf(
                filepath=filepath,
                canvas_width=self.CANVAS_WIDTH,
                page_height_px=self.PAGE_HEIGHT,
                bg_color=self.bg_color,
                bg_pattern=self.bg_pattern,
                grid_spacing=self.GRID_SPACING,
                strokes_data=list(self.stroke_segments.values()),
                texts_data=list(self.text_blocks.values()),
            )
            messagebox.showinfo(
                "PDF Exported ✅",
                f"Saved {pages} page(s) to:\n{os.path.abspath(filepath)}",
            )
        except Exception as exc:
            messagebox.showerror("Export Failed", f"Could not export PDF:\n{exc}")


if __name__ == "__main__":
    root = tk.Tk()
    app = TrackpadTablet(root)
    root.mainloop()