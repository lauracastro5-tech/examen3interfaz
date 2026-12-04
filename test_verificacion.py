"""Script de verificación integral para GestorDatos + ConectorCPP + motor.exe."""

import math
from pathlib import Path

from conector_cpp import ConectorCPP
from gestor_datos import GestorDatos


def generar_datos_prueba(carpeta_datos: Path) -> None:
    """Crea la carpeta datos_prueba/ y todos los archivos CSV de prueba."""
    carpeta_datos.mkdir(parents=True, exist_ok=True)

    archivos = {
        "caso_obligatorio.csv": (
            "Equipo A,Equipo B,Equipo C\n"
            "100,200,0\n"
            "200,100,50\n"
            "0,300,100\n"
            "100,0,50\n"
        ),
        "tabla_vacia.csv": "",
        "no_rectangular.csv": (
            "Equipo A,Equipo B,Equipo C\n"
            "100,200,0\n"
            "200,100\n"
        ),
        "valores_texto.csv": (
            "Equipo A,Equipo B,Equipo C\n"
            "100,abc,0\n"
            "200,100,50\n"
        ),
        "potencia_negativa.csv": (
            "Equipo A,Equipo B,Equipo C\n"
            "100,-50,0\n"
            "200,100,50\n"
        ),
    }

    for nombre, contenido in archivos.items():
        (carpeta_datos / nombre).write_text(contenido, encoding="utf-8")


def _assert_cerca(actual: float, esperado: float, etiqueta: str) -> None:
    assert math.isclose(actual, esperado, rel_tol=1e-9, abs_tol=1e-9), (
        f"{etiqueta}: esperado {esperado}, obtenido {actual}"
    )


def _assert_excepcion(fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
    except (ValueError, RuntimeError, FileNotFoundError):
        return
    raise AssertionError(f"Se esperaba una excepción controlada en {fn.__name__}.")


def ejecutar_pruebas() -> None:
    """Ejecuta la batería de verificación de extremo a extremo con C++."""
    base_dir = Path(__file__).resolve().parent
    carpeta_datos = base_dir / "datos_prueba"
    generar_datos_prueba(carpeta_datos)

    gestor = GestorDatos()
    conector = ConectorCPP()

    if not conector.ruta_exe.is_file():
        raise FileNotFoundError(
            f"No se encontró el ejecutable C++ requerido en: {conector.ruta_exe}"
        )

    gestor.cargar_csv(carpeta_datos / "caso_obligatorio.csv")
    dt = 1.0
    tarifa = 800.0

    # 1. Matriz completa (dt=1, c=800)
    sub_full, filas_full, cols_full = gestor.seleccionar_corte(0, 4, 1, [0, 1, 2])
    assert filas_full == [0, 1, 2, 3]
    assert cols_full == [0, 1, 2]
    res_full = conector.calcular(sub_full, dt, tarifa)
    _assert_cerca(res_full["energias_equipo"][0], 0.4, "E_A")
    _assert_cerca(res_full["energias_equipo"][1], 0.6, "E_B")
    _assert_cerca(res_full["energias_equipo"][2], 0.2, "E_C")
    _assert_cerca(res_full["energia_total"], 1.2, "E_total matriz completa")
    _assert_cerca(res_full["costo_total"], 960.0, "Costo matriz completa")

    # 2. Listas filas [0, 2] y cols [0, 2]
    sub_listas, filas_listas, cols_listas = gestor.seleccionar_listas([0, 2], [0, 2])
    assert filas_listas == [0, 2]
    assert cols_listas == [0, 2]
    res_listas = conector.calcular(sub_listas, dt, tarifa)
    _assert_cerca(res_listas["energia_total"], 0.2, "E_total listas [0, 2] x [0, 2]")
    _assert_cerca(res_listas["costo_total"], 160.0, "Costo listas [0, 2] x [0, 2]")

    # 3. Corte [0:4:2]
    sub_corte, filas_corte, _ = gestor.seleccionar_corte(0, 4, 2, [0, 1, 2])
    assert filas_corte == [0, 2], f"Corte esperado [0, 2], obtenido {filas_corte}"
    res_corte = conector.calcular(sub_corte, dt, tarifa)
    _assert_cerca(res_corte["energia_total"], 0.7, "E_total corte [0:4:2]")

    # 4. Máscara >= 350 W
    sub_masc, filas_masc, _ = gestor.seleccionar_mascara(350, [0, 1, 2])
    assert filas_masc == [1, 2], f"Máscara esperada [1, 2], obtenida {filas_masc}"
    res_masc = conector.calcular(sub_masc, dt, tarifa)
    _assert_cerca(res_masc["energia_total"], 0.75, "E_total máscara >= 350 W")
    _assert_cerca(res_masc["costo_total"], 600.0, "Costo máscara >= 350 W")

    # 5. Un solo dato (fila [0], col [0])
    sub_uno, filas_uno, cols_uno = gestor.seleccionar_listas([0], [0])
    assert filas_uno == [0] and cols_uno == [0]
    res_uno = conector.calcular(sub_uno, dt, tarifa)
    _assert_cerca(res_uno["energia_total"], 0.1, "E_total un solo dato")
    _assert_cerca(res_uno["costo_total"], 80.0, "Costo un solo dato")

    # 6. Selección vacía y archivos inválidos -> excepciones controladas
    _assert_excepcion(gestor.seleccionar_listas, [], [0])
    _assert_excepcion(gestor.seleccionar_listas, [0], [])
    _assert_excepcion(gestor.seleccionar_mascara, 999999, [0, 1, 2])
    _assert_excepcion(conector.calcular, [], dt, tarifa)

    for archivo_invalido in (
        "tabla_vacia.csv",
        "no_rectangular.csv",
        "valores_texto.csv",
        "potencia_negativa.csv",
    ):
        gestor_tmp = GestorDatos()
        _assert_excepcion(gestor_tmp.cargar_csv, carpeta_datos / archivo_invalido)

    print("TODAS LAS PRUEBAS DE VERIFICACIÓN PASARON CORRECTAMENTE.")


if __name__ == "__main__":
    ejecutar_pruebas()

