from pathlib import Path
import csv
import subprocess
import sys


class ConectorCPP:
    """Conector aislado para ejecutar el motor C++ mediante archivos CSV temporales."""

    def __init__(self) -> None:
        self.base_dir = Path(__file__).resolve().parent
        nombre_exe = "motor.exe" if sys.platform.startswith("win") else "motor"
        self.ruta_exe = self.base_dir / nombre_exe
        self.ruta_in = self.base_dir / "temp_in.csv"
        self.ruta_out = self.base_dir / "temp_out.csv"

    def _validar_y_convertir_matriz(self, submatriz_np) -> list[list]:
        if submatriz_np is None:
            raise ValueError("submatriz_np no puede estar vacía.")

        if hasattr(submatriz_np, "size"):
            if submatriz_np.size == 0:
                raise ValueError("submatriz_np no puede estar vacía.")
            datos = submatriz_np.tolist()
        else:
            datos = list(submatriz_np)

        if not datos:
            raise ValueError("submatriz_np no puede estar vacía.")

        if not isinstance(datos[0], (list, tuple)):
            return [datos]

        if all(len(fila) == 0 for fila in datos):
            raise ValueError("submatriz_np no puede estar vacía.")

        return [list(fila) for fila in datos]

    def _escribir_entrada(self, filas: list[list]) -> None:
        with self.ruta_in.open("w", newline="", encoding="utf-8") as archivo:
            escritor = csv.writer(archivo, lineterminator="\n")
            escritor.writerows(filas)

    def _leer_salida(self) -> dict:
        with self.ruta_out.open("r", newline="", encoding="utf-8") as archivo:
            filas = [fila for fila in csv.reader(archivo) if fila]

        claves_esperadas = [
            "ENERGIA_EQUIPO",
            "POTENCIA_INTERVALO",
            "ENERGIA_TOTAL",
            "COSTO_TOTAL",
        ]
        if len(filas) != 4 or [fila[0] for fila in filas] != claves_esperadas:
            raise ValueError(
                "Formato inválido en temp_out.csv: se esperaban las 4 líneas del contrato."
            )

        if len(filas[2]) < 2 or len(filas[3]) < 2:
            raise ValueError(
                "Formato inválido en temp_out.csv: faltan valores en ENERGIA_TOTAL o COSTO_TOTAL."
            )

        return {
            "energias_equipo": [float(v) for v in filas[0][1:] if v.strip() != ""],
            "potencias_intervalo": [float(v) for v in filas[1][1:] if v.strip() != ""],
            "energia_total": float(filas[2][1]),
            "costo_total": float(filas[3][1]),
        }

    def calcular(self, submatriz_np, delta_t, tarifa) -> dict:
        """Valida la matriz, ejecuta el binario C++ y retorna el resultado parseado."""
        filas = self._validar_y_convertir_matriz(submatriz_np)
        self._escribir_entrada(filas)

        result = subprocess.run(
            [
                str(self.ruta_exe),
                str(self.ruta_in),
                str(self.ruta_out),
                str(delta_t),
                str(tarifa),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr)

        return self._leer_salida()

