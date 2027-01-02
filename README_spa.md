<!-- =============================================================================
URTC-GATEWAY
Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/URTC_GATEWAY_BANNER.svg" alt="URTC-GATEWAY banner" width="100%">
</p>

# 🛡️ URTC-GATEWAY

<p align="center"><a href="README.md">🇺🇸 English</a> | 🇪🇸 <b>Español</b> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### Una pasarela delante del bus CAN: los identificadores que un host puede enviar, un límite de frecuencia y una clave de sesión

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Format-Python-083fa1.svg" alt="Format">
  <img src="https://img.shields.io/badge/Languages-8-00E5FF.svg" alt="Languages">
  <img src="https://img.shields.io/badge/Version-0.1.7-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Tests-569-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Maturity-scaffolding-FFB020.svg" alt="Maturity">
</p>

---

**Aviso de honestidad: lo que realmente funciona hoy:** este repositorio contiene una pasarela escrita como software: la lista de identificadores se hace a partir de la especificación del protocolo, la carga de cada trama se comprueba contra ella, la frecuencia está limitada y un interlocutor tiene que demostrar que posee una clave. Todo se prueba en CI con simulaciones y un socket local. Se ha probado en banco con una placa real por USB-CAN; ninguna instalación la usa todavía y lo que ha cambiado desde entonces solo está probado con simulaciones.

---

> **Estado de seguridad física y de ciberseguridad:** este ecosistema no es un sistema de seguridad certificado y todavía no existe ninguna placa URTC poblada. El bootloader principal comprueba las imágenes de firmware con CRC32 y un registro Ed25519 frente a una tabla de claves públicas, y no guarda ningún secreto; las versiones oficiales se firman con la clave de firma de imágenes de la versión, mientras que las compilaciones de banco confían en una clave pública de desarrollo (`signing_key_kind: dev`), así que cualquiera puede producir una imagen que un bootloader de banco acepte; no se ha transmitido nada a una placa real. Lee la [línea base de seguridad](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/SECURITY_BASELINE.md) y el [modelo de amenazas](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/THREAT_MODEL.md) antes de fiarte de cualquier afirmación de este repositorio sobre la seguridad de una persona.

## 📋 De un vistazo

| | |
|---|---|
| Versión | `0.1.7` |
| Madurez | Andamiaje |
| Tests | 569 |
| Tecnología | Python / CAN / HMAC |
| Destino | El PC de quien lo usa |
| En hardware real | Probado en banco con una placa real por USB-CAN; los cambios posteriores solo están probados con dobles de prueba o un simulador |

**Ir a:** [Resumen](#-resumen) · [Arquitectura](#-arquitectura) · [Seguridad](#-seguridad-y-protección) · [Interfaces](#-interfaces) · [Configuración](#-configuración) · [Inicio rápido](#-inicio-rápido) · [Pruebas](#-pruebas) · [Estructura](#-estructura-del-repositorio) · [Relacionados](#-proyectos-relacionados)

<!-- urtc-section:status_gateway -->
## 🚦 Estado del proyecto

🟢 hecho y verificado · 🟡 funciona, con límites conocidos · 🟠 a medias o sin verificar · 🔴 sin hacer o sin funcionar. Nada es verde si nunca corrió en hardware real.

| Parte | Estado | Lo que el repositorio puede demostrar |
| --- | :---: | --- |
| Software | 🟡 | Funciona en un PC y contra el simulador; probado en banco con una placa real. |
| Pruebas | 🟡 | La batería de pruebas pasa en la CI en cada subida. |
| Hardware real | 🟡 | Probado en banco con una placa real; no está en uso diario y los últimos cambios no se han repetido en ella. |
| Seguridad | 🟡 | Solo deja pasar los identificadores listados y limita su frecuencia; comprobado en un PC; las reglas más recientes, nunca en un bus real. |
| Interfaz y protocolos | 🟡 | Las rutas o los mensajes que ofrece están documentados y probados con un cliente; aún no los han usado todos los clientes |
| Documentación | 🟡 | README en ocho idiomas y documentos de referencia; las traducciones no las ha revisado ningún hablante nativo. |

<!-- /urtc-section:status_gateway -->

## 🎯 Resumen

El bus CAN del cabezal de herramienta no autentica al emisor: se obedece a cualquier nodo conectado a los cables. Cuando una instalación no puede mantener el bus cerrado, esta pasarela se coloca delante:

* **Lista de identificadores, hecha a partir de la especificación:** solo cruzan hacia el bus los identificadores que envía un host; los peligrosos (bootloader, actualización del esclavo de expansión, borrado del estado guardado, cualquier ajuste persistente) se rechazan salvo que el operador los desbloquee. [La tabla de identificadores](docs/ALLOWED_IDS.md) se genera.
* **Comprobación de la carga:** una trama debe tener la longitud y los valores que permite la especificación (una consigna dentro de su rango, una dirección que existe, los bytes mágicos donde se exigen).
* **Límite de frecuencia:** un cubo de fichas por identificador y para todo el enlace, y uno más estricto para un identificador peligroso desbloqueado.
* **Clave de sesión:** un interlocutor demuestra que posee una clave con un HMAC sobre un nonce de la conexión, un contador y la trama, de modo que nada capturado puede repetirse.
* **Toda protección se puede desactivar:** desde el archivo de configuración o la línea de comandos, y el programa enumera al arrancar cada protección que está apagada. No cifra, y no sustituye las medidas de hardware del modelo de amenazas.

## 🧩 Papel en URTC

El modelo de amenazas del repositorio URTC dice que, si una instalación no puede mantener el bus cerrado o no puede evitar conectarlo a una red, la protección va en una pasarela delante del bus y no en cada cabezal. Este repositorio es esa pasarela: útil para un túnel entre el controlador del robot y los cabezales y para exponer el bus a una red. Usa la especificación del protocolo de URTC-COMMON como única fuente de identificadores y formatos.

## 🏛️ Arquitectura

<p align="center">
  <img src="images/architecture.svg" alt="Arquitectura de URTC-GATEWAY: quién lo usa, qué contiene y de qué depende" width="100%">
</p>

Cómo encajan las partes de este repositorio: quién lo usa, qué contiene y de qué depende. La imagen se dibuja desde `docs/architecture.json` y se comprueba contra el código.

<!-- urtc-section:screenshots -->
## 🖼️ Capturas de pantalla

Capturadas en un banco de pruebas con datos de ejemplo inventados y sin ninguna instalación real detrás.

<p align="center">
  <img src="images/screenshots/identifier-policy.png" alt="Política de cada identificador" width="100%">
</p>

<p align="center"><em>Lo que hace la pasarela con cada identificador CAN: reenviarlo o rechazarlo, en cada sentido.</em></p>

<p align="center">
  <img src="images/screenshots/options.png" alt="Opciones efectivas" width="100%">
</p>

<p align="center"><em>Las opciones efectivas: todas las protecciones están activas por defecto.</em></p>
<!-- /urtc-section:screenshots -->

## 🔒 Seguridad y protección

| Amenaza | Defensa |
|---|---|
| Un nodo en los cables envía una orden peligrosa (bootloader, actualización del esclavo de expansión, borrado del estado guardado, un ajuste persistente) | La lista de identificadores las rechaza hasta que el operador las desbloquea con `--unlock-dangerous` |
| Un valor fuera de lo que permite el protocolo (una consigna fuera de rango, una dirección que no existe, bytes mágicos incorrectos) | La comprobación de la carga rechaza la trama |
| Un emisor descontrolado u hostil inunda el bus | Un cubo de fichas por identificador y para todo el enlace, y uno más estricto para un identificador peligroso desbloqueado |
| Se vuelve a enviar un mensaje capturado | La clave de sesión: un HMAC sobre un nonce de la conexión, un contador que debe crecer y la trama, de modo que una captura no sirve después ni en otro sitio |
| La pasarela es accesible desde una red sin clave | Escuchar en una dirección no local sin clave de sesión se rechaza salvo que se indique `--allow-open-network` |

No cifra: el bus no es un secreto. No detiene a un interlocutor que tenga la clave y se porte mal; para eso están la lista, la comprobación de la carga y el límite de frecuencia, y los perros guardianes de los cabezales. No sustituye las medidas de hardware del modelo de amenazas del CAN (un enclavamiento que ninguna trama pueda cerrar, un bus cerrado, una parada que corte la alimentación). Nunca se ha usado en un bus real.

## 🔌 Interfaces

La línea de comandos es `urtc-gateway` (o `python -m urtc_gateway.cli`):

| Comando | Qué hace |
|---|---|
| `policy` | muestra las opciones efectivas y un aviso por cada protección desactivada |
| `ids` | lista cada identificador y lo que hace la pasarela con él |
| `keygen FILE PEER [PEER ...]` | escribe un archivo de claves con una clave aleatoria nueva para cada interlocutor (solo legible por su propietario, nunca sobre uno existente, las claves no se muestran); da a cada interlocutor solo su línea |
| `run` | escucha en un puerto TCP (`--host`, por defecto `127.0.0.1`; `--port`, por defecto `8765`) y reenvía a un bus (`--bus loopback`, una URL de pyserial como `socket://127.0.0.1:7777` o el puerto serie de un adaptador SLCAN; `--bitrate`, por defecto 1000000; `--serial-baud`, la velocidad del puerto serie del adaptador, por defecto 115200) |

**El protocolo de líneas.** Al conectar, la pasarela envía `{"type": "hello", "nonce": "<hex>", "session": true}`. Cada mensaje del interlocutor es un objeto JSON por línea: `{"id": 304, "data": "012C", "peer": "controller", "counter": 1, "mac": "<32 dígitos hex>"}`. `mac` son los 16 primeros bytes de HMAC-SHA256, con la clave del interlocutor, sobre `urtc-gw/1|<nonce>|<contador>|<id en tres dígitos hex>|<datos en hex>`; el contador debe crecer con cada mensaje de la conexión y el nonce es nuevo en cada conexión. Un mensaje rechazado se responde con `{"type": "refused", "code": "<motivo>"}`, y las tramas del bus vuelven como `{"type": "frame", "id": ..., "data": "<hex>"}`. Consulta [la política](docs/POLICY.md).

## ⚙️ Configuración

Cada protección está activada por defecto y cualquiera puede desactivarse, en un archivo de configuración JSON (`--config FILE`, `"schema": 1`; una sección u opción desconocida, un tipo erróneo o una frecuencia negativa es un error que dice qué falla) y en la línea de comandos, que prevalece sobre el archivo. Una protección desactivada o relajada se lista como aviso al arrancar el programa.

| Protección | Sección del archivo | Desactivar / activar | Qué hace |
|---|---|---|---|
| Lista de identificadores | `whitelist.enabled` | `--no-whitelist` / `--whitelist` | solo cruzan hacia el bus los identificadores que envía un host |
| Identificadores peligrosos | `whitelist.unlock_dangerous` | `--unlock-dangerous` | el bootloader, la actualización del esclavo de expansión, el borrado del estado guardado y todo ajuste persistente siguen rechazados hasta desbloquearlos |
| Órdenes de actuadores | `whitelist.allow_actuators`, `.actuator_peers` | `--actuators` / `--no-actuators`, `--actuator-peer` | las órdenes que mueven, calientan o conmutan una salida pasan desde cualquier par (activado por defecto); desactivado, solo desde los pares del fichero de claves que se nombren, y el resto se rechazan como `actuator` |
| Cabecera de la imagen de una actualización | `update_image.header` | `--image-header` | una actualización cuya imagen no lleva cabecera dentro se reenvía con una nota en la auditoría (`warn`, el valor por defecto), se reenvía tal cual (`accept`) o se rechaza (`require`); una cabecera presente siempre se comprueba y el resto de una actualización con cabecera incorrecta se rechaza |
| Actualizaciones rechazadas tras reiniciar | `update_image.remember_refused`, `.state_file` | `--no-remember-refused` / `--remember-refused`, `--update-state-file` | una actualización rechazada se escribe en un fichero de estado (uno por bus en la carpeta `.urtc-gateway` de la carpeta personal) y sigue rechazada tras reiniciar la pasarela, hasta una trama de inicio nueva (activado por defecto); también se rechaza una actualización cuya cabecera no se había leído aún al reiniciar; un fichero que existe pero no se puede leer rechaza toda actualización hasta una trama de inicio nueva |
| Bus que mezcla velocidades | `bus_health.tec_warn`, `.rec_warn`, `.bus_off_warn`, `.legacy_heads` | - | la pasarela guarda las tramas de salud (`0x1B8`) que lee del bus y el `summary` lista `bus_warnings`: contadores de error (96 por defecto) o bus-off (1) de los cabezales que se oyen, y un cabezal nombrado en `legacy_heads` (hecho para 500 kbit/s); un cabezal a otra velocidad no se oye, así que el bus se reconoce por sus síntomas |
| Identificadores añadidos / quitados | `whitelist.extra_allow`, `whitelist.deny` | `--allow-id`, `--deny-id` | añadir un identificador a mano o quitar uno diga lo que diga el resto |
| Comprobación de la carga | `payload.enabled` | `--no-payload-check` / `--payload-check` | la longitud y los valores deben ser los que permite la especificación |
| Límite de frecuencia | `rate.*` | `--no-rate-limit` / `--rate-limit` | 20 tramas por segundo y una ráfaga de 10 por identificador, una ráfaga de 50 para el enlace, una de 2 para un identificador peligroso desbloqueado; `rate.overrides` da a un identificador su propia frecuencia y ráfaga |
| Clave de sesión | `session.enabled`, `session.key_file` | `--no-session` / `--session`, `--key-file` | un interlocutor demuestra que tiene una clave |
| Filtro de salida | `outbound.enabled`, `outbound.rate_hz` | `--no-outbound-filter` / `--outbound-filter` | solo lo que envía una placa va hacia la red, hasta 500 tramas por segundo |
| Red abierta | `server.allow_open_network` | `--allow-open-network` | escuchar en una dirección no local sin clave de sesión se rechaza salvo que se pida |
| Tiempo de envío | `server.send_timeout_s` | - | un mensaje hacia el interlocutor que no se puede escribir durante este tiempo (30 segundos por defecto, 0 para sin límite) termina la conexión |
| Plazo de autenticación | `server.auth_timeout_s` | - | con sesiones, un interlocutor que no ha enviado ningún mensaje válido en este tiempo (30 segundos por defecto, 0 para sin límite) se desconecta |
| Plazo cuando alguien espera | `server.auth_timeout_waiting_s` | - | con sesiones, mientras otra conexión espera el sitio, un interlocutor que no ha demostrado su clave se desconecta a los 3 segundos (0 para no acortar el plazo) |
| Avisos durante la conexión | `bus_health.report_every_s`, `.report_to_peer` | - | los avisos del bus se escriben en el registro cuando cambian, mirándolos cada 10 segundos (0 solo al final); al interlocutor se le envían solo si se pide (apagado por defecto) |
| Plazo de inactividad | `server.idle_timeout_s` | - | un interlocutor que no ha enviado nada en este tiempo se desconecta (0 para sin límite, el valor por defecto) |
| Inactividad cuando alguien espera | `server.idle_timeout_waiting_s` | - | un interlocutor que no ha enviado nada en este tiempo deja el sitio cuando otra conexión está esperando (15 segundos por defecto, 0 para usar solo el plazo de inactividad); un interlocutor que solo escucha envía `{"type":"ping"}` |
| Comprobación de la conexión | `server.keepalive_s` | - | tras estos segundos de silencio el sistema pregunta si el interlocutor sigue ahí, de modo que una red cortada termina la conexión (10 por defecto, 0 para no comprobar) |
| Apagado al perder al interlocutor | `server.safe_off_on_peer_loss` | - | cuando un interlocutor que envió una orden de actuador se va, o se detiene la pasarela, se manda apagar las salidas peligrosas (activado por defecto) |
| Mantener el electroimán | `server.keep_magnet_on_peer_loss` | - | ese apagado deja el electroimán como está, para que no se caiga la pieza que sujeta (activado por defecto); `false` lo suelta también. La parada de emergencia lo suelta como hasta ahora (probado solo contra un bus simulado) |
| Cola hacia el interlocutor | `server.send_queue` | - | las tramas del bus esperan en una cola de este tamaño a un escritor propio, de modo que un interlocutor que lee despacio cuesta las tramas más antiguas y no el lector del bus (0 escribe cada trama al instante, el valor por defecto); cada trama descartada se cuenta como `out_slow_peer`; solo en el fichero |
| Bus antes de la clave | `server.forward_bus_before_auth` | - | con sesiones, las tramas del bus solo se muestran a un interlocutor después de que demuestre su clave; `true` se las muestra desde el principio (desactivado por defecto) |

Un par puede pedir el estado (`{"type":"status"}`) y demostrar su clave sin enviar una trama; [`examples/client.py`](examples/client.py) muestra cómo, y [`docs/urtc-gateway.service`](docs/urtc-gateway.service) ejecuta la pasarela como servicio.

```json
{
  "schema": 1,
  "session": {"enabled": true, "key_file": "keys.txt"},
  "rate": {"per_id_hz": 20, "per_id_burst": 10, "overrides": {"0x160": [5, 2]}},
  "whitelist": {"extra_allow": ["0x1B0"], "deny": []},
  "server": {"host": "127.0.0.1", "port": 8765}
}
```

## 🚀 Inicio rápido

**Requisitos:** Python 3.10 o superior; pyserial solo para usar un adaptador SLCAN real

```bash
python tools/make_id_table.py --check                              # la tabla de identificadores está al día
python -m pytest tests -q                                          # las pruebas
python -m urtc_gateway.cli policy                                  # las opciones efectivas y un aviso por cada protección apagada
python -m urtc_gateway.cli keygen keys.txt controller              # un archivo de claves nuevo (solo para su propietario, nunca se sobrescribe)
python -m urtc_gateway.cli run --key-file keys.txt --bus loopback  # escuchar en 127.0.0.1:8765 sin nada en el bus
python -m urtc_gateway.cli run --key-file keys.txt --bus socket://127.0.0.1:7777  # la placa virtual de URTC-COMMON (o cualquier URL de pyserial) en lugar de un adaptador
```

<!-- urtc-section:compatibility -->
### Requisitos y compatibilidad

Qué versiones de los programas de URTC funcionan juntas, y qué versión del protocolo habla cada una, figura en la tabla de compatibilidad que genera URTC-COMMON: [docs/COMPATIBILITY.md](https://github.com/JuanenRac/URTC/blob/main/docs/COMPATIBILITY.md). Las notas de una versión de los repositorios que llevan `tools/changelog_section.py` (el firmware, el flasher, el tester y el updater) son la sección del CHANGELOG de esa versión seguida de esta tabla: `python tools/changelog_section.py VERSION --compat`.
<!-- /urtc-section:compatibility -->

## 🧪 Pruebas

La suite tiene 569 pruebas (`python -m pytest tests -q`): la lista de identificadores, la comprobación de la carga, el límite de frecuencia, la sesión y sus rechazos, las opciones y el archivo de configuración, la línea de comandos, una prueba sobre un socket local real y el extremo serie contra un puerto simulado. Una prueba se omite si falta su dependencia opcional. `python -m mypy` revisa los tipos del paquete y `ruff check .` el código.

## 🏗️ Compilación y publicación

`build.sh` / `build.bat` instalan el paquete y ejecutan las pruebas; `build-test.sh` / `build-test.bat` comprueban sin cambiar ninguna versión; `run.sh` / `run.bat` arrancan la línea de comandos (`policy`, `ids`, `keygen`, `run`). `python tools/make_id_table.py` escribe la tabla de identificadores de [docs/ALLOWED_IDS.md](docs/ALLOWED_IDS.md) a partir de la especificación (`--check` compara).

## 📂 Estructura del repositorio

<p align="center">
  <img src="images/repository-structure.svg" alt="Estructura del repositorio URTC-GATEWAY" width="100%">
</p>

<details>
<summary>Versión en texto del árbol</summary>

```text
URTC-GATEWAY/
├── src/urtc_gateway/                                la pasarela: lista de identificadores, política, límite de tasa, claves de sesión, opciones, extremos TCP y serie y línea de comandos
├── docs/                                            las opciones (POLICY.md) y la tabla generada de identificadores
├── examples/                                        un cliente pequeño que demuestra una clave y pide el estado
├── tests/                                           pruebas unitarias de cada protección y una prueba sobre un socket local real
├── tools/                                           make_id_table.py y las herramientas compartidas de CI e imágenes
├── images/                                          banner, icono, imágenes y capturas del README
├── .github/                                         flujo de CI y plantillas de issues y pull requests
├── build.sh build.bat                               scripts de compilación
├── build-test.sh build-test.bat                     scripts de compilación y pruebas que no cambian nada en el repositorio
├── test.sh test.bat                                 ejecutan las pruebas
├── run.sh run.bat                                   arrancan el programa
├── urtc.project.json                                manifiesto: versión, papel, madurez y comando de compilación
├── CHANGELOG.md                                     qué cambió en cada versión
├── SECURITY.md SUPPORT.md LICENSE                   política de seguridad, soporte y licencia
├── CONTRIBUTING.md CODE_OF_CONDUCT.md               cómo contribuir y código de conducta
├── .gitattributes .gitignore                        ajustes de Git
├── bump_version.py bump_manifest_version.py         scripts que suben la versión
└── pyproject.toml requirements-dev.lock ruff.toml   paquete, herramientas fijadas y ajustes de lint
```

</details>

## 🗺️ Hoja de ruta y límites conocidos

**Límites conocidos hoy**

* Se ha probado en banco con una placa real por USB-CAN; ninguna instalación la usa todavía y lo que ha cambiado desde entonces solo está probado con simulaciones.
* Los cabezales de calefacción, láser y soldadura siguen necesitando las medidas de hardware del modelo de amenazas: un enclavamiento que ninguna trama pueda cerrar, un bus cerrado y una parada que corte la alimentación.
* No cifra ni detiene a un interlocutor que tenga la clave y se porte mal.

**Siguiente**

* Probarlo entre un controlador y un cabezal real en banco, primero detrás de la placa virtual.

## 🌍 Idiomas

El README y los textos existen en inglés, español, francés, italiano, alemán, chino, japonés y portugués de Portugal.

## 🔗 Proyectos relacionados

URTC se compone de repositorios independientes, cada uno con su versión, sus pruebas y su README. Esta es la familia, por grupos:

* **URTC Tool Platform:**
  * [URTC](https://github.com/JuanenRac/URTC) - firmware de la placa del cabezal de herramienta (25 perfiles de herramienta, bootloader CAN) y la referencia del protocolo CAN.
  * [URTC-COMMON](https://github.com/JuanenRac/URTC-COMMON) - el protocolo CAN escrito una sola vez como datos (especificación, tablas generadas, vectores de conformidad) y el código que comparten los programas.
  * [URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER) - herramienta de escritorio que actualiza el firmware de la placa por CAN o por SWD/JTAG.
  * **URTC-GATEWAY** (este repositorio) - pasarela delante del bus CAN: solo deja pasar los identificadores de una lista, limita su frecuencia y pide una clave de sesión.
  * [URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK) - lógica en C independiente del hardware y protocolo de órdenes para un soporte de herramientas con precalentamiento y seguimiento del ciclo de vida.
  * [URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER) - tester de escritorio del bus CAN en vivo que muestra los controles y la telemetría del perfil de herramienta que informa una placa.
  * [URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL) - protocolo de tramas de sensor en C y un acompañante en Python térmico/RGB para un cabezal de inspección.
  * [URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO) - aplicación de navegador que graba y prueba la placa por Web Serial y SLCAN, sin instalar nada.
* **Ecosystem Operations:**
  * [URTC-DEVTOOLS](https://github.com/JuanenRac/URTC-DEVTOOLS) - las herramientas de repositorio compartidas de la familia como un conjunto con versión y un archivo de bloqueo que distingue una copia editada de una desfasada.
  * [URTC-DOCS](https://github.com/JuanenRac/URTC-DOCS) - arquitectura, interfaces, línea base de seguridad y catálogo generado del ecosistema, más las herramientas que comparan todos los repositorios.
  * [URTC-UPDATER](https://github.com/JuanenRac/URTC-UPDATER) - herramienta de escritorio que detecta, instala y actualiza los repositorios de la familia URTC, una acción explícita cada vez.

**Proyectos hermanos (independientes, con la misma base y herramientas):**

* **[HYDRA-UMC-DOCS](https://github.com/JuanenRac/HYDRA-UMC-DOCS)** - proyecto hermano: el centro de documentación de HYDRA-UMC, un ecosistema independiente que comparte base y herramientas con este
* **[ARMOR-DOCS](https://github.com/JuanenRac/ARMOR-DOCS)** - proyecto hermano: el centro de documentación de A.R.M.O.R., el ecosistema de seguridad, también independiente y sobre la misma base
* **[JuanenRac](https://github.com/JuanenRac/JuanenRac)** - el perfil y el panel de estado de todos los ecosistemas

## 📚 Documentación

Dónde leer más:

* [Política: cada opción, su valor por defecto y cómo desactivarla](docs/POLICY.md)
* [Identificadores: qué hace la pasarela con cada uno](docs/ALLOWED_IDS.md)
* [Registro de cambios de este repositorio](CHANGELOG.md)
* [Licencia (GPL-3.0-or-later)](LICENSE)
* Preguntas, ideas e informes: electrohobby3d@gmail.com

## 🤝 Contribuir y comunidad

* Antes de abrir una pull request, ejecuta `URTC_CI=1 python tools/ci_validate.py`: debe pasar. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) y el [código de conducta](CODE_OF_CONDUCT.md).
* El README existe en ocho idiomas: un cambio en el texto se hace en los ocho archivos, y las secciones compartidas con otros repositorios las escribe `tools/readme_sections.py` de URTC-COMMON.
* Un cambio en el protocolo CAN empieza en URTC-COMMON (`spec/can_protocol.json`) y llega a este repositorio mediante la copia comprobada.
* No describas como funcionando en una placa lo que solo se ha compilado.
* Informa de una vulnerabilidad en privado: [SECURITY.md](SECURITY.md). Preguntas, ideas e informes: electrohobby3d@gmail.com ([SUPPORT.md](SUPPORT.md)).

## 👤 AUTOR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENCIA

GPL-3.0-or-later - véase [LICENSE](LICENSE).
