  arquivos no zip: ['EmendasParlamentares.csv', 'EmendasParlamentares_Convenios.csv', 'EmendasParlamentares_Parcerias.csv', 'EmendasParlamentares_PlanodeTrabalhoParcerias.csv', 'EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv', 'EmendasParlamentares_PorFavorecido.csv']
  usando: EmendasParlamentares_PorFavorecido.csv
  colunas emendas: ['Código da Emenda', 'Código do Autor da Emenda', 'Nome do Autor da Emenda', 'Número da emenda', 'Tipo de Emenda', 'Ano/Mês', 'Código do Favorecido', 'Favorecido', 'Natureza Jurídica', 'Tipo Favorecido', 'UF Favorecido', 'Município Favorecido', 'Valor Recebido']
  mapeamento: {'codigo': 'Código da Emenda', 'ano': 'Ano/Mês', 'tipo': 'Tipo de Emenda', 'autor': 'Nome do Autor da Emenda', 'municipio': 'Município Favorecido', 'uf': 'UF Favorecido', 'localidade': None, 'funcao': None, 'pago': 'Valor Recebido', 'favorecido': 'Favorecido', 'cod_favorecido': 'Código do Favorecido', 'empenhado': None, 'natureza': 'Natureza Jurídica', 'tipo_favorecido': 'Tipo Favorecido'}
  emendas no arquivo: 840295
# Análises do arquivo de emendas (Portal da Transparência)

Valores em R$ milhões, por ano da emenda, pago + restos a pagar pagos.

## Total por tipo de emenda

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| Emenda Individual - Transferências com Finalidade Definida | 7.791 | 7.695 | 6.863 | 7.027 | 13.085 | 16.044 | 15.810 | 12.923 |
| Emenda de Bancada | 4.089 | 5.999 | 6.472 | 5.277 | 6.519 | 6.764 | 8.382 | 4.979 |
| Emenda de Relator | 367 | 18.409 | 13.686 | 8.075 | 0 | 0 | 0 | 0 |
| Emenda Individual - Transferências Especiais | 0 | 621 | 2.039 | 3.317 | 7.079 | 7.682 | 6.930 | 6.115 |
| Emenda de Comissão | 137 | 529 | 0 | 235 | 4.170 | 9.966 | 7.163 | 5.531 |

## Total por função

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| Saúde | 6.499 | 12.161 | 15.341 | 14.622 | 14.062 | 23.416 | 24.807 | 20.863 |
| Encargos especiais | 227 | 1.210 | 2.043 | 3.333 | 7.220 | 7.851 | 7.167 | 6.227 |
| Urbanismo | 1.700 | 3.027 | 4.043 | 1.435 | 1.999 | 1.162 | 1.344 | 211 |
| Múltiplo | 6 | 5.608 | 2.473 | 405 | 272 | 2.137 | 0 | 0 |
| Educação | 971 | 1.835 | 721 | 826 | 1.218 | 1.204 | 1.011 | 204 |
| Agricultura | 554 | 1.006 | 1.375 | 288 | 2.555 | 544 | 794 | 186 |
| Assistência social | 190 | 960 | 287 | 1.266 | 765 | 889 | 788 | 956 |
| Segurança pública | 654 | 3.108 | 354 | 256 | 324 | 512 | 232 | 37 |
| Desporto e lazer | 242 | 340 | 378 | 310 | 408 | 824 | 705 | 266 |
| Transporte | 344 | 1.484 | 458 | 280 | 573 | 124 | 123 | 0 |
| Defesa nacional | 281 | 571 | 565 | 498 | 463 | 336 | 157 | 61 |
| Direitos da cidadania | 76 | 454 | 169 | 133 | 138 | 334 | 199 | 90 |
| Comércio e serviços | 208 | 118 | 109 | 56 | 260 | 331 | 331 | 92 |
| Cultura | 98 | 210 | 68 | 83 | 164 | 260 | 285 | 244 |
| Gestão ambiental | 157 | 402 | 73 | 26 | 61 | 62 | 74 | 7 |
| Ciência e Tecnologia | 106 | 126 | 76 | 47 | 87 | 64 | 84 | 16 |
| Organização agrária | 8 | 70 | 93 | 29 | 65 | 157 | 89 | 53 |
| Saneamento | 2 | 358 | 25 | 0 | 49 | 0 | 0 | 0 |
| Previdência social | 0 | 94 | 322 | 0 | 0 | 12 | 0 | 0 |
| Trabalho | 12 | 17 | 13 | 10 | 114 | 122 | 53 | 22 |
| Comunicações | 0 | 20 | 56 | 11 | 33 | 70 | 20 | 8 |
| Administração | 23 | 44 | 0 | 2 | 4 | 21 | 7 | 0 |
| Indústria | 26 | 12 | 7 | 0 | 7 | 21 | 8 | 3 |
| Habitação | 0 | 9 | 7 | 13 | 2 | 0 | 0 | 0 |
| Relações exteriores | 0 | 3 | 4 | 2 | 10 | 5 | 2 | 2 |

## Função × tipo (funções com queda/alta relevantes)

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| Saúde / Emenda Individual - Transferências com Finalidade Definida | 4.704 | 5.273 | 4.963 | 5.609 | 10.690 | 12.870 | 12.761 | 11.082 |
| Encargos especiais / Emenda Individual - Transferências Especiais | 0 | 621 | 2.039 | 3.317 | 7.079 | 7.682 | 6.930 | 6.115 |
| Saúde / Emenda de Bancada | 1.744 | 3.247 | 2.928 | 2.583 | 3.330 | 3.516 | 6.361 | 4.660 |
| Saúde / Emenda de Comissão | 22 | 101 | 0 | 102 | 41 | 7.030 | 5.684 | 5.121 |
| Saúde / Emenda de Relator | 29 | 3.540 | 7.451 | 6.328 | 0 | 0 | 0 | 0 |
| Múltiplo / Emenda de Relator | 0 | 5.529 | 2.440 | 405 | 0 | 0 | 0 | 0 |
| Urbanismo / Emenda de Bancada | 350 | 802 | 1.344 | 931 | 196 | 562 | 420 | 102 |
| Educação / Emenda de Bancada | 687 | 381 | 490 | 471 | 732 | 707 | 599 | 56 |
| Urbanismo / Emenda de Relator | 11 | 1.485 | 2.166 | 184 | 0 | 0 | 0 | 0 |
| Urbanismo / Emenda Individual - Transferências com Finalidade Definida | 1.336 | 672 | 533 | 284 | 85 | 285 | 245 | 57 |
| Urbanismo / Emenda de Comissão | 2 | 69 | 0 | 36 | 1.719 | 316 | 679 | 51 |
| Segurança pública / Emenda de Relator | 0 | 2.644 | 0 | 0 | 0 | 0 | 0 | 0 |
| Educação / Emenda Individual - Transferências com Finalidade Definida | 262 | 331 | 231 | 245 | 347 | 497 | 412 | 148 |
| Transporte / Emenda de Bancada | 317 | 650 | 445 | 272 | 331 | 120 | 117 | 0 |
| Segurança pública / Emenda de Bancada | 581 | 305 | 270 | 190 | 178 | 323 | 123 | 6 |
| Múltiplo / Emenda de Comissão | 0 | 3 | 0 | 0 | 0 | 1.849 | 0 | 0 |
| Educação / Emenda de Relator | 21 | 1.035 | 0 | 110 | 0 | 0 | 0 | 0 |
| Defesa nacional / Emenda de Bancada | 0 | 170 | 175 | 358 | 254 | 143 | 23 | 2 |
| Defesa nacional / Emenda Individual - Transferências com Finalidade Definida | 245 | 173 | 102 | 73 | 144 | 164 | 134 | 59 |
| Encargos especiais / Emenda de Relator | 209 | 583 | 0 | 0 | 0 | 0 | 0 | 0 |
| Transporte / Emenda de Relator | 23 | 758 | 0 | 0 | 0 | 0 | 0 | 0 |
| Segurança pública / Emenda Individual - Transferências com Finalidade Definida | 74 | 137 | 84 | 62 | 74 | 186 | 109 | 31 |
| Encargos especiais / Emenda de Bancada | 10 | 0 | 0 | 9 | 121 | 134 | 218 | 100 |
| Defesa nacional / Emenda de Relator | 35 | 199 | 288 | 67 | 0 | 0 | 0 | 0 |
| Gestão ambiental / Emenda de Relator | 0 | 355 | 0 | 0 | 0 | 0 | 0 | 0 |
| Múltiplo / Emenda Individual - Transferências com Finalidade Definida | 6 | 76 | 33 | 0 | 197 | 26 | 0 | 0 |
| Múltiplo / Emenda de Bancada | 0 | 0 | 0 | 0 | 74 | 261 | 0 | 0 |
| Transporte / Emenda de Comissão | 4 | 50 | 0 | 0 | 211 | 3 | 0 | 0 |
| Gestão ambiental / Emenda Individual - Transferências com Finalidade Definida | 19 | 14 | 39 | 25 | 16 | 52 | 74 | 7 |
| Gestão ambiental / Emenda de Bancada | 133 | 21 | 35 | 1 | 37 | 2 | 0 | 0 |
| Educação / Emenda de Comissão | 0 | 87 | 0 | 0 | 139 | 0 | 0 | 0 |
| Defesa nacional / Emenda de Comissão | 0 | 28 | 0 | 0 | 65 | 29 | 0 | 0 |
| Segurança pública / Emenda de Comissão | 0 | 22 | 0 | 4 | 72 | 3 | 0 | 0 |
| Encargos especiais / Emenda Individual - Transferências com Finalidade Definida | 4 | 4 | 4 | 7 | 9 | 34 | 18 | 12 |
| Transporte / Emenda Individual - Transferências com Finalidade Definida | 1 | 26 | 13 | 8 | 30 | 1 | 6 | 0 |
| Gestão ambiental / Emenda de Comissão | 5 | 12 | 0 | 0 | 9 | 8 | 0 | 0 |
| Encargos especiais / Emenda de Comissão | 3 | 2 | 0 | 0 | 10 | 0 | 0 | 0 |

## Segurança pública: onde foi aplicada

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| estado | 538 | 1.597 | 309 | 177 | 163 | 395 | 205 | 28 |
| nacional | 6 | 991 | 8 | 17 | 101 | 77 | 25 | 9 |
| região/outro | 45 | 495 | 31 | 33 | 52 | 34 | 3 | 0 |
| município | 64 | 25 | 6 | 29 | 8 | 5 | 1 | 0 |

## Segurança pública: subfunção

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| Policiamento | 622 | 2.383 | 345 | 253 | 314 | 508 | 222 | 34 |
| Defesa civil | 31 | 399 | 5 | 2 | 1 | 2 | 0 | 0 |
| Múltiplo | 0 | 277 | 0 | 0 | 0 | 0 | 0 | 0 |
| Direitos individuais, coletivos e difusos | 0 | 27 | 1 | 0 | 0 | 2 | 2 | 3 |
| Administração geral | 0 | 20 | 0 | 0 | 0 | 0 | 0 | 0 |
| Custódia e reintegração social | 0 | 1 | 2 | 1 | 6 | 1 | 8 | 0 |
| Assistência comunitária | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| Informação e inteligência | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Segurança pública: ação

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A CRIMINALIDA | 0 | 449 | 322 | 195 | 262 | 413 | 144 | 4 |
| APRIMORAMENTO DA SEGURANCA PUBLICA NACIONAL | 0 | 1.258 | 0 | 0 | 0 | 0 | 0 | 0 |
| FORTALECIMENTO E MODERNIZACAO DAS INSTITUICOES DE SEGURANCA PUBLICA | 493 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| IMPLEMENTACAO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A CRIMINALIDADE | 0 | 426 | 0 | 0 | 0 | 0 | 0 | 0 |
| ACOES DE PROTECAO E DEFESA CIVIL | 1 | 342 | 0 | 0 | 0 | 1 | 0 | 0 |
| Múltiplo | 0 | 277 | 0 | 0 | 1 | 0 | 0 | 0 |
| PREVENCAO E REPRESSAO AO TRAFICO ILICITO DE DROGAS E A CRIMES PRATICADOS CONTRA BENS, SERV | 0 | 215 | 1 | 1 | 3 | 13 | 25 | 19 |
| POLICIAMENTO, FISCALIZACAO, ENFRENTAMENTO A CRIMINALIDADE E CORRUPCAO | 6 | 29 | 8 | 13 | 31 | 64 | 37 | 8 |
| APOIO A MODERNIZACAO DAS INSTITUICOES DE SEGURANCA PUBLICA | 119 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CONSTRUCAO E AMPLIACAO DE UNIDADES OPERACIONAIS E ADMINISTRATIVAS DA PRF | 3 | 7 | 14 | 42 | 16 | 15 | 8 | 3 |
| APOIO A PLANOS, PROJETOS E OBRAS DE REDUCAO DE RISCOS DE MOVIMENTOS DE MASSA EM AREAS URBA | 0 | 57 | 0 | 0 | 1 | 0 | 0 | 0 |
| COORDENACAO E FORTALECIMENTO DO SISTEMA NACIONAL DE PROTECAO E DEFESA CIVIL - SINPDEC | 28 | 0 | 5 | 2 | 0 | 0 | 0 | 0 |
| ARTICULACAO DE POLITICA PUBLICA SOBRE DROGAS | 0 | 27 | 1 | 0 | 0 | 2 | 2 | 3 |
| ADMINISTRACAO DA UNIDADE | 0 | 20 | 0 | 0 | 0 | 0 | 0 | 0 |
| APOIO AO SISTEMA PENITENCIARIO NACIONAL | 0 | 0 | 0 | 0 | 6 | 1 | 8 | 0 |
| APRIMORAMENTO DA INFRAESTRUTURA DA POLICIA FEDERAL | 0 | 0 | 1 | 2 | 1 | 2 | 7 | 1 |
| APRIMORAMENTO DO SISTEMA PENITENCIARIO NACIONAL E INCENTIVO AO DESENVOLVIMENTO DA INTELIGE | 0 | 0 | 2 | 1 | 0 | 0 | 0 | 0 |
| APOIO AS ACOES EMERGENCIAIS DE PREVENCAO E MITIGACAO PARA A REDUCAO DE DESASTRES | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| REDUCAO DA DEMANDA DE DROGAS | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| PREVENCAO A VIOLENCIA E A CRIMINALIDADE | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Empenhado sem relator, 2024 × 2025: o que explica cada variação

### Saúde: 2024 R$ 23.918 mi → 2025 R$ 25.647 mi
- INCREMENTO TEMPORARIO AO CUSTEIO DOS SERVICOS DE ASSISTENCIA HOSPITALAR E AMBULA [Emenda de Bancada]: 2.208 → 3.692
- INCREMENTO TEMPORARIO AO CUSTEIO DOS SERVICOS DE ATENCAO PRIMARIA A SAUDE PARA C [Emenda de Bancada]: 1.214 → 2.557
- Múltiplo [Emenda de Comissão]: 1.224 → 0
- INCREMENTO TEMPORARIO AO CUSTEIO DOS SERVICOS DE ASSISTENCIA HOSPITALAR E AMBULA [Emenda de Comissão]: 3.390 → 2.599
- INCREMENTO TEMPORARIO AO CUSTEIO DOS SERVICOS DE ATENCAO PRIMARIA A SAUDE PARA C [Emenda de Comissão]: 2.285 → 3.029

### Encargos especiais: 2024 R$ 7.851 mi → 2025 R$ 7.203 mi
- TRANSFERENCIAS ESPECIAIS [Emenda Individual - Transferências Especiais]: 7.682 → 6.966
- SUBVENCAO ECONOMICA DESTINADA A AMPLIACAO DO ACESSO AO FINANCIAMENTO HABITACIONA [Emenda de Bancada]: 109 → 206
- PARTICIPACAO DA UNIAO NO CAPITAL DA EMPRESA BRASILEIRA DE INFRAESTRUTURA AEROPOR [Emenda de Bancada]: 25 → 0
- PARTICIPACAO DA UNIAO NO CAPITAL DA EMPRESA BRASILEIRA DE INFRAESTRUTURA AEROPOR [Emenda de Bancada]: 0 → 13
- CONTRIBUICAO A ASSOCIACAO PARA PROMOCAO DA EXCELENCIA DO SOFTWARE BRASILEIRO - S [Emenda Individual - Transferências com Finalidade Definida]: 17 → 7

### Urbanismo: 2024 R$ 1.709 mi → 2025 R$ 4.735 mi
- APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO [Emenda de Comissão]: 577 → 1.840
- APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO [Emenda de Bancada]: 582 → 1.138
- APOIO A POLITICA NACIONAL DE DESENVOLVIMENTO URBANO VOLTADO A IMPLANTACAO E QUAL [Emenda de Comissão]: 0 → 533
- APOIO A POLITICA NACIONAL DE DESENVOLVIMENTO URBANO VOLTADO A IMPLANTACAO E QUAL [Emenda de Bancada]: 51 → 422
- IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE [Emenda de Bancada]: 0 → 286

### Educação: 2024 R$ 1.484 mi → 2025 R$ 1.602 mi
- APOIO A AQUISICAO DE VEICULOS PARA O TRANSPORTE ESCOLAR DA EDUCACAO BASICA - CAM [Emenda de Bancada]: 57 → 276
- APOIO A INFRAESTRUTURA PARA A EDUCACAO BASICA [Emenda de Bancada]: 82 → 0
- REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES DA REDE FEDERAL DE EDUCACAO PROFI [Emenda de Bancada]: 212 → 291
- FOMENTO AS ACOES DE GRADUACAO, POS-GRADUACAO, ENSINO, PESQUISA E EXTENSAO [Emenda de Bancada]: 58 → 0
- FUNCIONAMENTO DAS INSTITUICOES DA REDE FEDERAL DE EDUCACAO PROFISSIONAL, CIENTIF [Emenda de Bancada]: 37 → 0

### Desporto e lazer: 2024 R$ 1.296 mi → 2025 R$ 1.645 mi
- DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE [Emenda de Comissão]: 87 → 448
- DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE [Emenda de Bancada]: 217 → 0
- APOIO A IMPLANTACAO E MODERNIZACAO DE INFRAESTRUTURA PARA ESPORTE AMADOR, EDUCAC [Emenda de Comissão]: 449 → 596
- DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE [Emenda Individual - Transferências com Finalidade Definida]: 390 → 462
- APOIO A REALIZACAO DE EVENTOS DE ESPORTE AMADOR, EDUCACIONAL, DE LAZER E INCLUSA [Emenda Individual - Transferências com Finalidade Definida]: 33 → 0

### Agricultura: 2024 R$ 937 mi → 2025 R$ 1.843 mi
- FOMENTO AO SETOR AGROPECUARIO [Emenda de Comissão]: 150 → 800
- FOMENTO AO SETOR AGROPECUARIO [Emenda de Bancada]: 547 → 838
- DESENVOLVIMENTO DA AQUICULTURA [Emenda de Bancada]: 37 → 0
- FOMENTO AO SETOR AGROPECUARIO [Emenda Individual - Transferências com Finalidade Definida]: 118 → 134
- PESQUISA, DESENVOLVIMENTO E TRANSFERENCIA DE TECNOLOGIAS PARA A AGROPECUARIA [Emenda de Bancada]: 10 → 0

### Múltiplo: 2024 R$ 2.768 mi → 2025 R$ 0 mi
- Múltiplo [Emenda de Comissão]: 2.445 → 0
- Múltiplo [Emenda de Bancada]: 290 → 0
- Múltiplo [Emenda Individual - Transferências com Finalidade Definida]: 33 → 0

### Comércio e serviços: 2024 R$ 855 mi → 2025 R$ 1.535 mi
- PROMOCAO E MARKETING DO TURISMO NO MERCADO NACIONAL [Emenda de Comissão]: 0 → 318
- APOIO A PROJETOS DE INFRAESTRUTURA TURISTICA [Emenda de Comissão]: 730 → 881
- QUALIDADE, SUSTENTABILIDADE E ACOES CLIMATICAS NO TURISMO [Emenda de Comissão]: 0 → 81
- PROMOCAO E MARKETING DO TURISMO NO MERCADO NACIONAL [Emenda de Bancada]: 35 → 96
- PROMOCAO DO DESENVOLVIMENTO DE MICRO E PEQUENAS EMPRESAS, MICROEMPREENDEDOR INDI [Emenda Individual - Transferências com Finalidade Definida]: 11 → 36

### Assistência social: 2024 R$ 912 mi → 2025 R$ 826 mi
- ESTRUTURACAO DA REDE DE SERVICOS E FORTALECIMENTO DA GESTAO DO SISTEMA UNICO DE  [Emenda de Bancada]: 252 → 65
- ESTRUTURACAO DA REDE DE SERVICOS E FORTALECIMENTO DA GESTAO DO SISTEMA UNICO DE  [Emenda Individual - Transferências com Finalidade Definida]: 546 → 623
- AQUISICAO E DISTRIBUICAO DE ALIMENTOS DA AGRICULTURA FAMILIAR PARA PROMOCAO DA S [Emenda Individual - Transferências com Finalidade Definida]: 27 → 49
- APOIO E ACOLHIMENTO OBJETIVANDO A REINSERCAO DE USUARIOS E DEPENDENTES DE ALCOOL [Emenda Individual - Transferências com Finalidade Definida]: 49 → 39
- APOIO AOS EQUIPAMENTOS DE SEGURANCA ALIMENTAR E NUTRICIONAL [Emenda Individual - Transferências com Finalidade Definida]: 1 → 6

### Segurança pública: 2024 R$ 671 mi → 2025 R$ 640 mi
- DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A C [Emenda Individual - Transferências com Finalidade Definida]: 143 → 85
- DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A C [Emenda de Bancada]: 410 → 445
- POLICIAMENTO, FISCALIZACAO, ENFRENTAMENTO A CRIMINALIDADE E CORRUPCAO [Emenda Individual - Transferências com Finalidade Definida]: 58 → 40
- CONSTRUCAO E AMPLIACAO DE UNIDADES OPERACIONAIS E ADMINISTRATIVAS DA PRF [Emenda de Bancada]: 20 → 4
- APRIMORAMENTO DA INFRAESTRUTURA DA POLICIA FEDERAL [Emenda Individual - Transferências com Finalidade Definida]: 3 → 10

### Defesa nacional: 2024 R$ 815 mi → 2025 R$ 214 mi
- IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE [Emenda de Bancada]: 569 → 0
- CONSTRUCAO DE NAVIOS-PATRULHA DE 500 TONELADAS (NPA 500T) [Emenda de Comissão]: 24 → 0
- IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE [Emenda Individual - Transferências com Finalidade Definida]: 21 → 0
- IMPLANTACAO DA ESCOLA DE SARGENTOS DO EXERCITO [Emenda de Bancada]: 0 → 13
- ADMINISTRACAO DA UNIDADE [Emenda Individual - Transferências com Finalidade Definida]: 26 → 38

### Direitos da cidadania: 2024 R$ 452 mi → 2025 R$ 265 mi
- Múltiplo [Emenda de Comissão]: 114 → 0
- PROMOCAO DA IGUALDADE DE DIREITOS E DA AUTONOMIA ECONOMICA DAS MULHERES [Emenda de Bancada]: 34 → 0
- DEMOCRATIZACAO DO ACESSO A JUSTICA E A CIDADANIA [Emenda Individual - Transferências com Finalidade Definida]: 10 → 30
- PROMOCAO DA POLITICA NACIONAL DE JUSTICA [Emenda de Bancada]: 17 → 0
- PROMOCAO E DEFESA DOS DIREITOS HUMANOS PARA TODOS E REPARACAO DE VIOLACOES [Emenda Individual - Transferências com Finalidade Definida]: 28 → 43

### Cultura: 2024 R$ 275 mi → 2025 R$ 306 mi
- PROMOCAO E FOMENTO A CULTURA BRASILEIRA [Emenda Individual - Transferências com Finalidade Definida]: 224 → 277
- PROMOCAO E FOMENTO A CULTURA BRASILEIRA [Emenda de Bancada]: 16 → 0
- IMPLANTACAO, INSTALACAO E AMPLIACAO DE ESPACOS E EQUIPAMENTOS CULTURAIS [Emenda de Bancada]: 6 → 0
- IMPLANTACAO, INSTALACAO E AMPLIACAO DE ESPACOS E EQUIPAMENTOS CULTURAIS [Emenda Individual - Transferências com Finalidade Definida]: 4 → 0
- APOIO A IMPLEMENTACAO E MODERNIZACAO DE ESPACOS E EQUIPAMENTOS CULTURAIS [Emenda Individual - Transferências com Finalidade Definida]: 0 → 3

### Organização agrária: 2024 R$ 202 mi → 2025 R$ 123 mi
- ESTRUTURACAO PRODUTIVA, PROMOCAO E FORTALECIMENTO DA AGRICULTURA FAMILIAR E DA A [Emenda de Bancada]: 56 → 0
- DESENVOLVIMENTO E GESTAO AMBIENTAL PARA O PUBLICO DA REFORMA AGRARIA [Emenda de Bancada]: 16 → 0
- REFORMA AGRARIA E GOVERNANCA FUNDIARIA [Emenda de Bancada]: 15 → 0
- ESTRUTURACAO PRODUTIVA, PROMOCAO E FORTALECIMENTO DA AGRICULTURA FAMILIAR E DA A [Emenda Individual - Transferências com Finalidade Definida]: 24 → 37
- APOIO AO DESENVOLVIMENTO TERRITORIAL SUSTENTAVEL A INCLUSAO PRODUTIVA E A INFRAE [Emenda de Bancada]: 12 → 21

### Transporte: 2024 R$ 137 mi → 2025 R$ 140 mi
- CONSTRUCAO DE ACESSO RODOVIARIO AO TERMINAL PORTUARIO DE CAPUABA - NA BR-447/ES [Emenda de Bancada]: 0 → 35
- CONSTRUCAO DE TRECHO RODOVIARIO - ENTRONCAMENTO BR-424/AL-101 - DIVISA AL/SE - N [Emenda de Bancada]: 29 → 16
- ADEQUACAO DE TRECHO RODOVIARIO - ENTRONCAMENTO DF-001/240 - ENTRONCAMENTO DF-180 [Emenda de Bancada]: 11 → 0
- CONSTRUCAO DE TRECHO RODOVIARIO - ENTRONCAMENTO BR-163 (RIO VERDE DE MATO GROSSO [Emenda de Bancada]: 10 → 20
- CONSTRUCAO DE ANEL RODOVIARIO EM TRES LAGOAS - NAS BRS 262/158/MS [Emenda de Bancada]: 10 → 0

### Gestão ambiental: 2024 R$ 128 mi → 2025 R$ 113 mi
- APOIO A REALIZACAO DE ESTUDOS, PROJETOS E OBRAS DOS ENTES FEDERADOS PARA CONTENC [Emenda de Bancada]: 48 → 0
- IMPLEMENTACAO DA AGENDA NACIONAL DE PROTECAO, DEFESA, BEM-ESTAR E DIREITOS ANIMA [Emenda Individual - Transferências com Finalidade Definida]: 33 → 78
- FISCALIZACAO AMBIENTAL E PREVENCAO E COMBATE A INCENDIOS FLORESTAIS [Emenda de Comissão]: 9 → 0
- APOIO A IMPLANTACAO, AMPLIACAO OU MELHORIAS DE INFRAESTRUTURAS DE OFERTA DE AGUA [Emenda de Bancada]: 6 → 0
- APOIO A REALIZACAO DE ESTUDOS, PROJETOS E OBRAS DOS ENTES FEDERADOS PARA CONTENC [Emenda Individual - Transferências com Finalidade Definida]: 4 → 0

### Trabalho: 2024 R$ 157 mi → 2025 R$ 67 mi
- QUALIFICACAO SOCIAL E PROFISSIONAL DE TRABALHADORES [Emenda de Bancada]: 83 → 0
- FOMENTO E FORTALECIMENTO DA ECONOMIA SOLIDARIA, ASSOCIATIVISMO E COOPERATIVISMO [Emenda Individual - Transferências com Finalidade Definida]: 33 → 44
- QUALIFICACAO SOCIAL E PROFISSIONAL DE TRABALHADORES [Emenda Individual - Transferências com Finalidade Definida]: 27 → 20
- INCLUSAO PRODUTIVA DAS JUVENTUDES [Emenda Individual - Transferências com Finalidade Definida]: 7 → 0
- ESTUDOS, PESQUISAS E GERACAO DE INFORMACOES SOBRE TRABALHO, EMPREGO E RENDA [Emenda Individual - Transferências com Finalidade Definida]: 6 → 2

## Empresas, entidades e estatais que mais receberam em 2026: para quê

Ação orçamentária da emenda (arquivo principal), rateada pelo valor da emenda.

### XCMG BRASIL INDUSTRIA LTDA [Sociedade Empresária Limitada] – POUSO ALEGRE-MG: R$ 289 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 183 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 96 mi
- Urbanismo › IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE: R$ 9 mi
- Múltiplo › Múltiplo: R$ 0 mi
- autores: BANCADA DO RIO GRANDE DO SUL R$ 81 mi; COM. AGRICULTURA E REFORMA AGRARIA R$ 56 mi; COM. DE INTEGRACAO NACIONAL E DES. REGIONAL R$ 24 mi; BANCADA DE PERNAMBUCO R$ 19 mi

### FIOTEC - FUNDACAO PARA O DESENVOLVIMENTO CIENTIFICO E TECNOLOGICO EM SAUDE [Fundação Privada] – RIO DE JANEIRO-RJ: R$ 233 mi
- Saúde › EDUCACAO E TRABALHO NA SAUDE: R$ 144 mi
- Saúde › PESQUISA, DESENVOLVIMENTO TECNOLOGICO E INOVACAO EM SAUDE: R$ 43 mi
- Saúde › COMUNICACAO E INFORMACOES PARA A EDUCACAO EM SAUDE E EM CIENCIA E TECNOLOGIA: R$ 24 mi
- Direitos da cidadania › Múltiplo: R$ 10 mi
- autores: PASTOR HENRIQUE VIEIRA R$ 18 mi; ERIKA KOKAY R$ 18 mi; TARCISIO MOTTA R$ 13 mi; CHICO ALENCAR R$ 13 mi

### CAIXA ECONOMICA FEDERAL [Empresa Pública] – BRASÍLIA-DF: R$ 172 mi
- Encargos especiais › SUBVENCAO ECONOMICA DESTINADA A AMPLIACAO DO ACESSO AO FINANCIAMENTO HABITACIONAL(LEI N. 14.620, DE 13 DE JULHO DE 2023): R$ 103 mi
- Urbanismo › APOIO A POLITICA NACIONAL DE DESENVOLVIMENTO URBANO VOLTADO A IMPLANTACAO E QUALIFICACAO VIARIA: R$ 18 mi
- Comércio e serviços › APOIO A PROJETOS DE INFRAESTRUTURA TURISTICA: R$ 16 mi
- Agricultura › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 13 mi
- autores: BANCADA DO MATO GROSSO DO SUL R$ 100 mi; COM. DESENV REGIONAL E TURISMO R$ 29 mi; COM. DESENV. URBANO R$ 9 mi; COM. TURISMO R$ 8 mi

### BANCO DO BRASIL SA [Sociedade de Economia Mista] – BRASÍLIA-DF: R$ 113 mi
- Educação › FOMENTO AS ACOES DE GRADUACAO, POS-GRADUACAO, ENSINO, PESQUISA E EXTENSAO: R$ 21 mi
- Encargos especiais › TRANSFERENCIAS ESPECIAIS: R$ 15 mi
- Segurança pública › DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A CRIMINALIDADE: R$ 13 mi
- Educação › FUNCIONAMENTO DE INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 8 mi
- autores: BANCADA DA BAHIA R$ 15 mi; PEDRO PAULO R$ 8 mi; BANCADA DO RIO DE JANEIRO R$ 7 mi; REIMONT R$ 4 mi

### HPE AUTOMOTORES DO BRASIL LTDA [Sociedade Empresária Limitada] – CATALÃO-GO: R$ 97 mi
- Segurança pública › DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A CRIMINALIDADE: R$ 91 mi
- Segurança pública › POLICIAMENTO, FISCALIZACAO, ENFRENTAMENTO A CRIMINALIDADE E CORRUPCAO: R$ 2 mi
- Educação › APOIO AO FUNCIONAMENTO DAS INSTITUICOES FEDERAIS DE EDUCACAO SUPERIOR: R$ 2 mi
- Agricultura › PESQUISA, DESENVOLVIMENTO E TRANSFERENCIA DE TECNOLOGIAS PARA A AGROPECUARIA: R$ 1 mi
- autores: BANCADA DE MINAS GERAIS R$ 29 mi; BANCADA DO RIO DE JANEIRO R$ 24 mi; BANCADA DA BAHIA R$ 12 mi; BANCADA DE RORAIMA R$ 4 mi

### YANMAR SOUTH AMERICA INDUSTRIA DE MAQUINAS LTDA [Sociedade Empresária Limitada] – INDAIATUBA-SP: R$ 72 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 71 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 1 mi
- autores: COM. DE INTEGRACAO NACIONAL E DES. REGIONAL R$ 24 mi; BANCADA DE GOIAS R$ 11 mi; BANCADA DE TOCANTINS R$ 6 mi; JAQUES WAGNER R$ 4 mi

### GENERAL MOTORS DO BRASIL LTDA [Sociedade Empresária Limitada] – BRASÍLIA-DF: R$ 71 mi
- Segurança pública › DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A CRIMINALIDADE: R$ 39 mi
- Segurança pública › POLICIAMENTO, FISCALIZACAO, ENFRENTAMENTO A CRIMINALIDADE E CORRUPCAO: R$ 28 mi
- Educação › REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES DA REDE FEDERAL DE EDUCACAO PROFISSIONAL, CIENTIFICA E TECNOLOGICA: R$ 2 mi
- Urbanismo › IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE: R$ 1 mi
- autores: BANCADA DE MINAS GERAIS R$ 16 mi; BANCADA DA BAHIA R$ 4 mi; DAMARES ALVES R$ 4 mi; DELEGADO PALUMBO R$ 4 mi

### IVG BRASIL LTDA [Sociedade Empresária Limitada] – SETE LAGOAS-MG: R$ 63 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 30 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 28 mi
- Educação › REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 2 mi
- Urbanismo › APOIO A PROJETOS PARA DESENVOLVIMENTO REGIONAL: R$ 2 mi
- autores: BANCADA DO MATO GROSSO R$ 19 mi; COM. AGRICULTURA E REFORMA AGRARIA R$ 6 mi; BANCADA DE GOIAS R$ 5 mi; BANCADA DA BAHIA R$ 5 mi

### DE NIGRIS DISTRIBUIDORA DE VEICULOS LTDA [Sociedade Empresária Limitada] – SÃO PAULO-SP: R$ 63 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 58 mi
- Segurança pública › DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA, PREVENCAO E ENFRENTAMENTO A CRIMINALIDADE: R$ 4 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 1 mi
- autores: BANCADA DO MATO GROSSO R$ 32 mi; BANCADA DO RIO GRANDE DO SUL R$ 20 mi; COM. AGRICULTURA E REFORMA AGRARIA R$ 5 mi; JOSE GUIMARAES R$ 1 mi

### FUNDACAO DE EMPREENDIMENTOS CIENTIFICOS E TECNOLOGICOS [Fundação Privada] – BRASÍLIA-DF: R$ 60 mi
- Educação › FUNCIONAMENTO DE INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 35 mi
- Direitos da cidadania › Múltiplo: R$ 16 mi
- Ciência e Tecnologia › PESQUISA E DESENVOLVIMENTO NO INSTITUTO BRASILEIRO DE INFORMACAO EM CIENCIA E TECNOLOGIA - IBICT: R$ 3 mi
- Comércio e serviços › QUALIDADE, SUSTENTABILIDADE E ACOES CLIMATICAS NO TURISMO: R$ 2 mi
- autores: BANCADA DO DISTRITO FEDERAL R$ 35 mi; COM. DEFESA DOS DIREITOS DA MULHER R$ 16 mi; RODRIGO ROLLEMBERG (EX-PARLAMENTAR GILVAN MAXIMO, NOS TERMOS ART. 78 LDO 2025 E DA MENSAGEM 95-CN, DE 06.11.25) R$ 3 mi; COM. TURISMO R$ 2 mi

### INSTITUTO REINVENTAR EDUCACAO, CULTURA E SUSTENTABILIDADE [Associação Privada] – RIO DE JANEIRO-RJ: R$ 59 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 49 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 5 mi
- Organização agrária › ESTRUTURACAO PRODUTIVA, PROMOCAO E FORTALECIMENTO DA AGRICULTURA FAMILIAR E DA AGROECOLOGIA: R$ 4 mi
- Direitos da cidadania › PROMOCAO E DEFESA DOS DIREITOS DAS PESSOAS COM DEFICIENCIA: R$ 0 mi
- autores: BANCADA DO ACRE R$ 49 mi; COM. AGRICULTURA E REFORMA AGRARIA R$ 5 mi; ALAN RICK R$ 4 mi; MARIO FRIAS R$ 0 mi

### COMPANHIA DE DESENVOLVIMENTO E ACAO REGIONAL-CAR [Empresa Pública] – SALVADOR-BA: R$ 50 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 46 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 4 mi
- autores: BANCADA DA BAHIA R$ 46 mi; COM. DESENV REGIONAL E TURISMO R$ 4 mi

### FUNDACAO DE DESENVOLVIMENTO DA PESQUISA [Fundação Privada] – BELO HORIZONTE-MG: R$ 43 mi
- Ciência e Tecnologia › APOIO A PROJETOS DE TECNOLOGIA SOCIAL E ASSISTIVA: R$ 35 mi
- Educação › FOMENTO AS ACOES DE GRADUACAO, POS-GRADUACAO, ENSINO, PESQUISA E EXTENSAO: R$ 3 mi
- Ciência e Tecnologia › PROMOCAO DA PESQUISA, DESENVOLVIMENTO INOVACAO (PD&I) EM TECNOLOGIAS DIGITAIS: R$ 2 mi
- Educação › FUNCIONAMENTO DE INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 1 mi
- autores: BANCADA DO DISTRITO FEDERAL R$ 29 mi; IZALCI LUCAS R$ 8 mi; ROGERIO CORREIA R$ 1 mi; GUILHERME BOULOS R$ 1 mi

### FORTLEV INDUSTRIA E COMERCIO DE PLASTICOS LTDA [Sociedade Empresária Limitada] – CAMAÇARI-BA: R$ 34 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 32 mi
- Agricultura › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 3 mi
- autores: COM. DE INTEGRACAO NACIONAL E DES. REGIONAL R$ 10 mi; FERNANDO COELHO FILHO R$ 7 mi; JAQUES WAGNER R$ 4 mi; BANCADA DA BAHIA R$ 4 mi

### MPM COMERCIO DE MAQUINAS, PECAS E SERVICOS LTDA [Sociedade Empresária Limitada] – VILA MARIA-RS: R$ 34 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 33 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 1 mi
- Urbanismo › Múltiplo: R$ 0 mi
- autores: COM. DE INTEGRACAO NACIONAL E DES. REGIONAL R$ 11 mi; COM. DESENV REGIONAL E TURISMO R$ 3 mi; BANCADA DE TOCANTINS R$ 3 mi; FERNANDO DUEIRE R$ 3 mi

### FUNDACAO CULTURAL E DE FOMENTO A PESQUISA, ENSINO, EXTENSAO E INOVACAO - FADEX [Fundação Privada] – TERESINA-PI: R$ 34 mi
- Desporto e lazer › DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE AMADOR, EDUCACAO, LAZER E INCLUSAO SOCIAL: R$ 13 mi
- Comércio e serviços › QUALIDADE, SUSTENTABILIDADE E ACOES CLIMATICAS NO TURISMO: R$ 12 mi
- Agricultura › REGISTRO, MONITORAMENTO, PESQUISA E ESTATISTICA DA ATIVIDADE PESQUEIRA: R$ 3 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 1 mi
- autores: COM. TURISMO R$ 12 mi; COM. ESPORTE R$ 9 mi; JADYEL ALENCAR R$ 3 mi; COM. AGRICULTURA E REFORMA AGRARIA R$ 1 mi

### KOHLER IMPLEMENTOS AGRICOLAS LTDA [Sociedade Empresária Limitada] – SÃO LOURENÇO DO SUL-RS: R$ 32 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 31 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 0 mi
- Direitos da cidadania › REGULARIZACAO FUNDIARIA, PROTECAO E GESTAO DOS TERRITORIOS INDIGENAS: R$ 0 mi
- autores: COM. DE INTEGRACAO NACIONAL E DES. REGIONAL R$ 7 mi; BANCADA DE TOCANTINS R$ 4 mi; COM. DESENV REGIONAL E TURISMO R$ 3 mi; BANCADA DE SERGIPE R$ 3 mi

### ASSOCIACAO CIVIL DA SOCIEDADE INOVA [Associação Privada] – RIO DE JANEIRO-RJ: R$ 29 mi
- Desporto e lazer › DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE AMADOR, EDUCACAO, LAZER E INCLUSAO SOCIAL: R$ 29 mi
- Cultura › PROMOCAO E FOMENTO A CULTURA BRASILEIRA: R$ 1 mi
- autores: CARLOS PORTINHO R$ 10 mi; MARCOS TAVARES R$ 6 mi; JORGE BRAZ R$ 3 mi; COM. ESPORTE R$ 3 mi

### STELLANTIS AUTOMOVEIS BRASIL LTDA. [Sociedade Empresária Limitada] – BETIM-MG: R$ 29 mi
- Assistência social › ESTRUTURACAO DA REDE DE SERVICOS E FORTALECIMENTO DA GESTAO DO SISTEMA UNICO DE ASSISTENCIA SOCIAL (SUAS): R$ 25 mi
- Defesa nacional › FISCALIZACAO DA NAVEGACAO AQUAVIARIA: R$ 1 mi
- Defesa nacional › APRESTAMENTO DAS FORCAS - MANUTENCAO DA PRONTIDAO E DA CAPACIDADE OPERATIVA: R$ 1 mi
- Defesa nacional › ESTRUTURACAO E MODERNIZACAO DE UNIDADES DE SAUDE DAS FORCAS ARMADAS: R$ 1 mi
- autores: BANCADA DE GOIAS R$ 24 mi; FERNANDO MINEIRO R$ 1 mi; FLAVIO BOLSONARO R$ 1 mi; FELIX MENDONCA JUNIOR R$ 0 mi

### FUNDACAO EUCLIDES DA CUNHA DE APOIO INSTITUCIONAL A UFF [Fundação Privada] – NITERÓI-RJ: R$ 27 mi
- Educação › FOMENTO AS ACOES DE GRADUACAO, POS-GRADUACAO, ENSINO, PESQUISA E EXTENSAO: R$ 23 mi
- Educação › FUNCIONAMENTO DE INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 2 mi
- Organização agrária › IDENTIFICACAO, RECONHECIMENTO E TITULACAO DE TERRITORIOS QUILOMBOLAS: R$ 1 mi
- Direitos da cidadania › PROMOCAO E DEFESA DOS DIREITOS HUMANOS PARA TODOS E REPARACAO DE VIOLACOES: R$ 0 mi
- autores: ENFERMEIRA REJANE R$ 8 mi; DR. DANIEL SORANZ R$ 6 mi; TALIRIA PETRONE R$ 4 mi; CHICO ALENCAR R$ 2 mi

### LIDER NOTEBOOKS COMERCIO E SERVICOS LTDA [Sociedade Empresária Limitada] – SERRA-ES: R$ 24 mi
- Educação › REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 7 mi
- Educação › REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES DA REDE FEDERAL DE EDUCACAO PROFISSIONAL, CIENTIFICA E TECNOLOGICA: R$ 5 mi
- Educação › APOIO A EXPANSAO, CONSOLIDACAO, REESTRUTURACAO DAS INSTITUICOES DA REDE FEDERAL DE EDUCACAO PROFISSIONAL, CIENTIFICA E TECNOLOGICA: R$ 4 mi
- Encargos especiais › TRANSFERENCIAS ESPECIAIS: R$ 3 mi
- autores: BANCADA DO RIO GRANDE DO SUL R$ 3 mi; BANCADA DO ESPIRITO SANTO R$ 3 mi; BANCADA DO MATO GROSSO R$ 2 mi; BANCADA DO CEARA R$ 1 mi

### VALENCE MAQUINAS E EQUIPAMENTOS LTDA [Sociedade Empresária Limitada] – GOIÂNIA-GO: R$ 23 mi
- Agricultura › FOMENTO AO SETOR AGROPECUARIO: R$ 22 mi
- Urbanismo › APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO: R$ 1 mi
- Urbanismo › IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE: R$ 0 mi
- Defesa nacional › APRESTAMENTO DAS FORCAS - MANUTENCAO DA PRONTIDAO E DA CAPACIDADE OPERATIVA: R$ 0 mi
- autores: COM. AGRICULTURA E REFORMA AGRARIA R$ 21 mi; ZEQUINHA MARINHO R$ 1 mi; COM. AGRICULTURA PEC ABAST D. RURAL R$ 1 mi; JORGE SEIF R$ 1 mi

### FUNDACAO COORDENACAO DE PROJETOS,PESQUISAS E ESTUDOS TECNOLOGICOS COPPETEC [Fundação Privada] – RIO DE JANEIRO-RJ: R$ 22 mi
- Educação › FOMENTO AS ACOES DE GRADUACAO, POS-GRADUACAO, ENSINO, PESQUISA E EXTENSAO: R$ 16 mi
- Educação › REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 6 mi
- Cultura › PRESERVACAO DO PATRIMONIO CULTURAL BRASILEIRO: R$ 0 mi
- autores: MARCOS TAVARES R$ 9 mi; BANCADA DO RIO DE JANEIRO R$ 6 mi; MAX LEMOS R$ 2 mi; CHICO ALENCAR R$ 2 mi

### FUNDACAO DE APOIO E DESENVOLVIMENTO AO ENSINO, PESQUISA E EXTENSAO UNIVERSITARIA NO ACRE [Fundação Privada] – RIO BRANCO-AC: R$ 20 mi
- Educação › FUNCIONAMENTO DE INSTITUICOES FEDERAIS DE ENSINO SUPERIOR: R$ 15 mi
- Educação › REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES DA REDE FEDERAL DE EDUCACAO PROFISSIONAL, CIENTIFICA E TECNOLOGICA: R$ 3 mi
- Educação › FOMENTO AS ACOES DE GRADUACAO, POS-GRADUACAO, ENSINO, PESQUISA E EXTENSAO: R$ 2 mi
- Comunicações › APOIO A INICIATIVAS E PROJETOS DE INCLUSAO DIGITAL: R$ 0 mi
- autores: BANCADA DO ACRE R$ 15 mi; BANCADA DE RONDONIA R$ 3 mi; LUCAS BARRETO R$ 1 mi; LEDA SADALA R$ 0 mi

### INSTITUTO NACIONAL DE PARCERIAS PUBLICAS - INPP [Associação Privada] – BRASÍLIA-DF: R$ 20 mi
- Cultura › PROMOCAO E FOMENTO A CULTURA BRASILEIRA: R$ 6 mi
- Comércio e serviços › PROMOCAO E MARKETING DO TURISMO NO MERCADO NACIONAL: R$ 6 mi
- Comércio e serviços › QUALIDADE, SUSTENTABILIDADE E ACOES CLIMATICAS NO TURISMO: R$ 5 mi
- Desporto e lazer › DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE AMADOR, EDUCACAO, LAZER E INCLUSAO SOCIAL: R$ 3 mi
- autores: MURILLO GOUVEA R$ 6 mi; COM. TURISMO R$ 6 mi; MARUSSA BOLDRIN R$ 3 mi; COM. ESPORTE R$ 2 mi

