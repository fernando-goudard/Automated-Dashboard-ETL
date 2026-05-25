# Automated Dashboard ETL

### Objetivo:
 Esse projeto busca simular um ETL automatizado que irá transformar os dados brutos do log operacional de um fazenda de impressoras 3D, em indicadores de performance relevantes para os stakeholders, focando principalmente nos custos com eletricidade da operação, comparação entre possíveis tarifas, e na quantidade de falhas por tipo e equipamento.

### Desenvolvimento:
#### Fonte:
Para a realização desse projeto foi utilizado um [database sintético da kaggle](https://www.kaggle.com/datasets/ziya07/smart-manufacturing-iot-cloud-monitoring-dataset/)

#### Experimentação:
Um Jupyter Notebook foi utilizado para:

 - Converter o dataset original em logs operacionais, simulando o que seria obtido por um sistema de monitoramento;
 - Inserir os logs em um database SQL (o SQLite foi utilizado para reduzir a complexidade)
 - Realizar a EDA para criar funções para o script ETL
 - Popular o database com outras informações relevantes para o projeto como valores de tarifas de energia elétrica (Obtidas pela ENEL)

#### Automação:
Após realizar a análise exploratória de dados, e definir as transformações necessárias, o passo a passo final foi automatizado em um script .py.
O Script faz a consulta diretamente ao banco de dados para obter as informações dos logs de operação.
O Script foi programado com 3 modos de operação:

 1 - Realizar as transformações em um range de datas definido
 
 2 - Realizar as transformações por um numero definido de dias anterior
 
 3 - Realizar as transformações em todos os dados disponíveis.
 
O Script carrega as informações transformadas em 3 tabelas .csv que alimentam o dashboard no Tableau.
O Script foi montado com funções, em especial as de extração e carregamento de dados que podem ser alteradas para conectar com outros tipos de Database.

#### Dashboard
Como finalização os dados transformados foram organizados em um dashboard para exibição.
O dashboard mostra:

 - Dados históricos de despesas de energia elétrica (por tarifa)
 - Previa de conta elétrica mensal (por tarifa)
 - Dados históricos de falhas detectadas pelo sistema de monitoramento
 - Comparativo de proporção por tipo de falha
 - Quantidade de falhas por equipamento

O Dashboard pode ser acessado pelo [link](https://public.tableau.com/app/profile/fernando.goudard/viz/dash_17780963679680/Painel1?publish=yes)

### Resultados:
#### Dashboard:
<img width="1366" height="723" alt="image" src="https://github.com/user-attachments/assets/430f820a-9cd8-4d41-b037-19df2ea9d6d2" />

#### Script:
<img width="975" height="395" alt="Captura de tela 2026-05-25 120238" src="https://github.com/user-attachments/assets/db99542c-c4c0-40be-83cb-a410d9731bcb" />


    
