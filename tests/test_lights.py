# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gcal.lights import Lights, desired_state, lights_settings
from gcal.render import Event

t = datetime(2026, 12, 1, 15, 0)
M = lambda m: timedelta(minutes=m)
S = lights_settings({"lights": {"enabled": True, "webhook_url": "http://x"}})
assert S["enabled"] and S["minutes_before"] == 5 and S["repeat_seconds"] == 300
assert not lights_settings({"lights": {"enabled": True}})["enabled"]            # sem URL: desligado
assert not lights_settings({})["enabled"]

A = Event("Reunião A", t, t + M(60), "#A142F4", False, "Rigonatti")
B = Event("Reunião B", t + M(30), t + M(90), "#FF9500", False, "VNDI")
DIA = Event("Dia todo", t.replace(hour=0), t.replace(hour=0) + timedelta(days=1), "#0F9D58", True, "Nebula")
st = lambda evs, now, s=S: desired_state(evs, now, s)

# estados básicos
assert st([A], t - M(6)) == {"modo": "apagado"}
assert st([A], t - M(5)) == {"modo": "pre", "cor": "#A142F4", "titulo": "Reunião A", "calendario": "Rigonatti"}
assert st([A], t - timedelta(seconds=1))["modo"] == "pre"
assert st([A], t)["modo"] == "ativo"
assert st([A], t + M(59))["modo"] == "ativo"
assert st([A], t + M(60)) == {"modo": "apagado"}                                 # no fim apaga
assert st([DIA], t) == {"modo": "apagado"}                                       # dia inteiro não acende
# cor inválida vira branco
assert st([Event("X", t, t + M(5), "azul", False, "C")], t)["cor"] == "#FFFFFF"
# sobrepostos: o aviso do próximo evento vence o que está em andamento; depois volta o que segue ativo
assert st([A, B], t + M(26))["modo"] == "pre" and st([A, B], t + M(26))["cor"] == "#FF9500"
assert st([A, B], t + M(31))["cor"] == "#FF9500"                                 # B começou depois: vence A
assert st([A, B], t + M(61))["cor"] == "#FF9500"                                 # A acabou, B segue
# filtro de calendários e janela configurável
S2 = lights_settings({"lights": {"enabled": True, "webhook_url": "x", "only_calendars": ["VNDI"], "minutes_before": 10}})
assert st([A], t - M(5), S2) == {"modo": "apagado"}
assert st([B], t + M(20), S2)["modo"] == "pre"

# envio: só quando muda, "ativo" repete, "pre"/"apagado" não repetem
sent, clk = [], [0.0]
L = Lights({"lights": {"enabled": True, "webhook_url": "http://x", "repeat_seconds": 300}},
           post=lambda u, p: sent.append(p), clock=lambda: clk[0], threaded=False)
modes = lambda: [m["modo"] for m in sent]
assert not L.update([A], t - M(30)) and sent == []                               # início: não apaga o que existe
assert L.update([A], t - M(5)) and modes() == ["pre"]
clk[0] = 10
assert not L.update([A], t - M(4)) and modes() == ["pre"]                        # pre não repete
clk[0] = 20
assert L.update([A], t) and modes() == ["pre", "ativo"]
clk[0] = 200
assert not L.update([A], t + M(3)) and len(sent) == 2                            # ainda sem repetir
clk[0] = 330
assert L.update([A], t + M(5)) and modes() == ["pre", "ativo", "ativo"]          # repete a cada 300 s
clk[0] = 340
assert L.update([A], t + M(60)) and modes()[-1] == "apagado"                     # fim: apaga uma vez
clk[0] = 1000
assert not L.update([A], t + M(120)) and modes()[-1] == "apagado" and len(sent) == 4

# falha de entrega: tenta de novo depois de 15 s, sem martelar a cada segundo
calls, fail = [], [True]
def flaky(u, p):
    calls.append(p["modo"])
    if fail[0]:
        raise OSError("down")
clk[0] = 0.0
F = Lights({"lights": {"enabled": True, "webhook_url": "http://x"}}, post=flaky, clock=lambda: clk[0], threaded=False)
assert not F.update([A], t) and calls == ["ativo"]
clk[0] = 5
assert not F.update([A], t) and calls == ["ativo"]                               # espera
clk[0] = 16
fail[0] = False
assert F.update([A], t) and calls == ["ativo", "ativo"] and F.last["modo"] == "ativo"
# nova URL: reenvia o estado atual
F.configure({"lights": {"enabled": True, "webhook_url": "http://y"}})
clk[0] = 20
assert F.update([A], t) and len(calls) == 3
# desligado: nada é enviado
assert not Lights({}, post=lambda u, p: calls.append("x"), threaded=False).update([A], t)
assert "x" not in calls
print("ok")
