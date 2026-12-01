# Decisiones técnicas

## D01 · Autoridades

La fuente de SIGER se lee en C:\sigera. Las operaciones recurren a originales verificados byte a byte de A07. Python controla secuencia, autorizaciones, confinamiento, captura y evidencia. El adaptador de consulta PowerShell se apoya en Common.ps1, Environment.ps1 y Estado.ps1. El contraste de originales sigue U6 de DESPLIEGUE_VM.md. Update.ps1 es la única entrada para migrar. Start.ps1 efectúa la sonda HTTPS con el certificado local fijado.

## D02 · Identidad y contraseñas

Runas.exe /profile abre otra instancia de la aplicación. La interfaz que solicita el cambio nunca recibe ni captura la contraseña. Dentro del supervisor se verifica el SID de la cuenta conocida, el perfil cargado, la colmena HKEY_USERS y la ausencia de pertenencia a Administradores, incluso en token filtrado. Se exige el resultado completo de Test-ServiceIdentity.ps1. El adaptador oficial usa sus temporales privados de MySQL. El código Python sólo revisa nombres y ACL en el directorio temporal.

## D03 · Autorización y roles

El binario restringe el host y la raíz. El perfil de producción es declarativo y su ejecución queda bloqueada. La autorización de una ventana se vincula en disco a la huella de la distribución, el ZIP, el equipo, la raíz y una referencia institucional. TI conserva el control de escritura de la carpeta del binario. La cuenta propietaria confirma las etapas de parada, migración y arranque. El SID acredita la cuenta de Windows. Cuando se trata de una cuenta de servicio compartida, la identidad de la persona se vincula por el registro institucional de la ventana. El código no implementa autenticación humana independiente de Windows.

## D04 · Máquina de estados e interrupciones

NUEVA → PREPARADA → DETENIDA → RESPALDADA → ENSAYADA → ACTUALIZADA → COMPLETA. Cada operación registra EN_CURSO antes de lanzar scripts. La transición hacia ACTUALIZADA incluye la frontera persistida inmediatamente antes de invocar Update.ps1. Desde ese punto la aplicación trata incluso un lanzamiento indeterminado como intervención posible del esquema.

| Caso | Evidencia | Acción |
|---|---|---|
| Cierre de ventana | Evento de la interfaz si se alcanza a registrar | El cierre no envía señales a los procesos |
| Desconexión RDP | Estado WTS y notificación cuando es observable | Mantiene la etapa si el PID y su hora de creación siguen vigentes |
| Cierre de sesión | Notificación de Windows si llega antes del cierre. Una sesión inaccesible se informa como indeterminada | Preserva el estado y bloquea si desaparece el supervisor |
| Interrupción del supervisor | Hora de inicio del equipo igual, PID ausente o reutilizado | Registra interrupción. Se considera posible que aún existan procesos hijos |
| Reinicio | Marca del arranque de Windows diferente | Bloquea la ejecución pendiente. Requiere inspección del diario oficial |

SQLite confirma cada transición con sincronización completa. El mutex global excluye supervisores de otras sesiones. La exclusión no alcanza consolas manuales, mantenimientos externos ni acciones de administradores. La ventana de mantenimiento y los cotejos inmediatos de topología reducen ese riesgo.

## D05 · Confinamiento, integridad y evidencia

Los binarios se copian a una carpeta de administración bajo D:\Operaciones-SIGER\Updater. El registro local y los trabajos se escriben bajo D:\SIGER-Updater-Datos con acceso de la cuenta propietaria, SYSTEM y Administradores. Las rutas canónicas, ACL, huellas, ejecutables y árbol de candidatas se comprueban antes de continuar. Los lanzamientos usan rutas y argumentos explícitos. Para Java y MySQL se comprueba el firmante Authenticode y se revisan los permisos de sus binarios y dependencias. El anfitrión del servicio se coteja con su constancia oficial.

La consola conserva salidas identificadas por contrato, códigos y diagnósticos categorizados. Los logs nativos de SIGER, los respaldos y los ensayos permanecen privados. La exportación JSON tiene una huella del contenido como ayuda de cotejo. Un administrador o la cuenta propietaria tienen facultades legítimas sobre sus respectivas carpetas. Para una auditoría independiente, TI debe custodiar la copia exportada y su huella por separado.

## D06 · Empaquetado

Distribución x64 en carpeta mediante PyInstaller, con un ejecutable principal y dependencias incluidas. Se eligió este formato para cargar Qt sin autoextracción en un directorio de usuario. El ZIP de Microsoft se fija por SHA-256. El manifiesto de la distribución cubre todos los binarios y guías. El ejecutable generado localmente no dispone de firma de publicación institucional. Antes de aprovisionar, TI debe verificar el ZIP y el manifiesto por un canal confiable.
