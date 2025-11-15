import customtkinter as ctk
import torch
import mss
import cv2
import numpy as np
from pynput.mouse import Controller, Button
import time
import threading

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
        self.toggle_insta_step_button = ctk.CTkButton(self, text="Toggle Insta Step")
        self.toggle_insta_step_button.grid(row=14, column=0, padx=10, pady=5, sticky="ew")

        self.aimbot_status_label = ctk.CTkLabel(self, text="Aimbot in currently set to: True")
        self.aimbot_status_label.grid(row=15, column=0, padx=10, pady=5, sticky="ew")

        self.toggle_aim_button = ctk.CTkButton(self, text="Toggle Aim", command=self.toggle_aimbot)
        self.toggle_aim_button.grid(row=16, column=0, padx=10, pady=5, sticky="ew")

        self.quit_button = ctk.CTkButton(self, text="Quit", command=self.destroy)
        self.quit_button.grid(row=17, column=0, padx=10, pady=5, sticky="ew")

        self.show_hide_button = ctk.CTkButton(self, text="Show/Hide Rectangle")
        self.show_hide_button.grid(row=18, column=0, padx=10, pady=5, sticky="ew")

    def create_slider(self, text, row, from_, to):
        label = ctk.CTkLabel(self, text=text)
        label.grid(row=row, column=0, padx=10, pady=5, sticky="w")
        slider = ctk.CTkSlider(self, from_=from_, to=to)
        slider.grid(row=row + 1, column=0, padx=10, pady=5, sticky="ew")
        return slider

    def toggle_aimbot(self):
        self.aimbot.aimbot_enabled = not self.aimbot.aimbot_enabled
        status = "True" if self.aimbot.aimbot_enabled else "False"
        self.aimbot_status_label.configure(text=f"Aimbot in currently set to: {status}")


class Aimbot:
    def __init__(self, gui):
        self.gui = gui
        self.model = torch.hub.load('ultralytics/yolov5', 'yolov5s', pretrained=True)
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

                    results = self.model(img)

                    persons = results.pandas().xyxy[0]
                    persons = persons[persons['name'] == 'person']

                    if not persons.empty:
                        center_x = self.screen_width / 2
                        center_y = self.screen_height / 2

                        persons['distance_to_center'] = np.sqrt(
                            (((persons['xmin'] + persons['xmax']) / 2) - center_x)**2 +
                            (((persons['ymin'] + persons['ymax']) / 2) - center_y)**2
                        )

                        closest_person = persons.loc[persons['distance_to_center'].idxmin()]

                        target_x = (closest_person['xmin'] + closest_person['xmax']) / 2
                        target_y = (closest_person['ymin'] + closest_person['ymax']) / 2

                        fov = self.gui.fov_slider.get()
                        if abs(target_x - center_x) < fov and abs(target_y - center_y) < fov:
                            self.move_mouse(target_x, target_y)

                time.sleep(self.gui.delay_slider.get())

if __name__ == "__main__":
    app = AimbotGUI()
    aimbot_thread = threading.Thread(target=app.aimbot.run, daemon=True)
    aimbot_thread.start()
    app.mainloop()
