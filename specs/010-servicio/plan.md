# Registro híbrido local

Conservar la tabla projects para el observador en ejecución. Identificar cada raíz por su ruta física normalizada y resolver los worktrees mediante el directorio común de Git. Reservar etiquetas al retirar un proyecto para impedir que otra carpeta herede su historial. Mantener la lista de exclusiones y la configuración en SQLite del usuario. La detección no autoriza el alta. No ejecutar archivos del proyecto durante el inventario.

La CLI permite iniciar desde una subcarpeta y explorar rutas explícitas. El Mod ofrece registro desde la sesión. Las señales históricas identificadas solo por nombre no permiten una reasignación retroactiva fiable. No instalar hooks globales ni alterar arneses durante el alta.
