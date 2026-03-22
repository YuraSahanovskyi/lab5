import csv
import os
from statistics import mean

from kivy.app import App
from kivy.clock import Clock
from kivy_garden.mapview import MapMarker, MapView

from lineMapLayer import LineMapLayer
from fileDatasource import FileDatasource
from storeDatasource import StoreDatasource


class MapViewApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.base_dir = os.path.dirname(os.path.abspath(__file__))

        self.data_file = os.path.join(self.base_dir, "data.csv")
        self.gps_file = os.path.join(self.base_dir, "gps.csv")
        self.images_dir = os.path.join(self.base_dir, "images")

        self.car_icon = os.path.join(self.images_dir, "car.png")
        self.pothole_icon = os.path.join(self.images_dir, "pothole.png")
        self.bump_icon = os.path.join(self.images_dir, "bump.png")

        # Дані
        self.datasource = None
        self.accelerometer_data = []
        self.gps_data = []
        self.points = []

        self.current_index = 0

        # Елементи карти
        self.mapview = None
        self.car_marker = None
        self.route_layer = None

        # Аналіз дороги
        self.z_window = []
        self.window_size = 25
        self.cooldown_frames = 10
        self.event_cooldown = 0

        # Базове "спокійне" значення z
        self.z_baseline = 16667

        # Пороги визначення подій
        self.bump_threshold = 900
        self.pothole_threshold = 900

        # Швидкість відтворення
        self.update_interval = 0.2

    def build(self):
        """
        Ініціалізує мапу MapView(zoom, lat, lon)
        :return: мапу
        """
        self.mapview = MapView(zoom=16, lat=50.4501, lon=30.5234)
        return self.mapview

    def on_start(self):
        """
        Встановлює необхідні маркери, викликає функцію для оновлення мапи
        """
        # File datasource
        self.datasource = FileDatasource(
            data_file=os.path.join(self.base_dir, "data.csv"),
            gps_file=os.path.join(self.base_dir, "gps.csv")
        )

        self.points = self.datasource.combine_data()

        if not self.points:
            print("Немає даних")
            return

        first_point = self.points[0]

        self.mapview.center_on(first_point["lat"], first_point["lon"])
        self.mapview.zoom = 17

        self.route_layer = LineMapLayer(coordinates=[], color=[0, 0, 1, 1], width=3)
        self.mapview.add_layer(self.route_layer, mode="scatter")

        self.car_marker = MapMarker(
            lat=first_point["lat"],
            lon=first_point["lon"],
            source=self.car_icon
        )

        self.mapview.add_marker(self.car_marker)

        self.route_layer.add_point([first_point["lat"], first_point["lon"]])

        Clock.schedule_interval(self.update, self.update_interval)

    @staticmethod
    def load_accelerometer_data(filepath):
        """
        Читає data.csv формату X,Y,Z
        """
        if not os.path.exists(filepath):
            print(f"Файл {filepath} не знайдено")
            return []

        points = []

        with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    x = float(row["X"])
                    y = float(row["Y"])
                    z = float(row["Z"])
                    points.append({"x": x, "y": y, "z": z})
                except (KeyError, ValueError):
                    continue

        return points

    def load_gps_data(self, filepath):
        """
        Читає gps.csv формату lat,lon
        """
        if not os.path.exists(filepath):
            print(f"Файл {filepath} не знайдено")
            return []

        points = []

        with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    lat = float(row["lat"])
                    lon = float(row["lon"])
                    points.append({"lat": lat, "lon": lon})
                except (KeyError, ValueError):
                    continue

        return points

    def combine_data(self, gps_points, accel_points):
        """
        Об'єднує GPS та акселерометричні дані.
        Якщо довжини різні, використовується мінімальна довжина.
        """
        count = min(len(gps_points), len(accel_points))
        combined = []

        for i in range(count):
            combined.append({
                "lat": gps_points[i]["lat"],
                "lon": gps_points[i]["lon"],
                "x": accel_points[i]["x"],
                "y": accel_points[i]["y"],
                "z": accel_points[i]["z"],
            })

        print(f"Завантажено GPS точок: {len(gps_points)}")
        print(f"Завантажено акселерометричних точок: {len(accel_points)}")
        print(f"Використано спільних точок: {count}")

        return combined

    def update(self, dt):
        """
        Викликається регулярно для оновлення мапи
        """
        if self.current_index >= len(self.points):
            print("Відтворення завершено")
            return False

        point = self.points[self.current_index]

        self.update_car_marker(point)
        self.route_layer.add_point([point["lat"], point["lon"]])
        self.check_road_quality(point)

        self.current_index += 1

    def check_road_quality(self, point):
        """
        Аналізує дані акселерометра для подальшого визначення
        та відображення ям та лежачих поліцейських
        """
        z = point["z"]
        self.z_window.append(z)

        if len(self.z_window) > self.window_size:
            self.z_window.pop(0)

        if len(self.z_window) < self.window_size:
            return

        if self.event_cooldown > 0:
            self.event_cooldown -= 1
            return

        avg_z = mean(self.z_window)
        delta_local = z - avg_z
        delta_baseline = z - self.z_baseline

        if delta_local > self.bump_threshold and delta_baseline > 700:
            self.set_bump_marker(point)
            self.event_cooldown = self.cooldown_frames
            return

        if delta_local < -self.pothole_threshold and delta_baseline < -700:
            self.set_pothole_marker(point)
            self.event_cooldown = self.cooldown_frames

    def update_car_marker(self, point):
        """
        Оновлює відображення маркера машини на мапі
        :param point: GPS координати
        """
        self.car_marker.lat = point["lat"]
        self.car_marker.lon = point["lon"]
        self.mapview.center_on(point["lat"], point["lon"])

    def set_pothole_marker(self, point):
        """
        Встановлює маркер для ями
        :param point: GPS координати
        """
        marker = MapMarker(
            lat=point["lat"],
            lon=point["lon"],
            source=self.pothole_icon
        )
        self.mapview.add_marker(marker)

    def set_bump_marker(self, point):
        """
        Встановлює маркер для лежачого поліцейського
        :param point: GPS координати
        """
        marker = MapMarker(
            lat=point["lat"],
            lon=point["lon"],
            source=self.bump_icon
        )
        self.mapview.add_marker(marker)


if __name__ == "__main__":
    MapViewApp().run()
