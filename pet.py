import tkinter as tk
from PIL import Image, ImageTk
import random
import os

# ── CONFIG ──────────────────────────────────────────────────────────────────
SPRITE_FOLDER = "2"          # Change to "2","3","4","5","6" to pick a different pet
SCALE         = 3            # How big the pet appears (4 = 192x192 px per frame)
FPS           = 120          # Milliseconds between frames (~8 fps)
# ─────────────────────────────────────────────────────────────────────────────

ANIMATIONS = ["Idle", "Walk", "Attack", "Hurt", "Death"]

def load_animation(folder, name, scale):
    """Slice a horizontal sprite sheet into individual frames."""
    path = os.path.join(folder, f"{name}.png")
    sheet = Image.open(path).convert("RGBA")
    w, h = sheet.size
    frame_size = h  # each frame is h×h
    n_frames = w // frame_size
    frames = []
    for i in range(n_frames):
        frame = sheet.crop((i * frame_size, 0, (i + 1) * frame_size, frame_size))
        frame = frame.resize((frame_size * scale, frame_size * scale), Image.NEAREST)
        frames.append(ImageTk.PhotoImage(frame))
    return frames


class DesktopPet:
    def __init__(self, root, sprite_folder, scale, fps):
        self.root = root
        self.fps  = fps

        # Transparent, always-on-top, no border window
        root.overrideredirect(True)
        root.attributes("-transparentcolor", "black")
        root.attributes("-topmost", True)
        root.configure(bg="black")

        # Start in a corner of the screen
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        frame_px = 48 * scale
        self.x = sw - frame_px - 40
        self.y = sh - frame_px - 60
        root.geometry(f"+{self.x}+{self.y}")

        # Canvas (black = transparent)
        self.canvas = tk.Canvas(root, width=frame_px, height=frame_px,
                                bg="black", highlightthickness=0)
        self.canvas.pack()
        self.img_item = self.canvas.create_image(0, 0, anchor="nw")

        # Load all animations
        self.anims = {name: load_animation(sprite_folder, name, scale)
                      for name in ANIMATIONS}

        # State
        self.current_anim  = "Idle"
        self.frame_index   = 0
        self.walking       = False
        self.walk_dx       = 0
        self.walk_steps    = 0
        self.flipped       = False
        self.queued_anim   = None   # animation to play once, then resume idle

        # Drag support
        self._drag_x = 0
        self._drag_y = 0
        self.canvas.bind("<ButtonPress-1>",   self._drag_start)
        self.canvas.bind("<B1-Motion>",        self._drag_move)
        self.canvas.bind("<ButtonRelease-1>",  self._drag_end)
        self.canvas.bind("<ButtonPress-3>",    self._right_click)

        # Start loops
        self._animate()
        self._behaviour()

    # ── ANIMATION LOOP ───────────────────────────────────────────────────────

    def _animate(self):
        frames = self.anims[self.current_anim]
        frame  = frames[self.frame_index]

        # Flip horizontally when walking left
        if self.flipped:
            img = self.anims[self.current_anim]  # already PhotoImage list
            # Re-derive PIL frame for flipping
            raw_sheet = Image.open(
                os.path.join(SPRITE_FOLDER,
                             f"{self.current_anim}.png")).convert("RGBA")
            h = raw_sheet.size[1]
            raw_frame = raw_sheet.crop(
                (self.frame_index * h, 0, (self.frame_index + 1) * h, h))
            raw_frame = raw_frame.transpose(Image.FLIP_LEFT_RIGHT)
            raw_frame = raw_frame.resize(
                (h * SCALE, h * SCALE), Image.NEAREST)
            frame = ImageTk.PhotoImage(raw_frame)

        self.canvas.itemconfig(self.img_item, image=frame)
        self._keep = frame  # prevent GC

        self.frame_index += 1
        total = len(self.anims[self.current_anim])

        if self.frame_index >= total:
            self.frame_index = 0
            # One-shot animations: return to idle when done
            if self.queued_anim:
                self._set_anim(self.queued_anim)
                self.queued_anim = None

        # Move if walking
        if self.walking:
            self.x += self.walk_dx
            self.root.geometry(f"+{self.x}+{self.y}")
            self.walk_steps -= 1
            if self.walk_steps <= 0:
                self.walking = False
                self._set_anim("Idle")

        self.root.after(self.fps, self._animate)

    def _set_anim(self, name):
        if self.current_anim != name:
            self.current_anim = name
            self.frame_index  = 0

    # ── BEHAVIOUR LOOP (random actions) ──────────────────────────────────────

    def _behaviour(self):
        if not self.walking and not self.queued_anim:
            action = random.choices(
                ["idle", "walk_left", "walk_right", "attack"],
                weights=[50, 20, 20, 10])[0]

            if action == "walk_left":
                self.flipped    = True
                self.walk_dx    = -2
                self.walk_steps = random.randint(30, 80)
                self.walking    = True
                self._set_anim("Walk")

            elif action == "walk_right":
                self.flipped    = False
                self.walk_dx    = 2
                self.walk_steps = random.randint(30, 80)
                self.walking    = True
                self._set_anim("Walk")

            elif action == "attack":
                self._play_once("Attack")

            # else: just keep idling

        self.root.after(random.randint(2000, 5000), self._behaviour)

    def _play_once(self, anim):
        """Play an animation once, then go back to Idle."""
        self._set_anim(anim)
        self.queued_anim = "Idle"

    # ── DRAG ─────────────────────────────────────────────────────────────────

    def _drag_start(self, e):
        self._drag_x = e.x_root - self.x
        self._drag_y = e.y_root - self.y
        self._play_once("Hurt")

    def _drag_move(self, e):
        self.x = e.x_root - self._drag_x
        self.y = e.y_root - self._drag_y
        self.root.geometry(f"+{self.x}+{self.y}")

    def _drag_end(self, e):
        pass

    # ── RIGHT-CLICK MENU ──────────────────────────────────────────────────────

    def _right_click(self, e):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="👋 Pet it",    command=lambda: self._play_once("Attack"))
        menu.add_command(label="💀 Bye bye",   command=self._quit)
        menu.tk_popup(e.x_root, e.y_root)

    def _quit(self):
        self._play_once("Death")
        self.root.after(2000, self.root.destroy)


# ── MAIN ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    root = tk.Tk()
    pet  = DesktopPet(root, SPRITE_FOLDER, SCALE, FPS)
    root.mainloop()
