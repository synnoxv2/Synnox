import customtkinter as ctk
from ultralytics import YOLO
import torch
import mss
import cv2
import numpy as np
from pynput.mouse import Controller
import time
import threading
import tkinter as tk

class AimbotGUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Aimbot/Aim-Assist")
        self.geometry("300x500")

        self.grid_columnconfigure(0, weight=1)

        self.aimbot = Aimbot(self)

        # Title
        self.title_label = ctk.CTkLabel(self, text="Opula Aim Dessist", font=ctk.CTkFont(size=20, weight="bold"))
        self.title_label.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

        # Sliders
        self.offset_x_slider = self.create_slider("Offset CenterX Manually", 1, -50, 50)
        self.offset_y_slider = self.create_slider("Offset CenterY Manually", 3, -50, 50)
        self.sensitivity_slider = self.create_slider("Ingame Sensitivity", 5, 0.1, 2.0)
        self.delay_slider = self.create_slider("Delay after movement", 7, 0.001, 0.1)
        self.coeff_x_slider = self.create_slider("Movement Scalar CoefficientX", 9, 0.1, 2.0)
        self.coeff_y_slider = self.create_slider("Movement Scalar CoefficientY", 11, 0.1, 2.0)
        self.fov_slider = self.create_slider("Fov", 13, 10, 100)

        # Set default values
        self.offset_x_slider.set(0)
        self.offset_y_slider.set(0)
        self.sensitivity_slider.set(1.0)
        self.delay_slider.set(0.007)
        self.coeff_x_slider.set(0.8)
        self.coeff_y_slider.set(0.65)
        self.fov_slider.set(60)

        # Buttons
        self.aimbot_status_label = ctk.CTkLabel(self, text="Aimbot is currently set to: True")
        self.aimbot_status_label.grid(row=14, column=0, padx=10, pady=5, sticky="ew")

        self.toggle_aim_button = ctk.CTkButton(self, text="Toggle Aim", command=self.toggle_aimbot)
        self.toggle_aim_button.grid(row=16, column=0, padx=10, pady=5, sticky="ew")

        self.quit_button = ctk.CTkButton(self, text="Quit", command=self.destroy)
        self.quit_button.grid(row=17, column=0, padx=10, pady=5, sticky="ew")

        self.show_hide_button = ctk.CTkButton(self, text="Show/Hide Rectangle", command=self.toggle_fov_overlay)
        self.show_hide_button.grid(row=18, column=0, padx=10, pady=5, sticky="ew")

        self.overlay = FovOverlay(self)
        self.overlay.withdraw()

    def create_slider(self, text, row, from_, to):
        label = ctk.CTkLabel(self, text=text)
        label.grid(row=row, column=0, padx=10, pady=5, sticky="w")
        slider = ctk.CTkSlider(self, from_=from_, to=to)
        slider.grid(row=row + 1, column=0, padx=10, pady=5, sticky="ew")
        return slider

    def toggle_aimbot(self):
        self.aimbot.aimbot_enabled = not self.aimbot.aimbot_enabled
        status = "True" if self.aimbot.aimbot_enabled else "False"
        self.aimbot_status_label.configure(text=f"Aimbot is currently set to: {status}")

    def toggle_fov_overlay(self):
        if self.overlay.winfo_viewable():
            self.overlay.withdraw()
        else:
            self.overlay.deiconify()


class Aimbot:
    def __init__(self, gui):
        self.gui = gui
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = YOLO('yolov8n.pt')
        self.model.to(self.device)
        self.mouse = Controller()
        self.screen_width = 1920
        self.screen_height = 1080
        self.aimbot_enabled = True

    def move_mouse(self, target_x, target_y):
        coeff_x = self.gui.coeff_x_slider.get()
        coeff_y = self.gui.coeff_y_slider.get()

        move_x = (target_x - self.screen_width / 2) * coeff_x
        move_y = (target_y - self.screen_height / 2) * coeff_y

        self.mouse.move(move_x, move_y)

    def run(self):
        with mss.mss() as sct:
            monitor = {"top": 0, "left": 0, "width": self.screen_width, "height": self.screen_height}

            while True:
                if self.aimbot_enabled:
                    img = np.array(sct.grab(monitor))
                    img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

                    results = self.model(img, stream=True)

                    closest_person = None
                    min_distance = float('inf')

                    for r in results:
                        boxes = r.boxes
                        for box in boxes:
                            cls = int(box.cls[0])
                            if cls == 0:
                                x1, y1, x2, y2 = box.xyxy[0]
                                x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)

                                center_x = self.screen_width / 2
                                center_y = self.screen_height / 2

                                target_x = (x1 + x2) / 2
                                target_y = (y1 + y2) / 2

                                fov = self.gui.fov_slider.get()
                                if abs(target_x - center_x) < fov and abs(target_y - center_y) < fov:
                                    distance_to_center = np.sqrt((target_x - center_x)**2 + (target_y - center_y)**2)
                                    if distance_to_center < min_distance:
                                        min_distance = distance_to_center
                                        closest_person = (target_x, target_y)

                    if closest_person:
                        self.move_mouse(closest_person[0], closest_person[1])

                time.sleep(self.gui.delay_slider.get())

class FovOverlay(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.overrideredirect(True)
        self.geometry(f"{self.master.winfo_screenwidth()}x{self.master.winfo_screenheight()}+0+0")
        self.lift()
        self.wm_attributes("-topmost", True)
        self.wm_attributes("-disabled", True)
        self.wm_attributes("-transparentcolor", "white")

        self.canvas = tk.Canvas(self, bg='white', highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.update_fov_box()

    def update_fov_box(self):
        if self.winfo_viewable():
            fov_size = self.master.fov_slider.get()
            center_x = self.master.winfo_screenwidth() / 2
            center_y = self.master.winfo_screenheight() / 2

            self.canvas.delete("fov_box")
            self.canvas.create_rectangle(
                center_x - fov_size,
                center_y - fov_size,
                center_x + fov_size,
                center_y + fov_size,
                outline='red',
                width=2,
                tags="fov_box"
            )
        self.master.after(100, self.update_fov_box)

if __name__ == "__main__":
    app = AimbotGUI()
    aimbot_thread = threading.Thread(target=app.aimbot.run, daemon=True)
    aimbot_thread.start()
    app.mainloop()
