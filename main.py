import tkinter as tk
from tkinter import colorchooser

class TrackpadTablet:
    def __init__(self, root):
        self.root = root
        self.root.title("Trackpad Drawing Tablet ✍️")
        self.root.geometry("900x650")

        self.brush_color = "black"
        self.brush_size = 4
        self.eraser_on = False
        self.pen_down_toggle = False  # Trackpad hover-draw mode

        self.old_x = None
        self.old_y = None
        self.strokes = []
        self.current_stroke = []

        # Top Toolbar
        toolbar = tk.Frame(self.root, bg="#222222", pady=8)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        tk.Button(toolbar, text="🎨 Color", command=self.choose_color, bg="#444", fg="white").pack(side=tk.LEFT, padx=6)
        self.eraser_btn = tk.Button(toolbar, text="🧽 Eraser: OFF", command=self.toggle_eraser, bg="#444", fg="white")
        self.eraser_btn.pack(side=tk.LEFT, padx=6)

        tk.Label(toolbar, text="Size:", bg="#222222", fg="white").pack(side=tk.LEFT, padx=(10, 2))
        self.size_slider = tk.Scale(toolbar, from_=1, to=30, orient=tk.HORIZONTAL, command=self.change_size, bg="#222222", fg="white", highlightthickness=0)
        self.size_slider.set(self.brush_size)
        self.size_slider.pack(side=tk.LEFT, padx=5)

        tk.Button(toolbar, text="↩️ Undo (Ctrl+Z)", command=self.undo, bg="#444", fg="white").pack(side=tk.LEFT, padx=6)
        tk.Button(toolbar, text="🗑️ Clear", command=self.clear_canvas, bg="#b22222", fg="white").pack(side=tk.LEFT, padx=6)

        # Status Label (Trackpad Mode Indicator)
        self.status_label = tk.Label(
            toolbar,
            text="PEN UP (Press SPACE to Hover-Draw) 🖱️",
            bg="#222222",
            fg="#ff6b6b",
            font=("Arial", 10, "bold")
        )
        self.status_label.pack(side=tk.RIGHT, padx=12)

        # Drawing Canvas
        self.canvas = tk.Canvas(self.root, bg="white", cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Mouse / Trackpad Bindings
        self.canvas.bind("<ButtonPress-1>", self.start_stroke)
        self.canvas.bind("<B1-Motion>", self.paint)
        self.canvas.bind("<ButtonRelease-1>", self.reset)
        self.canvas.bind("<Motion>", self.hover_paint)
        self.canvas.bind("<Leave>", self.reset)

        # Keyboard Shortcuts
        self.root.bind("<space>", self.toggle_pen)
        self.root.bind("<Control-z>", self.undo)

    def start_stroke(self, event):
        self.current_stroke = []
        self.old_x = event.x
        self.old_y = event.y

    def hover_paint(self, event):
        if self.pen_down_toggle:
            self.paint(event)

    def paint(self, event):
        if self.old_x is not None and self.old_y is not None:
            color = "white" if self.eraser_on else self.brush_color
            line_id = self.canvas.create_line(
                self.old_x, self.old_y, event.x, event.y,
                width=self.brush_size,
                fill=color,
                capstyle=tk.ROUND,
                smooth=True
            )
            self.current_stroke.append(line_id)
        self.old_x = event.x
        self.old_y = event.y

    def reset(self, event):
        if self.current_stroke:
            self.strokes.append(self.current_stroke)
            self.current_stroke = []
        self.old_x = None
        self.old_y = None

    def toggle_pen(self, event=None):
        self.pen_down_toggle = not self.pen_down_toggle
        if self.pen_down_toggle:
            self.current_stroke = []
            self.old_x = None
            self.old_y = None
            self.status_label.config(text="PEN DOWN (Slide on Trackpad!) ✍️", fg="#4cd137")
        else:
            self.reset(None)
            self.status_label.config(text="PEN UP (Press SPACE to Hover-Draw) 🖱️", fg="#ff6b6b")

    def choose_color(self):
        color = colorchooser.askcolor(color=self.brush_color)[1]
        if color:
            self.brush_color = color
            self.eraser_on = False
            self.eraser_btn.config(text="🧽 Eraser: OFF", bg="#444")

    def toggle_eraser(self):
        self.eraser_on = not self.eraser_on
        if self.eraser_on:
            self.eraser_btn.config(text="🧽 Eraser: ON", bg="#007acc")
        else:
            self.eraser_btn.config(text="🧽 Eraser: OFF", bg="#444")

    def change_size(self, val):
        self.brush_size = int(val)

    def undo(self, event=None):
        if self.strokes:
            last_stroke = self.strokes.pop()
            for item in last_stroke:
                self.canvas.delete(item)

    def clear_canvas(self):
        self.canvas.delete("all")
        self.strokes.clear()
        self.current_stroke.clear()

if __name__ == "__main__":
    root = tk.Tk()
    app = TrackpadTablet(root)
    root.mainloop()