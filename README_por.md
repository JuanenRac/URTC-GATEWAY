<!-- =============================================================================
URTC-GATEWAY
Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/URTC_GATEWAY_BANNER.svg" alt="URTC-GATEWAY banner" width="100%">
</p>

# 🛡️ URTC-GATEWAY

<p align="center"><a href="README.md">🇺🇸 English</a> | <a href="README_spa.md">🇪🇸 Español</a> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | 🇵🇹 <b>Português</b></p>

### Um gateway à frente do barramento CAN: os identificadores que um anfitrião pode enviar, um limite de frequência e uma chave de sessão

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Format-Python-083fa1.svg" alt="Format">
  <img src="https://img.shields.io/badge/Languages-8-00E5FF.svg" alt="Languages">
  <img src="https://img.shields.io/badge/Version-0.1.7-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Tests-569-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Maturity-scaffolding-FFB020.svg" alt="Maturity">
</p>

---

**Ponto de honestidade: o que realmente funciona hoje:** este repositório contém um gateway escrito como software: a lista de identificadores é feita a partir da especificação do protocolo, o conteúdo de cada trama é verificado contra ela, a frequência é limitada e um par tem de provar que possui uma chave. Tudo é testado na CI com simulações e um socket local. Foi testado em bancada com uma placa real por USB-CAN; nenhuma instalação o usa ainda e o que mudou desde então só está testado com simulações.

---

> **Estado de segurança (safety e security):** este ecossistema não é um sistema de segurança certificado e ainda não existe nenhuma placa URTC montada. O bootloader principal verifica as imagens de firmware com CRC32 e um registo Ed25519 face a uma tabela de chaves públicas e não guarda nenhum segredo; as versões oficiais são assinadas com a chave de assinatura de imagens das versões, enquanto as compilações de bancada confiam numa chave pública de desenvolvimento (`signing_key_kind: dev`), pelo que qualquer pessoa pode produzir uma imagem que um bootloader de bancada aceita; nada foi transmitido a uma placa real. Leia a [base de segurança](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/SECURITY_BASELINE.md) e o [modelo de ameaças](https://github.com/JuanenRac/URTC-DOCS/blob/main/docs/THREAT_MODEL.md) antes de confiar em qualquer afirmação deste repositório sobre a segurança de uma pessoa.

## 📋 Num relance

| | |
|---|---|
| Versão | `0.1.7` |
| Maturidade | Estrutura inicial |
| Testes | 569 |
| Tecnologia | Python / CAN / HMAC |
| Destino | O PC de quem o usa |
| Em hardware real | Testado em bancada com uma placa real por USB-CAN; as alterações feitas depois só foram testadas com dublês ou um simulador |

**Ir para:** [Visão geral](#-visão-geral) · [Arquitetura](#-arquitetura) · [Segurança](#-segurança-e-proteção) · [Interfaces](#-interfaces) · [Configuração](#-configuração) · [Início rápido](#-início-rápido) · [Testes](#-testes) · [Estrutura](#-estrutura-do-repositório) · [Relacionados](#-projetos-relacionados)

<!-- urtc-section:status_gateway -->
## 🚦 Estado do projeto

🟢 feito e verificado · 🟡 funciona, com limites conhecidos · 🟠 a meio ou por verificar · 🔴 por fazer ou a não funcionar. Nada é verde se nunca correu em hardware real.

| Parte | Estado | O que o repositório consegue demonstrar |
| --- | :---: | --- |
| Software | 🟡 | Funciona num PC e contra o simulador; testado em bancada com uma placa real. |
| Testes | 🟡 | A bateria de testes passa na CI em cada envio. |
| Hardware real | 🟡 | Testado em bancada com uma placa real; não está em uso diário e as últimas alterações não foram repetidas nela. |
| Segurança | 🟡 | Deixa passar só os identificadores listados e limita a sua frequência; verificado num PC; as regras mais recentes nunca num barramento real. |
| Interface e protocolos | 🟡 | As rotas ou mensagens que oferece estão documentadas e testadas com um cliente; ainda nem todos os clientes as usaram |
| Documentação | 🟡 | README em oito línguas e documentos de referência; as traduções não foram revistas por falantes nativos. |

<!-- /urtc-section:status_gateway -->

## 🎯 Visão geral

O barramento CAN da cabeça de ferramenta não autentica o emissor: qualquer nó ligado aos fios é obedecido. Quando uma instalação não consegue manter o barramento fechado, este gateway coloca-se à frente:

* **Lista de identificadores, feita a partir da especificação:** só atravessam para o barramento os identificadores que um anfitrião envia; os perigosos (bootloader, atualização do escravo de expansão, apagamento do estado guardado, qualquer definição persistente) são recusados, a menos que o operador os desbloqueie. [A tabela de identificadores](docs/ALLOWED_IDS.md) é gerada.
* **Verificação da carga:** uma trama tem de ter o comprimento e os valores que a especificação permite (um valor pretendido dentro do intervalo, um endereço que existe, os bytes mágicos onde são exigidos).
* **Limite de frequência:** um balde de fichas por identificador e para toda a ligação, e outro mais apertado para um identificador perigoso desbloqueado.
* **Chave de sessão:** um par prova que possui uma chave com um HMAC sobre um nonce da ligação, um contador e a trama, de modo que nada capturado pode ser repetido.
* **Qualquer proteção pode ser desligada:** no ficheiro de configuração ou na linha de comandos, e o programa enumera ao arrancar cada proteção que está desligada. Não cifra e não substitui as medidas de hardware do modelo de ameaças.

## 🧩 Papel no URTC

O modelo de ameaças do repositório URTC diz que, se uma instalação não consegue manter o barramento fechado ou não pode evitar ligá-lo a uma rede, a proteção deve estar num gateway à frente do barramento e não em cada cabeça de ferramenta. Este repositório é esse gateway: útil para um túnel entre o controlador do robô e as cabeças de ferramenta e para expor o barramento a uma rede. Usa a especificação do protocolo do URTC-COMMON como única fonte de identificadores e formatos.

## 🏛️ Arquitetura

<p align="center">
  <img src="images/architecture.svg" alt="Arquitetura de URTC-GATEWAY: quem o usa, o que contém e de que depende" width="100%">
</p>

Como as partes deste repositório se encaixam: quem o usa, o que contém e de que depende. A imagem é desenhada a partir de `docs/architecture.json` e verificada com o código.

<!-- urtc-section:screenshots -->
## 🖼️ Capturas de ecrã

Capturadas numa bancada de testes com dados de exemplo inventados e sem qualquer instalação real por trás.

<p align="center">
  <img src="images/screenshots/identifier-policy.png" alt="Política de cada identificador" width="100%">
</p>

<p align="center"><em>O que a passarela faz com cada identificador CAN: reencaminhar ou recusar, em cada sentido.</em></p>

<p align="center">
  <img src="images/screenshots/options.png" alt="Opções efetivas" width="100%">
</p>

<p align="center"><em>As opções efetivas: todas as proteções estão ativas por omissão.</em></p>
<!-- /urtc-section:screenshots -->

## 🔒 Segurança e proteção

| Ameaça | Defesa |
|---|---|
| Um nó nos fios envia um comando perigoso (bootloader, atualização do escravo de expansão, apagamento do estado guardado, uma definição persistente) | A lista de identificadores recusa-os até o operador os desbloquear com `--unlock-dangerous` |
| Um valor fora do que o protocolo permite (um valor pretendido fora do intervalo, um endereço que não existe, bytes mágicos errados) | A verificação da carga recusa a trama |
| Um emissor descontrolado ou hostil inunda o barramento | Um balde de fichas por identificador e para toda a ligação, e um mais rigoroso para um identificador perigoso desbloqueado |
| Uma mensagem capturada é enviada outra vez | A chave de sessão: um HMAC sobre um nonce da ligação, um contador que tem de crescer e a trama, pelo que uma captura é inútil mais tarde e noutro sítio |
| O gateway é acessível a partir de uma rede sem chave | Escutar num endereço não local sem chave de sessão é recusado, salvo se `--allow-open-network` for indicado |

Não cifra: o barramento não é um segredo. Não trava um par que tenha a chave e se comporte mal; a lista, a verificação da carga, o limite de frequência e os cães de guarda das cabeças de ferramenta servem para isso. Não substitui as medidas de hardware do modelo de ameaças do CAN (um interbloqueio que nenhuma trama possa fechar, um barramento fechado, uma paragem que corte a alimentação). Nunca foi usado num barramento real.

## 🔌 Interfaces

A linha de comandos é `urtc-gateway` (ou `python -m urtc_gateway.cli`):

| Comando | O que faz |
|---|---|
| `policy` | mostra as opções efetivas e um aviso por cada proteção desativada |
| `ids` | lista cada identificador e o que o gateway faz com ele |
| `keygen FILE PEER [PEER ...]` | escreve um ficheiro de chaves com uma chave aleatória nova para cada par (legível só pelo dono, nunca sobre um existente, as chaves não são mostradas); dê a cada par só a sua linha |
| `run` | escuta numa porta TCP (`--host`, por omissão `127.0.0.1`; `--port`, por omissão `8765`) e reencaminha para um barramento (`--bus loopback`, um URL do pyserial como `socket://127.0.0.1:7777`, ou a porta série de um adaptador SLCAN; `--bitrate`, por omissão 1000000; `--serial-baud`, a velocidade da porta série do adaptador, por omissão 115200) |

**O protocolo de linhas.** Ao ligar, o gateway envia `{"type": "hello", "nonce": "<hex>", "session": true}`. Cada mensagem do par é um objeto JSON por linha: `{"id": 304, "data": "012C", "peer": "controller", "counter": 1, "mac": "<32 dígitos hex>"}`. `mac` são os primeiros 16 bytes de HMAC-SHA256, com a chave do par, sobre `urtc-gw/1|<nonce>|<contador>|<id em três dígitos hex>|<dados em hex>`; o contador tem de crescer a cada mensagem da ligação e o nonce é novo em cada ligação. Uma mensagem recusada recebe `{"type": "refused", "code": "<motivo>"}`, e as tramas do barramento regressam como `{"type": "frame", "id": ..., "data": "<hex>"}`. Veja [a política](docs/POLICY.md).

## ⚙️ Configuração

Cada proteção está ativada por omissão e qualquer uma pode ser desativada, num ficheiro de configuração JSON (`--config FILE`, `"schema": 1`; uma secção ou opção desconhecida, um tipo errado ou uma frequência negativa é um erro que diz o que está mal) e na linha de comandos, que prevalece sobre o ficheiro. Uma proteção desativada ou relaxada é listada como aviso quando o programa arranca.

| Proteção | Secção do ficheiro | Desativar / ativar | O que faz |
|---|---|---|---|
| Lista de identificadores | `whitelist.enabled` | `--no-whitelist` / `--whitelist` | só os identificadores que um anfitrião envia passam para o barramento |
| Identificadores perigosos | `whitelist.unlock_dangerous` | `--unlock-dangerous` | o bootloader, a atualização do escravo de expansão, o apagamento do estado guardado e qualquer definição persistente continuam recusados até serem desbloqueados |
| Comandos de atuadores | `whitelist.allow_actuators`, `.actuator_peers` | `--actuators` / `--no-actuators`, `--actuator-peer` | os comandos que movem, aquecem ou comutam uma saída passam a partir de qualquer par (ativo por omissão); desativado, apenas a partir dos pares do ficheiro de chaves que forem indicados, os restantes são recusados como `actuator` |
| Cabeçalho da imagem de uma atualização | `update_image.header` | `--image-header` | uma atualização cuja imagem não tem cabeçalho no interior é reencaminhada com uma nota na auditoria (`warn`, o valor por omissão), reencaminhada tal como está (`accept`) ou recusada (`require`); um cabeçalho presente é sempre verificado e o resto de uma atualização com cabeçalho incorreto é recusado |
| Atualizações recusadas depois de reiniciar | `update_image.remember_refused`, `.state_file` | `--no-remember-refused` / `--remember-refused`, `--update-state-file` | uma atualização recusada é escrita num ficheiro de estado (um por barramento na pasta `.urtc-gateway` da pasta pessoal) e continua recusada depois de reiniciar o gateway, até uma nova trama de início (ligado por omissão); também é recusada uma atualização cujo cabeçalho ainda não tinha sido lido ao reiniciar; um ficheiro que existe mas não pode ser lido recusa todas as atualizações até uma nova trama de início |
| Barramento que mistura velocidades | `bus_health.tec_warn`, `.rec_warn`, `.bus_off_warn`, `.legacy_heads` | - | a gateway guarda as tramas de saúde (`0x1B8`) que lê do barramento e o `summary` lista `bus_warnings`: contadores de erros (96 por omissão) ou bus-offs (1) das cabeças que se ouvem, e uma cabeça indicada em `legacy_heads` (feita para 500 kbit/s); uma cabeça a outra velocidade não se ouve, por isso o barramento reconhece-se pelos sintomas |
| Identificadores adicionados / removidos | `whitelist.extra_allow`, `whitelist.deny` | `--allow-id`, `--deny-id` | adicionar um identificador à mão ou retirar um, diga o que disser o resto |
| Verificação da carga | `payload.enabled` | `--no-payload-check` / `--payload-check` | o comprimento e os valores têm de ser os que a especificação permite |
| Limite de frequência | `rate.*` | `--no-rate-limit` / `--rate-limit` | 20 tramas por segundo e uma rajada de 10 por identificador, uma rajada de 50 para a ligação, uma de 2 para um identificador perigoso desbloqueado; `rate.overrides` dá a um identificador a sua própria taxa e rajada |
| Chave de sessão | `session.enabled`, `session.key_file` | `--no-session` / `--session`, `--key-file` | um par prova que tem uma chave |
| Filtro de saída | `outbound.enabled`, `outbound.rate_hz` | `--no-outbound-filter` / `--outbound-filter` | só o que uma placa envia vai para a rede, até 500 tramas por segundo |
| Rede aberta | `server.allow_open_network` | `--allow-open-network` | escutar num endereço não local sem chave de sessão é recusado, salvo se for pedido |
| Tempo de envio | `server.send_timeout_s` | - | uma mensagem para o par que não pode ser escrita durante este tempo (30 segundos por omissão, 0 para sem limite) termina a ligação |
| Prazo de autenticação | `server.auth_timeout_s` | - | com sessões, um par que não enviou nenhuma mensagem válida dentro deste tempo (30 segundos por omissão, 0 para sem limite) é desligado |
| Prazo quando alguém está à espera | `server.auth_timeout_waiting_s` | - | com sessões, enquanto outra ligação espera pelo lugar, um par que não provou a sua chave é desligado ao fim de 3 segundos (0 para não encurtar o prazo) |
| Avisos durante a ligação | `bus_health.report_every_s`, `.report_to_peer` | - | os avisos do barramento são escritos no registo quando mudam, verificados a cada 10 segundos (0 só no fim); enviados ao par apenas se for pedido (desligado por omissão) |
| Prazo de inatividade | `server.idle_timeout_s` | - | um par que não enviou nada durante este tempo é desligado (0 para sem limite, o valor por omissão) |
| Inatividade quando alguém espera | `server.idle_timeout_waiting_s` | - | um par que não enviou nada durante este tempo cede o lugar quando outra ligação está à espera (15 segundos por omissão, 0 para usar apenas o prazo de inatividade); um par que só escuta envia `{"type":"ping"}` |
| Verificação da ligação | `server.keepalive_s` | - | após estes segundos de silêncio o sistema pergunta se o par ainda está presente, para que uma rede cortada termine a ligação (10 por omissão, 0 para não verificar) |
| Desligar ao perder o par | `server.safe_off_on_peer_loss` | - | quando um par que enviou um comando de atuador sai, ou a passagem é parada, é dada ordem de desligar às saídas perigosas (ativo por omissão) |
| Manter o eletroíman | `server.keep_magnet_on_peer_loss` | - | esse desligar deixa o eletroíman como está, para que a peça que segura não caia (ativo por omissão); `false` solta-o também. A paragem de emergência solta-o como até agora (testado apenas com um barramento simulado) |
| Fila para o par | `server.send_queue` | - | as tramas do barramento esperam numa fila deste tamanho por um escritor próprio, pelo que um par que lê devagar custa as tramas mais antigas e não o leitor do barramento (0 escreve cada trama de imediato, o valor por omissão); cada trama descartada é contada como `out_slow_peer`; só no ficheiro |
| Barramento antes da chave | `server.forward_bus_before_auth` | - | com sessões, as tramas do barramento só são mostradas a um par depois de ele provar a sua chave; `true` mostra-as desde o início (desativado por omissão) |

Um par pode pedir o estado (`{"type":"status"}`) e provar a sua chave sem enviar uma trama; [`examples/client.py`](examples/client.py) mostra como, e [`docs/urtc-gateway.service`](docs/urtc-gateway.service) executa a passagem como serviço.

```json
{
  "schema": 1,
  "session": {"enabled": true, "key_file": "keys.txt"},
  "rate": {"per_id_hz": 20, "per_id_burst": 10, "overrides": {"0x160": [5, 2]}},
  "whitelist": {"extra_allow": ["0x1B0"], "deny": []},
  "server": {"host": "127.0.0.1", "port": 8765}
}
```

## 🚀 Início rápido

**Requisitos:** Python 3.10 ou superior; pyserial apenas para usar um adaptador SLCAN real

```bash
python tools/make_id_table.py --check                              # a tabela de identificadores está atualizada
python -m pytest tests -q                                          # os testes
python -m urtc_gateway.cli policy                                  # as opções efetivas e um aviso por cada proteção desativada
python -m urtc_gateway.cli keygen keys.txt controller              # um novo ficheiro de chaves (só para o proprietário, nunca é substituído)
python -m urtc_gateway.cli run --key-file keys.txt --bus loopback  # escutar em 127.0.0.1:8765 sem nada no barramento
python -m urtc_gateway.cli run --key-file keys.txt --bus socket://127.0.0.1:7777  # a placa virtual do URTC-COMMON (ou qualquer URL do pyserial) em vez de um adaptador
```

<!-- urtc-section:compatibility -->
### Requisitos e compatibilidade

As versões dos programas URTC que funcionam em conjunto, e a versão do protocolo que cada uma fala, constam da tabela de compatibilidade que o URTC-COMMON gera: [docs/COMPATIBILITY.md](https://github.com/JuanenRac/URTC/blob/main/docs/COMPATIBILITY.md). As notas de uma versão dos repositórios que incluem `tools/changelog_section.py` (o firmware, o flasher, o tester e o updater) são a secção do CHANGELOG dessa versão seguida desta tabela: `python tools/changelog_section.py VERSION --compat`.
<!-- /urtc-section:compatibility -->

## 🧪 Testes

O conjunto tem 569 testes (`python -m pytest tests -q`): a lista de identificadores, a verificação da carga, o limite de frequência, a sessão e as suas recusas, as opções e o ficheiro de configuração, a linha de comandos, um teste sobre um socket local real e o extremo série contra uma porta simulada. Um teste é ignorado quando falta a sua dependência opcional. `python -m mypy` verifica os tipos do pacote e `ruff check .` o código.

## 🏗️ Compilação e publicação

`build.sh` / `build.bat` instalam o pacote e executam os testes; `build-test.sh` / `build-test.bat` verificam sem alterar nenhuma versão; `run.sh` / `run.bat` arrancam a linha de comandos (`policy`, `ids`, `keygen`, `run`). `python tools/make_id_table.py` escreve a tabela de identificadores de [docs/ALLOWED_IDS.md](docs/ALLOWED_IDS.md) a partir da especificação (`--check` compara).

## 📂 Estrutura do repositório

<p align="center">
  <img src="images/repository-structure.svg" alt="Estrutura do repositório URTC-GATEWAY" width="100%">
</p>

<details>
<summary>Versão em texto da árvore</summary>

```text
URTC-GATEWAY/
├── src/urtc_gateway/                                a gateway: lista de identificadores, política, limite de taxa, chaves de sessão, opções, extremos TCP e série e linha de comandos
├── docs/                                            as opções (POLICY.md) e a tabela gerada de identificadores
├── examples/                                        um cliente pequeno que prova uma chave e pede o estado
├── tests/                                           testes unitários de cada proteção e um teste sobre um socket local real
├── tools/                                           make_id_table.py e as ferramentas partilhadas de CI e imagens
├── images/                                          faixa, ícone, imagens e capturas do README
├── .github/                                         fluxo de CI e modelos de issues e pull requests
├── build.sh build.bat                               scripts de compilação
├── build-test.sh build-test.bat                     scripts de compilação e testes que não alteram nada no repositório
├── test.sh test.bat                                 executam os testes
├── run.sh run.bat                                   arrancam o programa
├── urtc.project.json                                manifesto: versão, papel, maturidade e comando de compilação
├── CHANGELOG.md                                     o que mudou em cada versão
├── SECURITY.md SUPPORT.md LICENSE                   política de segurança, suporte e licença
├── CONTRIBUTING.md CODE_OF_CONDUCT.md               como contribuir e código de conduta
├── .gitattributes .gitignore                        definições do Git
├── bump_version.py bump_manifest_version.py         scripts que sobem a versão
└── pyproject.toml requirements-dev.lock ruff.toml   pacote, ferramentas fixadas e definições de lint
```

</details>

## 🗺️ Roteiro e limites conhecidos

**Limites conhecidos hoje**

* Foi testado em bancada com uma placa real por USB-CAN; nenhuma instalação o usa ainda e o que mudou desde então só está testado com simulações.
* As cabeças de aquecimento, laser e soldadura continuam a precisar das medidas de hardware do modelo de ameaças: um interbloqueio que nenhuma trama possa fechar, um barramento fechado e uma paragem que corte a alimentação.
* Não cifra nem trava um par que tenha a chave e se comporte mal.

**A seguir**

* Experimentá-lo em bancada entre um controlador e uma cabeça de ferramenta real, primeiro atrás da placa virtual.

## 🌍 Idiomas

O README e os textos existem em inglês, espanhol, francês, italiano, alemão, chinês, japonês e português europeu.

## 🔗 Projetos relacionados

O URTC é feito de repositórios independentes, cada um com a sua versão, os seus testes e o seu README. Esta é a família, por grupos:

* **URTC Tool Platform:**
  * [URTC](https://github.com/JuanenRac/URTC) - firmware da placa da cabeça de ferramenta (25 perfis de ferramenta, bootloader CAN) e a referência do protocolo CAN.
  * [URTC-COMMON](https://github.com/JuanenRac/URTC-COMMON) - o protocolo CAN escrito uma só vez como dados (especificação, tabelas geradas, vetores de conformidade) e o código que os programas partilham.
  * [URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER) - ferramenta de ambiente de trabalho que atualiza o firmware da placa por CAN ou por SWD/JTAG.
  * **URTC-GATEWAY** (este repositório) - gateway à frente do barramento CAN: só deixa passar os identificadores de uma lista, limita a sua frequência e pede uma chave de sessão.
  * [URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK) - lógica em C independente do hardware e protocolo de comandos para um suporte de ferramentas com pré-aquecimento e acompanhamento do ciclo de vida.
  * [URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER) - tester de ambiente de trabalho do barramento CAN em direto que mostra os controlos e a telemetria do perfil de ferramenta que uma placa reporta.
  * [URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL) - protocolo de tramas de sensor em C e um acompanhante em Python térmico/RGB para uma cabeça de ferramenta de inspeção.
  * [URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO) - aplicação de navegador que grava e testa a placa por Web Serial e SLCAN, sem instalar nada.
* **Ecosystem Operations:**
  * [URTC-DEVTOOLS](https://github.com/JuanenRac/URTC-DEVTOOLS) - as ferramentas de repositório partilhadas da família como um conjunto com versão e um ficheiro de bloqueio que distingue uma cópia editada de uma desatualizada.
  * [URTC-DOCS](https://github.com/JuanenRac/URTC-DOCS) - arquitetura, interfaces, base de segurança e catálogo gerado do ecossistema, mais as ferramentas que comparam todos os repositórios.
  * [URTC-UPDATER](https://github.com/JuanenRac/URTC-UPDATER) - ferramenta de ambiente de trabalho que deteta, instala e atualiza os repositórios da família URTC, uma ação explícita de cada vez.

**Projetos irmãos (independentes, com a mesma base e as mesmas ferramentas):**

* **[HYDRA-UMC-DOCS](https://github.com/JuanenRac/HYDRA-UMC-DOCS)** - projeto irmão: o centro de documentação do HYDRA-UMC, um ecossistema independente que partilha a base e as ferramentas com este
* **[ARMOR-DOCS](https://github.com/JuanenRac/ARMOR-DOCS)** - projeto irmão: o centro de documentação do A.R.M.O.R., o ecossistema de segurança, também independente e sobre a mesma base
* **[JuanenRac](https://github.com/JuanenRac/JuanenRac)** - o perfil e o painel de estado de todos os ecossistemas

## 📚 Documentação

Onde ler mais:

* [Política: cada opção, o seu valor por omissão e como a desligar](docs/POLICY.md)
* [Identificadores: o que o gateway faz com cada um](docs/ALLOWED_IDS.md)
* [Registo de alterações deste repositório](CHANGELOG.md)
* [Licença (GPL-3.0-or-later)](LICENSE)
* Perguntas, ideias e relatos: electrohobby3d@gmail.com

## 🤝 Contribuir e comunidade

* Antes de um pull request execute `URTC_CI=1 python tools/ci_validate.py`: tem de passar. Veja [CONTRIBUTING.md](CONTRIBUTING.md) e o [código de conduta](CODE_OF_CONDUCT.md).
* O README existe em oito idiomas: uma alteração ao texto faz-se nos oito ficheiros, e as secções partilhadas com outros repositórios são escritas por `tools/readme_sections.py` do URTC-COMMON.
* Uma alteração ao protocolo CAN começa no URTC-COMMON (`spec/can_protocol.json`) e chega a este repositório através da cópia verificada.
* Não descreva como a funcionar numa placa aquilo que só foi compilado.
* Comunique uma vulnerabilidade em privado: [SECURITY.md](SECURITY.md). Perguntas, ideias e relatórios: electrohobby3d@gmail.com ([SUPPORT.md](SUPPORT.md)).

## 👤 AUTOR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENÇA

GPL-3.0-or-later - consulte [LICENSE](LICENSE).
