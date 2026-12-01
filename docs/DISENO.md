# Diseño visual de SIGER Updater

La vista principal adopta la estructura del SIGER institucional en una operación de escritorio. La franja con el entorno permanece visible. El lateral blanco reúne el emblema, la secuencia de etapas y la identidad Windows. El área de trabajo agrupa la comparación de releases, el ZIP y la acción vigente. Las pestañas Evidencias y Consola forman parte de la misma superficie.

El área de trabajo usa Cabin y las superficies de tokens.css. El azul profundo identifica la acción principal. Ámbar señala el entorno de validación y permisos por revisar. Verde acompaña resultados acreditados y ciruela roja se reserva para confirmaciones críticas y bloqueos. La cinta de marca mantiene los colores y orden del shell de SIGER. Los iconos complementan rótulos y estados escritos.

La identificación es una ventana compacta con el emblema institucional y un único botón de acceso. El aviso entre ese botón y el encabezado indica el estado de Windows. El resultado final mantiene visible la transición de versiones y reúne las evidencias de la candidata y de su arranque.

## Recursos incorporados

- Emblema original de SIGER desde frontend/src/assets/emblema-320.png, sobre fondo blanco y con proporciones intactas.
- Cabin desde frontend/src/assets/fonts/cabin-latin-wght.woff2, descomprimida a TrueType para Qt y distribuida con OFL-Cabin.txt. Se carga de forma local.
- Iconos de la versión de Lucide usada en el frontend de SIGER, incluidos con su licencia. La geometría se conserva y la tinta sigue el estado del control.

Referencias de solo lectura en C:\sigera. Se revisaron el manual de brand, los tokens, el shell, Login, Icon, los estilos de componentes y los diálogos del frontend. Las capturas se generan a partir de los widgets reales con Windows y estados de prueba mediante scripts/Render-UI.py.
