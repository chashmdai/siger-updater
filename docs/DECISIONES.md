# Decisiones técnicas

## D01 · Autoridades

La fuente de SIGER se lee en C:\sigera. Las operaciones recurren a originales verificados byte a byte de A07. Python controla secuencia, autorizaciones, confinamiento, captura y evidencia. El adaptador de consulta PowerShell se apoya en Common.ps1, Environment.ps1 y Estado.ps1. El contraste de originales sigue U6 de DESPLIEGUE_VM.md. Update.ps1 es la única entrada para migrar. Start.ps1 efectúa la sonda HTTPS con el certificado local fijado.

## D02 · Identidad y contraseñas

Runas.exe /profile abre otra instancia de la aplicación. La interfaz que solicita el cambio nunca recibe ni captura la contraseña. Dentro del supervisor se verifica el SID de la cuenta conocida, el perfil cargado, la colmena HKEY_USERS y la ausencia de pertenencia a Administradores, incluso en token filtrado. Se exige el resultado completo de Test-ServiceIdentity.ps1. El adaptador oficial usa sus temporales privados de MySQL. El código Python sólo revisa nombres y ACL en el directorio temporal.

La ventana compacta de identificación coordina el traspaso con un evento local de Windows por intento. La nueva interfaz confirma el traspaso tras verificar el perfil propietario y la distribución. La sonda de identidad trabaja en su carpeta privada y queda fuera del mutex operativo y del diario de actualizaciones. La exclusión entre operaciones de todas las sesiones se conserva con el mismo mutex global.

## D03 · Autorización y roles

El binario restringe el host y la raíz. El perfil de producción es declarativo y su ejecución queda bloqueada. El inicio de sesión y la autenticación DPAPI se acreditan antes de autorizar la ventana. La confirmación de parada registra en el diario una referencia, inicio UTC y término UTC vinculados al SID, equipo, raíz, paquete y distribución. TI conserva el control de escritura de la carpeta del binario. La cuenta propietaria confirma por separado la parada, migración y arranque. Para una cuenta de servicio compartida, la identidad de la persona se vincula por el registro institucional.

## D04 · Máquina de estados e interrupciones

NUEVA → INSPECCIONADA → PREPARADA → DETENIDA → RESPALDADA → ENSAYADA → ACTUALIZADA → COMPLETA. Cada operación registra EN_CURSO antes de lanzar scripts. La transición hacia ACTUALIZADA incluye la frontera persistida inmediatamente antes de invocar Update.ps1. Desde ese punto la aplicación trata incluso un lanzamiento indeterminado como intervención posible del esquema.

| Caso | Evidencia | Acción |
|---|---|---|
| Cierre de ventana | Evento de la interfaz si se alcanza a registrar | El cierre no envía señales a los procesos |
| Desconexión RDP | Estado WTS y notificación cuando es observable | Mantiene la etapa si el PID y su hora de creación siguen vigentes |
| Cierre de sesión | Notificación de Windows si llega antes del cierre. Una sesión inaccesible se informa como indeterminada | Preserva el estado y bloquea si desaparece el supervisor |
| Interrupción del supervisor | Hora de inicio del equipo igual, PID ausente o reutilizado | Registra interrupción. Se considera posible que aún existan procesos hijos |
| Reinicio | Marca del arranque de Windows diferente | Bloquea la ejecución pendiente. Requiere inspección del diario oficial |

SQLite confirma cada transición con sincronización completa. El mutex global excluye supervisores de otras sesiones. La exclusión no alcanza consolas manuales, mantenimientos externos ni acciones de administradores. La ventana de mantenimiento y los cotejos inmediatos de topología reducen ese riesgo.

## D05 · Confinamiento, integridad y evidencia

Los binarios se copian a una carpeta de administración por versión bajo D:\Operaciones-SIGER. El registro local y los trabajos se escriben bajo D:\SIGER-Updater-Datos con acceso de la cuenta propietaria, SYSTEM y Administradores. Las rutas canónicas, ACL, huellas, ejecutables y árbol de candidatas se comprueban antes de continuar. Los lanzamientos usan rutas y argumentos explícitos. Para Java y MySQL se comprueba el firmante Authenticode y se revisan los permisos de sus binarios y dependencias. El anfitrión del servicio se coteja con su constancia oficial.

En el equipo físico temporal DDN-TEST-SIGER, el operador puede aceptar una lista exacta de concesiones observadas en la instancia, Java y MySQL. El diario conserva los SID, máscaras, ruta y carácter directo o heredado, huella y alcance de la aceptación. Una concesión directa nueva o un cambio en las categorías heredadas observadas detiene el flujo. Las ACL del ejecutable, custodia, candidato, respaldo y ensayo son obligatorias. La aceptación registra el riesgo de modificación concurrente por otras identidades en la instancia.

Las consultas y el árbol de scripts invocado por el supervisor usan los helpers oficiales de MySQL con su directorio temporal dentro de la custodia privada del trabajo. Se copia únicamente el CA público para conservar TLS. Python trabaja con nombres y existencia de temporales. En modalidad de servicios, el SCM inicia un proceso separado y la ACL del directorio temporal nativo de SIGER debe seguir siendo privada. Con Defender configurado, se detiene la sonda DPAPI de consulta para evitar el temporal sintético en la instancia.

La consola conserva salidas identificadas por contrato, códigos y diagnósticos categorizados. Los logs nativos de SIGER, los respaldos y los ensayos permanecen privados. La exportación JSON tiene una huella del contenido como ayuda de cotejo. Un administrador o la cuenta propietaria tienen facultades legítimas sobre sus respectivas carpetas. Para una auditoría independiente, TI debe custodiar la copia exportada y su huella por separado.

## D06 · Empaquetado

Distribución x64 en carpeta mediante PyInstaller, con un ejecutable principal y dependencias incluidas. Se eligió este formato para cargar Qt sin autoextracción en un directorio de usuario. El ZIP de Microsoft se fija por SHA-256. El manifiesto de la distribución cubre todos los binarios y guías. El ejecutable generado localmente no dispone de firma de publicación institucional. Antes de aprovisionar, TI debe verificar el ZIP y el manifiesto por un canal confiable.

## D07 · Comprobación del supervisor congelado

Las pruebas desde el código fuente no detectan importaciones hechas por extensiones nativas, como `win32timezone` desde pywintypes. El ejecutable admite `--comprobar-supervisor <carpeta nueva en D:>`. El proceso se lanza a sí mismo como supervisor con las mismas banderas que usa la interfaz (proceso desacoplado y grupo propio). El hijo recorre la ruta nativa de `preparar`: identidad, `Journal.create` con PID, huella de proceso y sesión, la observación del supervisor activo, la consulta de ACL y el cierre de la etapa. Deja la constancia con el mismo escritor que el supervisor operativo. El padre exige el código 0, el vínculo entre la solicitud y el diario, la secuencia de eventos y, en modo congelado, que el PID registrado sea el del proceso iniciado.

La comprobación trabaja sólo en la carpeta privada que crea. No toma el mutex operativo ni abre D:\SIGER-Updater-Datos, la instancia o sus scripts. No requiere la cuenta propietaria. Rechaza cualquier argumento operativo. Build.ps1 detiene la entrega si la comprobación falla.

## D08 · Entorno de PowerShell y diagnóstico de errores

El adaptador lanza PowerShell con un entorno mínimo y fijo: PATH de System32, módulos del sistema, temporales privados y PATHEXT con el valor predeterminado de Windows. PATHEXT es necesario para que PowerShell ejecute un .exe dentro de una canalización. Ninguna de estas variables se hereda del proceso que llama.

Los adaptadores propios emiten un error terminante en la línea `SIGER_UPDATER_ERROR:` con mensaje, identificador, script y línea, y conservan el código de salida 1. Python reduce ese texto a una sola línea acotada y omite valores asociados a nombres de credenciales. La salida libre de los scripts sigue fuera del diario; sólo se registran mensajes del catálogo y este diagnóstico.

Una ejecución bloqueada en inspección o verificación nunca invocó Stop.ps1. La interfaz permite relevarla con una ejecución nueva, sin modificar la anterior más allá del evento RELEVADA. La regla está en `journal.restartable` y la aplican el diario, el supervisor y la interfaz.

## D09 · Perfiles y catálogo de entregas

Un único ejecutable contiene los perfiles de validación y producción. El equipo elige el perfil y la sesión debe pertenecer a su cuenta propietaria. El propósito del descriptor, la rama de MySQL de la sonda y el nombre del mutex provienen del perfil. Sólo validación admite aceptar observaciones de ACL; en producción toda concesión amplia bloquea.

Las entregas se describen con su registro oficial, ZIP, cantidad de archivos, JAR, versión, esquema y huella de la sonda de identidad. A07 está incorporada. Las siguientes se agregan al catálogo D:\Operaciones-SIGER\Catalogo\entregas.json, con propietario Administradores y escritura sólo de Administradores y SYSTEM. El catálogo se valida en cada lectura como la distribución. Lo registra un proceso elevado por UAC que verifica la distribución, cada huella interna y el manifiesto, y exige que el administrador transcriba el SHA-256 del registro oficial. No reemplaza ni retira entradas.

Una ejecución guarda la entrega y la huella del catálogo. En cada etapa la entrega debe seguir acreditada. La instancia debe tener un JAR conocido (línea base 0.8.1 o una entrega acreditada) y la candidata debe ser posterior en versión, sin retroceder el esquema. Hasta 1.0.6 los scripts instalados debían coincidir con los de la candidata; desde 1.0.7 se acreditan contra la entrega activa (D10). No hay firma digital en esta versión.

## D10 · Contrato con SIGER (2026-12-04, versión 1.0.7)

Decisiones del responsable tras el bloqueo de UV-0.9.2 con 1.0.6 (ejecución 97f60197…, «Un script instalado difiere de la entrega»). La causa fue comparar los scripts instalados con la candidata B10, que modifica seis y agrega dos respecto de 0.9.1. El objetivo es que el actualizador sea independiente de la versión de SIGER mientras se mantenga el contrato operativo ([CONTRATO-SIGER.md](CONTRATO-SIGER.md)). No se rebaja ningún control de seguridad ni de integridad.

- **D1 · Principio.** Lo instalado se acredita contra la entrega activa; la candidata, contra su registro en el catálogo. Nunca se cruzan.
- **D2 · Scripts instalados.** La referencia es la carpeta de la entrega activa (la del JAR activo, `releases\<carpeta>\`). Su SHA256SUMS.txt debe existir con las ACL de la instancia; su línea de `app/siger-a.jar` debe ser la huella del JAR activo acreditado y su línea de `manifest.json` debe coincidir con el archivo (segundo ancla, GO del 2026-12-04). Cada script del inventario activo debe estar instalado e idéntico; si difiere o falta, se bloquea. Un script instalado que no figura en el inventario es un sobrante: se registra con nombre y SHA-256 (evento SCRIPTS_SOBRANTES y contexto de la ejecución) y no bloquea. Hasta «actualizar», el conjunto de sobrantes debe ser el de la preparación; en «arrancar» se calcula contra la entrega promovida. Las ACL de `scripts\` no cambian.
- **D3 · Sonda de identidad.** La sonda instalada se acredita contra el inventario de la entrega activa, con una sola regla para «verificar» e «identidad». No se ejecuta la sonda de la candidata, que sigue acreditada por `identity_hash` en su registro. Se elimina la aceptación de cualquier huella del catálogo.
- **D4 · Mensajes.** La línea de Start.ps1 se reconoce por su patrón, «SIGER <x.y.z> disponible; esquema <n>.», sin versión fija, y sólo se registra esa parte. Los demás mensajes del catálogo no tienen versión.
- **D5 · Valores explícitos.** check_journal, check_status y las funciones de entrega de files.py no tienen valores por defecto de una versión: reciben la entrega y la candidata explícitas.
- **D6 · Catálogo.** El formato del catálogo no cambia y no se vuelven a registrar entregas. A07 y BASE_JARS se conservan como base incorporada; son los únicos datos de versión de SIGER en el código (prueba guardián). Los scripts del contrato se exigen al registrar y al preparar una entrega.
- **D7 · Fuera de alcance.** Los perfiles y direcciones de contracts.py, el repositorio siger-a y la producción. La instalación de 1.0.7 en producción requiere su propio GO, con la lectura previa de SHA256SUMS.txt y `scripts\` de la entrega activa de producción.

Decisiones del GO de implementación del mismo día:

- **Flyway.** El control fijo de V25 y V26 para el esquema 26 se generaliza. Probe.ps1 recibe `-SinceSchema` e informa las migraciones exitosas posteriores al esquema de partida; el actualizador exige exactamente V(partida+1) … V(destino), enteros consecutivos: ninguna antes de Update.ps1 y todas después. Para A07 equivale al control anterior; para B10 acredita V27, V28 y V29. Que las versiones sean consecutivas es una cláusula del contrato (SIGER, AGENTS.md: «la siguiente `Vn__`»).
- **Respaldo vigente.** El actualizador no copia el límite de 24 horas que Update.ps1 aplica desde SIGER 0.9.2. El manual pide respaldar, ensayar y actualizar en la misma ventana, y el contrato documenta el rechazo previo a Flyway y su camino de reintento.
- **Riesgos residuales** documentados en el contrato: ancla del inventario activo, migración fallida con scripts nuevos, huella de ACL al revisar SHA256SUMS.txt y regla de Flyway consecutiva.
