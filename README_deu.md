<!-- =============================================================================
URTC-GATEWAY
Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/URTC_GATEWAY_BANNER.svg" alt="URTC-GATEWAY banner" width="100%">
</p>

# 🛡️ URTC-GATEWAY

<p align="center"><a href="README.md">🇺🇸 English</a> | <a href="README_spa.md">🇪🇸 Español</a> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | 🇩🇪 <b>Deutsch</b> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### Ein Gateway vor dem CAN-Bus: die Kennungen, die ein Host senden darf, eine Ratenbegrenzung und ein Sitzungsschlüssel

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Format-Python-083fa1.svg" alt="Format">
  <img src="https://img.shields.io/badge/Languages-8-00E5FF.svg" alt="Languages">
  <img src="https://img.shields.io/badge/Version-0.1.7-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Tests-569-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Maturity-scaffolding-FFB020.svg" alt="Maturity">
</p>

---

**Ehrlicher Zwischenstand: Was heute tatsächlich läuft:** Dieses Repository enthält ein Gateway als Software: Die Liste der Kennungen wird aus der Protokollspezifikation erzeugt, die Nutzdaten jedes Frames werden dagegen geprüft, die Rate ist begrenzt, und ein Teilnehmer muss nachweisen, dass er einen Schlüssel besitzt. Alles wird in der CI mit Attrappen und einem lokalen Socket getestet. Es wurde am Prüfplatz mit einer echten Platine über USB-CAN erprobt; keine Installation nutzt es bisher, und spätere Änderungen sind nur mit Attrappen getestet.

---

> **Stand von Sicherheit (Safety) und Security:** Dieses Ökosystem ist kein zertifiziertes Sicherheitssystem, und es existiert noch keine bestückte URTC-Platine. Der Haupt-Bootloader prüft Firmware-Images mit CRC32 und einem Ed25519-Eintrag gegen eine Tabelle öffentlicher Schlüssel und speichert kein Geheimnis; offizielle Releases sind mit dem Image-Signaturschlüssel der Releases signiert, Bench-Builds vertrauen dagegen einem öffentlichen Entwicklungsschlüssel (`signing_key_kind: dev`), sodass jeder ein von einem Bench-Bootloader akzeptiertes Image erzeugen kann; an eine echte Platine wurde noch nichts gesendet. Lesen Sie die [Sicherheitsbasis](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/SECURITY_BASELINE.md) und das [Bedrohungsmodell](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/THREAT_MODEL.md), bevor Sie sich bei der Sicherheit einer Person auf eine Aussage in diesem Repository verlassen.

## 📋 Auf einen Blick

| | |
|---|---|
| Version | `0.1.7` |
| Reifegrad | Gerüst |
| Tests | 569 |
| Technik | Python / CAN / HMAC |
| Ziel | Der PC der Person, die es benutzt |
| Auf echter Hardware | Am Prüfplatz mit einer echten Platine über USB-CAN erprobt; spätere Änderungen sind nur mit Attrappen oder einem Simulator getestet |

**Weiter zu:** [Überblick](#-überblick) · [Architektur](#-architektur) · [Sicherheit](#-sicherheit-und-schutz) · [Schnittstellen](#-schnittstellen) · [Konfiguration](#-konfiguration) · [Schnellstart](#-schnellstart) · [Tests](#-tests) · [Struktur](#-struktur-des-repositorys) · [Verwandte](#-verwandte-projekte)

<!-- urtc-section:status_gateway -->
## 🚦 Projektstatus

🟢 fertig und überprüft · 🟡 funktioniert, mit bekannten Grenzen · 🟠 halb fertig oder nicht überprüft · 🔴 nicht gemacht oder funktioniert nicht. Nichts ist grün, wenn es nie auf echter Hardware lief.

| Teil | Status | Was das Repository belegen kann |
| --- | :---: | --- |
| Software | 🟡 | Läuft am PC und gegen den Simulator; am Prüfplatz mit einer echten Platine erprobt. |
| Tests | 🟡 | Die Testsuite besteht bei jedem Push in der CI. |
| Echte Hardware | 🟡 | Am Prüfplatz mit einer echten Platine erprobt; nicht im täglichen Einsatz, die letzten Änderungen wurden darauf nicht wiederholt. |
| Sicherheit | 🟡 | Lässt nur gelistete Kennungen durch und begrenzt ihre Rate; am PC geprüft; die neuesten Regeln nie an einem echten Bus. |
| Schnittstelle und Protokolle | 🟡 | Die angebotenen Routen oder Nachrichten sind dokumentiert und mit einem Client getestet; noch nicht jeder Client hat sie benutzt |
| Dokumentation | 🟡 | README in acht Sprachen und Referenzdokumente; die Übersetzungen wurden nicht von Muttersprachlern geprüft. |

<!-- /urtc-section:status_gateway -->

## 🎯 Überblick

Der CAN-Bus des Werkzeugkopfs authentifiziert den Absender nicht: Jedem Knoten an den Leitungen wird gehorcht. Wenn eine Installation den Bus nicht geschlossen halten kann, sitzt dieses Gateway davor:

* **Kennungsliste, aus der Spezifikation erzeugt:** Nur die Kennungen, die ein Host sendet, gehen zum Bus; die gefährlichen (Bootloader, Update des Erweiterungs-Slaves, Löschen des gespeicherten Zustands, jede dauerhafte Einstellung) werden abgelehnt, solange der Betreiber sie nicht freigibt. [Die Kennungstabelle](docs/ALLOWED_IDS.md) wird erzeugt.
* **Prüfung der Nutzdaten:** Ein Frame muss die Länge und die Werte haben, die die Spezifikation erlaubt (ein Sollwert in seinem Bereich, eine existierende Adresse, die Magic Bytes dort, wo sie verlangt werden).
* **Ratenbegrenzung:** ein Token-Bucket je Kennung und für die ganze Verbindung, und ein strengerer für eine freigegebene gefährliche Kennung.
* **Sitzungsschlüssel:** Ein Teilnehmer weist den Besitz eines Schlüssels mit einem HMAC über eine Nonce der Verbindung, einen Zähler und den Frame nach, sodass nichts Aufgezeichnetes wiedereingespielt werden kann.
* **Jeder Schutz lässt sich abschalten:** in der Konfigurationsdatei oder auf der Befehlszeile, und das Programm listet beim Start jeden abgeschalteten Schutz auf. Es verschlüsselt nicht und ersetzt nicht die Hardware-Maßnahmen des Bedrohungsmodells.

## 🧩 Rolle in URTC

Das Bedrohungsmodell des URTC-Repositorys sagt: Kann eine Installation den Bus nicht geschlossen halten oder die Verbindung zu einem Netz nicht vermeiden, gehört der Schutz in ein Gateway vor dem Bus und nicht in jeden Werkzeugkopf. Dieses Repository ist dieses Gateway: nützlich für einen Tunnel zwischen der Robotersteuerung und den Werkzeugköpfen und um den Bus einem Netz zugänglich zu machen. Es nutzt die Protokollspezifikation von URTC-COMMON als einzige Quelle für Kennungen und Formate.

## 🏛️ Architektur

<p align="center">
  <img src="images/architecture.svg" alt="Architektur von URTC-GATEWAY: wer es nutzt, was es enthält und wovon es abhängt" width="100%">
</p>

Wie die Teile dieses Repositorys zusammenpassen: wer es nutzt, was es enthält und wovon es abhängt. Das Bild wird aus `docs/architecture.json` gezeichnet und gegen den Code geprüft.

<!-- urtc-section:screenshots -->
## 🖼️ Screenshots

Aufgenommen auf einem Prüfstand mit erfundenen Beispieldaten und ohne eine echte Anlage dahinter.

<p align="center">
  <img src="images/screenshots/identifier-policy.png" alt="Regel für jede Kennung" width="100%">
</p>

<p align="center"><em>Was das Gateway mit jeder CAN-Kennung macht: weiterleiten oder ablehnen, in jeder Richtung.</em></p>

<p align="center">
  <img src="images/screenshots/options.png" alt="Wirksame Optionen" width="100%">
</p>

<p align="center"><em>Die wirksamen Optionen: Jeder Schutz ist standardmäßig eingeschaltet.</em></p>
<!-- /urtc-section:screenshots -->

## 🔒 Sicherheit und Schutz

| Bedrohung | Abwehr |
|---|---|
| Ein Knoten an den Leitungen sendet einen gefährlichen Befehl (Bootloader, Aktualisierung des Erweiterungs-Slaves, Löschen des gespeicherten Zustands, eine dauerhafte Einstellung) | Die Kennungsliste lehnt sie ab, bis der Betreiber sie mit `--unlock-dangerous` freigibt |
| Ein Wert außerhalb dessen, was das Protokoll erlaubt (ein Sollwert außerhalb des Bereichs, eine nicht existierende Adresse, falsche Magic Bytes) | Die Nutzdatenprüfung lehnt den Frame ab |
| Ein außer Kontrolle geratener oder feindlicher Sender überflutet den Bus | Ein Token-Bucket je Kennung und für die ganze Verbindung sowie ein strengerer für eine freigegebene gefährliche Kennung |
| Eine aufgezeichnete Nachricht wird erneut gesendet | Der Sitzungsschlüssel: ein HMAC über eine Nonce der Verbindung, einen wachsenden Zähler und den Frame, sodass eine Aufzeichnung später und anderswo nutzlos ist |
| Das Gateway ist ohne Schlüssel aus einem Netz erreichbar | Das Lauschen auf einer nicht lokalen Adresse ohne Sitzungsschlüssel wird abgelehnt, außer `--allow-open-network` wird angegeben |

Es verschlüsselt nicht: Der Bus ist kein Geheimnis. Es hält keinen Teilnehmer auf, der den Schlüssel besitzt und sich schlecht benimmt; dafür sind die Liste, die Nutzdatenprüfung, die Ratenbegrenzung und die Watchdogs der Werkzeugköpfe da. Es ersetzt nicht die Hardware-Maßnahmen des CAN-Bedrohungsmodells (eine Verriegelung, die kein Frame schließen kann, ein geschlossener Bus, ein Stopp, der die Stromversorgung trennt). Es wurde nie an einem echten Bus verwendet.

## 🔌 Schnittstellen

Die Befehlszeile heißt `urtc-gateway` (oder `python -m urtc_gateway.cli`):

| Befehl | Was er tut |
|---|---|
| `policy` | zeigt die wirksamen Optionen und eine Warnung für jede abgeschaltete Schutzfunktion |
| `ids` | listet jede Kennung und was das Gateway mit ihr tut |
| `keygen FILE PEER [PEER ...]` | schreibt eine Schlüsseldatei mit einem neuen Zufallsschlüssel je Teilnehmer (nur für den Besitzer lesbar, nie über eine vorhandene, Schlüssel werden nicht angezeigt); jedem Teilnehmer nur seine eigene Zeile geben |
| `run` | lauscht auf einem TCP-Port (`--host`, Standard `127.0.0.1`; `--port`, Standard `8765`) und leitet an einen Bus weiter (`--bus loopback`, eine pyserial-URL wie `socket://127.0.0.1:7777` oder der serielle Port eines SLCAN-Adapters; `--bitrate`, Standard 1000000; `--serial-baud`, die Geschwindigkeit der seriellen Schnittstelle des Adapters, Standard 115200) |

**Das Zeilenprotokoll.** Beim Verbinden sendet das Gateway `{"type": "hello", "nonce": "<hex>", "session": true}`. Jede Nachricht des Teilnehmers ist ein JSON-Objekt pro Zeile: `{"id": 304, "data": "012C", "peer": "controller", "counter": 1, "mac": "<32 Hex-Ziffern>"}`. `mac` sind die ersten 16 Bytes von HMAC-SHA256 mit dem Schlüssel des Teilnehmers über `urtc-gw/1|<nonce>|<counter>|<id als drei Hex-Ziffern>|<Daten als Hex>`; der Zähler muss mit jeder Nachricht der Verbindung wachsen, und die Nonce ist bei jeder Verbindung neu. Eine abgelehnte Nachricht wird mit `{"type": "refused", "code": "<Grund>"}` beantwortet, die Frames des Busses kommen als `{"type": "frame", "id": ..., "data": "<hex>"}` zurück. Siehe [die Richtlinie](docs/POLICY.md).

## ⚙️ Konfiguration

Jede Schutzfunktion ist standardmäßig aktiv und jede lässt sich abschalten, in einer JSON-Konfigurationsdatei (`--config FILE`, `"schema": 1`; ein unbekannter Abschnitt oder eine unbekannte Option, ein falscher Typ oder eine negative Rate ist ein Fehler, der sagt, was falsch ist) und in der Befehlszeile, die die Datei überschreibt. Eine abgeschaltete oder gelockerte Schutzfunktion wird beim Start des Programms als Warnung aufgelistet.

| Schutzfunktion | Abschnitt der Datei | Aus / an | Was sie tut |
|---|---|---|---|
| Kennungsliste | `whitelist.enabled` | `--no-whitelist` / `--whitelist` | nur die Kennungen, die ein Host sendet, gelangen zum Bus |
| Gefährliche Kennungen | `whitelist.unlock_dangerous` | `--unlock-dangerous` | Bootloader, Aktualisierung des Erweiterungs-Slaves, Löschen des gespeicherten Zustands und jede dauerhafte Einstellung bleiben abgelehnt, bis sie freigegeben werden |
| Aktorbefehle | `whitelist.allow_actuators`, `.actuator_peers` | `--actuators` / `--no-actuators`, `--actuator-peer` | Befehle, die bewegen, heizen oder einen Ausgang schalten, gehen von jeder Gegenstelle durch (standardmäßig an); ausgeschaltet nur von den namentlich genannten Gegenstellen der Schlüsseldatei, die übrigen werden als `actuator` abgelehnt |
| Header im Image eines Updates | `update_image.header` | `--image-header` | ein Update, dessen Image keinen Header enthält, wird mit einem Vermerk im Audit weitergeleitet (`warn`, der Standard), unverändert weitergeleitet (`accept`) oder abgelehnt (`require`); ein vorhandener Header wird immer geprüft, und der Rest eines Updates mit fehlerhaftem Header wird abgelehnt |
| Abgelehnte Updates nach einem Neustart | `update_image.remember_refused`, `.state_file` | `--no-remember-refused` / `--remember-refused`, `--update-state-file` | ein abgelehntes Update wird in eine Zustandsdatei geschrieben (eine je Bus im Ordner `.urtc-gateway` des Benutzerordners) und bleibt nach einem Neustart des Gateways abgelehnt, bis zu einem neuen Start-Frame (standardmäßig an); auch ein Update, dessen Kopf beim Neustart noch nicht gelesen war, wird abgelehnt; eine vorhandene, aber nicht lesbare Datei lehnt jedes Update bis zu einem neuen Start-Frame ab |
| Bus mit gemischten Geschwindigkeiten | `bus_health.tec_warn`, `.rec_warn`, `.bus_off_warn`, `.legacy_heads` | - | das Gateway behält die Gesundheitsframes (`0x1B8`), die es vom Bus liest, und die `summary` listet `bus_warnings`: Fehlerzähler (standardmäßig 96) oder Bus-offs (1) der gehörten Köpfe und einen in `legacy_heads` genannten Kopf (für 500 kbit/s gebaut); ein Kopf mit anderer Geschwindigkeit ist nicht zu hören, der Bus wird also an seinen Symptomen erkannt |
| Hinzugefügte / entfernte Kennungen | `whitelist.extra_allow`, `whitelist.deny` | `--allow-id`, `--deny-id` | eine Kennung von Hand hinzufügen oder eine entfernen, was auch immer der Rest sagt |
| Nutzdatenprüfung | `payload.enabled` | `--no-payload-check` / `--payload-check` | Länge und Werte müssen die sein, die die Spezifikation erlaubt |
| Ratenbegrenzung | `rate.*` | `--no-rate-limit` / `--rate-limit` | 20 Frames pro Sekunde und ein Burst von 10 je Kennung, ein Burst von 50 für die Verbindung, ein Burst von 2 für eine freigegebene gefährliche Kennung; `rate.overrides` gibt einer Kennung eine eigene Rate und einen eigenen Burst |
| Sitzungsschlüssel | `session.enabled`, `session.key_file` | `--no-session` / `--session`, `--key-file` | ein Teilnehmer beweist, dass er einen Schlüssel besitzt |
| Ausgangsfilter | `outbound.enabled`, `outbound.rate_hz` | `--no-outbound-filter` / `--outbound-filter` | nur was eine Platine sendet, geht Richtung Netz, mit bis zu 500 Frames pro Sekunde |
| Offenes Netz | `server.allow_open_network` | `--allow-open-network` | das Lauschen auf einer nicht lokalen Adresse ohne Sitzungsschlüssel wird abgelehnt, außer es wird verlangt |
| Sendezeitlimit | `server.send_timeout_s` | - | eine Nachricht an den Teilnehmer, die so lange nicht geschrieben werden kann (standardmäßig 30 Sekunden, 0 für kein Limit), beendet die Verbindung |
| Frist für die Anmeldung | `server.auth_timeout_s` | - | mit Sitzungen wird ein Teilnehmer, der in dieser Zeit keine gültige Nachricht gesendet hat (standardmäßig 30 Sekunden, 0 für kein Limit), getrennt |
| Frist, wenn jemand wartet | `server.auth_timeout_waiting_s` | - | mit Sitzungen wird, solange eine andere Verbindung auf den Platz wartet, ein Teilnehmer ohne nachgewiesenen Schlüssel nach 3 Sekunden getrennt (0 für keine kürzere Frist) |
| Warnungen während der Verbindung | `bus_health.report_every_s`, `.report_to_peer` | - | die Warnungen des Busses werden ins Protokoll geschrieben, wenn sie sich ändern, geprüft alle 10 Sekunden (0 nur am Ende); an den Teilnehmer nur auf Wunsch (standardmäßig aus) |
| Frist für Inaktivität | `server.idle_timeout_s` | - | ein Teilnehmer, der in dieser Zeit nichts gesendet hat, wird getrennt (0 für kein Limit, der Standard) |
| Inaktivität, wenn jemand wartet | `server.idle_timeout_waiting_s` | - | ein Teilnehmer, der so lange nichts gesendet hat, gibt den Platz frei, wenn eine andere Verbindung wartet (standardmäßig 15 Sekunden, 0 für nur die Frist für Inaktivität); ein Teilnehmer, der nur zuhört, sendet `{"type":"ping"}` |
| Verbindungsprüfung | `server.keepalive_s` | - | nach so vielen Sekunden Stille fragt das System, ob der Teilnehmer noch da ist, damit ein getrenntes Netz die Verbindung beendet (standardmäßig 10, 0 für keine Prüfung) |
| Abschalten beim Verlust des Teilnehmers | `server.safe_off_on_peer_loss` | - | wenn ein Teilnehmer, der einen Aktorbefehl gesendet hat, geht oder das Gateway angehalten wird, erhalten die gefährlichen Ausgänge den Befehl zum Abschalten (standardmäßig an) |
| Elektromagnet halten | `server.keep_magnet_on_peer_loss` | - | dieses Abschalten lässt den Elektromagneten wie er ist, damit das gehaltene Teil nicht herunterfällt (standardmäßig an); `false` löst auch ihn. Der Not-Halt löst ihn wie bisher (nur gegen einen simulierten Bus getestet) |
| Warteschlange zum Teilnehmer | `server.send_queue` | - | die Frames des Busses warten in einer Warteschlange dieser Größe auf einen eigenen Schreiber, sodass ein Teilnehmer, der langsam liest, die ältesten Frames kostet und nicht den Busleser (0 schreibt jeden Frame sofort, der Standard); jeder verworfene Frame wird als `out_slow_peer` gezählt; nur in der Datei |
| Bus vor dem Schlüssel | `server.forward_bus_before_auth` | - | mit Sitzungen werden Frames des Busses einem Teilnehmer erst gezeigt, nachdem er seinen Schlüssel nachgewiesen hat; `true` zeigt sie von Anfang an (standardmäßig aus) |

Eine Gegenstelle kann den Zustand abfragen (`{"type":"status"}`) und ihren Schlüssel ohne Rahmen nachweisen; [`examples/client.py`](examples/client.py) zeigt wie, und [`docs/urtc-gateway.service`](docs/urtc-gateway.service) betreibt das Gateway als Dienst.

```json
{
  "schema": 1,
  "session": {"enabled": true, "key_file": "keys.txt"},
  "rate": {"per_id_hz": 20, "per_id_burst": 10, "overrides": {"0x160": [5, 2]}},
  "whitelist": {"extra_allow": ["0x1B0"], "deny": []},
  "server": {"host": "127.0.0.1", "port": 8765}
}
```

## 🚀 Schnellstart

**Voraussetzungen:** Python 3.10 oder neuer; pyserial nur für einen echten SLCAN-Adapter

```bash
python tools/make_id_table.py --check                              # die Kennungstabelle ist aktuell
python -m pytest tests -q                                          # die Tests
python -m urtc_gateway.cli policy                                  # die wirksamen Optionen und eine Warnung für jeden abgeschalteten Schutz
python -m urtc_gateway.cli keygen keys.txt controller              # eine neue Schlüsseldatei (nur für den Besitzer, nie überschrieben)
python -m urtc_gateway.cli run --key-file keys.txt --bus loopback  # auf 127.0.0.1:8765 lauschen, ohne etwas am Bus
python -m urtc_gateway.cli run --key-file keys.txt --bus socket://127.0.0.1:7777  # die virtuelle Platine von URTC-COMMON (oder eine beliebige pyserial-URL) statt eines Adapters
```

<!-- urtc-section:compatibility -->
### Voraussetzungen und Kompatibilität

Welche Versionen der URTC-Programme zusammenarbeiten und welche Protokollversion jede spricht, steht in der Kompatibilitätstabelle, die URTC-COMMON erzeugt: [docs/COMPATIBILITY.md](https://github.com/JuanenRac/URTC/blob/main/docs/COMPATIBILITY.md). Die Notizen einer Version der Repositories, die `tools/changelog_section.py` mitführen (die Firmware, der Flasher, der Tester und der Updater), sind der Abschnitt des CHANGELOG dieser Version, gefolgt von dieser Tabelle: `python tools/changelog_section.py VERSION --compat`.
<!-- /urtc-section:compatibility -->

## 🧪 Tests

Die Suite hat 569 Tests (`python -m pytest tests -q`): die Kennungsliste, die Nutzdatenprüfung, die Ratenbegrenzung, die Sitzung und ihre Ablehnungen, die Optionen und die Konfigurationsdatei, die Befehlszeile, ein Test über einen echten lokalen Socket und das serielle Ende gegen einen Schein-Port. Ein Test wird übersprungen, wenn seine optionale Abhängigkeit fehlt. `python -m mypy` prüft die Typen des Pakets und `ruff check .` den Quelltext.

## 🏗️ Build und Veröffentlichung

`build.sh` / `build.bat` installieren das Paket und führen die Tests aus; `build-test.sh` / `build-test.bat` prüfen, ohne eine Version zu ändern; `run.sh` / `run.bat` starten die Befehlszeile (`policy`, `ids`, `keygen`, `run`). `python tools/make_id_table.py` schreibt die Kennungstabelle von [docs/ALLOWED_IDS.md](docs/ALLOWED_IDS.md) aus der Spezifikation (`--check` vergleicht).

## 📂 Struktur des Repositorys

<p align="center">
  <img src="images/repository-structure.svg" alt="Struktur des Repositorys URTC-GATEWAY" width="100%">
</p>

<details>
<summary>Textversion des Baums</summary>

```text
URTC-GATEWAY/
├── src/urtc_gateway/                                das Gateway: Bezeichnerliste, Richtlinie, Ratenbegrenzung, Sitzungsschlüssel, Optionen, TCP- und serielle Enden, Befehlszeile
├── docs/                                            die Optionen (POLICY.md) und die erzeugte Bezeichnertabelle
├── examples/                                        ein kleiner Client, der einen Schlüssel nachweist und den Zustand abfragt
├── tests/                                           Unit-Tests jeder Schutzfunktion und ein Test über einen echten lokalen Socket
├── tools/                                           make_id_table.py und die gemeinsamen CI- und Bild-Werkzeuge
├── images/                                          Banner, Symbol, README-Bilder und Screenshots
├── .github/                                         CI-Workflow sowie Vorlagen für Issues und Pull Requests
├── build.sh build.bat                               Build-Skripte
├── build-test.sh build-test.bat                     Build- und Testskripte, die im Repository nichts ändern
├── test.sh test.bat                                 führen die Tests aus
├── run.sh run.bat                                   starten das Programm
├── urtc.project.json                                Manifest: Version, Rolle, Reifegrad und Build-Befehl
├── CHANGELOG.md                                     was sich in jeder Version geändert hat
├── SECURITY.md SUPPORT.md LICENSE                   Sicherheitsrichtlinie, Support und Lizenz
├── CONTRIBUTING.md CODE_OF_CONDUCT.md               wie man mitwirkt, und der Verhaltenskodex
├── .gitattributes .gitignore                        Git-Einstellungen
├── bump_version.py bump_manifest_version.py         Skripte, die die Version erhöhen
└── pyproject.toml requirements-dev.lock ruff.toml   Paket, festgelegte Werkzeuge und Lint-Einstellungen
```

</details>

## 🗺️ Roadmap und bekannte Grenzen

**Bekannte Grenzen heute**

* Es wurde am Prüfplatz mit einer echten Platine über USB-CAN erprobt; keine Installation nutzt es bisher, und spätere Änderungen sind nur mit Attrappen getestet.
* Die Heiz-, Laser- und Schweißköpfe brauchen weiterhin die Hardware-Maßnahmen des Bedrohungsmodells: eine Verriegelung, die kein Frame schließen kann, einen geschlossenen Bus und einen Stopp, der die Stromversorgung trennt.
* Es verschlüsselt nicht und hält keinen Teilnehmer auf, der den Schlüssel besitzt und sich schlecht benimmt.

**Als Nächstes**

* Es auf einem Prüfstand zwischen einer Steuerung und einem echten Werkzeugkopf ausprobieren, zuerst hinter der virtuellen Platine.

## 🌍 Sprachen

README und Texte gibt es auf Englisch, Spanisch, Französisch, Italienisch, Deutsch, Chinesisch, Japanisch und europäischem Portugiesisch.

## 🔗 Verwandte Projekte

URTC besteht aus unabhängigen Repositories mit jeweils eigener Version, eigenen Tests und eigenem README. Das ist die Familie, nach Gruppen:

* **URTC Tool Platform:**
  * [URTC](https://github.com/JuanenRac/URTC) - Firmware der Werkzeugkopf-Platine (25 Werkzeugprofile, CAN-Bootloader) und die Referenz des CAN-Protokolls.
  * [URTC-COMMON](https://github.com/JuanenRac/URTC-COMMON) - das CAN-Protokoll einmal als Daten geschrieben (Spezifikation, erzeugte Tabellen, Konformitätsvektoren) und der Code, den die Programme teilen.
  * [URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER) - Desktop-Werkzeug, das die Platinen-Firmware über CAN oder über SWD/JTAG aktualisiert.
  * **URTC-GATEWAY** (dieses Repository) - Gateway vor dem CAN-Bus: lässt nur gelistete Kennungen durch, begrenzt ihre Rate und verlangt einen Sitzungsschlüssel.
  * [URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK) - hardwareunabhängige C-Logik und Befehlsprotokoll für eine Werkzeugablage mit Vorheizen und Lebenszyklusverfolgung.
  * [URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER) - Desktop-Live-Tester für den CAN-Bus, der die Bedienelemente und die Telemetrie des von einer Platine gemeldeten Werkzeugprofils zeigt.
  * [URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL) - Sensor-Frame-Protokoll in C und ein Python-Thermo-/RGB-Begleiter für einen Inspektions-Werkzeugkopf.
  * [URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO) - Browser-App, die die Platine über Web Serial und SLCAN flasht und testet, ohne Installation.
* **Ecosystem Operations:**
  * [URTC-DEVTOOLS](https://github.com/JuanenRac/URTC-DEVTOOLS) - die gemeinsamen Repository-Werkzeuge der Familie als versionierter Satz, mit einer Sperrdatei, die eine bearbeitete von einer veralteten Kopie unterscheidet.
  * [URTC-DOCS](https://github.com/JuanenRac/URTC-DOCS) - Architektur, Schnittstellen, Sicherheitsbasis und erzeugter Katalog des Ökosystems sowie die Werkzeuge, die alle Repositories vergleichen.
  * [URTC-UPDATER](https://github.com/JuanenRac/URTC-UPDATER) - Desktop-Werkzeug, das die Repositories der URTC-Familie erkennt, installiert und aktualisiert, jeweils eine ausdrückliche Aktion.

**Schwesterprojekte (unabhängig, mit derselben Basis und denselben Werkzeugen):**

* **[HYDRA-UMC-DOCS](https://github.com/JuanenRac/HYDRA-UMC-DOCS)** - Schwesterprojekt: das Dokumentationszentrum von HYDRA-UMC, einem unabhängigen Ökosystem, das Basis und Werkzeuge mit diesem teilt
* **[ARMOR-DOCS](https://github.com/JuanenRac/ARMOR-DOCS)** - Schwesterprojekt: das Dokumentationszentrum von A.R.M.O.R., dem Sicherheits-Ökosystem, ebenfalls unabhängig und auf derselben Basis
* **[JuanenRac](https://github.com/JuanenRac/JuanenRac)** - das Profil und das Status-Dashboard aller Ökosysteme

## 📚 Dokumentation

Mehr zum Lesen:

* [Richtlinie: jede Option, ihr Standardwert und wie man sie abschaltet](docs/POLICY.md)
* [Kennungen: was das Gateway mit jeder tut](docs/ALLOWED_IDS.md)
* [Änderungsprotokoll dieses Repositorys](CHANGELOG.md)
* [Lizenz (GPL-3.0-or-later)](LICENSE)
* Fragen, Ideen und Meldungen: electrohobby3d@gmail.com

## 🤝 Mitwirken und Community

* Führen Sie vor einem Pull Request `URTC_CI=1 python tools/ci_validate.py` aus: es muss bestehen. Siehe [CONTRIBUTING.md](CONTRIBUTING.md) und den [Verhaltenskodex](CODE_OF_CONDUCT.md).
* Das README gibt es in acht Sprachen: Eine Textänderung wird in allen acht Dateien vorgenommen, und die mit anderen Repositories geteilten Abschnitte schreibt `tools/readme_sections.py` von URTC-COMMON.
* Eine Änderung am CAN-Protokoll beginnt in URTC-COMMON (`spec/can_protocol.json`) und gelangt über die geprüfte Kopie in dieses Repository.
* Beschreiben Sie nichts als auf einer Platine funktionierend, was nur gebaut wurde.
* Melden Sie eine Schwachstelle privat: [SECURITY.md](SECURITY.md). Fragen, Ideen und Meldungen: electrohobby3d@gmail.com ([SUPPORT.md](SUPPORT.md)).

## 👤 AUTOR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LIZENZ

GPL-3.0-or-later - siehe [LICENSE](LICENSE).
