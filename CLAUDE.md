# Contexto del proyecto: IP Fija Optimizacion

Usuario: Danner (Bogotá, Colombia). Escribe en español; responde siempre en español, claro y directo.
Trabaja en Puesta en Marcha (aprovisionamiento FTTx/GPON) para Claro Colombia. Es tecnólogo en desarrollo de software.
Sistema: Windows. Python 3 (py3) para la interfaz y los lectores; SecureCRT Portable ejecuta el script con Python 2.7 embebido.

## Qué hace la aplicación
Automatiza el aprovisionamiento de **IP fija FTTx** (solicitudes HAC/ZAC):
1. Una solicitud llega a una lista de **SharePoint** ("Asignar PEM": Seguimiento Expertos y Estándar - Solicitud IP Fija FTTx Campo).
2. El técnico se **autoasigna** la solicitud. Una cuenta **RR** (solo dígitos) identifica el caso.
3. Llega un **correo en Outlook** con la plantilla de la solicitud (SOLICITUD ID, MAC o serial, etc.).
4. El **script de SecureCRT** configura equipos (jump host, OLT/capa 2, capa 3) y la **GUI** (tkinter) maneja cola, historial, ajustes y centro de control.
5. Se documenta en Forms/portal (Playwright) y se escribe **Est_Seg** en SharePoint: Exitosa / No exitosa / Escalamiento.
   Solo se autoasigna otra solicitud cuando todas las propias están en esos estados.

## Estructura
- `SCRIPT_HAC_ZAC_UNIFICADO.py`: script de SecureCRT (py2.7). Recibe los datos por archivos JSON en la carpeta de datos.
- `hac_zac_gui.py` + `hac_zac/`: interfaz (pestañas Operación, Cola, Historial, IP Capa 2, Admin, Ajustes) y núcleo.
  - `cola.py` (cola.json con bloqueo entre procesos, estados `asignada/en_proceso/por_documentar/terminada`, pedidos de Est_Seg a SP), `servicio.py`, `plantilla.py`, `sesion.py` (latido de la ventana y `caso_entrante.json`), `forms_bot.py` (Playwright), `panel*.py`, `adaptable.py` (escala/DPI y scroll), `credenciales.py`, `log.py` (hac_zac.log rotativo).
- `servidor_central.py` + `hac_zac/reparto.py` (lógica pura) + `hac_zac/central_cliente.py` (latido de la app del PEM cada 15 s):
  reparto central por HTTP con token por PEM; el central tiene la única sesión de SharePoint. Fase 1 del sistema central.
- Fase 3: `hac_zac/agente.py` (lógica pura, barreras en código; la IA solo clasifica), `hac_zac/whatsapp.py` (Cloud API,
  firma X-Hub-Signature-256, transporte Consola), `hac_zac/ia.py` (Azure OpenAI por REST; token de `az` o api key),
  `chat_tecnico.py` (simulador). Rutas del central: /latido, /mensaje (PEM→técnico literal), /whatsapp (webhook).
- `hac_zac/presencia.py` (en línea/ausente/desconectado por carpeta compartida de OneDrive, `carpeta_equipo`),
  `hac_zac/tiempos.py` (límite Claro 15 / neutras 30 min desde la asignación; justificación obligatoria al documentar:
  fotos o observación o "Demora por parte del PEM"; `DialogoDemora` en panel.py), pestaña Equipo (`PanelEquipo`).
- Instalador: `armar_instalador.py` (zip con programa + copia del Python 3.15 local sin pip/pruebas) e
  `instalar.py` (lo corre INSTALAR.bat; no pisa datos del usuario; detecta SecureCRT/sesión por IP del jump host).
  `iniciar_hac_zac.py`/`INICIAR_HAC_ZAC.bat`: SecureCRT /S sesión /SCRIPT (con Portable llama al SecureCRT interno /F Data\Config).
- Estados/causas: `hac_zac/causas.py` (tabla No exitosa/Escalamiento por red), `estados.a_sp` ("No Exitosa",
  "Sin Asignar"), `DialogoResultado` en panel.py, `sp_lector.cambios_estado`/`JS_ESTADO` (Est_Seg + causa + nota
  agregada a Observaciones), `JS_LIBERAR` + `cola.pedir_liberar` (Sin Asignar, no se retoma 3 h).
- Reparto del admin: `hac_zac/reparto_equipo.py` (lógica pura + reparto.json + PIN), `sp_lector.repartir_equipo`
  (en cada vuelta si ajustes rol_admin + admin_repartir; admin_simular por defecto True), `PanelAdmin` (pestaña solo con
  rol_admin). Liberar deja nota "PEM X: liberó la solicitud" en Observaciones. `admin_agente.py` quedó obsoleto.
- `sp_lector.py`: lee la lista de SharePoint con Selenium y escribe estados (REST/ETag). Vuelta cada 6 s (`CADA_S`); recarga la página cada 5 min o tras un error.
- `correo_lector.py`: busca en Outlook web la cuenta RR, abre los correos y confirma el SOLICITUD ID exacto antes de guardar la plantilla. Cada 5 s con pendientes, si no cada 60 s (`espera_siguiente`); no reabre correos de otra solicitud (`YA_VISTOS`); recarga la bandeja cada 5 min.
- `portal_csr.py`: consulta del Support Portal por serial o MAC.
- `navegador.py`: abre Chrome con perfil persistente en `%LOCALAPPDATA%\hac_zac\`; mostrar u ocultar ventana moviéndola fuera de pantalla (no headless).
- `ms_login.py` / `ms_numero.py`: inicio de sesión automático de Microsoft y ventana con el número de MFA.
- `hac_zac_dpapi.py`: cifrado DPAPI de las claves de `credenciales.json` (py2.7 y py3, sin dependencias).
- `tests/`: 51 pruebas (`py -3 -m unittest discover -s tests`; pytest no está instalado).

## Reglas de trabajo
- No usar OneDrive para perfiles de Chrome (rompe el arranque); por eso están en `%LOCALAPPDATA%`.
- Las credenciales se escriben en Ajustes (se guardan cifradas con DPAPI) y nunca en el código ni en el repositorio;
  `tests/test_seguridad.py` falla si el script trae una clave. Los datos de trabajo (`historial_capa2.json`, cola, ajustes,
  credenciales, registros) están en `.gitignore`.
- Python 3.15 con Tk 9: no mezclar `pack` y `grid` en el mismo contenedor.
- No hay SecureCRT, Chrome, SharePoint ni Outlook reales en el entorno de pruebas de Claude: lo que dependa de ellos se prueba con simulaciones y el usuario lo verifica en su PC. Dilo con claridad al entregar.
- Antes de cambiar la GUI, mantener la compatibilidad con pantallas y escalas distintas (`adaptable.py`).
- Correr las pruebas antes de entregar. Cambios en una rama `claude/...`, no directo en `master`.

## Estado actual (2026-11-17)
- Historial de Git reiniciado (tenía credenciales y datos de red); el repo debe quedar privado y las claves viejas cambiadas.
- Ventana cortada al abrir: causa real en `adaptable.py` (Scrollable no se enteraba del contenido que crecía). Arreglado; falta confirmar en el PC.
- Sin verificar en sistemas reales: selectores de Outlook, columnas de escritura en SharePoint, arranque de Chrome, descifrado DPAPI dentro de SecureCRT.
  Outlook: `py -3 correo_lector.py --una --debug` genera `outlook_debug_diagnostico.txt` (sin datos de clientes) y otros archivos de depuración.
- Fases 1 (reparto central) y 2 (correo central: `hilo_correo` en servidor_central.py reutiliza `correo_lector.revisar` con
  `pendientes`/`guardar` propios; el latido entrega `_correo`) hechas; falta probar con SharePoint/Outlook reales. Fase 3 (agente WhatsApp) hecha en simulación; falta app de Meta + ngrok y la IA real.
- Pendiente: Microsoft Graph para SharePoint/Outlook (requiere app en Entra ID por TI), partir el script de SecureCRT en módulos probables.

- Azure CLI del PC está dañado (`No module named 'knack.cli'`): reinstalar o usar api_key en ia.json.

## Proyecto aparte: agente de técnicos (`agente_tecnicos.zip`, no está en este repositorio)
Agente de IA que responde a técnicos (y luego por WhatsApp): lee el estado de la solicitud en SharePoint (asignada, exitosa, no exitosa, escalamiento).
- Rol **técnico**: recibe información de su caso.
- Rol **PEM**: da la observación (no exitosa/escalamiento) y el direccionamiento/IP final; el agente luego pregunta al técnico si todo quedó en orden.
- Azure del usuario: Foundry `foundry-danner`, proyecto `proj-default`, despliegue `gpt-5-mini`, autenticación con Entra ID (`az login`, rol Cognitive Services OpenAI User o Azure AI User).
- Barreras en código, no en el modelo: datos limitados por teléfono, direccionamiento literal, no inventar IPs.
- Pendiente: que `probar_ia` funcione con Azure, conectar el SharePoint real (Graph o Power Automate), WhatsApp Business API, alojarlo en Azure.
- Reportes (`hac_zac/reportes.py`): CSV `;` UTF-8-BOM en `<carpeta_equipo>/reportes/<tipo>_<AAAA-MM>_<PEM>.csv`
  (pausas, conexion, solicitudes), un archivo por PEM para evitar conflictos de OneDrive; pendientes locales si no
  hay carpeta. Pausa del PEM (`presencia.poner_pausa/quitar_pausa/cerrar_pausa_vencida`, `DialogoPausa`), origen
  de la solicitud en la cola (`cola.poner_origen`: auto/admin/sharepoint). Pestaña Reportes (`PanelReportes`, solo admin).
- Solo los administradores asignan (reparto en la pestaña Admin): el lector del PEM ya no se autoasigna
  (`cola.auto_asignar_configurado()` es False). PIN de admin fijo (`reparto_equipo.PIN_ADMIN`, solo la huella).
  Equipo/Admin muestran `presencia.situacion`: En proceso (con la solicitud), Disponible, En pausa, Ausente, Desconectado.
- Turnos (`hac_zac/turnos.py`): franja semanal por PEM (temprano A/B, medio C/D, tarde E/F; sábado = B/D/F; domingo
  sin turno); solo recibe en turno, corte 1 min antes de salir, aviso 10 min antes si tiene una abierta.
  Lista de PEM compartida en `<carpeta_equipo>/roster.json` (`reparto_equipo.roster/agregar/poner_franja`).
  Varios admin: reparte uno (`debo_repartir`, LIDER_S 90 s) y otro lo toma si se detiene; respaldo de PEM en turno
  tras RESPALDO_MIN 5 min sin admin (`respaldo_activo`, ajuste `admin_respaldo`). Reasignar desde Admin
  (`cola.pedir_reasignar` → `sp_lector.JS_REASIGNAR`; el PEM anterior la suelta con `cola.soltar_si_ya_no_es_mia`).
- Ritmo del reparto (`reparto_equipo.RITMO`/`en_descanso`): el PEM que acaba de cerrar (Modified de SP) descansa
  1 min 30 s con 1-3 libres, 45 s con 4, nada con 5+ (de una).
- Contingencia (`hac_zac/panel_emergencia.py`, pestaña «Contingencia», `PanelContingencia`): Guía de emergencia (`GUIA`, comandos iguales
  al script; prueba en test_ritmo_buscador) y Buscador de IPs por nodo (`hac_zac/buscador_ips.py`: lee el .xlsx sin
  openpyxl; índice sin datos de clientes en `<carpeta_equipo>/buscador_ips.json`; «Actualizar Excel…»).
- Al fallar/cancelar (vista de proceso): «↻ Volver a intentar» (`_reintentar` relanza `_iniciar`), «Copiar solicitud» y
  «Copiar datos para reportar» (`plantilla.datos_reporte`: RR / REGIONAL / ALIADO). En la plantilla también «Copiar datos
  de reporte». Tarjeta «Para entrar a la ONT»: Cliente (`plantilla.descripcion_cliente` = NOMBRE_RR, igual que el script)
  y «Con BRIDGE» (NOMBRE_RR_BRIDGE) si la cuenta lleva bridge.
- Final que no se pierde: al volver a «esperando» el script manda `ultimo` (copia del fin/error/cancelado); la
  ventana lo recupera con `final_perdido` si estaba ocupada y no vio el final (antes quedaba pegada en «Verificando y
  cerrando»). `_poll` ya no se detiene si falla al mostrar (queda en hac_zac.log). Prueba: test_fin_perdido.
- Serial o MAC (`es_mac` del script = `tipo_valor` de la ventana): MAC solo si son 12 hexadecimales y sin prefijo de
  serial (SCOM, ZTE, HWTC, FHTT, ALCL…); lo demás es serial. Solicitud compacta (`plantilla.compactar_solicitud` /
  `extraer_solicitud`): sin blancos de sobra, dos tras el encabezado y uno antes de PROPIEDAD RED, SERVICIO SOBRE ATP,
  CUENTA RR, ALIADO, CANTIDAD DE IPs y FECHA SOLICITUD; en la caja al pegar, en la plantilla y al copiar. Prueba: test_serial_formato.
- Navegador oculto (Ajustes «Ver navegador» apagado): fuera de pantalla y sin botón en la barra de tareas
  (`navegador.barra_de_tareas`: WS_EX_TOOLWINDOW por Win32/ctypes); vuelve solo al iniciar sesión. Probado con Chrome real.
- Al abrir (`App._preguntar_inicio`, `panel.DialogoInicio`): 1a vez el nombre de `reparto_equipo.EQUIPO` (+ roster);
  una vez por día (lun-sáb) el turno A-F por lista (`turnos.lista_turnos`) → franja en roster (`poner_mi_turno`);
  lo elegido queda en `turno_hoy.json` (`reparto_equipo.turno_elegido_hoy`) aunque cierre la app. Clic en el estado del encabezado = cambiar turno.
- Fin de turno con una abierta: la termina (ya no es «huérfana» en Admin salvo desconectado); el tiempo tras la salida
  es hora extra. `hac_zac/horas_extra.py` (extra.json): «Terminando solicitud» automática y «Voluntaria» (botón
  «⏱ Horas extra» fuera de turno, `DialogoExtra`; recibe hasta 15 min antes; `reparto_equipo.extras_por_nombre`).
  Reporte `horas_extra_<mes>_<PEM>.csv`; Reportes muestra horas extra del día y del mes. Prueba: test_turnos_extra.
- Horas extra: SOLO las voluntarias. Terminar una solicitud después del turno se permite pero NO cuenta.
- Observaciones en SP: solo la observación del PEM (sin fecha/PEM/estado/causa; `sp_lector.cambios_estado`).
  Sin botón «Liberar» en la Cola. Pausas de 7/15/60 min (`presencia.MINUTOS_PAUSA`); motivo «Asuntos personales» en vez de «Baño».
- Reportes: `reportes/<PEM>/<AAAA-MM>/Solicitudes|Pausas|Conexion|Horas extra.csv`; los archivos sueltos de antes
  se mueven solos (`reportes.migrar`, al leer).
- Conteo de la cola: el lector de SP deja `sp_conteo.json` en cada vuelta (`cola.guardar_conteo`); la pestaña Cola lo
  muestra cada 3 s (`texto_conteo`: sin asignar, la más vieja, en proceso). Presencia: una fila por PEM (la más
  reciente) y cada app borra sus copias en conflicto de OneDrive (`presencia.limpiar_copias`). Prueba: test_cola_presencia.
- Abierta desde el script (`PanelCola(desde_script=True)`): el flujo arranca siempre al abrir; la casilla queda fija.
  Detener el flujo o un lector pide confirmación con aviso (`panel_centro.confirmar_detener`, por defecto «No»).
  Prueba: test_flujo_automatico.
- «↻ Reiniciar flujo» (`PanelCola._reiniciar`, visible con el flujo encendido): apaga y reabre los lectores en 3 s, sin
  la alerta de Detener; al cambiar «Ver navegador» con el flujo encendido ofrece reiniciar (`_cambio_ver`).
- Fallas del ACS (Support Portal): no encuentra MAC/serial (`portal_csr` codigo «no_encontrado» → `PortalNoEncontrado`)
  → «NO SE PUDO SACAR DATOS DEL CLIENTE MAC O SERIAL NO ENCONTRADA»; encuentra la ONT sin datos del cliente →
  «ONT MAL APROVISIONADA, no se cuenta con los datos al cliente»; ambos + RR / REGIONAL / ALIADO (`falla_acs` en el
  script, `plantilla.reporte_falla`/`motivo_acs` en la ventana: título en grande y «Copiar datos para reportar»).
- Plantillas cerradas: SOLO en `reportes/SOLICITUDES` (ya no hay carpetas Exitosas/No exitosas/Escalamiento por PEM;
  `ordenar_existentes` mueve las de antes y quita esas carpetas).
  Prueba: test_acs_carpetas.
- SOLICITUDES (carpeta que creó el equipo en `reportes`): cada cierre también deja la plantilla en
  `reportes/SOLICITUDES/<11 Noviembre 2026>/<20>/<solicitud>_<RR> - <Resultado> - <PEM>.txt` (`carpeta_dia`); el mes
  nuevo se crea solo. `reportes.ordenar_existentes` copia las que ya había. `leer` ignora esa carpeta.
- Fin de turno: corte `turnos.CORTE_MIN` = 1 min (deja de recibir 1 min antes de salir).
- Paso 2 (A9K): `login_a9k` entra SIEMPRE con `SSH_A9K` (OPENSSL_ENABLE_SHA1_SIGNATURES=1 + KexAlgorithms/HostKey/
  Pubkey/Ciphers viejos) a A9KTRIARA2 con el usuario y la clave de Ajustes (`comando_a9k`). «Unable to negotiate» / «no
  matching» fallan rápido; la lectura del BGP tiene límite (90 s). Prueba: test_paso2_a9k.
- Rol de administrador: activarlo con el PIN prende el reparto de verdad (`admin_repartir` True, `admin_simular` False);
  quitarlo lo apaga. Las casillas de Admin siguen a los ajustes (`_sincronizar_casillas`). La Cola avisa en rojo si soy
  admin y el reparto está apagado o en simulación (`panel_centro.aviso_reparto`). Prueba: test_admin_reparto.
- Mejoras PEM (2026-11-26): alerta de asignado (`PanelCola._avisar_nuevas` → `App._alerta_asignada`: sonido, al frente
  y aviso); descanso entre cuentas LO ESCOGE CADA PEM en Ajustes («Mi tiempo entre cuentas», ajuste `mi_descanso`,
  pocas/cuatro/muchas en s; se publica en su presencia y el reparto lo usa por PEM: `descansos_por_nombre`, `por_pem`); tiempo de gestión se repinta al abrir otra cuenta y cada 5 s (`_pintar_tiempo`);
  documentar obligatorio (`cola.pendiente_de_documentar`: no se procesa otra con una «por documentar");
  Historial por días (◀ fecha ▶ / Hoy / Todas, `fecha_historial`) y «Retomar como soporte…» (justificación
  obligatoria, `DialogoSoporte`, `Servicio.puede_retomar`/`retomar_soporte`, máx. 24 h desde el cierre; reporte
  «Retomada como soporte» y el cierre sale «Soporte»); SOLICITUDES guarda SOLO las exitosas; Ajustes «Inicio de
  sesión al A9K» largo (defecto) / normal (`a9k_inicio`, el script lo lee con `leer_ajuste`); si falla el paso 2,
  el PEM puede escribir la IP del Capa 3 a mano (`pedir_capa3_manual`, `UI.preguntar_texto`). Prueba: test_mejoras_pem.
- `servicio.AJUSTES_DEFECTO` debe tener TODA clave nueva de ajustes: `cargar_ajustes` descarta las que no están (pasó con
  `a9k_inicio`, `mi_descanso`, `admin_respaldo`). Prueba: test_mejoras_pem.PruebasAjustesPersisten.
- Tiempo entre cuentas del PEM: de 0 a 90 s (`reparto_equipo.RITMO_MAX_S`); más no se guarda y un valor publicado
  mayor se toma como 90 (`normalizar_ritmo`).
- Plantillas cerradas (SOLO Exitosas): directo en `<DOCUMENTACIONES_IPFIJA>/IP FIJA GENERAL/<solicitud>_<RR> - <PEM>.txt`,
  sin subcarpetas, para todo el equipo (`reportes.carpeta_general` = junto a la carpeta del equipo; no se crea si la
  carpeta de Jonatan no está en el PC). `SOLICITUDES` ya no se usa. Prueba: test_acs_carpetas.PruebasIPFijaGeneral.
- Demoras en la carpeta del PEM (`reportes.registrar_demora`, desde `registrar_solicitud` si superó el tiempo y no
  es Corrección): «Demora por parte del PEM» → `reportes/<PEM>/<AAAA-MM>/Demoras del PEM.csv` (solicitud, RR, error
  del PEM); fotos u observación → `reportes/<PEM>/Justificantes/<solicitud>_<RR>/` (Justificante.txt + fotos;
  sin carpeta queda en `justificantes_pendientes.json` y se reintenta). Prueba: test_registros_demora.
- No exitosa y Escalamiento NO se guardan en .txt (`estados.se_guarda`): sin pregunta «sin guardar», el Historial no
  las cuenta y «Guardar .txt» avisa; la plantilla sigue visible en la app/historial.
- Alerta al admin por cuenta demorada: la app del PEM publica `tiempo` (desde/limite/red) con su caso
  (`App._tiempo_caso`, `presencia.publicar(tiempo=)`); `presencia.demora`/`nuevas_demoras`; Equipo y Admin en rojo
  «⏱ 18/15 min ⚠» y, con rol_admin, aviso + sonido una vez por solicitud (`PanelAdmin._alertar_demoras`).
- Bridges TCO/INCLA (`hac_zac/bridges.py`, pestaña «Bridges» `panel_bridges.PanelBridges`, para todos):
  «Más ▸ Caso bridge» registra `<carpeta_equipo>/bridges/<TCO|INCLA>_<n>.json` (solicitud, RR, serial, MAC, ONT
  _BRIDGE, IP bridge, direccionamiento, creado_por); filtro texto/estado/red; «Marcar resuelto» / «Volver a
  pendiente». Prueba: test_bridges_alerta.
- Navegador cerrado o caído: `navegador.sesion_muerta(e)` (invalid session id, no such window…); sp_lector y
  correo_lector cierran y vuelven a abrir Chrome con su inicio de sesión (`iniciar()`); antes repetían el error
  cada 6 s para siempre (401 veces en el log). Outlook: `_clic_caja` espera `#loadingScreen` y si sigue tapado
  da foco por JS. Prueba: test_navegador_reabrir.
- Escalamiento «Escalado por solicitud de Direccionamiento»: la observación por defecto es la acción + «Capa 2:
  <nombre> <IP>» y «Capa 3: <IP>» de la solicitud (`causas.texto_defecto`/`capas`, usado en `DialogoResultado`).
  Prueba: test_escalamiento_capas.
- ACS en otro navegador (el ACS se cayo solo en Chrome y la app decia «MAC o serial no encontrada»):
  `portal_csr.consultar(navegador=)` auto = Chrome y, si no encuentra o falla, Edge (`ORDEN`, `orden_navegadores`;
  clave rechazada `codigo="clave"` no se repite; ambos no encontrada → «probado en Chrome y Edge»); `--navegador`;
  `navegador.abrir_navegador(navegador="edge"|"firefox")`. Script: `navegador_acs` (sol["navegador"] o ajuste
  `navegador_acs`), avisos al log. Ajustes «Navegador del ACS» (`PanelAjustes._tarjeta_navegador_acs`); en la falla
  «↻ Reintentar con otro navegador» (`_menu_navegador`, `navegador_pedido` solo para esa solicitud).
  Prueba: test_acs_navegador. Edge y Firefox abren con Selenium en el PC de Danner.
- Falla del ACS con datos a mano (como el script viejo): «✎ Datos a mano (sin ACS)» en la falla y enlace «¿El ACS no
  funciona? Escribirlos a mano» en el formulario → `panel.DialogoACSManual` (IP ONT, serial, MAC opcional, cliente, RR;
  `plantilla.datos_acs_manual` valida) → `solicitud.json["manual"]` (solo esa solicitud; «Volver a intentar» lo repite,
  otro navegador vuelve al ACS). Script `pedir_datos_ont`: con `manual` no llama a `consultar_portal`. Prueba: test_acs_manual.
- ZAC: después de las megas y sin salir del vport, `service-port 5 description NOMBRE_RR` (`cmd_desc_sp` =
  `descripcion_cliente`, igual que el name/description de la ONT); en comandos aplicados, evidencia «config_velocidad»
  y Guía de emergencia. Prueba: test_zac_service_port.
- Mejoras 2026-12-07 (prueba: test_mejoras_acs_bridge):
  Falla del ACS en la vista de proceso: título + observación (`plantilla.falla_acs_sp`: serial → «Datos mal ingresados
  por el técnico»; MAC → «… u ONT mal activada. Se recomienda reiniciar de fábrica la ONT»; sin datos del cliente →
  «ONT mal activada, no se encuentra la información del cliente…») + RR/REGIONAL/ALIADO para copiar
  (`reporte_falla`); botón «Documentar en SP» (`App._documentar_falla_acs`: `aplicar_resultado` + `_cerrar_sin_forms`;
  a SP SOLO la observación): no encontrada / RR o nombre distintos = No exitosa «Solicitud con Inconsistencia en
  Datos»; sin datos del cliente = Escalamiento «<red> ONT No Sincronizada». Registro del proceso sin la hora.
  Filtro en el script (`cliente_no_concuerda`, tras el ACS y antes de tocar equipos, no con datos a mano): RR igual;
  nombre sin tildes/mayúsculas, la 1.ª palabra de uno está en el otro (DANNER/ARIAS DANNER pasa, JOSE no)
  → `ACS_RR_DIFERENTE` / `ACS_NOMBRE_DIFERENTE`. Historial sin «Eliminar». Soporte: `Servicio.soporte_abierto`
  (`soporte_abierto.json`) → `presencia.publicar(soporte=)` → «↺ Retomando cuenta <RR>» y `presencia_por_nombre`
  = 'soporte' (no se le asigna) hasta documentarla. Ausente por uso del COMPUTADOR (`presencia.ultimo_uso_pc`,
  GetLastInputInfo; `ultima_actividad`). `RESPALDO_MIN` = 2. Plantilla sin «Más» (sin Guardar con otro nombre ni
  Netcracker); «↻ Regenerar» flotante arriba a la derecha; botón «Bridge» (`panel.DialogoBridge`): ONNET = enlace
  ServiceNow + `bridges.plantilla_tco` (CTA-RR/<RR>/CONFIGURACIÓN MODO BRIDGE, RR, OT, ProductId = ID SERVICIO
  ONNET, Serial y Product class del ACS, OLT = Capa 2 OH_…, IP de la ONT) + número del TCO → Bridges; ATP = solo
  el INCLA. Tarjeta «RED NEUTRA» con ID de reserva / ID de servicio para copiar (`bridges.ids_red_neutra`).
- «⚡ Asignarme ya» (2026-12-07): en el descanso entre cuentas (`presencia.marcar_cierre` al cerrar en `servicio._reportar`,
  `en_mi_descanso`) el encabezado muestra el botón; `saltar_descanso` → presencia `sin_descanso` (vale hasta recibir la
  siguiente o 5 min) → `reparto_equipo.sin_descanso_por_nombre` / `en_descanso(saltan=)`. A gusto: sin pulsarlo descansa.
  El subtítulo del encabezado se oculta si no cabe (`App._ajustar_subtitulo`). Prueba: test_asignarme_ya.
- Nombre flexible (2026-12-10): `nombres_relacionados` en el script reemplaza la regla de la 1.a palabra: sin mayusculas,
  tildes, signos ni relleno (DE, SAS, LTDA...), pegados iguales o uno dentro del otro, una palabra de 4+ dentro del otro,
  mismo inicio (5+), errores de 1-2 letras / 75 %, otro orden, siglas. Solo frena si no hay nada en comun; la RR sigue exacta.
  Caso real: INSTITUTONEUROCIENCIASDE / INSTITUTON EUROCIENCIAS. Prueba: test_mejoras_acs_bridge.
