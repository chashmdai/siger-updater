# SIGER Updater 1.0.1 · Validación

- Portable x64 en dist\build-9c3b6ba5\SIGER-Updater-1.0.1-win-x64.zip. SHA-256 8b1c365fe15df26f557bce2605262bf67ec73700ebcf3ecd92c56d42bc1c0274.
- Manifiesto SHA-256 7e3f7883f62a19b268c2c3498b55665779b11a05852ba4b38ae842ecd43d61dd. Se verificaron 1.038 archivos en la extracción y nuevamente en la copia protegida.
- La copia para el operador se dejó en D:\Operaciones-SIGER\Updater\SIGER Updater.exe. El ZIP A07 se dejó en D:\Operaciones-SIGER\Entregas\SIGER-20261201-091441.zip con la huella oficial. Los permisos se establecieron sobre las carpetas nuevas del actualizador. D:\sigervalidacion y el MySQL instalado conservaron sus ACL.
- Suite de Windows: 86 pruebas aprobadas. Incluye inventario de ACL, aceptación vinculada a la huella, ventana vigente, bloqueo de producción, cancelación visual de la parada y el recorrido del supervisor con operaciones simuladas.
- Ensayo real de scripts y adaptadores en .lab\ensayo-16ac2e2bd2. MySQL 8.4.13, modo proceso, 0.8.1 / 24 → 0.9.1 / 26. Restore-Check se ejecutó mediante PowerShell 7 portable. Restauración conforme, HTTPS UP, diario COMPLETE y cero errores de Flyway. El CA de la custodia coincide con el original. Cero temporales client-*.cnf al terminar y motor aislado detenido.
- Prueba congelada de interfaz conforme. La copia protegida aprobó el control de host y de custodia. El diario operativo de la instancia activa aún no se inició. La autenticación de la cuenta propietaria mediante runas y la prueba real quedan a cargo del operador en el equipo de validación.
