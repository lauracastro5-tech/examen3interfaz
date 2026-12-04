"""Módulo de gestión y selección de datos de consumo eléctrico mediante NumPy."""

import csv
from pathlib import Path
import numpy as np


class GestorDatos:
    """Gestiona la carga, validación y subselección de matrices de potencia (en W)."""

    def __init__(self):
        self.matriz = None
        self.nombres_equipos = []

    def cargar_csv(self, ruta):
        """Carga y valida un archivo CSV de potencias eléctricas.

        La primera fila debe contener los nombres de los equipos y las filas
        siguientes deben contener únicamente potencias numéricas finitas >= 0.
        """
        ruta_archivo = Path(ruta)
        if not ruta_archivo.is_file():
            raise FileNotFoundError(
                f"No se encontró el archivo CSV especificado: {ruta_archivo}"
            )

        with ruta_archivo.open("r", encoding="utf-8-sig", newline="") as archivo:
            lector = csv.reader(archivo)
            filas_crudas = list(lector)

        if not filas_crudas:
            raise ValueError("El archivo CSV está vacío.")

        encabezado = [col.strip() for col in filas_crudas[0]]
        if not encabezado or any(nombre == "" for nombre in encabezado):
            raise ValueError(
                "La primera fila debe contener nombres válidos para todos los equipos."
            )

        filas_datos = filas_crudas[1:]
        if not filas_datos:
            raise ValueError(
                "El archivo CSV solo contiene encabezados y no tiene filas de datos."
            )

        num_columnas = len(encabezado)
        datos_numericos = []

        for idx_fila, fila in enumerate(filas_datos, start=2):
            if len(fila) != num_columnas:
                raise ValueError(
                    f"El CSV no es rectangular: la fila {idx_fila} tiene "
                    f"{len(fila)} columnas y se esperaban {num_columnas}."
                )

            valores_fila = []
            for idx_col, celda in enumerate(fila, start=1):
                texto = celda.strip()
                if texto == "":
                    raise ValueError(
                        f"Celda vacía en la fila {idx_fila}, columna {idx_col}."
                    )
                try:
                    valor = float(texto)
                except ValueError as exc:
                    raise ValueError(
                        f"Valor no numérico en la fila {idx_fila}, columna {idx_col}: '{celda}'."
                    ) from exc

                if not np.isfinite(valor):
                    raise ValueError(
                        f"Valor no finito (NaN/Inf) en la fila {idx_fila}, columna {idx_col}: '{celda}'."
                    )
                if valor < 0.0:
                    raise ValueError(
                        f"Potencia negativa ({valor}) en la fila {idx_fila}, columna {idx_col}. "
                        "Todos los valores deben ser >= 0."
                    )

                valores_fila.append(valor)

            datos_numericos.append(valores_fila)

        self.nombres_equipos = encabezado
        self.matriz = np.array(datos_numericos, dtype=float)

    def _validar_datos_cargados(self):
        """Verifica que exista una matriz 2D válida cargada antes de indexar."""
        if self.matriz is None or self.matriz.size == 0:
            raise ValueError(
                "No hay datos cargados. Ejecute primero cargar_csv(ruta)."
            )

    @staticmethod
    def _validar_indices_enteros(indices, limite_superior, nombre_eje):
        """Valida una lista o secuencia no vacía de índices enteros dentro de [0, limite_superior)."""
        if isinstance(indices, (str, bytes)):
            raise ValueError(
                f"La selección de {nombre_eje} debe ser una secuencia de índices enteros."
            )

        try:
            lista_indices = list(indices)
        except TypeError as exc:
            raise ValueError(
                f"La selección de {nombre_eje} debe ser iterable."
            ) from exc

        if not lista_indices:
            raise ValueError(
                f"Selección vacía: debe indicar al menos un índice para {nombre_eje}."
            )

        indices_validados = []
        for idx in lista_indices:
            if isinstance(idx, bool) or not isinstance(idx, (int, np.integer)):
                raise ValueError(
                    f"Índice inválido en {nombre_eje}: {idx!r}. Debe ser entero."
                )
            idx_int = int(idx)
            if idx_int < 0 or idx_int >= limite_superior:
                raise ValueError(
                    f"Índice fuera de rango en {nombre_eje}: {idx_int}. "
                    f"Rango permitido: 0 a {limite_superior - 1}."
                )
            indices_validados.append(idx_int)

        return indices_validados

    def obtener_mapeo_indices(self):
        """Devuelve la relación de equipos indexados desde 0 y el rango de filas (0 a N-1)."""
        self._validar_datos_cargados()
        mapeo_equipos = " | ".join(
            f"[{idx}] {nombre}" for idx, nombre in enumerate(self.nombres_equipos)
        )
        num_filas = self.matriz.shape[0]
        return f"{mapeo_equipos} | Rango de filas: 0 a {num_filas - 1}"

    def seleccionar_listas(self, filas, columnas):
        """Extrae una submatriz usando listas explícitas de índices con np.ix_.

        Utiliza indexación avanzada en malla abierta mediante ``np.ix_(filas, columnas)``,
        lo que construye el producto cartesiano de ambos conjuntos de índices conservando
        el orden exacto indicado por el usuario para filas y columnas.
        """
        self._validar_datos_cargados()
        num_filas, num_cols = self.matriz.shape

        filas_reales = self._validar_indices_enteros(filas, num_filas, "filas")
        cols_reales = self._validar_indices_enteros(columnas, num_cols, "columnas")

        # np.ix_ genera arreglos de índices ortogonales (Nx1 y 1xM) para extraer
        # exactamente la intersección rectangular en el orden solicitado.
        submatriz_np = self.matriz[np.ix_(filas_reales, cols_reales)]
        return submatriz_np, filas_reales, cols_reales

    def seleccionar_corte(self, inicio, fin, paso, columnas):
        """Extrae una submatriz aplicando slicing sobre las filas y selección de columnas.

        Valida 0 <= inicio < fin <= num_filas y paso >= 1, y aplica
        ``self.matriz[inicio:fin:paso, cols_reales]`` combinando un slice regular en el
        eje 0 con indexación por lista entera en el eje 1.
        """
        self._validar_datos_cargados()
        num_filas, num_cols = self.matriz.shape

        for nombre_param, valor in (("inicio", inicio), ("fin", fin), ("paso", paso)):
            if isinstance(valor, bool) or not isinstance(valor, (int, np.integer)):
                raise ValueError(
                    f"El parámetro '{nombre_param}' debe ser un número entero."
                )

        inicio_int = int(inicio)
        fin_int = int(fin)
        paso_int = int(paso)

        if paso_int < 1:
            raise ValueError(f"El paso debe ser >= 1. Recibido: {paso_int}.")
        if not (0 <= inicio_int < fin_int <= num_filas):
            raise ValueError(
                f"Límites de corte inválidos ({inicio_int}:{fin_int}). "
                f"Se requiere 0 <= inicio < fin <= {num_filas}."
            )

        cols_reales = self._validar_indices_enteros(columnas, num_cols, "columnas")
        filas_reales = list(range(inicio_int, fin_int, paso_int))
        if not filas_reales:
            raise ValueError("La selección de corte produjo un conjunto vacío de filas.")

        # Slicing [inicio:fin:paso] en filas combinado con lista de columnas en eje 1.
        submatriz_np = self.matriz[inicio_int:fin_int:paso_int, cols_reales]
        return submatriz_np, filas_reales, cols_reales

    def seleccionar_mascara(self, umbral_w, columnas):
        """Filtra filas cuya potencia total original supera o iguala un umbral en W.

        Primero calcula la potencia total por fila sobre la MATRIZ ORIGINAL mediante
        ``self.matriz.sum(axis=1)``, construye la máscara booleana
        ``potencias_fila >= umbral_w`` para filtrar las filas válidas y después
        selecciona únicamente las columnas elegidas.
        """
        self._validar_datos_cargados()
        num_cols = self.matriz.shape[1]

        if isinstance(umbral_w, bool) or not isinstance(umbral_w, (int, float, np.number)):
            raise ValueError("El umbral en vatios debe ser un valor numérico.")
        umbral_float = float(umbral_w)
        if not np.isfinite(umbral_float):
            raise ValueError("El umbral en vatios debe ser un número finito.")

        cols_reales = self._validar_indices_enteros(columnas, num_cols, "columnas")

        # Suma horizontal por intervalo (axis=1) sobre toda la matriz original.
        potencias_fila = self.matriz.sum(axis=1)
        mascara = potencias_fila >= umbral_float

        filas_reales = [int(i) for i in np.flatnonzero(mascara)]
        if not filas_reales:
            raise ValueError(
                f"Selección vacía: ninguna fila alcanza el umbral de {umbral_float} W."
            )

        # Filtrado booleano de filas primero, y selección de columnas después
        # para garantizar siempre una submatriz 2D sin conflictos de broadcasting.
        filas_filtradas = self.matriz[mascara]
        submatriz_np = filas_filtradas[:, cols_reales]
        return submatriz_np, filas_reales, cols_reales
