from pathlib import Path
import csv
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import sv_ttk

from conector_cpp import ConectorCPP
from gestor_datos import GestorDatos


class InterfazApp:
    """Interfaz gráfica ttk + sv_ttk conectada a GestorDatos y ConectorCPP."""

    def __init__(
        self,
        root: tk.Tk,
        gestor: GestorDatos | None = None,
        conector: ConectorCPP | None = None,
    ) -> None:
        self.root = root
        self.root.title("Análisis Energético - Motor C++")
        self.root.geometry("1220x820")
        self.root.minsize(980, 680)

        self.base_dir = Path(__file__).resolve().parent
        self.gestor = gestor if gestor is not None else GestorDatos()
        self.conector = conector if conector is not None else ConectorCPP()

        self.tema_actual = "dark"
        sv_ttk.set_theme(self.tema_actual)

        self.equipos: list[str] = []
        self.total_intervalos: int = 0
        self.ultimo_estado: dict | None = None
        self.selecciones: dict[str, dict | None] = {"A": None, "B": None}

        self._inicializar_variables()
        self._construir_interfaz()
        self._actualizar_estilo_grafica()

    def _inicializar_variables(self) -> None:
        self.var_archivo = tk.StringVar(value="Ningún archivo cargado")
        self.var_leyenda = tk.StringVar(value="Equipos: (sin datos)")
        self.var_intervalos = tk.StringVar(value="Intervalos totales: 0")

        self.var_delta_t = tk.StringVar(value="1.0")
        self.var_tarifa = tk.StringVar(value="850.0")

        # (a) Listas explícitas
        self.var_filas_lista = tk.StringVar(value="0, 1, 2")
        self.var_cols_lista = tk.StringVar(value="0, 1")

        # (b) Corte inicio:fin:paso + columnas
        self.var_corte_inicio = tk.StringVar(value="0")
        self.var_corte_fin = tk.StringVar(value="5")
        self.var_corte_paso = tk.StringVar(value="1")
        self.var_cols_corte = tk.StringVar(value="0, 1")

        # (c) Máscara booleana por umbral W + columnas
        self.var_umbral = tk.StringVar(value="100.0")
        self.var_operador = tk.StringVar(value=">=")
        self.var_cols_umbral = tk.StringVar(value="0, 1")

        # Resultados C++
        self.var_energia_total = tk.StringVar(value="Energía total: -- kWh")
        self.var_costo_total = tk.StringVar(value="Costo total: -- COP")
        self.var_energias_eq = tk.StringVar(value="Energía por equipo (E_j): --")

    def _construir_interfaz(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        self._construir_barra_superior()
        self._construir_panel_configuracion()
        self._construir_panel_central()
        self._construir_panel_comparador()

    def _construir_barra_superior(self) -> None:
        marco = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        marco.grid(row=0, column=0, sticky="ew")
        marco.columnconfigure(1, weight=1)

        ttk.Button(
            marco, text="Cargar CSV", command=self._evento_cargar_csv
        ).grid(row=0, column=0, padx=(0, 10))

        info = ttk.Frame(marco)
        info.grid(row=0, column=1, sticky="ew")
        info.columnconfigure(0, weight=1)

        ttk.Label(info, textvariable=self.var_archivo).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(info, textvariable=self.var_leyenda).grid(
            row=1, column=0, sticky="w"
        )
        ttk.Label(info, textvariable=self.var_intervalos).grid(
            row=0, column=1, sticky="e", padx=(12, 0)
        )

        self.btn_tema = ttk.Button(
            marco, text="Tema: Claro", command=self._alternar_tema
        )
        self.btn_tema.grid(row=0, column=2, padx=(12, 0))

    def _construir_panel_configuracion(self) -> None:
        contenedor = ttk.Frame(self.root, padding=(12, 4, 12, 6))
        contenedor.grid(row=1, column=0, sticky="ew")
        contenedor.columnconfigure(1, weight=1)

        # Parámetros de cálculo
        params = ttk.LabelFrame(contenedor, text="Parámetros", padding=10)
        params.grid(row=0, column=0, sticky="ns", padx=(0, 10))

        ttk.Label(params, text="delta_t (h):").grid(row=0, column=0, sticky="w")
        ttk.Entry(params, textvariable=self.var_delta_t, width=12).grid(
            row=0, column=1, padx=(6, 0), pady=2
        )

        ttk.Label(params, text="Tarifa (COP/kWh):").grid(
            row=1, column=0, sticky="w"
        )
        ttk.Entry(params, textvariable=self.var_tarifa, width=12).grid(
            row=1, column=1, padx=(6, 0), pady=2
        )

        # Pestañas de filtros
        self.notebook_filtros = ttk.Notebook(contenedor)
        self.notebook_filtros.grid(row=0, column=1, sticky="nsew")

        self._construir_tab_listas()
        self._construir_tab_corte()
        self._construir_tab_umbral()

        # Acciones principales
        acciones = ttk.Frame(contenedor, padding=(10, 0, 0, 0))
        acciones.grid(row=0, column=2, sticky="ns")

        ttk.Button(
            acciones, text="Calcular (C++)", command=self._evento_calcular
        ).grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ttk.Button(
            acciones, text="Exportar CSV", command=self._evento_exportar_csv
        ).grid(row=1, column=0, sticky="ew")

    def _construir_tab_listas(self) -> None:
        tab = ttk.Frame(self.notebook_filtros, padding=10)
        tab.columnconfigure(1, weight=1)

        ttk.Label(tab, text="Filas (ej. 0,1,2):").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Entry(tab, textvariable=self.var_filas_lista).grid(
            row=0, column=1, sticky="ew", padx=(8, 0), pady=2
        )

        ttk.Label(tab, text="Columnas/Equipos (ej. 0,1):").grid(
            row=1, column=0, sticky="w"
        )
        ttk.Entry(tab, textvariable=self.var_cols_lista).grid(
            row=1, column=1, sticky="ew", padx=(8, 0), pady=2
        )

        self.notebook_filtros.add(tab, text="Listas explícitas")

    def _construir_tab_corte(self) -> None:
        tab = ttk.Frame(self.notebook_filtros, padding=10)
        for col in (1, 3, 5):
            tab.columnconfigure(col, weight=1)

        ttk.Label(tab, text="Inicio:").grid(row=0, column=0, sticky="w")
        ttk.Entry(tab, textvariable=self.var_corte_inicio, width=8).grid(
            row=0, column=1, sticky="ew", padx=(4, 10), pady=2
        )

        ttk.Label(tab, text="Fin:").grid(row=0, column=2, sticky="w")
        ttk.Entry(tab, textvariable=self.var_corte_fin, width=8).grid(
            row=0, column=3, sticky="ew", padx=(4, 10), pady=2
        )

        ttk.Label(tab, text="Paso:").grid(row=0, column=4, sticky="w")
        ttk.Entry(tab, textvariable=self.var_corte_paso, width=8).grid(
            row=0, column=5, sticky="ew", padx=(4, 0), pady=2
        )

        ttk.Label(tab, text="Columnas/Equipos (ej. 0,1):").grid(
            row=1, column=0, columnspan=2, sticky="w"
        )
        ttk.Entry(tab, textvariable=self.var_cols_corte).grid(
            row=1, column=2, columnspan=4, sticky="ew", padx=(4, 0), pady=2
        )

        self.notebook_filtros.add(tab, text="Corte (inicio:fin:paso)")

    def _construir_tab_umbral(self) -> None:
        tab = ttk.Frame(self.notebook_filtros, padding=10)
        tab.columnconfigure(1, weight=1)
        tab.columnconfigure(3, weight=1)

        ttk.Label(tab, text="Umbral (W):").grid(row=0, column=0, sticky="w")
        ttk.Entry(tab, textvariable=self.var_umbral, width=12).grid(
            row=0, column=1, sticky="ew", padx=(6, 10), pady=2
        )

        ttk.Label(tab, text="Condición:").grid(row=0, column=2, sticky="w")
        combo = ttk.Combobox(
            tab,
            textvariable=self.var_operador,
            values=(">", ">=", "<", "<="),
            state="readonly",
            width=6,
        )
        combo.grid(row=0, column=3, sticky="w", padx=(6, 0), pady=2)

        ttk.Label(tab, text="Columnas/Equipos (ej. 0,1):").grid(
            row=1, column=0, sticky="w"
        )
        ttk.Entry(tab, textvariable=self.var_cols_umbral).grid(
            row=1, column=1, columnspan=3, sticky="ew", padx=(6, 0), pady=2
        )

        self.notebook_filtros.add(tab, text="Máscara por umbral (W)")

    def _construir_panel_central(self) -> None:
        central = ttk.Frame(self.root, padding=(12, 4, 12, 6))
        central.grid(row=2, column=0, sticky="nsew")
        central.columnconfigure(0, weight=1)
        central.columnconfigure(1, weight=1)
        central.rowconfigure(1, weight=1)

        # Resumen numérico devuelto por C++
        resumen = ttk.LabelFrame(central, text="Resultados del Motor C++", padding=8)
        resumen.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        resumen.columnconfigure(2, weight=1)

        ttk.Label(resumen, textvariable=self.var_energia_total).grid(
            row=0, column=0, sticky="w", padx=(0, 18)
        )
        ttk.Label(resumen, textvariable=self.var_costo_total).grid(
            row=0, column=1, sticky="w", padx=(0, 18)
        )
        ttk.Label(resumen, textvariable=self.var_energias_eq).grid(
            row=0, column=2, sticky="w"
        )

        # Tabla Treeview + Scrollbars
        marco_tabla = ttk.LabelFrame(
            central, text="Submatriz Seleccionada", padding=8
        )
        marco_tabla.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        marco_tabla.columnconfigure(0, weight=1)
        marco_tabla.rowconfigure(0, weight=1)

        self.tabla_submatriz = ttk.Treeview(
            marco_tabla, show="headings", columns=("intervalo",)
        )
        self.tabla_submatriz.heading("intervalo", text="Intervalo")
        self.tabla_submatriz.column("intervalo", width=85, anchor="center")

        scroll_y = ttk.Scrollbar(
            marco_tabla, orient="vertical", command=self.tabla_submatriz.yview
        )
        scroll_x = ttk.Scrollbar(
            marco_tabla, orient="horizontal", command=self.tabla_submatriz.xview
        )
        self.tabla_submatriz.configure(
            yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set
        )

        self.tabla_submatriz.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        # Gráfica Matplotlib incrustada en ttk.Frame
        marco_grafica = ttk.LabelFrame(
            central, text="Potencia Total por Intervalo (W)", padding=8
        )
        marco_grafica.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        marco_grafica.columnconfigure(0, weight=1)
        marco_grafica.rowconfigure(0, weight=1)

        self.figura = Figure(figsize=(5.2, 3.6), dpi=100)
        self.ax = self.figura.add_subplot(111)
        self.canvas_grafica = FigureCanvasTkAgg(self.figura, master=marco_grafica)
        self.canvas_grafica.get_tk_widget().grid(row=0, column=0, sticky="nsew")

    def _construir_panel_comparador(self) -> None:
        marco = ttk.LabelFrame(
            self.root, text="Comparador de Selecciones", padding=10
        )
        marco.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 12))
        marco.columnconfigure(1, weight=1)

        botones = ttk.Frame(marco)
        botones.grid(row=0, column=0, sticky="ns", padx=(0, 12))

        ttk.Button(
            botones,
            text="Guardar como Selección A",
            command=lambda: self._guardar_seleccion("A"),
        ).grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ttk.Button(
            botones,
            text="Guardar como Selección B",
            command=lambda: self._guardar_seleccion("B"),
        ).grid(row=1, column=0, sticky="ew")

        columnas = ("seleccion", "filas", "equipos", "energia", "costo")
        self.tabla_comp = ttk.Treeview(
            marco, columns=columnas, show="headings", height=3
        )
        encabezados = {
            "seleccion": ("Selección", 100),
            "filas": ("Filas", 180),
            "equipos": ("Equipos", 260),
            "energia": ("Energía Total (kWh)", 150),
            "costo": ("Costo (COP)", 150),
        }
        for col, (texto, ancho) in encabezados.items():
            self.tabla_comp.heading(col, text=texto)
            self.tabla_comp.column(col, width=ancho, anchor="center")

        self.tabla_comp.grid(row=0, column=1, sticky="ew")

    def _alternar_tema(self) -> None:
        self.tema_actual = "light" if self.tema_actual == "dark" else "dark"
        sv_ttk.set_theme(self.tema_actual)
        texto_btn = "Tema: Oscuro" if self.tema_actual == "light" else "Tema: Claro"
        self.btn_tema.configure(text=texto_btn)
        self._actualizar_estilo_grafica()

    def _actualizar_estilo_grafica(self) -> None:
        if self.tema_actual == "dark":
            bg_fig = "#1c1c1c"
            bg_ax = "#252526"
            fg = "#f3f3f3"
            grid_color = "#3f3f46"
            line_color = "#4fc3f7"
        else:
            bg_fig = "#fafafa"
            bg_ax = "#ffffff"
            fg = "#1f1f1f"
            grid_color = "#d4d4d8"
            line_color = "#0067c0"

        self.figura.patch.set_facecolor(bg_fig)
        self.ax.set_facecolor(bg_ax)
        self.ax.tick_params(colors=fg)
        self.ax.xaxis.label.set_color(fg)
        self.ax.yaxis.label.set_color(fg)
        self.ax.title.set_color(fg)
        for spine in self.ax.spines.values():
            spine.set_color(fg)
        self.ax.grid(True, linestyle="--", alpha=0.5, color=grid_color)

        for linea in self.ax.get_lines():
            linea.set_color(line_color)

        self.figura.tight_layout()
        self.canvas_grafica.draw_idle()

    def _evento_cargar_csv(self) -> None:
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo CSV de consumos",
            initialdir=str(self.base_dir),
            filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return

        try:
            resultado = self.gestor.cargar_csv(ruta)
            equipos, total_intervalos = self._extraer_estado_gestor(resultado)
            if not equipos or total_intervalos <= 0:
                raise ValueError("El archivo CSV no contiene equipos o intervalos válidos.")

            self.equipos = list(equipos)
            self.total_intervalos = int(total_intervalos)

            leyenda = " | ".join(
                f"[{idx}] {nombre}" for idx, nombre in enumerate(self.equipos)
            )
            self.var_archivo.set(f"Archivo: {Path(ruta).name}")
            self.var_leyenda.set(leyenda)
            self.var_intervalos.set(f"Intervalos totales: {self.total_intervalos}")
            self.var_corte_fin.set(str(self.total_intervalos))
            self.var_cols_lista.set(
                ", ".join(str(i) for i in range(len(self.equipos)))
            )
            self.var_cols_corte.set(self.var_cols_lista.get())
            self.var_cols_umbral.set(self.var_cols_lista.get())
        except Exception as exc:
            messagebox.showerror("Error al cargar CSV", str(exc))

    def _extraer_estado_gestor(self, resultado) -> tuple[list[str], int]:
        equipos = None
        total = None

        if isinstance(resultado, dict):
            equipos = resultado.get("equipos") or resultado.get("nombres_equipos")
            matriz = resultado.get("matriz") or resultado.get("datos")
            if matriz is not None:
                total = len(matriz)
        elif isinstance(resultado, tuple) and len(resultado) >= 2:
            equipos, matriz = resultado[0], resultado[1]
            total = len(matriz)

        if equipos is None:
            for attr in ("equipos", "nombres_equipos", "columnas", "encabezados"):
                val = getattr(self.gestor, attr, None)
                if val is not None:
                    equipos = list(val)
                    break

        if total is None:
            for attr in ("matriz", "datos", "potencias"):
                mat = getattr(self.gestor, attr, None)
                if mat is not None:
                    total = len(mat)
                    break
            if total is None:
                total = getattr(self.gestor, "total_intervalos", 0)

        return (list(equipos or []), int(total or 0))

    @staticmethod
    def _parsear_enteros(texto: str, campo: str) -> list[int]:
        partes = [p.strip() for p in texto.split(",") if p.strip()]
        if not partes:
            raise ValueError(f"Debe especificar al menos un índice en {campo}.")
        try:
            return [int(p) for p in partes]
        except ValueError as exc:
            raise ValueError(
                f"Formato inválido en {campo}: use enteros separados por comas."
            ) from exc

    def _obtener_parametros_y_filtro(self) -> tuple[float, float, str, dict, str]:
        try:
            delta_t = float(self.var_delta_t.get().strip())
            tarifa = float(self.var_tarifa.get().strip())
        except ValueError as exc:
            raise ValueError("delta_t y tarifa deben ser valores numéricos.") from exc

        if delta_t <= 0:
            raise ValueError("delta_t debe ser mayor que 0.")
        if tarifa < 0:
            raise ValueError("La tarifa no puede ser negativa.")

        tab_idx = self.notebook_filtros.index(self.notebook_filtros.select())

        if tab_idx == 0:
            filas = self._parsear_enteros(self.var_filas_lista.get(), "filas")
            cols = self._parsear_enteros(self.var_cols_lista.get(), "columnas")
            desc = f"Listas: filas={filas}, cols={cols}"
            return delta_t, tarifa, "listas", {"filas": filas, "columnas": cols}, desc

        if tab_idx == 1:
            try:
                inicio = int(self.var_corte_inicio.get().strip())
                fin = int(self.var_corte_fin.get().strip())
                paso = int(self.var_corte_paso.get().strip())
            except ValueError as exc:
                raise ValueError("Inicio, fin y paso deben ser enteros.") from exc
            if paso == 0:
                raise ValueError("El paso del corte no puede ser 0.")
            cols = self._parsear_enteros(self.var_cols_corte.get(), "columnas")
            desc = f"Corte {inicio}:{fin}:{paso}, cols={cols}"
            return (
                delta_t,
                tarifa,
                "corte",
                {"inicio": inicio, "fin": fin, "paso": paso, "columnas": cols},
                desc,
            )

        try:
            umbral = float(self.var_umbral.get().strip())
        except ValueError as exc:
            raise ValueError("El umbral (W) debe ser numérico.") from exc
        operador = self.var_operador.get().strip() or ">"
        cols = self._parsear_enteros(self.var_cols_umbral.get(), "columnas")
        desc = f"Umbral {operador} {umbral} W, cols={cols}"
        return (
            delta_t,
            tarifa,
            "umbral",
            {"umbral": umbral, "operador": operador, "columnas": cols},
            desc,
        )

    def _aplicar_filtro_en_gestor(
        self, modo: str, params: dict
    ) -> tuple[object, list[int], list[int]]:
        cols = params["columnas"]

        if modo == "listas":
            filas = params["filas"]
            res = self._llamar_primer_metodo(
                (
                    "seleccionar_listas",
                    "filtrar_por_listas",
                    "filtrar_listas",
                    "obtener_submatriz_listas",
                ),
                filas,
                cols,
            )
            return self._normalizar_filtro_resultado(res, filas, cols)

        if modo == "corte":
            ini, fin, paso = params["inicio"], params["fin"], params["paso"]
            filas_esperadas = list(range(ini, fin, paso))
            res = self._llamar_primer_metodo(
                (
                    "seleccionar_corte",
                    "filtrar_por_corte",
                    "filtrar_corte",
                    "filtrar_slice",
                    "obtener_submatriz_corte",
                ),
                ini,
                fin,
                paso,
                cols,
            )
            return self._normalizar_filtro_resultado(res, filas_esperadas, cols)

        umbral = params["umbral"]
        operador = params["operador"]
        res = self._llamar_umbral_gestor(umbral, cols, operador)
        return self._normalizar_filtro_resultado(res, None, cols)

    def _llamar_primer_metodo(self, nombres: tuple[str, ...], *args):
        for nombre in nombres:
            metodo = getattr(self.gestor, nombre, None)
            if callable(metodo):
                return metodo(*args)
        raise AttributeError(
            f"GestorDatos no implementa ninguno de los métodos esperados: {', '.join(nombres)}"
        )

    def _llamar_umbral_gestor(self, umbral: float, cols: list[int], operador: str):
        nombres = (
            "seleccionar_mascara",
            "filtrar_por_umbral",
            "filtrar_umbral",
            "filtrar_mascara",
            "obtener_submatriz_umbral",
        )
        for nombre in nombres:
            metodo = getattr(self.gestor, nombre, None)
            if callable(metodo):
                try:
                    return metodo(umbral, cols, operador)
                except TypeError:
                    return metodo(umbral, cols)
        raise AttributeError(
            f"GestorDatos no implementa ninguno de los métodos de umbral: {', '.join(nombres)}"
        )

    @staticmethod
    def _normalizar_filtro_resultado(
        res, filas_defecto: list[int] | None, cols_defecto: list[int]
    ) -> tuple[object, list[int], list[int]]:
        if isinstance(res, dict):
            sub = res["submatriz"]
            filas = list(res.get("indices_filas", filas_defecto or range(len(sub))))
            cols = list(res.get("indices_columnas", cols_defecto))
            return sub, filas, cols

        if isinstance(res, tuple):
            sub = res[0]
            filas = list(res[1]) if len(res) > 1 and res[1] is not None else list(
                filas_defecto if filas_defecto is not None else range(len(sub))
            )
            cols = list(res[2]) if len(res) > 2 and res[2] is not None else list(cols_defecto)
            return sub, filas, cols

        filas = list(filas_defecto if filas_defecto is not None else range(len(res)))
        return res, filas, list(cols_defecto)

    def _evento_calcular(self) -> None:
        if not self.equipos:
            messagebox.showerror("Error", "Primero debe cargar un archivo CSV.")
            return

        try:
            delta_t, tarifa, modo, params, desc = self._obtener_parametros_y_filtro()
            submatriz, idx_filas, idx_cols = self._aplicar_filtro_en_gestor(modo, params)

            resultado_cpp = self.conector.calcular(submatriz, delta_t, tarifa)
        except Exception as exc:
            messagebox.showerror("Error en el cálculo", str(exc))
            return

        self.ultimo_estado = {
            "delta_t": delta_t,
            "tarifa": tarifa,
            "filtro_desc": desc,
            "submatriz": submatriz.tolist() if hasattr(submatriz, "tolist") else list(submatriz),
            "idx_filas": idx_filas,
            "idx_cols": idx_cols,
            "resultados": resultado_cpp,
        }

        self._mostrar_resultados_cpp(resultado_cpp, idx_cols)
        self._actualizar_tabla_submatriz(self.ultimo_estado["submatriz"], idx_filas, idx_cols)
        self._actualizar_grafica(resultado_cpp["potencias_intervalo"], idx_filas)

    def _mostrar_resultados_cpp(self, res: dict, idx_cols: list[int]) -> None:
        self.var_energia_total.set(f"Energía total: {res['energia_total']:.4f} kWh")
        self.var_costo_total.set(f"Costo total: {res['costo_total']:,.2f} COP")

        detalle_eq = []
        for pos, energia in enumerate(res["energias_equipo"]):
            idx_real = idx_cols[pos] if pos < len(idx_cols) else pos
            nombre = self.equipos[idx_real] if idx_real < len(self.equipos) else f"Eq {idx_real}"
            detalle_eq.append(f"[{idx_real}] {nombre}: {energia:.4f} kWh")
        self.var_energias_eq.set("E_j -> " + " | ".join(detalle_eq))

    def _actualizar_tabla_submatriz(
        self, filas_datos: list[list], idx_filas: list[int], idx_cols: list[int]
    ) -> None:
        self.tabla_submatriz.delete(*self.tabla_submatriz.get_children())

        columnas_ids = ["intervalo"] + [f"col_{c}" for c in idx_cols]
        self.tabla_submatriz.configure(columns=columnas_ids)

        self.tabla_submatriz.heading("intervalo", text="Intervalo")
        self.tabla_submatriz.column("intervalo", width=85, anchor="center")

        for c in idx_cols:
            col_id = f"col_{c}"
            nombre = self.equipos[c] if c < len(self.equipos) else f"Equipo {c}"
            self.tabla_submatriz.heading(col_id, text=f"[{c}] {nombre}")
            self.tabla_submatriz.column(col_id, width=130, anchor="center")

        for i, fila in enumerate(filas_datos):
            idx_real = idx_filas[i] if i < len(idx_filas) else i
            valores = [idx_real] + [f"{float(v):.2f}" for v in fila]
            self.tabla_submatriz.insert("", "end", values=valores)

    def _actualizar_grafica(self, potencias: list[float], idx_filas: list[int]) -> None:
        self.ax.clear()
        eje_x = idx_filas[: len(potencias)] if len(idx_filas) >= len(potencias) else list(range(len(potencias)))
        color_linea = "#4fc3f7" if self.tema_actual == "dark" else "#0067c0"

        self.ax.plot(eje_x, potencias, marker="o", linewidth=2, color=color_linea)
        self.ax.set_title("Potencia Total por Intervalo")
        self.ax.set_xlabel("Índice de intervalo")
        self.ax.set_ylabel("Potencia (W)")
        self._actualizar_estilo_grafica()

    def _guardar_seleccion(self, clave: str) -> None:
        if self.ultimo_estado is None:
            messagebox.showerror(
                "Error", "Debe ejecutar un cálculo antes de guardar la selección."
            )
            return

        res = self.ultimo_estado["resultados"]
        idx_filas = self.ultimo_estado["idx_filas"]
        idx_cols = self.ultimo_estado["idx_cols"]
        equipos_txt = ", ".join(
            f"[{c}] {self.equipos[c] if c < len(self.equipos) else c}"
            for c in idx_cols
        )
        filas_txt = f"{len(idx_filas)} ({','.join(map(str, idx_filas[:5]))}{'...' if len(idx_filas) > 5 else ''})"

        self.selecciones[clave] = {
            "filas": filas_txt,
            "equipos": equipos_txt,
            "energia_total": res["energia_total"],
            "costo_total": res["costo_total"],
        }
        self._refrescar_comparador()

    def _refrescar_comparador(self) -> None:
        self.tabla_comp.delete(*self.tabla_comp.get_children())
        for clave in ("A", "B"):
            datos = self.selecciones[clave]
            if datos is None:
                continue
            self.tabla_comp.insert(
                "",
                "end",
                values=(
                    f"Selección {clave}",
                    datos["filas"],
                    datos["equipos"],
                    f"{datos['energia_total']:.4f}",
                    f"{datos['costo_total']:,.2f}",
                ),
            )

    def _evento_exportar_csv(self) -> None:
        if self.ultimo_estado is None:
            messagebox.showerror(
                "Error", "No hay resultados calculados para exportar."
            )
            return

        ruta_str = filedialog.asksaveasfilename(
            title="Exportar reporte CSV (dentro del proyecto)",
            initialdir=str(self.base_dir),
            initialfile="reporte_consumo.csv",
            defaultextension=".csv",
            filetypes=[("Archivos CSV", "*.csv")],
        )
        if not ruta_str:
            return

        ruta_destino = Path(ruta_str).resolve()
        if not ruta_destino.is_relative_to(self.base_dir):
            messagebox.showerror(
                "Ruta no permitida",
                f"El archivo debe guardarse estrictamente dentro de: {self.base_dir}",
            )
            return

        try:
            self._escribir_reporte_csv(ruta_destino)
            messagebox.showinfo(
                "Exportación exitosa", f"Reporte guardado en {ruta_destino.name}"
            )
        except Exception as exc:
            messagebox.showerror("Error al exportar CSV", str(exc))

    def _escribir_reporte_csv(self, ruta_destino: Path) -> None:
        estado = self.ultimo_estado
        res = estado["resultados"]
        idx_cols = estado["idx_cols"]
        idx_filas = estado["idx_filas"]

        with ruta_destino.open("w", newline="", encoding="utf-8") as archivo:
            w = csv.writer(archivo, lineterminator="\n")

            w.writerow(["PARAMETROS"])
            w.writerow(["delta_t_h", estado["delta_t"]])
            w.writerow(["tarifa_cop_kwh", estado["tarifa"]])
            w.writerow(["filtro", estado["filtro_desc"]])
            w.writerow([])

            w.writerow(["SUBMATRIZ"])
            encabezado = ["Intervalo"] + [
                f"[{c}] {self.equipos[c] if c < len(self.equipos) else c}"
                for c in idx_cols
            ]
            w.writerow(encabezado)
            for i, fila in enumerate(estado["submatriz"]):
                idx_real = idx_filas[i] if i < len(idx_filas) else i
                w.writerow([idx_real] + list(fila))
            w.writerow([])

            w.writerow(["RESULTADOS_CPP"])
            w.writerow(["ENERGIA_EQUIPO"] + list(res["energias_equipo"]))
            w.writerow(["POTENCIA_INTERVALO"] + list(res["potencias_intervalo"]))
            w.writerow(["ENERGIA_TOTAL", res["energia_total"]])
            w.writerow(["COSTO_TOTAL", res["costo_total"]])
            w.writerow([])

            w.writerow(["COMPARACION_SELECCIONES"])
            w.writerow(["Seleccion", "Filas", "Equipos", "Energia_Total_kWh", "Costo_COP"])
            for clave in ("A", "B"):
                sel = self.selecciones[clave]
                if sel is not None:
                    w.writerow(
                        [
                            f"Seleccion {clave}",
                            sel["filas"],
                            sel["equipos"],
                            sel["energia_total"],
                            sel["costo_total"],
                        ]
                    )

