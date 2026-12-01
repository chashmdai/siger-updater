# Corrección de la ACL del motor MySQL en producción

Hallazgo de la entrega 1.0.5. En DDN-SIGER, Usuarios hereda la creación de archivos y carpetas (0x2 y 0x4) en `D:\Herramientas\mysql-8.4`, `bin` y doce subcarpetas de `lib`. Cualquier usuario local podría colocar una DLL junto a `mysqld.exe`, que corre como `svc-siger`. SIGER Updater no acepta observaciones de ACL en producción y bloquea la inspección hasta que se corrija.

La corrección deja a Usuarios lectura y ejecución heredables y retira cualquier otra concesión de Usuarios en esa carpeta. No cambia `D:\`, `D:\Herramientas`, otras herramientas, la instancia de SIGER ni los servicios. Los procesos de MySQL en ejecución no se ven afectados y `svc-siger`, que pertenece a Usuarios, conserva la lectura y ejecución del motor. No requiere detener SIGER.

## Guion

`scripts\Corregir-ACL-MySQL.ps1`, en Windows PowerShell elevada, en DDN-SIGER. Copia el guion a `D:\Diagnostico-SIGER-Updater` y coteja su SHA-256 con el de la entrega.

| Modo | Efecto |
|---|---|
| `Verificar` | Solo lectura. Lista concesiones de escritura fuera de SYSTEM, Administradores y TrustedInstaller. Código 1 si hay hallazgos. |
| `Corregir` | Comprobación previa, respaldo y modificación acotada con verificación posterior. Se detiene sin cambios si alguna concesión proviene de otra identidad distinta de Usuarios. |
| `Restaurar` | Devuelve la ACL respaldada con `icacls /restore` y compara la raíz y el inventario. |

Solo opera `D:\Herramientas\mysql-8.4` en DDN-SIGER. Antes de actuar exige una sesión administrativa elevada, una ruta sin enlaces y `mysqld.exe` con firma válida de Oracle.

## Pasos

1. Comprobación previa:

        powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\Diagnostico-SIGER-Updater\Corregir-ACL-MySQL.ps1 -Modo Verificar

   Resultado esperado: hallazgos solo de `BUILTIN\Usuarios`, con máscaras 0x00000002 y 0x00000004.

2. Corrección:

        powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\Diagnostico-SIGER-Updater\Corregir-ACL-MySQL.ps1 -Modo Corregir

   El guion respalda en una carpeta nueva `D:\Diagnostico-SIGER-Updater\acl-mysql-<fecha>`:
   - `acl-original.txt`, con la ACL de cada elemento (`icacls /save`), y su SHA-256;
   - `raiz-original.sddl`;
   - `inventario.txt`, con ruta, tamaño, fecha y SHA-256 de cada `.exe` y `.dll`.

   No modifica nada si el respaldo no cubre todos los elementos. Después aplica, solo en la carpeta del motor:

        icacls D:\Herramientas\mysql-8.4 /inheritance:d
        icacls D:\Herramientas\mysql-8.4 /remove:g *S-1-5-32-545
        icacls D:\Herramientas\mysql-8.4 /grant *S-1-5-32-545:(OI)(CI)RX

   La verificación posterior exige cero hallazgos, lectura y ejecución heredable para Usuarios, el inventario sin cambios y el mismo estado de `SIGERMySQL`. Termina con «Corrección conforme.».

3. Verificación independiente: repite el modo `Verificar` (código 0) y conserva la carpeta de respaldo con la bitácora de producción. En la próxima ventana, la inspección de SIGER Updater 1.0.5 vuelve a evaluar estas ACL.

## Vuelta atrás

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\Diagnostico-SIGER-Updater\Corregir-ACL-MySQL.ps1 -Modo Restaurar -Respaldo D:\Diagnostico-SIGER-Updater\acl-mysql-<fecha>

Restaura la ACL de todos los elementos y confirma que la raíz es igual al respaldo y que el inventario no cambió.

## Ensayo

Se ensayó el 2026-12-01 en réplicas con el patrón de producción (`.lab\servicios-bfbe07ec`), con Windows PowerShell 5.1 y el modificador `-Ensayo`:

- antes de corregir, 7 hallazgos de Usuarios;
- corrección: respaldo de 10 de 10 elementos, 0 hallazgos, Usuarios con lectura y ejecución, inventario sin cambios;
- segunda corrección: sin cambios;
- restauración: raíz igual al respaldo e inventario sin cambios;
- con una concesión de Usuarios autentificados: se detuvo sin respaldo ni cambios;
- fuera de DDN-SIGER sin `-Ensayo`: rechazado antes de actuar.

La regla estricta de SIGER Updater también acepta la carpeta del motor, `bin` y `lib` corregidos.
