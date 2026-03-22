import csv
import os


class FileDatasource:
    """
    Джерело даних з файлів CSV
    """

    def __init__(self, data_file, gps_file):
        self.data_file = data_file
        self.gps_file = gps_file

    def load_accelerometer_data(self):
        """
        Читає акселерометр з data.csv
        формат: X,Y,Z
        """
        if not os.path.exists(self.data_file):
            print(f"Файл {self.data_file} не знайдено")
            return []

        data = []

        with open(self.data_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)

            for row in reader:
                try:
                    data.append({
                        "x": float(row["X"]),
                        "y": float(row["Y"]),
                        "z": float(row["Z"])
                    })
                except:
                    continue

        return data

    def load_gps_data(self):
        """
        Читає координати з gps.csv
        формат: lat,lon
        """
        if not os.path.exists(self.gps_file):
            print(f"Файл {self.gps_file} не знайдено")
            return []

        data = []

        with open(self.gps_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)

            for row in reader:
                try:
                    data.append({
                        "lat": float(row["lat"]),
                        "lon": float(row["lon"])
                    })
                except:
                    continue

        return data

    def combine_data(self):
        """
        Об'єднує GPS і акселерометр
        """
        accel = self.load_accelerometer_data()
        gps = self.load_gps_data()

        count = min(len(accel), len(gps))

        combined = []

        for i in range(count):
            combined.append({
                "lat": gps[i]["lat"],
                "lon": gps[i]["lon"],
                "x": accel[i]["x"],
                "y": accel[i]["y"],
                "z": accel[i]["z"]
            })

        print(f"GPS точок: {len(gps)}")
        print(f"Акселерометр точок: {len(accel)}")
        print(f"Використано: {count}")

        return combined
