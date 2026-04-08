from t25_mini_controller import T25MiniController
import time

# Serial / USB
with T25MiniController.from_serial("COM5") as d:
    d.set_speed(1000)
    d.start()
    time.sleep(10)
    d.stop()