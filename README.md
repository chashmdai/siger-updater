<p align="center">
  <img src="siger_updater/data/visual/emblema-320.png" alt="Emblema de SIGER" width="120" />
</p>

<h1 align="center">SIGER Updater</h1>
<p align="center"><strong>Defensoría de la Niñez</strong><br />Actualización local, supervisada y verificable de SIGER en Windows</p>

<p align="center"><a href="docs/CONTRATO-SIGER.md"><strong>Versión 1.0.7 · independiente de la versión de SIGER</strong></a><br />Un ejecutable para validación y producción · acreditación real de 1.0.7 pendiente · estado documentado al 04/12/2026</p>

<p align="center"><a href="#calidad-y-verificación">Calidad</a> · <a href="#estado-del-proyecto">Estado</a> · <a href="#qué-hace-el-actualizador">Capacidades</a> · <a href="#la-aplicación">Capturas</a> · <a href="#arquitectura">Arquitectura</a> · <a href="#seguridad">Seguridad</a> · <a href="#flujo-de-actualización">Flujo</a> · <a href="#compilación-y-pruebas">Compilación</a> · <a href="#operación">Operación</a> · <a href="#documentación">Documentación</a></p>

Una aplicación de escritorio en español para **actualizar una instalación local de SIGER sin improvisar**: verifica la entrega oficial, acredita la identidad propietaria, comprueba la instancia, separa cada etapa crítica en una autorización expresa y conserva una bitácora transaccional de todo lo que ocurrió.

La actualización real acreditada en validación es **SIGER 0.8.1 / esquema 24 → 0.9.1 / esquema 26** con la entrega oficial **A07** (versión 1.0.4). Desde 1.0.7 el actualizador no depende de la versión de SIGER: lo instalado se acredita contra la entrega activa y la candidata contra su registro, y una entrega que agregue, cambie o elimine scripts, o suba versión y esquema, no exige recompilarlo mientras respete el [contrato con SIGER](docs/CONTRATO-SIGER.md). Las entregas posteriores se registran en un catálogo protegido con su SHA-256 y su registro oficial. Las mutaciones las ejecutan exclusivamente los scripts oficiales de SIGER; el actualizador decide cuándo es seguro invocarlos y qué evidencia exigir antes y después. Desarrollo e implementación: **Nexbyte SpA**.

## Una actualización que se puede explicar

Actualizar un sistema que custodia antecedentes de niñas, niños y adolescentes exige algo más que ejecutar un script. Antes de detener el servicio hay que saber qué versión está activa, si el paquete es auténtico, si el respaldo se puede restaurar y quién autorizó cada paso.

SIGER Updater convierte ese procedimiento en una secuencia guiada. Cada etapa deja constancia en un diario SQLite con sincronización completa, cada operación crítica requiere una confirmación separada y cualquier discrepancia detiene el flujo en lugar de intentar repararla. Si algo se interrumpe, la aplicación clasifica la interrupción y preserva la evidencia; no repite etapas ni declara éxitos que no puede acreditar.

## Calidad y verificación

<p align="center">
  <a href="docs/PRUEBAS.md"><img alt="184 pruebas" src="https://img.shields.io/badge/Pruebas-184-236176?style=for-the-badge" /></a>
  <a href="docs/PRUEBAS.md#contrato-con-siger-107"><img alt="0 fallos en el corte 1.0.7" src="https://img.shields.io/badge/Fallos_del_corte-0-236176?style=for-the-badge" /></a>
</p>
<p align="center">
  <a href="tests/test_contracts.py"><img alt="Contratos y autorización: 34" src="https://img.shields.io/badge/Contratos_y_autorizaci%C3%B3n-34-435A64" /></a>
  <a href="tests/test_contrato_siger.py"><img alt="Contrato con SIGER: 38" src="https://img.shields.io/badge/Contrato_con_SIGER-38-435A64" /></a>
  <a href="tests/test_catalog.py"><img alt="Catálogo y entregas: 16" src="https://img.shields.io/badge/Cat%C3%A1logo_y_entregas-16-435A64" /></a>
  <a href="tests/test_journal.py"><img alt="Diario y supervisor: 43" src="https://img.shields.io/badge/Diario_y_supervisor-43-435A64" /></a>
  <a href="tests/test_files_runtime.py"><img alt="Archivos, ACL y PowerShell: 29" src="https://img.shields.io/badge/Archivos%2C_ACL_y_PowerShell-29-435A64" /></a>
  <a href="tests/test_frozen_supervisor.py"><img alt="Supervisor congelado: 11" src="https://img.shields.io/badge/Supervisor_congelado-11-435A64" /></a>
  <a href="tests/test_ui_flow.py"><img alt="Interfaz: 13" src="https://img.shields.io/badge/Interfaz-13-435A64" /></a>
</p>

**Resultados documentados al 04/12/2026** en Windows Server 2022, con Python 3.13 y pywin32 reales: 184 casos, 183 aprobados desde el código fuente y uno que se ejecuta sobre el binario construido. Las pruebas usan permisos, procesos, mutex y diarios de Windows en carpetas temporales; no son una medida de cobertura ni una ejecución CI. [Procedimiento y alcance](docs/PRUEBAS.md).

| Verificación | Resultado acreditado |
| :--- | :--- |
| Ensayo Windows/MySQL aislado | 1.0.7: 0.9.1 / 26 → 0.9.2 / 29 con las entregas A07 y B10 reales, MySQL 8.4.13 y scripts de la candidata. Scripts instalados conformes antes (44) y después (46) de la promoción, sin sobrantes; Flyway V27 a V29; restauración conforme, HTTPS UP y diario oficial COMPLETE. Antes, 0.8.1 / 24 → 0.9.1 / 26. Datos sintéticos en un laboratorio propio. |
| Aceptación real en validación | 1.0.4 actualizó la instancia de validación de 0.8.1 / 24 a 0.9.1 / 26: respaldo íntegro, 195 documentos verificados en el ensayo, HTTPS UP y diario COMPLETE. 1.0.6 bloqueó UV-0.9.2 antes de la parada; 1.0.7 corrige la causa y su acreditación real está pendiente. |
| Modalidad de servicios | Cadena oficial completa con servicios Windows, cuenta propietaria sin privilegios y la misma ocultación WMI de producción, validada con los contratos del actualizador. |
| Ejecutable portable | Archivos cotejados contra el manifiesto. El ejecutable inicia su supervisor desacoplado y valida la respuesta en el build, en el ZIP extraído con un entorno sin Python y en la copia protegida. |
| Regresión de UV-0.9.2 | El bloqueo de 1.0.6 («Un script instalado difiere de la entrega») se reprodujo con entregas sintéticas N → N+1 y quedó cubierto. Las mutaciones que vuelven a comparar con la candidata u omiten la huella de un script hacen fallar sus pruebas. [Contrato con SIGER](docs/CONTRATO-SIGER.md). |
| Regresión 1.0.2 | El fallo «El supervisor se bloqueó (ModuleNotFoundError)» se reprodujo en un ejecutable real y quedó cubierto por pruebas. [Causa y corrección](evidence/ENTREGA-1.0.3.md). |

---

## Estado del proyecto

> [!IMPORTANT]
> **Producción compatible, aún sin ejecución.** El mismo ejecutable reconoce el equipo de producción y su cuenta propietaria. En producción no se aceptan observaciones de ACL: la primera inspección exige que TI retire la escritura de Usuarios en el motor MySQL y que exista una entrega posterior a 0.9.1 registrada en el catálogo.

<p>
  <a href="docs/CONTRATO-SIGER.md"><img alt="Versión 1.0.7" src="https://img.shields.io/badge/Versi%C3%B3n-1.0.7-236176" /></a>
  <a href="docs/BITACORA.md"><img alt="Validación aceptada" src="https://img.shields.io/badge/Validaci%C3%B3n-Aceptada-236176" /></a>
  <a href="docs/DECISIONES.md#d09--perfiles-y-catálogo-de-entregas"><img alt="Producción compatible, sin ejecución" src="https://img.shields.io/badge/Producci%C3%B3n-Compatible%2C_sin_ejecuci%C3%B3n-946200" /></a>
  <a href="docs/PLAN.md"><img alt="Aceptación real pendiente de GO" src="https://img.shields.io/badge/Aceptaci%C3%B3n-Pendiente_de_GO-946200" /></a>
</p>

Estos indicadores enlazan a evidencia fechada; **no son sellos de certificación**. Los límites efectivos son:

| Ámbito | Estado |
| :--- | :--- |
| Paquete y distribución | **Acreditado.** Huella de la entrega, manifiesto de la distribución, ACL de la copia protegida y supervisor congelado conformes. |
| Actualización en validación | **Acreditada con 1.0.4.** 0.8.1 / 24 → 0.9.1 / 26 con la cuenta propietaria, observaciones de ACL aceptadas, respaldo, ensayo con 195 documentos, HTTPS UP y diario COMPLETE. |
| Versión 1.0.6 en validación | **Acreditada por el operador.** Autenticación con la cuenta propietaria, DPAPI 1/1, «Nueva actualización» tras una ejecución completa y etiqueta de entorno conformes. Bloqueó UV-0.9.2 en la inspección, antes de detener SIGER. |
| Versión 1.0.7 | **Ensayada; acreditación real pendiente.** Suite, mutaciones, ensayo aislado 0.9.1 / 26 → 0.9.2 / 29 y verificación previa contra la instancia real de validación conformes. UV-0.9.2 requiere autorización expresa y la ejecuta la cuenta propietaria. |
| Compatibilidad de producción | **Acreditada con evidencia de solo lectura.** Equipo, cuenta, DPAPI 5/5, servicios, MySQL 8.4.13, scripts idénticos a A07 e integraciones privadas. |
| ACL del motor en producción | **Pendiente de TI.** Usuarios hereda la creación de archivos y carpetas en D:\Herramientas\mysql-8.4. El actualizador bloquea hasta su corrección. |
| Observaciones de ACL | **Pendiente de revisión.** El supervisor detecta permisos amplios en la instancia y en el motor, y exige su aceptación expresa en validación. La regularización corresponde a TI. |
| Modalidad de servicios registrados | **Acreditada en laboratorio.** Servicios oficiales con cuenta propietaria sin privilegios; falta la primera ejecución en producción. |
| Cortes de sesión reales | **Pendiente.** RDP, cierre de sesión y reinicio tienen cobertura automatizada; falta su observación en un Windows de laboratorio. |
| Producción | **Sin ejecución.** Aprovisionamiento y corrección de ACL preparados y ensayados. Producción ya está en 0.9.1: la primera actualización requiere una entrega posterior registrada y un GO separado. |

## Qué hace el actualizador

| Para la persona que opera | Para la institución |
| :--- | :--- |
| Ventana de identificación compacta; la contraseña se escribe sólo en la consola de Windows. | Identidad propietaria acreditada por SID, perfil cargado, ausencia de privilegios administrativos y DPAPI. |
| Arrastrar o seleccionar el ZIP oficial, con verificación inmediata de su huella registrada. | Entrega oficial cotejada byte a byte contra su registro; scripts y sonda instalados acreditados contra la entrega activa. |
| Una etapa visible a la vez, con la acción vigente y la evidencia que la respalda. | Diario transaccional por ejecución, con estados, eventos, PID, sesión y arranque de Windows. |
| Confirmaciones separadas para detener, migrar y arrancar, con ventana y referencia. | Ventana de operación registrada con referencia, inicio y término UTC vinculados al SID y al paquete. |
| Revisión legible de permisos por identidad, SID, máscara, alcance y herencia. | Aceptación de ACL ligada a una huella; una concesión nueva detiene el flujo. |
| Consola en vivo y exportación de bitácora JSON. | Bitácora con huella de contenido; respaldos, ensayos y logs en una custodia privada. |

## La aplicación

Capturas de los widgets reales de PySide6 renderizados con el backend de Windows, la fuente Cabin y **estados, equipo y cuenta sintéticos**.

<table>
  <tr>
    <td width="34%"><img src="docs/capturas/01-identificacion.png" alt="Ventana de identificación con cuenta sintética" /></td>
    <td width="66%"><img src="docs/capturas/02-paquete.png" alt="Preparación de la actualización con la huella del paquete" /></td>
  </tr>
  <tr>
    <td><sub><strong>Identificación.</strong> Un solo botón abre la aplicación como cuenta propietaria; Windows solicita la contraseña.</sub></td>
    <td><sub><strong>Preparar.</strong> Comparación de versiones, entrega registrada y la siguiente acción disponible.</sub></td>
  </tr>
</table>

<table>
  <tr>
    <td width="60%"><img src="docs/capturas/03-revision-acl.png" alt="Precondiciones con observaciones de permisos pendientes" /></td>
    <td width="40%"><img src="docs/capturas/04-dialogo-acl.png" alt="Detalle de observaciones de permisos" /></td>
  </tr>
  <tr>
    <td><sub><strong>Permisos por revisar.</strong> El flujo se detiene hasta aceptar las observaciones de ACL.</sub></td>
    <td><sub><strong>Detalle de ACL.</strong> Identidad, SID, máscara, herencia y ruta de cada concesión.</sub></td>
  </tr>
</table>

<table>
  <tr>
    <td width="33%"><img src="docs/capturas/05-precondiciones.png" alt="Precondiciones conformes antes de la parada" /></td>
    <td width="33%"><img src="docs/capturas/06-consola.png" alt="Consola de ejecución durante la migración" /></td>
    <td width="33%"><img src="docs/capturas/07-resultado.png" alt="Actualización verificada" /></td>
  </tr>
  <tr>
    <td><sub><strong>Precondiciones conformes.</strong> Versión, motor y permisos acreditados antes de autorizar la parada.</sub></td>
    <td><sub><strong>Consola.</strong> Eventos del diario con hora UTC durante la ejecución.</sub></td>
    <td><sub><strong>Resultado.</strong> HTTPS UP, esquema acreditado y diario oficial COMPLETE, con toda la evidencia reunida.</sub></td>
  </tr>
</table>

## Arquitectura

```mermaid
flowchart TB
    Operador["Persona operadora · cuenta propietaria"]

    subgraph Distribucion["Distribución protegida · carpeta por versión"]
        Auth["Identificación · runas /profile"]
        UI["Interfaz PySide6 · etapas, evidencias y consola"]
        Sup["Supervisor desacoplado · mismo ejecutable"]
        PS["Adaptador PowerShell · 5.1 del sistema y 7.7 portable"]
        Auth -->|Evento de traspaso| UI
        UI -->|Solicitud| Sup
        Sup -->|Constancia de respuesta| UI
        Sup --> PS
    end

    subgraph Custodia["Custodia privada · propietario, SYSTEM y Administradores"]
        Diario[("Diario SQLite · ejecuciones y eventos")]
        Trabajo["Paquete, respaldo, ensayo y bitácoras"]
    end

    subgraph Instancia["Instancia SIGER de validación"]
        Scripts["Scripts oficiales · Stop, Backup, Restore-Check, Update, Start"]
        App["SIGER · JAR, HTTPS y configuración"]
        MySQL[("MySQL propio")]
        Scripts --> App
        Scripts --> MySQL
    end

    Catalogo["Catálogo protegido · entregas registradas"]

    Operador --> Auth
    Sup -->|Mutex global y transiciones| Diario
    Sup --> Trabajo
    PS -->|Invocación verificada| Scripts
    Catalogo -->|Entrega acreditada| Sup

    classDef principal fill:#eef6fa,stroke:#236176,color:#153945
    class Auth,UI,Sup,PS,Diario,Trabajo principal
    classDef oficial fill:#f2f8ef,stroke:#527543,color:#253e1b
    class Scripts,App,MySQL oficial
    class Catalogo principal
```

Azul: componentes del actualizador. Verde: componentes oficiales de SIGER, que el actualizador invoca pero no reemplaza. El catálogo sólo lo escriben Administradores y SYSTEM; el supervisor vuelve a cotejar la entrega en cada etapa. La interfaz nunca ejecuta operaciones: lanza el supervisor como un proceso separado, que sobrevive al cierre de la ventana y responde mediante una constancia privada.

| Componente | Responsabilidad |
| :--- | :--- |
| `launcher.py` | Punto de entrada único: interfaz, traspaso de identidad, supervisor y comprobaciones del ejecutable. |
| `siger_updater/operations.py` | Orquestación de etapas, precondiciones y postcondiciones de cada script oficial. |
| `siger_updater/journal.py` | Máquina de estados persistente y clasificación de interrupciones. |
| `siger_updater/runtime.py` | Identidad Windows, ACL, mutex global, huella de procesos y verificación de la distribución. |
| `siger_updater/files.py` | Lectura estricta de la entrega, rutas confinadas y JSON sin claves duplicadas. |
| `siger_updater/catalog.py` | Catálogo protegido de entregas, registro con autorización administrativa y versiones admitidas. |
| `siger_updater/powershell.py` | Ejecución de PowerShell con canal privado, catálogo de módulos propio y captura categorizada. |
| `siger_updater/approval.py` | Observaciones de ACL y ventana de operación. |
| `siger_updater/supervisor.py` | Constancias de respuesta y comprobación del supervisor desde el ejecutable congelado. |
| `siger_updater/ui.py`, `theme.py` | Interfaz en español con el lenguaje visual de SIGER. |

## Tecnologías

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&amp;logoColor=white" />
  <img alt="PySide6 6.10" src="https://img.shields.io/badge/PySide6-6.10-41CD52?logo=qt&amp;logoColor=white" />
  <img alt="pywin32 311" src="https://img.shields.io/badge/pywin32-311-435A64" />
  <img alt="PowerShell 5.1 y 7.7" src="https://img.shields.io/badge/PowerShell-5.1_%C2%B7_7.7-5391FE?logo=powershell&amp;logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-diario-003B57?logo=sqlite&amp;logoColor=white" />
  <img alt="MySQL 8.4" src="https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&amp;logoColor=white" />
  <img alt="PyInstaller 6.19" src="https://img.shields.io/badge/PyInstaller-6.19-435A64" />
  <img alt="Windows Server 2022" src="https://img.shields.io/badge/Windows_Server-2022-0078D4" />
  <img alt="pytest 9" src="https://img.shields.io/badge/pytest-9-0A9EDC?logo=pytest&amp;logoColor=white" />
</p>

| Capa | Implementación |
| :--- | :--- |
| Interfaz | PySide6 Essentials 6.10.2, fuente Cabin e iconos Lucide del frontend de SIGER, con sus licencias. |
| Plataforma Windows | pywin32 311: tokens, SID, ACL, mutex, sesiones WTS, eventos y tiempos de proceso. |
| Persistencia | SQLite con `synchronous=FULL` y transacciones `BEGIN IMMEDIATE`. |
| Scripts oficiales | Windows PowerShell 5.1 del sistema; PowerShell 7.7.0 portable con huella fijada para Restore-Check. |
| Distribución | PyInstaller 6.19 en carpeta, sin autoextracción, con manifiesto SHA-256 de cada archivo. |
| Pruebas | pytest 9 sobre APIs reales de Windows, más un ensayo aislado con MySQL 8.4. |

## Seguridad

- **La contraseña nunca pasa por la aplicación.** `runas /profile` abre otra instancia como cuenta propietaria. El supervisor acredita SID, perfil cargado, colmena de registro, ausencia de pertenencia a Administradores y descifrado DPAPI con la sonda oficial.
- **Equipo, raíz y perfil fijados.** El binario sólo opera los perfiles declarados de validación y producción, cada uno en su equipo, con su cuenta, raíz y dirección. Sólo validación admite aceptar observaciones de ACL.
- **Distribución verificable.** La copia protegida pertenece a Administradores, con ACL protegida. Al iniciar se cotejan las ACL y el SHA-256 de cada archivo contra el manifiesto.
- **Autorización por etapa.** Detener, migrar y arrancar requieren confirmaciones distintas. La parada registra una ventana con referencia y término UTC.
- **Confinamiento.** Rutas canónicas en una sola unidad, sin enlaces ni puntos de reanálisis. Custodia privada por ejecución, temporales de MySQL bajo control y lanzamientos con rutas y argumentos explícitos.
- **Integridad de la entrega.** Huella del ZIP registrada en el binario o en el catálogo protegido, inventario interno, JAR activo y candidato, scripts y sonda instalados contra el SHA256SUMS.txt de la entrega activa (anclado a su JAR y su manifiesto) y binarios de Java y MySQL con firmante Authenticode.
- **Fallar de forma segura.** Ante cualquier discrepancia el flujo se bloquea con la evidencia preservada. Desde la frontera de migración, incluso un lanzamiento indeterminado se trata como una posible modificación del esquema.

Estos mecanismos describen la implementación; **no constituyen una certificación externa**. La revisión independiente está pendiente. [Decisiones y límites de confianza](docs/DECISIONES.md).

## Flujo de actualización

```mermaid
flowchart LR
    N([NUEVA]) -->|Inspeccionar paquete e instancia| I[INSPECCIONADA]
    I -->|Aceptar ACL · Verificar precondiciones| P[PREPARADA]
    P -->|Autorizar parada| D[DETENIDA]
    D -->|Generar respaldo| R[RESPALDADA]
    R -->|Ensayar restauración| E[ENSAYADA]
    E -->|Autorizar actualización| A[ACTUALIZADA]
    A -->|Autorizar arranque| C([COMPLETA])

    classDef critica fill:#fdf0f1,stroke:#9c1f2b,color:#5c1219
    class D,A,C critica
```

| Etapa | Qué acredita | Script oficial |
| :--- | :--- | :--- |
| Inspeccionar | Huella de la entrega, release, descriptor de la instancia, rutas y ACL. | — |
| Verificar | Versión y esquema instalados con JAR acreditado, en ejecución; motor propio, modalidad, DPAPI y espacio libre. | Sondas de lectura |
| **Detener** | Ventana vigente y sin usuarios; instancia detenida con la misma topología. | `Stop.ps1` |
| Respaldar | Respaldo coherente en una carpeta nueva y privada, con constancia propia. | `Backup.ps1` |
| Ensayar | Restauración en un esquema nuevo del MySQL propio y documentos verificados. | `Restore-Check.ps1` |
| **Actualizar** | Esquema de la candidata, migraciones de Flyway exactas y diario oficial PENDING_START; frontera persistida antes de invocar. | `Update.ps1` |
| **Arrancar** | Scripts conformes con la entrega promovida; HTTPS UP, versión y esquema de la candidata, diario COMPLETE y modalidad original. | `Start.ps1` |

En negrita, las etapas críticas con confirmación expresa. Cada transición queda EN_CURSO antes de lanzar el script. Ante un reinicio, un cierre de sesión o la desaparición del supervisor, la ejecución se bloquea y requiere revisión manual. [Máquina de estados e interrupciones](docs/DECISIONES.md#d04--máquina-de-estados-e-interrupciones).

## Compilación y pruebas

En Windows x64, con el proyecto en la unidad D:, CPython 3.13 x64 y un entorno virtual instalado desde `requirements-build.txt`:

```powershell
$env:TEMP = 'D:\siger-updater\.tools\tmp'
$env:TMP = $env:TEMP
$env:PYTHONDONTWRITEBYTECODE = '1'

.venv\Scripts\python.exe -m pytest -q --basetemp .lab\pytest-local
.venv\Scripts\python.exe scripts\Render-UI.py --screenshots evidence\ui
.\scripts\Build.ps1
```

`Build.ps1` descarga, si hace falta, PowerShell 7.7.0 x64 desde la publicación oficial y exige su huella SHA-256 y la firma Authenticode de Microsoft. El build genera el manifiesto y comprueba el ejecutable con `--version`, `--comprobar-interfaz` y `--comprobar-supervisor`. La entrega se detiene si el supervisor congelado no responde conforme.

<details>
<summary><strong>Comprobar una distribución construida</strong></summary>

```powershell
$env:SIGER_UPDATER_DIST = 'D:\ruta\SIGER Updater'
.venv\Scripts\python.exe -m pytest -q --basetemp .lab\pytest-congelado tests\test_frozen_supervisor.py
& "$env:SIGER_UPDATER_DIST\SIGER Updater.exe" --comprobar-supervisor D:\siger-updater\.lab\comprobacion-nueva
```

La comprobación trabaja sólo en la carpeta nueva que crea. No toma el mutex operativo ni abre la custodia, la instancia o sus scripts. El ensayo Windows/MySQL aislado requiere las entregas oficiales y un motor MySQL 8.4 dedicado; ver [Pruebas reproducibles](docs/PRUEBAS.md#ensayo-windowsmysql-aislado).

</details>

## Operación

1. **Aprovisionar.** TI verifica las huellas del ZIP y del manifiesto por un canal confiable y ejecuta `Guias\Aprovisionar-Portable.ps1` como administrador. Cada versión queda en su propia carpeta protegida; la anterior se preserva.
2. **Identificarse.** Elegir **Abrir como cuenta propietaria** y completar la autenticación en la consola de Windows. Comprobar **DPAPI acreditada**.
3. **Inspeccionar.** Seleccionar el ZIP oficial, confirmar que su huella es conforme y elegir **Inspeccionar paquete e instancia**. Revisar y, en validación, aceptar las observaciones de ACL.
4. **Verificar y detener.** Comprobar las precondiciones y autorizar la parada con la referencia y el término de la ventana.
5. **Respaldar, ensayar, migrar y arrancar.** Cada paso exige la constancia del anterior y una confirmación propia.
6. **Conservar.** Exportar la bitácora y custodiar el respaldo, el esquema de ensayo, el descriptor anterior y los logs.

Ante un bloqueo, conservar la custodia, el diario oficial y los logs. El actualizador no repara Flyway, no borra diarios ni reintenta etapas. [Manual de operación](docs/MANUAL.md).

## Documentación

| Lectura | Referencia |
| :--- | :--- |
| Manual de operación | [Preparar, ejecutar y atender bloqueos](docs/MANUAL.md) |
| Producción | [Aprovisionamiento de 1.0.6](docs/APROVISIONAMIENTO-PRODUCCION.md) · [corrección de ACL del motor MySQL](docs/PROCEDIMIENTO-ACL-MYSQL.md) |
| Contrato con SIGER | [Lo que el actualizador exige de cada entrega, con su dueño y archivo:línea](docs/CONTRATO-SIGER.md) |
| Arquitectura y decisiones | [Autoridades, identidad, autorización, estados, confinamiento y empaquetado](docs/DECISIONES.md) |
| Pruebas reproducibles | [Suite, supervisor congelado, ensayo aislado y pendientes de aceptación](docs/PRUEBAS.md) |
| Diseño visual | [Lenguaje visual de SIGER aplicado al escritorio](docs/DISENO.md) |
| Plan y bitácora | [Hitos](docs/PLAN.md) · [bitácora de implementación](docs/BITACORA.md) |
| **Entrega vigente** | [SIGER Updater 1.0.6](evidence/ENTREGA-1.0.6.md) · 1.0.7 en acreditación |
| Entregas anteriores | [1.0.0](evidence/ENTREGA.md) · [1.0.1](evidence/ENTREGA-1.0.1.md) · [1.0.2](evidence/ENTREGA-1.0.2.md) · [1.0.3](evidence/ENTREGA-1.0.3.md) · [1.0.4](evidence/ENTREGA-1.0.4.md) · [1.0.5](evidence/ENTREGA-1.0.5.md) · [inventario de calificación](evidence/INVENTARIO-ACEPTACION.md) |

Las entregas conservan su fecha y alcance. Los ensayos de laboratorio no acreditan por sí mismos una actualización real; la aceptación en validación y la habilitación de producción requieren autorizaciones separadas.

---

**Institución destinataria:** Defensoría de la Niñez.<br />
**Desarrollo e implementación:** Nexbyte SpA.<br />
**Aplicación:** SIGER Updater · actualización local supervisada de SIGER para Windows.
