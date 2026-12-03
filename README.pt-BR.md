# Gcal — calendário para o Turing Smart Screen 3.5"

Mostra os **próximos compromissos** e um **calendário mensal** num Turing Smart Screen 3.5" (USB, rev. A) ligado a um Raspberry Pi, com **flash de aviso** antes de cada evento e uma **página web** para configurar tudo. Lê quantos calendários Google Calendar / iCloud / ICS você quiser (quem usa o Fantastical: ele lê as contas por trás).

| Paisagem, lista primeiro | Retrato | Flash de aviso |
|---|---|---|
| ![paisagem](docs/images/landscape-pt-BR.png) | ![retrato](docs/images/portrait.png) | ![aviso](docs/images/alert.png) |

*(Imagens geradas com dados fictícios, a maioria sem a barra de status para mostrar os layouts, veja [Barra de status](#barra-de-status); a tela segue o idioma configurado, aqui em português.)* English: [README.md](README.md) · Novidades: [CHANGELOG.md](CHANGELOG.md) (em inglês)

## Recursos
- 4 orientações; posição da lista e do calendário trocável; **estilo dos compromissos**: barra colorida na lateral ou fundo colorido por calendário (veja [Estilo dos compromissos](#estilo-dos-compromissos)).
- **Google Agenda pela API** (OAuth, somente leitura) para calendários cujo feed iCal só mostra "Busy": títulos reais e várias agendas por conta (veja [Google Agenda com todos os detalhes](#google-agenda-com-todos-os-detalhes-oauth)).
- Vários calendários/contas mesclados e sem duplicatas; eventos recorrentes, fusos horários e eventos de dia inteiro.
- Regras para ocultar eventos (ex.: título "Busy" ou descrição "Bloquear Horário").
- Flash em tela cheia N minutos antes (ou na hora) de cada evento, com calendário, título e horário.
- Idioma da tela: inglês (padrão) ou português (pt-BR).
- **Visão semanal:** uma faixa de uma linha com a semana atual no topo e a lista de compromissos abaixo (veja [Visão semanal](#visão-semanal)).
- **Layout só com a lista:** esconda o calendário mensal e use a tela inteira para os compromissos (veja [Layout só com a lista](#layout-só-com-a-lista)).
- **Relógio com segundos** que acompanha o relógio do Pi: se os segundos pararem, o Pi (ou o serviço) travou (veja [Relógio com segundos](#relógio-com-segundos)).
- **Barra de status** (ligada por padrão, dá para esconder): IP do Pi, a conexão em uso (Ethernet / Wi-Fi) com o status dela e o espaço livre em disco (veja [Barra de status](#barra-de-status)).
- **Aparência clara e escura** (veja [Aparência](#aparência-clara--escura)).
- **Alertas em flash:** um primeiro flash N minutos antes do evento e um **segundo flash** opcional exatamente na hora do evento (veja [Alertas em flash](#alertas-em-flash)).
- Dois temas para a lista: **Default** e **Rigonatti Theme** (veja [Temas](#temas)).
- Página de configuração (inglês/português) com pré-visualização; as mudanças chegam à tela em segundos, sem reiniciar.
- Dados em cache: a tela continua funcionando sem rede.

## Temas
`layout.theme` (ou **Tema da lista de compromissos** na página web) escolhe como a lista de eventos é desenhada. O calendário, o cabeçalho, os avisos e as demais opções valem nos dois.

| `default` | `rigonatti` ("Rigonatti Theme") |
|---|---|
| ![default](docs/images/landscape-calendar-first.png) | ![rigonatti](docs/images/theme-rigonatti-landscape.png) |

**Rigonatti Theme:** cada evento mostra o **horário de início em fonte grande no canto superior esquerdo**, com o **nome do calendário logo abaixo**; o título fica à direita (até duas linhas). Um **separador com o nome do dia** (Hoje / Amanhã / dia da semana + data) divide os eventos de dias diferentes, e a lista mostra quantos eventos couberem na altura disponível. Evento em andamento mostra "Agora · até HH:MM". Evento de dia inteiro mostra "Dia todo" no lugar do horário. Com `layout.event_background: true` as linhas ficam preenchidas com a cor do calendário:

![rigonatti com linhas coloridas](docs/images/theme-rigonatti-landscape-bg.png)

## Relógio com segundos
O relógio mostra os segundos em fonte menor ao lado dos minutos (`14:20 37`) e acompanha o relógio do próprio Pi. Como um quadro completo leva cerca de 2 s para chegar à tela, o relógio **não** é redesenhado com o quadro inteiro: o Gcal envia só um retângulo minúsculo (uns 10-14 KB em vez de ~300 KB) uma vez por segundo, alinhado ao segundo cheio. De bônus ele funciona como um **batimento cardíaco**: **se os segundos pararem de andar, o Pi, o serviço ou a ligação com a tela travou.** Os calendários são baixados numa thread de fundo, então uma rede lenta nunca congela os segundos. Os segundos ficam sempre ligados; o resto da tela só é redesenhado quando algo visível muda.

## Barra de status
A barra de status vem **ligada por padrão** (desde a v1.2.0): uma barra fina (22 px de altura, texto de 12 px) reservada no topo da tela. Defina `layout.status_bar: false` (ou desmarque **Mostrar a barra de status** na página web) para escondê-la. Ela se adapta à largura disponível em cada orientação e mostra:

- um **ponto** colorido com a conexão em uso, **Ethernet** ou **Wi-Fi** (com barras de sinal e, quando houver espaço, o nome da rede);
- o **endereço IP** do Pi;
- o **status** da conexão: verde = online, âmbar = conectado sem internet, vermelho = offline;
- o **espaço livre em disco** (`Disco 112 GB livre (47%)`).

| Paisagem (escuro) | Retrato (claro, Ethernet) |
|---|---|
| ![barra de status, paisagem](docs/images/status-bar-landscape.png) | ![barra de status, retrato](docs/images/status-bar-portrait.png) |

O conteúdo abaixo da barra é organizado na altura restante, então tudo continua cabendo. Os dados são lidos no próprio Pi (`/proc/net`, `/sys/class/net` e `iwgetid` ou `nmcli` para o nome do Wi-Fi, se instalados) e atualizados em segundo plano a cada 15 s. A checagem de internet é uma conexão TCP curta para `1.1.1.1` / `8.8.8.8`. Não precisa de root. Num computador que não é um Pi (por exemplo o seu Mac durante o desenvolvimento) podem faltar alguns campos.

## Painel de status
Opcional (`status_panel.mode`, ou **Painel de status** na página de configuração), desligado por padrão. Lê um `status.json` gravado por um coletor separado ([pi-status-collector](https://github.com/rigonatti/pi-status-collector): temperatura/CPU/memória/disco do Pi, mais VPS, serviços e backups a partir de uma página de status do Uptime Kuma) e mostra de dois jeitos:

- `strip`: uma faixa fina no pé da tela do calendário com um ponto colorido por seção (Pi, VPS, Backup, Serviços; verde/âmbar/vermelho). O calendário perde 20 px de altura.
- `rotate`: páginas de status (Pi, VPS, Backup, Serviços) alternam com o calendário: o calendário por `calendar_seconds` (padrão 40) e depois cada página por `page_seconds` (padrão 10). Com `pin_on_problem` (padrão ligado), enquanto algo estiver **vermelho** só as páginas com problema ficam na tela até a correção. Os alertas de flash dos compromissos têm sempre prioridade.

Se o `status.json` não existir ou tiver mais de 3 minutos, a tela mostra **Sem dados** em vermelho, e um coletor travado nunca parece verde. O caminho do arquivo é `status_panel.file` no `config.yaml` (padrão `/DATA/AppData/pi-status-collector/data/status.json`); o modo e os tempos são salvos pela página de configuração.

## Aparência clara / escura
`layout.appearance` (ou **Aparência** na página web) escolhe `dark` (padrão, escuro) ou `light` (claro). Recolore a tela inteira — fundo, textos, separadores, calendário, barra de status e as telas de alerta — mantendo o mesmo layout.

| `dark` | `light` |
|---|---|
| ![escuro](docs/images/appearance-dark.png) | ![claro](docs/images/appearance-light.png) |

## Alertas em flash
A tela pisca em tela cheia na cor do calendário do evento, mostrando o nome do calendário, o título e o horário.

- **Primeiro flash** (`alerts.minutes_before`, padrão `5`): *na hora do evento*, 1, 5 ou 10 minutos antes, ou qualquer número de minutos (ou uma lista). Dura `alerts.flash_seconds` (padrão 3 s).
- **Segundo flash** (`alerts.second_flash`, padrão desligado): um flash extra que **sempre dura 3 s** exatamente quando o evento começa, com "Começando agora". Serve para usar junto com um primeiro flash antecipado (por exemplo, 5 minutos antes).
- As duas opções **se excluem**: se o primeiro flash estiver em *na hora do evento* (`0`), o segundo é desativado; e enquanto o segundo estiver ligado, não dá para escolher *na hora do evento* no primeiro. A página de configuração garante isso, e o arquivo de configuração segue a mesma regra (o segundo flash é ignorado se `minutes_before` incluir `0`).

| Primeiro flash (5 min antes) | Segundo flash (na hora do evento) |
|---|---|
| ![primeiro flash](docs/images/alert.png) | ![segundo flash](docs/images/alert-now.png) |

## Estilo dos compromissos
`layout.event_background` (ou **Estilo dos compromissos** na página web) escolhe como cada evento mostra a cor do calendário. Vale para os dois temas e todos os layouts.

| `false` — Barra colorida na lateral | `true` — Fundo colorido |
|---|---|
| ![barra lateral](docs/images/style-bar.png) | ![fundo colorido](docs/images/style-background.png) |

## Visão semanal
Defina `layout.calendar_view: week` (ou **Visão do calendário → Faixa semanal** na página web) para trocar a grade do mês por uma **faixa compacta de uma linha com a semana atual** no topo, e a lista de compromissos abaixo. Cada dia mostra o dia da semana e o número, hoje fica destacado e os dias com eventos ganham pontinhos coloridos. A semana começa em `week_start`. Vale para os dois temas, os dois estilos de compromisso e todas as orientações. Nessa visão `layout.agenda_first` e `layout.show_calendar` não têm efeito (a faixa fica sempre no topo), e a página de configuração desliga e desabilita **Mostrar o calendário** enquanto **Faixa semanal** estiver selecionada.

| Paisagem (Rigonatti Theme) | Retrato (tema default, fundo colorido) |
|---|---|
| ![semanal paisagem](docs/images/weekly-landscape.png) | ![semanal retrato](docs/images/weekly-portrait.png) |

## Layout só com a lista
Defina `layout.show_calendar: false` (ou desmarque **Mostrar o calendário mensal** na página web) para esconder a grade do mês. O cabeçalho (hora e data) continua no topo e a lista usa o resto da tela: cabem mais compromissos e os títulos ganham espaço. Vale para os dois temas, todas as orientações e as linhas coloridas; `layout.agenda_first` não tem efeito nesse modo. Vale para a visão mensal (`layout.calendar_view: month`); a faixa semanal sempre mostra a sua própria linha de calendário.

| Paisagem (Rigonatti Theme) | Retrato (tema default) |
|---|---|
| ![só lista, paisagem](docs/images/agenda-only-landscape.png) | ![só lista, retrato](docs/images/agenda-only-portrait.png) |

## Requisitos
- Turing Smart Screen 3.5" **rev. A** (id serial USB `USB35INCHIPS` / `USB35INCHIPSV2`). Outras revisões não são suportadas pelo driver deste projeto.
- Raspberry Pi (testado num Pi 5, Raspberry Pi OS, Python 3.11) ou outro Linux/macOS com a tela no USB.
- A biblioteca [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) clonada na máquina. O Gcal só a *importa* para falar com a tela.
- Calendários como URLs ICS (veja [Como obter as URLs](#como-obter-as-urls-dos-calendários)).

## Instalação
```bash
# 1. a biblioteca da tela
git clone https://github.com/mathoudebine/turing-smart-screen-python ~/turing-smart-screen-python

# 2. o Gcal
git clone https://github.com/rigonatti/Turing-SmartScreen-CalendarDisplay.git ~/Turing-SmartScreen-CalendarDisplay
cd ~/Turing-SmartScreen-CalendarDisplay
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 3. configuração (tem URLs secretas; fica fora do git, mantenha privada)
cp config.example.yaml config.yaml && chmod 600 config.yaml
nano config.yaml        # calendars, lib_path, com_port, web.password
```
Seu usuário precisa acessar a porta serial (`sudo usermod -aG dialout $USER` e entrar de novo). Prefira um caminho estável em `display.com_port` (veja `ls /dev/serial/by-id/`).

### Teste
Pare o que já usa a tela (o monitor oficial, por exemplo): só um processo pode abrir a porta serial. Depois:
```bash
.venv/bin/python -m gcal.run --once             # desenha uma vez e sai
.venv/bin/python -m gcal.run --dry-run --once   # sem hardware: grava out/dry_run.png
```
Se a tela ficar escura, use `display.reset_on_start: true`. (O Gcal envia *tela ligada* ao iniciar, porque o monitor oficial a desliga ao parar.)

### Como serviços
```bash
# edite User= e os caminhos nos dois arquivos; no gcal.service, Conflicts=/After= citam o
# serviço que deve ser parado (ex.: seu monitor do sistema) — troque o nome ou remova
sudo cp deploy/gcal.service deploy/gcal-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now gcal gcal-web
journalctl -u gcal -f
```
Para voltar ao programa anterior: `sudo systemctl disable --now gcal && sudo systemctl start <seu-serviço>`.

## Página de configuração
Abra `http://<pi>:8080`. Configure calendários (adicionar / remover / atualizar URL, nome e cor, com botão **Testar**), modo de visualização, aparência (escuro / claro), barra de status, tema da lista, visão do calendário (grade do mês ou faixa semanal), se mostra o calendário, template (posição da lista e do calendário), estilo dos compromissos, idioma da tela e os alertas em flash (liga/desliga, quando, duração e segundo flash). A pré-visualização muda conforme você ajusta.

- As escolhas vão para `settings.json` ao lado do `config.yaml` (fora do git, permissão 600) e **sobrepõem** as mesmas chaves do `config.yaml`. O serviço `gcal` recarrega sozinho.
- As URLs salvas nunca voltam ao navegador (o token secreto aparece mascarado). Campo de URL vazio mantém a atual.
- **Defina `web.password`** (HTTP Basic, qualquer usuário). A página usa HTTP simples: mantenha em rede confiável/VPN ou atrás de um proxy reverso com TLS.
- O idioma da *página* (inglês por padrão / Português) é escolhido no seletor do canto superior direito e fica salvo no navegador; o idioma da *tela* é outra opção.

## Como obter as URLs dos calendários
- **Google Agenda:** Configurações → seu calendário → *Integrar agenda* → **Endereço secreto no formato iCal**. Termina em `basic.ics` e tem um token privado: trate como senha (dá para redefinir ali). Administradores do Google Workspace podem desativar essa opção.
- **Calendários públicos do Google:** `https://calendar.google.com/calendar/ical/<endereço>/public/basic.ics`.
- **iCloud:** compartilhe o calendário como público e use o link `webcal://` (`https://` também serve).
- **Fantastical** é só um cliente: use a URL ICS da conta Google/iCloud por trás.
Links como `calendar.google.com/calendar/embed?src=...` **não** são feeds ICS.

**Se um calendário só mostra "Busy"** (o endereço público iCal do Google, ou não há endereço secreto porque o calendário só é compartilhado como disponível/ocupado ou o administrador do Workspace desativou), o feed não contém títulos, então nenhum leitor de ICS consegue mostrá-los. Use a fonte da API do Google abaixo.

## Google Agenda com todos os detalhes (OAuth)
`type: google` lê o calendário pela **API oficial do Google Agenda** com acesso somente leitura: **títulos** reais, eventos de dia inteiro e **todas as agendas** de uma conta (`calendars: all` = as marcadas no Google Agenda, ou uma lista de ids). Eventos que você recusou e os cancelados são ignorados; as regras de `ignore` continuam valendo. Nada fica público. Usa só a biblioteca padrão (nenhum pacote extra no Pi).

**Configuração única** (uns 10 minutos, num computador com navegador, por exemplo o seu Mac):

1. No [Google Cloud Console](https://console.cloud.google.com/) crie um projeto (qualquer nome) e ative a **Google Calendar API** (APIs e serviços → Biblioteca).
2. Configure a **tela de consentimento OAuth** (Google Auth Platform → Público). Se a conta pertence a uma organização do **Google Workspace**, escolha **Interno** (o token nunca expira). Caso contrário, escolha **Externo**, adicione você mesmo como *usuário de teste* e depois clique em **Publicar app** — no modo "Teste" o Google expira o token em 7 dias. O aviso de "app não verificado" que aparece é esperado num app pessoal: *Avançado → Acessar … (não seguro)*.
3. Credenciais → **Criar credenciais → ID do cliente OAuth → Tipo de aplicativo: App para computador**, depois **Baixar JSON** e salve como `google-client.json` na pasta do projeto (fica fora do git).
4. No `config.yaml`, troque a entrada ICS desse calendário por uma do Google (veja o [config.example.yaml](config.example.yaml)):
   ```yaml
   calendars:
     - {name: Pessoal, type: google, calendars: all, color: "#A142F4"}
   ```
   Se você já salvou pela página de configuração, a lista de calendários está no `settings.json` (que **sobrepõe** o `config.yaml`): altere a entrada lá.
5. Autorize uma vez; o navegador abre, você entra e aprova o acesso **somente leitura**:
   ```bash
   .venv/bin/python -m gcal.auth --calendar Pessoal
   ```
   Isso grava `google-token-pessoal.json` (permissão 600, fora do git).
6. Copie o token (e o seu `config.yaml`) para o Pi, ao lado do `config.yaml` dele:
   ```bash
   scp google-token-pessoal.json pi@<pi>:~/Turing-SmartScreen-CalendarDisplay/
   ```
   O `gcal` pega no próximo download (no máximo `refresh.events_minutes` depois) — ou rode `sudo systemctl restart gcal`.

Na página de configuração uma conta Google aparece como uma linha com o campo de URL desativado ("Conta Google (OAuth)"); dá para renomear, mudar a cor e usar **Testar** (faz uma chamada real à API e mostra quantos eventos voltaram). Para adicionar ou reautorizar uma conta use o `gcal.auth`. Para revogar o acesso: [myaccount.google.com/permissions](https://myaccount.google.com/permissions) e apague o arquivo de token. O `google-client.json` e o token só permitem **ler** os seus calendários; mantenha-os privados como qualquer credencial.

## Referência de configuração
`config.yaml` (veja [config.example.yaml](config.example.yaml)); chaves com ⚙ também podem ser mudadas na página web.

| Chave | Padrão | Descrição |
|---|---|---|
| `display.orientation` ⚙ | `portrait` | `portrait`, `landscape`, `reverse_portrait`, `reverse_landscape` (use uma "reverse" se a imagem sair de cabeça para baixo) |
| `display.brightness` | `25` | 0–100 |
| `display.com_port` | `AUTO` | caminho da porta serial ou `AUTO` |
| `display.lib_path` | `~/turing-smart-screen-python` | onde a biblioteca da tela está clonada |
| `display.reset_on_start` | `false` | reinicia a tela ao iniciar (+5 s) |
| `layout.appearance` ⚙ | `dark` | `dark` (escuro) ou `light` (claro) ([Aparência](#aparência-clara--escura)) |
| `layout.status_bar` ⚙ | `true` | barra fina no topo com IP, conexão (Ethernet / Wi-Fi) + status e disco livre ([Barra de status](#barra-de-status)) |
| `layout.theme` ⚙ | `default` | estilo da lista: `default` ou `rigonatti` ([Temas](#temas)) |
| `layout.calendar_view` ⚙ | `month` | `month`: grade mensal; `week`: faixa da semana atual com a lista abaixo ([Visão semanal](#visão-semanal)) |
| `layout.show_calendar` ⚙ | `true` | `false` = só a lista de compromissos, sem calendário mensal; só para `calendar_view: month` ([Layout só com a lista](#layout-só-com-a-lista)) |
| `layout.agenda_first` ⚙ | `true` | retrato: lista em cima; paisagem: lista à esquerda. `false` inverte |
| `layout.event_background` ⚙ | `false` | `false`: barra fina colorida na lateral; `true`: linha inteira preenchida com a cor do calendário ([Estilo dos compromissos](#estilo-dos-compromissos)) |
| `locale` ⚙ | `en` | idioma da tela: `en`, `pt-BR` |
| `timezone` | `America/Sao_Paulo` | fuso IANA usado para exibir os eventos |
| `week_start` | `monday` | `monday` ou `sunday` |
| `refresh.events_minutes` | `5` | intervalo de download dos calendários |
| `alerts.enabled` ⚙ | `true` | flash antes dos eventos |
| `alerts.minutes_before` ⚙ | `5` | número ou lista; `0` = na hora do evento; `[10, 5]` avisa duas vezes |
| `alerts.second_flash` ⚙ | `false` | flash extra de 3 s exatamente na hora do evento; desativado se `minutes_before` incluir `0` ([Alertas em flash](#alertas-em-flash)) |
| `alerts.flash_seconds` ⚙ | `3` | duração do primeiro flash |
| `alerts.blink_interval` | `0` | segundos mínimos por quadro (um quadro já leva ~2 s na serial USB) |
| `alerts.only_calendars` | `[]` | restringe os avisos a estes nomes de calendário |
| `ignore.description_contains` / `title_contains` / `title_equals` | `[]` | oculta eventos (ignora maiúsculas e acentos); vale também dentro de um calendário |
| `calendars[].name` ⚙ | – | nome único (aparece no aviso) |
| `calendars[].type` | `ics` | `ics` (URL iCal) ou `google` (API do Google Agenda, OAuth — veja [acima](#google-agenda-com-todos-os-detalhes-oauth)) |
| `calendars[].url` ⚙ | – | URL ICS `https://` ou `webcal://` (só para `ics`) |
| `calendars[].calendars` | `primary` | só para `google`: `primary`, `all` (agendas marcadas no Google Agenda) ou uma lista de ids de agenda |
| `calendars[].token_file` | `google-token-<nome>.json` | só para `google`: token gravado pelo `gcal.auth`, relativo ao arquivo de configuração |
| `google.client_file` | `google-client.json` | JSON do cliente OAuth do Google Cloud, usado pelo `gcal.auth` |
| `calendars[].color` ⚙ | `#4285F4` | `#rrggbb` |
| `web.host` / `web.port` / `web.password` | `0.0.0.0` / `8080` / vazio | página de configuração |

**Linha de comando**
```
python -m gcal.run  [--config ARQ] [--once] [--dry-run] [--orientation O] [--now "AAAA-MM-DD HH:MM:SS"]
python -m gcal.web  [--config ARQ] [--host H] [--port P]
python -m gcal      [--config ARQ] [--orientation O] [--out ARQ.png]   # um PNG de prévia com dados reais
```
`--orientation` fixa a orientação (ignora a página web). `--now` simula o relógio com `--dry-run` (útil para ver um aviso).

## Solução de problemas
| Sintoma | O que fazer |
|---|---|
| Tela escura depois de parar o monitor oficial | atualize o Gcal (ele envia *tela ligada*); senão `display.reset_on_start: true` |
| `Permission denied` na porta serial | coloque seu usuário no grupo `dialout` e entre de novo |
| "library not found" | corrija `display.lib_path` |
| Imagem de cabeça para baixo | use `reverse_landscape` / `reverse_portrait` |
| Sem eventos | use **Testar** na página; confira se a URL é um feed `.ics` de verdade; o Google pode atrasar algumas horas |
| Pisca devagar | cada quadro em tela cheia leva ~2 s na serial da tela; um flash de 3 s mostra 1–2 piscadas |
| Os segundos pararam | o Pi, o serviço `gcal` ou a ligação com a tela travou: veja `systemctl status gcal` e `journalctl -u gcal -f` |
| A barra de status não mostra o nome do Wi-Fi | instale `wireless-tools` (`iwgetid`) ou use o NetworkManager (`nmcli`); o nome é opcional |
| Dois programas disputam a tela | pare o outro serviço; mantenha `Conflicts=` no `gcal.service` |

## Como funciona
`sources.py` baixa os feeds ICS (com cache por calendário), expande recorrências, converte fusos, filtra e remove duplicatas. `render.py` desenha o quadro inteiro (320×480 / 480×320) com Pillow; `display.py` o envia com o `LcdCommRevA.DisplayPILImage` da biblioteca. `run.py` só redesenha o quadro completo quando algo visível muda (a serial é lenta), atualiza apenas a região do relógio a cada segundo, baixa os calendários e lê o status do sistema em threads de fundo, mostra os avisos e recarrega `config.yaml`/`settings.json` quando mudam. `web.py` é um servidor HTTP sem dependências para a página de configuração.

## Desenvolvimento
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_sources.py && .venv/bin/python tests/test_alerts.py && .venv/bin/python tests/test_web.py
.venv/bin/python tests/preview.py        # PNGs de prévia em out/ (dados fictícios)
.venv/bin/python tests/hw_alert_test.py  # no Pi, monitor parado: envia 8 quadros de aviso e mede o tempo
```
Para criar um tema: escreva uma função `_agenda_<nome>(draw, box, now, events, n, S, event_bg)` em `gcal/render.py` e registre em `AGENDAS` e `THEMES`.
Ideias futuras: fonte CalDAV, outras revisões de tela, mais idiomas, relógio de 12 horas.

## Licença
Copyright (C) 2026 [Thiago Rigonatti](https://www.rigonatti.com) · [github.com/rigonatti](https://github.com/rigonatti)

O Gcal é software livre: você pode redistribuí-lo e/ou modificá-lo sob os termos da **GNU General Public License v3.0 ou posterior** (veja [LICENSE](LICENSE)). Não há nenhuma garantia. Ele importa em tempo de execução a biblioteca *turing-smart-screen-python* (GPL-3.0), por isso usa a mesma licença.

## Créditos
Protocolo da tela: [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) (GPL-3.0). Fonte: Roboto (Apache-2.0).
