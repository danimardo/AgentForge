# Decisión 004 · Integración

Spec Kit organiza especificación, plan y tareas. Claude Code ofrece process.run, plugin.root, clock y eventos de sesión. CCAM 0.20.0 proporciona usage --json, cache, live y refresh global. Usar Python aislado en el directorio del complemento, argumentos cerrados y SQLite en el perfil local. Frente a un servidor residente, el coste se limita a sesiones abiertas. Coordinar lectores con arrendamiento transaccional y caducidad ante fallo. La interfaz mantiene datos previos durante lecturas. El historial es común al usuario de Windows. Riesgos principales son los tiempos de red, cambios de formato y observación parcial. Revertir reinstalando la versión anterior y eliminando los datos locales con las sesiones cerradas.

Referencias [CCAM](https://github.com/jhyunwoo/ccam), [Mods](https://code.claude.com/docs/en/plugins/mods/reference) y [Spec Kit](https://github.com/github/spec-kit).
