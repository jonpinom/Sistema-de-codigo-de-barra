"""
Generador Automático de Etiquetas de Código de Barras (Code 128)
- Botón para inventar códigos aleatorios que no se repiten (se guardan en codigos_usados.txt).
- Validación del código ANTES de elegir dónde guardar el PDF.
- Listo para compilar con PyInstaller.
"""

import os
import sys
import subprocess
import random
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path

# --- Configuración de la etiqueta (en milímetros) ---
ETQ_ANCHO_MM = 45
ETQ_ALTO_MM = 25
MODO_ROLLO = True
MODULO_MIN_MM = 0.25
CANTIDAD_MAX = 500

# ------------------- Registro de códigos usados --------------------- #
def carpeta_base():
    """Carpeta donde vive el .exe (o el .py si se ejecuta como script)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

ARCHIVO_CODIGOS = carpeta_base() / "codigos_usados.txt"

def cargar_codigos_usados():
    try:
        return {l.strip() for l in ARCHIVO_CODIGOS.read_text(encoding="utf-8").splitlines() if l.strip()}
    except FileNotFoundError:
        return set()
    except Exception:
        return set()

def registrar_codigo(codigo):
    """Guarda el código si aún no estaba registrado. Devuelve False si no se pudo escribir."""
    try:
        if codigo in cargar_codigos_usados():
            return True
        with open(ARCHIVO_CODIGOS, "a", encoding="utf-8") as f:
            f.write(codigo + "\n")
        return True
    except Exception:
        return False

# ------------------- Lógica Matemática del Código Code 128 --------------------- #
_C128 = (
    "212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 "
    "221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "
    "221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 "
    "212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "
    "231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 "
    "231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
    "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 "
    "112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
    "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "
    "214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "
    "114131 311141 411131 211412 211214 211232 2331112"
).split()

def code128_patron(texto):
    if not texto or any(not 32 <= ord(c) <= 126 for c in texto):
        raise ValueError(
            f"El código contiene caracteres no válidos: {texto!r}\n"
            "Usa solo letras sin tilde, números y símbolos básicos (sin ñ ni acentos)."
        )
    valores = [104] + [ord(c) - 32 for c in texto]
    suma = 104 + sum(v * i for i, v in enumerate(valores[1:], 1))
    valores += [suma % 103, 106]
    return "".join(_C128[v] for v in valores)

def validar_codigo(codigo):
    """Lanza ValueError si el código no es válido o no cabe en la etiqueta."""
    mm = 72 / 25.4
    patron = code128_patron(codigo)
    total = sum(int(d) for d in patron)
    util = ETQ_ANCHO_MM * mm - 4 * mm
    if util / (total + 20) / mm < MODULO_MIN_MM:
        raise ValueError(
            f"El código '{codigo}' es muy largo para una etiqueta de {ETQ_ANCHO_MM} mm.\n"
            "Usa un código más corto (máximo 9 caracteres)."
        )

def _esc(texto):
    return texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

def _etiqueta_pdf(x0, y0, ew, eh, codigo, nombre, borde):
    mm = 72 / 25.4
    patron = code128_patron(codigo)
    total = sum(int(d) for d in patron)
    util = ew - 4 * mm
    mw = util / (total + 20)
    if mw / mm < MODULO_MIN_MM:
        raise ValueError(f"El código '{codigo}' es muy largo para una etiqueta de {ETQ_ANCHO_MM} mm")
    mw = min(mw, 0.5 * mm)
    x = x0 + (ew - total * mw) / 2
    yb, alto = y0 + eh * 0.30, eh * 0.42

    p = []
    if borde:
        p.append(f"0.4 w 0.75 G {x0:.2f} {y0:.2f} {ew:.2f} {eh:.2f} re S 0 G")
    hay_barra = True
    for d in patron:
        w = int(d) * mw
        if hay_barra:
            p.append(f"{x:.2f} {yb:.2f} {w:.2f} {alto:.2f} re f")
        x += w
        hay_barra = not hay_barra

    nombre = nombre[: int(util / (0.5 * 7))]
    p.append(f"BT /F1 7 Tf {x0 + (ew - len(nombre) * 3.5) / 2:.2f} {y0 + eh * 0.80:.2f} Td ({_esc(nombre)}) Tj ET")
    p.append(f"BT /F2 8 Tf {x0 + (ew - len(codigo) * 4.8) / 2:.2f} {y0 + eh * 0.12:.2f} Td ({_esc(codigo)}) Tj ET")
    return "\n".join(p)

def generar_pdf(etiquetas, ruta):
    if not etiquetas:
        raise ValueError("No hay etiquetas para generar.")
    mm = 72 / 25.4
    ew, eh = ETQ_ANCHO_MM * mm, ETQ_ALTO_MM * mm
    if MODO_ROLLO:
        pw, ph, mx, my, cols, rows = ew, eh, 0, 0, 1, 1
    else:
        pw, ph = 595.28, 841.89
        mx = my = 10 * mm
        cols, rows = int((pw - 2 * mx) // ew), int((ph - 2 * my) // eh)

    por_pagina = cols * rows
    objs = [None, None,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>"]
    paginas = []

    for i in range(0, len(etiquetas), por_pagina):
        partes = []
        for k, (codigo, nombre) in enumerate(etiquetas[i:i + por_pagina]):
            c, r = k % cols, k // cols
            partes.append(_etiqueta_pdf(mx + c * ew, ph - my - (r + 1) * eh, ew, eh,
                                        codigo, nombre, borde=not MODO_ROLLO))
        flujo = "\n".join(partes).encode("cp1252", "replace")
        n_pagina = len(objs) + 1
        paginas.append(n_pagina)
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw:.2f} {ph:.2f}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {n_pagina + 1} 0 R >>".encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream")

    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    kids = " ".join(f"{n} 0 R" for n in paginas)
    objs[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(paginas)} >>".encode()

    salida, offsets = bytearray(b"%PDF-1.4\n"), []
    for n, cuerpo in enumerate(objs, 1):
        offsets.append(len(salida))
        salida += b"%d 0 obj\n" % n + cuerpo + b"\nendobj\n"
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offsets:
        salida += b"%010d 00000 n \n" % o
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)

    Path(ruta).write_bytes(bytes(salida))

def abrir_archivo(ruta):
    try:
        if sys.platform.startswith("win"):
            os.startfile(ruta)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", ruta])
        else:
            subprocess.Popen(["xdg-open", ruta])
    except Exception:
        pass


# ------------------------------- Interfaz Gráfica -------------------------------- #
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Generador de Etiquetas")
        self.geometry("480x300")
        self.eval('tk::PlaceWindow . center')
        self.configure(padx=20, pady=20)

        tk.Label(self, text="Generador de Códigos y Etiquetas", font=("Arial", 16, "bold")).pack(pady=(0, 15))

        frame = ttk.Frame(self)
        frame.pack(fill="x", expand=True)

        # 1. Nombre del producto
        tk.Label(frame, text="Nombre del Producto:", font=("Arial", 11)).grid(row=0, column=0, sticky="w", pady=5)
        self.entrada_nombre = ttk.Entry(frame, width=32, font=("Arial", 11))
        self.entrada_nombre.grid(row=0, column=1, pady=5, sticky="w")

        # 2. Código (SKU) con botón para inventar
        tk.Label(frame, text="Código (SKU):", font=("Arial", 11)).grid(row=1, column=0, sticky="w", pady=5)

        frame_codigo = ttk.Frame(frame)
        frame_codigo.grid(row=1, column=1, pady=5, sticky="w")

        self.entrada_codigo = ttk.Entry(frame_codigo, width=15, font=("Arial", 11))
        self.entrada_codigo.pack(side="left", padx=(0, 5))

        self.btn_inventar = tk.Button(frame_codigo, text="Inventar Código", bg="#1976d2", fg="white",
                                      command=self.inventar_codigo)
        self.btn_inventar.pack(side="left")

        # 3. Cantidad de copias
        tk.Label(frame, text="Cantidad de etiquetas:", font=("Arial", 11)).grid(row=2, column=0, sticky="w", pady=5)
        self.entrada_cantidad = ttk.Spinbox(frame, from_=1, to=CANTIDAD_MAX, width=5, font=("Arial", 11))
        self.entrada_cantidad.set(1)
        self.entrada_cantidad.grid(row=2, column=1, sticky="w", pady=5)

        # Botón Generar PDF
        self.btn_generar = tk.Button(self, text="Generar PDF y Guardar", bg="#2e7d32", fg="white",
                                     font=("Arial", 12, "bold"), command=self.generar_etiqueta)
        self.btn_generar.pack(pady=20, fill="x")

    def inventar_codigo(self):
        usados = cargar_codigos_usados()
        if len(usados) >= 900000:
            messagebox.showwarning("Sin códigos", "Ya se usaron todos los códigos de 6 dígitos.")
            return
        while True:
            nuevo = str(random.randint(100000, 999999))
            if nuevo not in usados:
                break
        self.entrada_codigo.delete(0, tk.END)
        self.entrada_codigo.insert(0, nuevo)

    def generar_etiqueta(self):
        nombre = self.entrada_nombre.get().strip()
        codigo = self.entrada_codigo.get().strip()

        try:
            cantidad = int(self.entrada_cantidad.get())
        except ValueError:
            messagebox.showerror("Error", "La cantidad debe ser un número entero válido.")
            return

        if not 1 <= cantidad <= CANTIDAD_MAX:
            messagebox.showerror("Error", f"La cantidad debe estar entre 1 y {CANTIDAD_MAX}.")
            return

        if not nombre or not codigo:
            messagebox.showwarning("Faltan datos", "Por favor, ingresa el nombre del producto y el código.")
            return

        # Validar el código ANTES de pedir dónde guardar
        try:
            validar_codigo(codigo)
        except ValueError as e:
            messagebox.showerror("Error en el código", str(e))
            return

        etiquetas = [(codigo, nombre)] * cantidad

        ruta = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile=f"etiqueta_{codigo}.pdf",
            title="Guardar PDF de Etiquetas"
        )

        if not ruta:
            return

        try:
            generar_pdf(etiquetas, ruta)
        except ValueError as e:
            messagebox.showerror("Error en el código", str(e))
            return
        except Exception as e:
            messagebox.showerror("Error inesperado", f"Ocurrió un error al guardar: {e}")
            return

        registrar_codigo(codigo)
        messagebox.showinfo("Éxito", f"¡Se generaron {cantidad} etiquetas correctamente!\nEl archivo PDF se abrirá ahora.")
        abrir_archivo(ruta)

        self.entrada_nombre.delete(0, tk.END)
        self.entrada_codigo.delete(0, tk.END)
        self.entrada_cantidad.set(1)
        self.entrada_nombre.focus()


if __name__ == "__main__":
    # Evita que la ventana se vea borrosa en pantallas de alta resolución (Windows)
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = App()
    app.mainloop()