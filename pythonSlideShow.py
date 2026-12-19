import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk

class ImageGalleryViewer(tk.Tk):
  def __init__(self):
    super().__init__()
    self.title("Image Scanner with Slideshow Controls")
    self.geometry("1200x750")
    
    # Image tracking and properties
    self.photo_images = {}  # Map filename to its thumbnail PhotoImage object
    self.image_files = []  # Ordered list of all absolute file paths
    self.current_index = -1  # Index of the currently viewed image
    self.thumbnail_size = (80, 80)
    self.current_large_image = None
    self.current_pil = None      # the full-size image, for re-rendering at any zoom
    self.zoom = 1.0              # 1.0 = fit the pane exactly
    self.zoom_min = 0.10
    self.zoom_max = 10.0
    self._preview_photo = None   # Tk drops the image without a reference
    self._img_box = (0, 0, 1, 1)
    self._drag = None
    self._resize_job = None
    self._message = "Select a thumbnail to preview"
    
    # Slideshow state tracking
    self.slideshow_running = False
    self.slideshow_id = None
    self.slideshow_delay = 3000  # Time between slides in milliseconds (3 seconds default)
    
    # Top Control Frame (Directory Scan Selection Bar)
    ctrl_frame = ttk.Frame(self, padding=10)
    ctrl_frame.pack(fill=tk.X, side=tk.TOP)
    
    self.dir_path_var = tk.StringVar(value="")
    
    ttk.Label(ctrl_frame, text="Directory:").pack(side=tk.LEFT, padx=5)
    ttk.Entry(ctrl_frame, textvariable=self.dir_path_var, width=60).pack(
        side=tk.LEFT, padx=5
    )
    ttk.Button(ctrl_frame, text="Browse...", command=self.browse_directory).pack(
        side=tk.LEFT, padx=5
    )
    ttk.Button(ctrl_frame, text="Scan & Display", command=self.load_images).pack(
        side=tk.LEFT, padx=5
    )
    
    # Main Split Layout (PanedWindow)
    self.paned_window = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
    self.paned_window.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
    
    # Left Frame: Scrollable Thumbnail List
    self.left_container = ttk.Frame(self.paned_window, width=400)
    self.canvas = tk.Canvas(self.left_container, bg="#f5f5f5")
    self.v_scrollbar = ttk.Scrollbar(
        self.left_container, orient=tk.VERTICAL, command=self.canvas.yview
    )
    self.scrollable_frame = ttk.Frame(self.canvas)
    self.scrollable_frame.bind(
        "<Configure>",
        lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")
        ),
    )
    self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
    self.canvas.configure(yscrollcommand=self.v_scrollbar.set)
    self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    self.v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    # Right Frame: Viewer & Navigation Panel Container
    self.right_container = ttk.Frame(self.paned_window)
    
    # Cycle Navigation Bar (Fixed Size Frame - separate from preview container)
    self.nav_frame = ttk.Frame(self.right_container, padding=10, height=65)
    self.nav_frame.pack(fill=tk.X, side=tk.TOP)
    self.nav_frame.pack_propagate(False)  # Prevents children size from resizing this frame
    
    self.prev_btn = ttk.Button(
        self.nav_frame, text="◀ Previous", command=self.show_previous
    )
    self.prev_btn.pack(side=tk.LEFT, expand=True)
    
    # Slideshow Start & Stop Buttons
    self.start_btn = ttk.Button(
        self.nav_frame, text="▶ Start Slideshow", command=self.start_slideshow
    )
    self.start_btn.pack(side=tk.LEFT, expand=True, padx=5)
    
    self.stop_btn = ttk.Button(
        self.nav_frame, text="⏹ Stop Slideshow", command=self.stop_slideshow, state=tk.DISABLED
    )
    self.stop_btn.pack(side=tk.LEFT, expand=True, padx=5)
    
    # Dynamic Speed Control Slider Interface
    speed_container = ttk.Frame(self.nav_frame)
    speed_container.pack(side=tk.LEFT, expand=True, padx=10)
    
    self.speed_label = ttk.Label(speed_container, text="Speed: 3.0s", font=("Arial", 9))
    self.speed_label.pack(side=tk.TOP)
    
    # Scale range from 1.0 to 10.0 seconds
    self.speed_slider = ttk.Scale(
        speed_container, from_=1.0, to=10.0, value=3.0, orient=tk.HORIZONTAL, command=self.update_slideshow_speed
    )
    self.speed_slider.pack(side=tk.BOTTOM, fill=tk.X)
    
    self.status_label = ttk.Label(
        self.nav_frame, text="0 / 0", font=("Arial", 10, "bold"), justify=tk.CENTER
    )
    self.status_label.pack(side=tk.LEFT, expand=True)
    
    self.next_btn = ttk.Button(
        self.nav_frame, text="Next ▶", command=self.show_next
    )
    self.next_btn.pack(side=tk.LEFT, expand=True)
    
    # Display area frame
    self.preview_box = ttk.LabelFrame(
        self.right_container, text=" Preview Pane ", padding=10
    )
    self.preview_box.pack(fill=tk.BOTH, expand=True)
    self.preview_box.rowconfigure(1, weight=1)
    self.preview_box.columnconfigure(0, weight=1)

    zoom_bar = ttk.Frame(self.preview_box)
    zoom_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    ttk.Button(zoom_bar, text="\u2212", width=3,
               command=lambda: self.zoom_by(1 / 1.25)).pack(side=tk.LEFT)
    ttk.Button(zoom_bar, text="Fit", width=5,
               command=self.zoom_fit).pack(side=tk.LEFT, padx=3)
    ttk.Button(zoom_bar, text="+", width=3,
               command=lambda: self.zoom_by(1.25)).pack(side=tk.LEFT)
    self.zoom_label = ttk.Label(zoom_bar, text="100%", width=7, anchor="center")
    self.zoom_label.pack(side=tk.LEFT, padx=8)
    ttk.Label(zoom_bar, text="Ctrl+wheel zooms, drag to pan",
              foreground="#888888").pack(side=tk.RIGHT)

    self.preview_canvas = tk.Canvas(self.preview_box, bg="#f5f5f5",
                                    highlightthickness=0)
    self.preview_canvas.grid(row=1, column=0, sticky="nsew")
    self.preview_vbar = ttk.Scrollbar(self.preview_box, orient="vertical",
                                      command=self.preview_canvas.yview)
    self.preview_vbar.grid(row=1, column=1, sticky="ns")
    self.preview_hbar = ttk.Scrollbar(self.preview_box, orient="horizontal",
                                      command=self.preview_canvas.xview)
    self.preview_hbar.grid(row=2, column=0, sticky="ew")
    self.preview_canvas.configure(yscrollcommand=self.preview_vbar.set,
                                  xscrollcommand=self.preview_hbar.set)
    
    # Add panes to the main window split
    self.paned_window.add(self.left_container, weight=1)
    self.paned_window.add(self.right_container, weight=2)
    
    # Event Bindings
    self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
    self.preview_box.bind("<Configure>", self.on_preview_panel_resize)
    
    # Keyboard shortcuts for cycling
    self.bind("<Left>", lambda event: self.show_previous())
    self.bind("<Right>", lambda event: self.show_next())

    # Zoom and pan
    self.preview_canvas.bind("<Control-MouseWheel>", self._on_zoom_wheel)
    self.preview_canvas.bind("<Control-Button-4>", self._on_zoom_wheel)
    self.preview_canvas.bind("<Control-Button-5>", self._on_zoom_wheel)
    self.preview_canvas.bind("<ButtonPress-1>", self._on_drag_start)
    self.preview_canvas.bind("<B1-Motion>", self._on_drag_move)
    self.preview_canvas.bind("<ButtonRelease-1>", self._on_drag_end)
    self.preview_canvas.bind("<Double-Button-1>", lambda e: self.zoom_fit())
    self.preview_canvas.bind("<Configure>", self._on_canvas_resize)
    self.preview_canvas.bind("<MouseWheel>", self._on_preview_wheel)
    self.preview_canvas.bind("<Button-4>", self._on_preview_wheel)
    self.preview_canvas.bind("<Button-5>", self._on_preview_wheel)

    self.bind("<Control-plus>", lambda e: self.zoom_by(1.25))
    self.bind("<Control-equal>", lambda e: self.zoom_by(1.25))
    self.bind("<Control-minus>", lambda e: self.zoom_by(1 / 1.25))
    self.bind("<Control-Key-0>", lambda e: self.zoom_fit())
    self.bind("<plus>", lambda e: self.zoom_by(1.25))
    self.bind("<minus>", lambda e: self.zoom_by(1 / 1.25))

    self.after(60, self._show_placeholder_if_empty)

  def _on_mousewheel(self, event):
    self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

  def browse_directory(self):
    selected_dir = filedialog.askdirectory(initialdir=self.dir_path_var.get())
    if selected_dir:
      self.dir_path_var.set(selected_dir)
      self.load_images()

  def load_images(self):
    self.stop_slideshow()  # Stop any active slideshow when scanning a new directory
    target_dir = self.dir_path_var.get()
    if not os.path.isdir(target_dir):
      messagebox.showerror("Error", "Selected path is not a valid directory.")
      return
    
    # Reset UI states
    for widget in self.scrollable_frame.winfo_children():
      widget.destroy()
    self.photo_images.clear()
    self.image_files.clear()
    self.current_index = -1
    self.show_message("Select a thumbnail to preview")
    self.status_label.config(text="0 / 0")
    
    valid_exts = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
    try:
      files = sorted(
          [
              f
              for f in os.listdir(target_dir)
              if f.lower().endswith(valid_exts)
          ]
      )
    except Exception as e:
      messagebox.showerror("Error", f"Failed to read directory: {e}")
      return
      
    if not files:
      ttk.Label(
          self.scrollable_frame, text="No image files found."
      ).pack(padx=20, pady=20)
      return
      
    self.image_files = [os.path.join(target_dir, f) for f in files]
    columns = 3
    for idx, filename in enumerate(files):
      file_path = self.image_files[idx]
      try:
        img = Image.open(file_path)
        img.thumbnail(self.thumbnail_size)
        photo = ImageTk.PhotoImage(img)
        self.photo_images[filename] = photo
        card = ttk.Frame(
            self.scrollable_frame, borderwidth=1, relief="solid", padding=2
        )
        r, c = idx // columns, idx % columns
        card.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")
        img_label = ttk.Label(card, image=photo, cursor="hand2")
        img_label.pack()
        img_label.bind(
            "<Button-1>",
            lambda e, idx_val=idx: self.select_image_manually(idx_val),
        )
        card.bind(
            "<Button-1>",
            lambda e, idx_val=idx: self.select_image_manually(idx_val),
        )
      except Exception as e:
        print(f"Skipping {filename}: {e}")

  def display_large_image_by_index(self, index):
    """Loads image tracking parameters by index array coordinates safely."""
    if not (0 <= index < len(self.image_files)):
      return
    self.current_index = index
    file_path = self.image_files[self.current_index]
    try:
      img = Image.open(file_path)
      img.load()
      self.current_pil = img.convert("RGB")
      self.zoom = 1.0                     # every new image starts fitted
      self.render_preview()
      # Update status counters
      filename = os.path.basename(file_path)
      self.status_label.config(
          text=f"{self.current_index + 1} / {len(self.image_files)}\n{filename}"
      )
    except Exception as e:
      self.current_pil = None
      self.show_message(f"Error displaying preview:\n{e}")

  def select_image_manually(self, index):
    """Handles manual selections and pauses slideshow view temporarily if active."""
    self.stop_slideshow()
    self.display_large_image_by_index(index)

  def show_previous(self):
    if not self.image_files:
      return
    new_index = (
        (self.current_index - 1) if self.current_index > 0 else (len(self.image_files) - 1)
    )
    self.display_large_image_by_index(new_index)

  def show_next(self):
    if not self.image_files:
      return
    new_index = (self.current_index + 1) % len(self.image_files)
    self.display_large_image_by_index(new_index)

  def update_slideshow_speed(self, value):
    """Dynamically parses scale floats to track live loop intervals configuration modifications."""
    seconds = float(value)
    self.speed_label.config(text=f"Speed: {seconds:.1f}s")
    self.slideshow_delay = int(seconds * 1000)

  def start_slideshow(self):
    """Begins cyclic rotation loop across loaded directory images."""
    if not self.image_files:
      messagebox.showwarning("Warning", "No images loaded to start a slideshow.")
      return
    if self.slideshow_running:
      return
      
    self.slideshow_running = True
    self.start_btn.config(state=tk.DISABLED)
    self.stop_btn.config(state=tk.NORMAL)
    
    # If no image is selected, start from the first one
    if self.current_index == -1:
      self.display_large_image_by_index(0)
      
    self._run_slideshow_loop()

  def _run_slideshow_loop(self):
    """Internal loop callback handler managing automatic cycle sequencing updates."""
    if self.slideshow_running:
      self.show_next()
      self.slideshow_id = self.after(self.slideshow_delay, self._run_slideshow_loop)

  def stop_slideshow(self):
    """Termines active loop and restores manual UI navigation operations."""
    if not self.slideshow_running:
      return
      
    self.slideshow_running = False
    self.start_btn.config(state=tk.NORMAL)
    self.stop_btn.config(state=tk.DISABLED)
    
    if self.slideshow_id:
      self.after_cancel(self.slideshow_id)
      self.slideshow_id = None

  def on_preview_panel_resize(self, event):
    """Maintains clean scaling updates during panel configuration modifications."""
    if self.current_pil is not None:
      self.after(50, self.render_preview)

  # ------------------------------------------------------------- zoom ----
  def show_message(self, text):
    """Clear the canvas and show a centred message instead of an image."""
    self.current_pil = None
    self._message = text
    self.preview_canvas.delete("all")
    self.preview_canvas.configure(scrollregion=(0, 0, 1, 1))
    width = max(self.preview_canvas.winfo_width(), 240)
    height = max(self.preview_canvas.winfo_height(), 120)
    self.preview_canvas.create_text(
        width / 2, height / 2, text=text, fill="#888888",
        width=width - 40, justify="center", anchor="center"
    )

  def _show_placeholder_if_empty(self):
    """Draw the opening prompt, but never over an image that is already up."""
    if self.current_pil is None:
      self.show_message(self._message)

  def _fit_scale(self):
    """Scale that makes the image fit the pane exactly (zoom 1.0)."""
    if self.current_pil is None:
      return 1.0
    pane_w = max(self.preview_canvas.winfo_width(), 50)
    pane_h = max(self.preview_canvas.winfo_height(), 50)
    return min(pane_w / self.current_pil.width, pane_h / self.current_pil.height)

  def render_preview(self, keep=None):
    """Redraw at the current zoom. keep = (fx, fy, view_x, view_y) to anchor."""
    if self.current_pil is None:
      return
    scale = self._fit_scale() * self.zoom
    width = max(1, int(self.current_pil.width * scale))
    height = max(1, int(self.current_pil.height * scale))
    if max(width, height) > 6000:          # never build an absurd bitmap
      shrink = 6000 / max(width, height)
      width, height = int(width * shrink), int(height * shrink)
    img = self.current_pil.resize((width, height), Image.Resampling.LANCZOS)
    self._preview_photo = ImageTk.PhotoImage(img)

    canvas = self.preview_canvas
    canvas.delete("all")
    pane_w = max(canvas.winfo_width(), 1)
    pane_h = max(canvas.winfo_height(), 1)
    ox = max(0, (pane_w - width) // 2)
    oy = max(0, (pane_h - height) // 2)
    canvas.create_image(ox, oy, anchor="nw", image=self._preview_photo)
    canvas.configure(scrollregion=(0, 0, max(pane_w, width), max(pane_h, height)))
    self._img_box = (ox, oy, width, height)
    self.zoom_label.config(text=f"{self.zoom * 100:.0f}%")
    if keep:
      self._scroll_to_fraction(*keep)

  def _fraction_at(self, view_x, view_y):
    """Where a point on screen sits inside the image, as 0..1 fractions."""
    ox, oy, width, height = self._img_box
    cx = self.preview_canvas.canvasx(view_x)
    cy = self.preview_canvas.canvasy(view_y)
    return ((cx - ox) / max(width, 1), (cy - oy) / max(height, 1))

  def _scroll_to_fraction(self, fx, fy, view_x, view_y):
    """Scroll so that image fraction (fx, fy) lands under (view_x, view_y)."""
    canvas = self.preview_canvas
    ox, oy, width, height = self._img_box
    pane_w = max(canvas.winfo_width(), 1)
    pane_h = max(canvas.winfo_height(), 1)
    scroll_w = max(pane_w, width)
    scroll_h = max(pane_h, height)
    x = (ox + fx * width - view_x) / scroll_w
    y = (oy + fy * height - view_y) / scroll_h
    canvas.xview_moveto(min(max(x, 0.0), 1.0))
    canvas.yview_moveto(min(max(y, 0.0), 1.0))

  def zoom_by(self, factor, view_x=None, view_y=None):
    """Multiply the zoom, keeping the point under the cursor in place."""
    if self.current_pil is None:
      return
    canvas = self.preview_canvas
    vx = canvas.winfo_width() / 2 if view_x is None else view_x
    vy = canvas.winfo_height() / 2 if view_y is None else view_y
    fx, fy = self._fraction_at(vx, vy)
    new_zoom = min(max(self.zoom * factor, self.zoom_min), self.zoom_max)
    if abs(new_zoom - self.zoom) < 1e-9:
      return
    self.zoom = new_zoom
    self.render_preview(keep=(fx, fy, vx, vy))

  def zoom_fit(self):
    """Back to fit-the-pane."""
    if self.current_pil is None:
      return
    self.zoom = 1.0
    self.render_preview()

  def _on_zoom_wheel(self, event):
    if self.current_pil is None:
      return "break"
    if getattr(event, "num", None) == 4:
      factor = 1.15
    elif getattr(event, "num", None) == 5:
      factor = 1 / 1.15
    else:
      factor = 1.15 if event.delta > 0 else 1 / 1.15
    self.zoom_by(factor, event.x, event.y)
    return "break"

  def _on_preview_wheel(self, event):
    """Plain wheel over the preview pans it, and does not scroll the thumbnails."""
    if self.current_pil is None:
      return "break"
    if getattr(event, "num", None) == 4:
      self.preview_canvas.yview_scroll(-2, "units")
    elif getattr(event, "num", None) == 5:
      self.preview_canvas.yview_scroll(2, "units")
    else:
      self.preview_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    return "break"

  def _on_canvas_resize(self, event):
    if self.current_pil is None:
      if self._message:                     # keep the placeholder centred
        self.show_message(self._message)
      return
    if self._resize_job is not None:
      self.after_cancel(self._resize_job)
    self._resize_job = self.after(80, self.render_preview)

  def _on_drag_start(self, event):
    self._drag = (event.x, event.y,
                  self.preview_canvas.xview()[0],
                  self.preview_canvas.yview()[0])
    self.preview_canvas.configure(cursor="fleur")

  def _on_drag_move(self, event):
    if not self._drag:
      return
    start_x, start_y, xview, yview = self._drag
    canvas = self.preview_canvas
    ox, oy, width, height = self._img_box
    scroll_w = max(canvas.winfo_width(), width, 1)
    scroll_h = max(canvas.winfo_height(), height, 1)
    canvas.xview_moveto(min(max(xview - (event.x - start_x) / scroll_w, 0.0), 1.0))
    canvas.yview_moveto(min(max(yview - (event.y - start_y) / scroll_h, 0.0), 1.0))

  def _on_drag_end(self, event):
    self._drag = None
    self.preview_canvas.configure(cursor="")


if __name__ == "__main__":
  app = ImageGalleryViewer()
  app.mainloop()
