"""make validate: validação do IAG (T07).

Uso: ``python -m iag.validacao [csv_radar] [pasta_dados]``

- csv_radar: tabela por deputado do Radar do Congresso, da T07a
  (padrão: dados/referencias/referencias-externas-radar-deputados.csv).
- pasta_dados: onde gravar a planilha da auditoria e as tabelas por deputado,
  que são dados e não vão para o Git (padrão: dados/validacao).
Os gráficos vão para relatorios/.
"""

import logging
import sys
from pathlib import Path

import pandas as pd

from iag.db import motor
from iag.validacao import validacao as v

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 200)

radar_csv = Path(sys.argv[1] if len(sys.argv) > 1 else "dados/referencias/referencias-externas-radar-deputados.csv")
pasta = Path(sys.argv[2] if len(sys.argv) > 2 else "dados/validacao")
pasta.mkdir(parents=True, exist_ok=True)
rel = Path("relatorios")

eng = motor()
l = v.linhas(eng)
iag = v.oficial(eng)

print("\n## 1. Face\n", v.face(eng, iag).round(1).to_string(index=False))

r = v.radar(l, radar_csv)
print("\n## 2. Radar: deputados ligados", r.por_deputado["presenca_simples"].notna().sum(), "de", len(r.por_deputado))
print(r.correlacoes.round(3).to_string(index=False))
print(r.por_ano.round(3).to_string(index=False))
print(r.por_partido.round(1).to_string())
print(r.camara.round(1).to_string(index=False))
dif = r.por_deputado.assign(dif=lambda d: d.iag_simples - d.radar)
dif = dif[(dif["n"] >= 30) & dif["dif"].notna()]
dif = dif.reindex(dif["dif"].abs().sort_values(ascending=False).index)
print(dif[["nome", "partido", "n", "n_iag", "radar", "iag_simples", "dif"]].head(15).round(1).to_string(index=False))
print("razão n_radar / n_iag:", (dif["n"] / dif["n_iag"]).describe().round(3).to_dict())
dif.to_csv(pasta / "T07-radar-por-deputado.csv", index=False)
print("\n## tendência\n", v.tendencia(l).round(1).to_string())

sens, resumo = v.sensibilidade(l, iag)
print("\n## 3. Sensibilidade\n", resumo.round(4).to_string(index=False))
aviso = sens[v.aviso(sens)].sort_values("oficial")
cols = ["nome_parlamentar", "partido_atual", "uf", "n_votacoes", "oficial", *v.VARIACOES, "faixa_oficial", "mudancas_de_faixa"]
print(len(aviso), "deputados com aviso\n", aviso[cols].round(1).to_string(index=False))
sens.to_csv(pasta / "T07-sensibilidade-por-deputado.csv")
print("ouro.validacao_sensibilidade: avisos =", v.gravar_sensibilidade(eng, sens))

aud = v.auditoria(eng, l, pasta / "T07-auditoria-amostral.xlsx")
print("\n## 4. Auditoria\n", aud[["n", "id_votacao", "data", "sigla_proposicao", "tipo_materia", "orientacao", "peso_final"]].to_string(index=False))

v.grafico_radar(r.por_deputado, rel / "T07-radar-vs-iag.png")
v.grafico_sensibilidade(sens, rel / "T07-sensibilidade.png")
v.grafico_tendencia(eng, rel / "T07-tendencia-mediana.png")
print("ok")
