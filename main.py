import tkinter as tk

from conector_cpp import ConectorCPP
from gestor_datos import GestorDatos
from interfaz import InterfazApp


def main() -> None:
    """Punto de entrada principal de la aplicación de escritorio."""
    root = tk.Tk()
    gestor = GestorDatos()
    conector = ConectorCPP()
    InterfazApp(root, gestor=gestor, conector=conector)
    root.mainloop()


if __name__ == "__main__":
    main()

