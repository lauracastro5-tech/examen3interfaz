# Análisis Energético - Interfaz Python + Motor C++

Aplicación de escritorio en Python para analizar matrices de potencia eléctrica (en vatios, W), filtrar intervalos y equipos con NumPy, delegar los cálculos energéticos y de costos a un binario compilado en C++ y visualizar los resultados con tablas, gráficas y comparación entre selecciones.

---

## Estructura del Proyecto

| Archivo / Carpeta | Descripción |
| :--- | :--- |
| `main.py` | Punto de entrada que inicializa `Tk`, `GestorDatos`, `ConectorCPP` e `InterfazApp`. |
| `interfaz.py` | Interfaz gráfica (`InterfazApp`) construida con widgets `ttk`, tema `sv_ttk` (oscuro/claro) y gráfica de Matplotlib incrustada. |
| `gestor_datos.py` | Módulo de carga, validación y selección de submatrices (`GestorDatos`) usando NumPy (listas explícitas, corte `inicio:fin:paso` y máscara por umbral). |
| `conector_cpp.py` | Puente aislado (`ConectorCPP`) que serializa la submatriz en `temp_in.csv`, ejecuta `motor.exe` (o `motor` en Linux/macOS) y parsea `temp_out.csv`. |
| `motor.cpp` | Motor de cálculo en C++17; valida entradas y calcula potencia por intervalo, energía por equipo, energía total y costo total. |
| `motor.exe` | Ejecutable compilado de `motor.cpp` para Windows. |
| `test_verificacion.py` | Script de pruebas automatizadas de extremo a extremo (`GestorDatos` + `ConectorCPP` + `motor.exe`). |
| `datos_prueba/` | Conjunto de archivos CSV válidos e inválidos para las pruebas de verificación. |
| `requirements.txt` | Dependencias de Python (`numpy`, `matplotlib`, `sv-ttk`, `ziglang`). |

---

## Requisitos e Instalación

### 1. Crear y activar el entorno virtual (Windows / PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Instalar dependencias

```powershell
.\venv\Scripts\pip.exe install -r requirements.txt
```

### 3. Compilar el motor C++ (`motor.cpp`)

Usando el compilador incluido con `ziglang` dentro del entorno virtual:

```powershell
.\venv\Scripts\python.exe -m ziglang c++ -std=c++17 motor.cpp -o motor.exe
```

> En Linux/macOS, compilar el ejecutable con nombre `motor` (`-o motor`) en la raíz del proyecto.

---

## Ejecución de la Aplicación

```powershell
.\venv\Scripts\python.exe main.py
```

### Funcionalidades principales

1. **Carga de CSV:** selecciona un archivo con encabezados de equipos en la primera fila y potencias numéricas finitas `>= 0`. Muestra la leyenda de índices (`[0] Equipo A | ...`) y el total de intervalos.
2. **Parámetros y Filtros:** permite definir `delta_t` (h) y `tarifa` (COP/kWh), y elegir entre tres modos de selección:
   - **Listas explícitas** de filas y columnas.
   - **Corte (`inicio:fin:paso`)** sobre filas + columnas.
   - **Máscara booleana por umbral (W)** sobre filas + columnas.
3. **Cálculo en C++:** envía la submatriz filtrada a `motor.exe` y muestra `E_j` por equipo (kWh), `E_total` (kWh) y `Costo` (COP). Cualquier error de validación o ejecución se reporta mediante `messagebox.showerror`.
4. **Visualización:** tabla `ttk.Treeview` con scrollbars e índices reales por fila/equipo, además de gráfica de **Potencia Total por Intervalo (W)** adaptada al tema oscuro o claro.
5. **Comparador A/B:** guarda dos configuraciones como **Selección A** y **Selección B** para comparar filas, equipos, energía total y costo.
6. **Exportación:** guarda un reporte CSV dentro de la carpeta del proyecto con parámetros, submatriz, resultados de C++ y comparación A/B.

---

## Contrato del Motor C++

`ConectorCPP` invoca el binario con cuatro argumentos:

```text
motor.exe <ruta_entrada_csv> <ruta_salida_csv> <delta_t> <tarifa>
```

El archivo de salida (`temp_out.csv`) respeta exactamente estas cuatro líneas:

```csv
ENERGIA_EQUIPO,<v0>,<v1>,...
POTENCIA_INTERVALO,<p0>,<p1>,...
ENERGIA_TOTAL,<E_total>
COSTO_TOTAL,<Costo>
```

---

## Pruebas de Verificación

Para validar la integración completa (`GestorDatos` + `ConectorCPP` + `motor.exe`) y el manejo de errores con los archivos de `datos_prueba/`:

```powershell
.\venv\Scripts\python.exe test_verificacion.py
```

El script verifica:
- Matriz completa (`caso_obligatorio.csv`, `dt=1.0`, `tarifa=800.0`).
- Selección por listas, corte `0:4:2`, máscara por umbral `>= 350 W` y selección de un solo dato.
- Lanzamiento de excepciones controladas para selecciones vacías y archivos inválidos (`tabla_vacia.csv`, `no_rectangular.csv`, `valores_texto.csv`, `potencia_negativa.csv`).


---

## Instalación y ejecución en Linux (Ubuntu/Debian/Mint)

Probado en Linux Mint (Ubuntu 22.04) con Python 3.10+ y g++ 11.

### 1. Dependencias del sistema
```bash
sudo apt install python3-tk python3-venv python3-pip build-essential
```

### 2. Entorno virtual y librerías
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Compilar el motor C++
En Linux el conector busca un ejecutable llamado `motor` (sin `.exe`) en la raíz del proyecto:
```bash
g++ -O2 -std=c++17 -o motor motor.cpp
```

### 4. Ejecutar
```bash
python main.py
```

### 5. Pruebas automáticas
```bash
python test_verificacion.py
```
