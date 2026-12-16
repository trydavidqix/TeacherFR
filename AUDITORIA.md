# Auditoria técnica e critérios do Romandie 2.0

A versão de partida é [695a6ea](https://github.com/trydavidqix/TeacherFR-/tree/695a6ea). A comparação técnica usou somente leitura do TeacherEN 2.0 na revisão `75f991e`, especialmente captura, avaliação por competência, memória, planejamento e painel. O professor continua sendo o Codex da conversa principal. O projeto não requer uma chave de API adicional.

## O que mudou

| Área | Versão de partida | Entrega |
|---|---|---|
| Memória | SQLite, FSRS, histórico, retomada, backups e tentativas com contagem | Mesmo banco, com evidência detalhada, metas pessoais, atividade e relatório estruturado |
| Progressão | Podia juntar êxitos de competências diferentes e não distinguia ajuda | Reconstituição por habilidade e nível, transferência, alerta de regressão e verificação de retenção |
| Planejamento | Roteiro da aula e sugestões por acerto | Plano atual, três próximos roteiros, objetivos semanais, quatro semanas e metas individuais |
| Curso | Nove cenários, A1 a C2 | 22 cenários com variações para sete faixas e 56 indicadores funcionais locais |
| Voz | Janela fixa de oito segundos, Whisper, Edge, SAPI e Piper | Silero VAD local, captura por tipo, janela fixa opcional, turnos autorizados e cancelamento |
| Fonética | 14 referências, wav2vec2 francês e CTC | 141 referências com variantes, pares, prática por som e comparação de amostras compatíveis |
| Visualização | Consultas por MCP e CLI | Painel responsivo no endereço de loopback, com séries, calendário e plano |
| Delegação | Reserva por abertura e dificuldade | Reserva também para reavaliação. O cliente lê o especialista `teacher_fr` com `gpt-6.3-astra` e esforço `high` |

### Referências consultadas

- [CEFR Companion Volume, 2020](https://rm.coe.int/cefr-companion-volume-with-new-descriptors-2020/16809ea0d4), [descritores do Conselho da Europa](https://rm.coe.int/cefr-descriptors-2020-/16809ed2c7) e [busca por escala](https://www.coe.int/en/web/common-european-framework-reference-languages/cefr-descriptors-search). As escalas orientam interação, recepção, produção, mediação, precisão, fluência e controle fonológico.
- [Guia fide de planejamento por cenários](https://fide-info.ch/doc/567/fideFR_GuidePlanificationCours.pdf) e [fichas fide de avaliação para docentes](https://fide-info.ch/doc/582/fideFR_FichesDEvaluationPourLesEnseignants.pdf). O desenho observa a realização de uma tarefa social, a compreensão do interlocutor, a reação a imprevistos e a inteligibilidade.
- [Silero VAD](https://github.com/snakers4/silero-vad/blob/master/src/silero_vad/utils_vad.py), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [modelo francês do Cnam](https://huggingface.co/Cnam-LMSSC/wav2vec2-french-phonemizer-v2) e [FSRS para Python](https://github.com/open-spaced-repetition/py-fsrs).

Os exercícios e indicadores são adaptações pedagógicas originais, inclusive as tarefas preparatórias em Pré-A1. As janelas, pontuações, pesos e limites são decisões locais que ainda precisam de calibração com alunos reais. O projeto não aplica um exame oficial do fide nem certifica o CEFR.

## Fluxo e responsabilidade

1. A conversa consulta `progresso` e chama `iniciar`. Se já houver uma aula, restaura a etapa, pergunta, turno, variante, preferências e orientação salvas. A autorização de microfone é sempre da sessão atual.
2. Em uma aula nova, a estratégia considera desempenho, padrões repetidos, cartões vencidos, retorno após pausa e objetivos. A abertura devolve `solicitar_especialista`. A conversa reserva `planejar` uma vez pelo motivo indicado. O diagnóstico e a perda de confiança em um nível estimado pedem reavaliação. Dois erros consecutivos confiáveis no mesmo conteúdo e competência sinalizam dificuldade persistente.
3. Somente o Codex principal aciona o especialista nativo e controla áudio e persistência. O especialista recebe informação mínima, propõe uma tarefa e devolve um parecer. O servidor não cria outro processo do Codex nem acessa credenciais. A indisponibilidade da delegação mantém o plano local. A reserva impede repetir a mesma delegação numa aula, inclusive após retomada.
4. `desempenho` salva uma tentativa por aula, competência e evento. Para um mesmo turno com mais de uma competência, a conversa registra primeiro a principal e mantém a mesma chave. `marcar_etapa` salva o próximo ponto. O aluno pode solicitar pausa ou encerramento antecipado.
5. `encerrar` gera o relatório e o planejamento na mesma transação do fechamento. O backup é feito em seguida. Um erro de backup permite repetir somente a cópia. O relatório permanece acessível por `relatorio(aula)`.

O planejamento atual fica em `sessoes.plano`. Cada fechamento conserva um retrato em `relatorios.corpo`. A dificuldade por tema e as estimativas são recalculadas a partir de `desempenho`, evitando manter duas cópias editáveis do perfil. O relatório traz duração observada, contagens por resultado, vocabulário apresentado e recuperado, dificuldades, pontos fortes, mudanças por habilidade, prioridades e próxima aula. As contagens são de tarefas por competência. Uma resposta pode fornecer evidência em mais de uma delas.

## Diagnóstico por conversação

O nivelamento parte de uma apresentação simples. A sequência cobre perguntas, léxico ativo e passivo, gramática, fala espontânea, pronúncia, entonação, fluência, escuta, improvisação, argumentação, reformulação e autonomia. Os roteiros têm até 5, 10, 14, 18 ou 24 tarefas em 5, 15, 30, 45 ou 60 minutos. O professor encerra antes se o tempo terminar. Em sessões longas transfere tarefas para reuniões e negociação.

A proposta de dificuldade sobe no máximo uma faixa após um acerto independente sem hesitação, limitada pelo nível realmente solicitado. Hesitação e autocorreção autônomas mantêm o desafio. Erro ou ajuda reduzem o próximo desafio em uma faixa. Uma suspeita de erro do reconhecedor pede confirmação. Evidência insuficiente permite passar adiante sem alterar a dificuldade. Cada evento conta uma única vez nesse percurso. Somente respostas orais e de escuta conduzem a sondagem.

Uma pergunta fácil continua sendo fácil mesmo quando o roteiro previa um desafio avançado. O professor registra a tarefa efetiva. Uma conversa não estabelece evidência de leitura ou escrita. Para leitura é necessário apresentar material escrito. Para escrita é necessário produzir texto. A ausência de uma modalidade fica visível no relatório.

## Modelo de evidências

A linha de `desempenho` guarda horário UTC, competência, evento, acertos, total e observação. O cenário vem da aula vinculada. O campo `detalhes` guarda nível do exercício, indicador de referência, modalidade, tipo, contexto, conteúdo, autonomia, pistas, dificuldade de 1 a 5, confiança de 0 a 1, resultado, gravidade de 0 a 3, uso espontâneo e vínculos opcionais de cartão e captura. Uma pista ou resposta-modelo elimina a condição de independência. A dificuldade percebida não modifica o nível da tarefa.

| Resultado | Peso do índice | Pode demonstrar autonomia |
|---|---:|---|
| Acerto independente | 1,00 | Sim |
| Acerto com hesitação | 0,85 | Sim, se sem ajuda |
| Autocorreção | 0,80 | Sim, se espontânea antes de ajuda |
| Acerto com ajuda | 0,50 | Não |
| Acerto após explicação | 0,25 | Não |
| Erro parcial | 0,50 | Não |
| Erro completo | 0 | Não |
| Evidência insuficiente ou possível erro de reconhecimento | Excluído | Não |

A confiança da tentativa reflete a clareza do critério, resposta e contexto. Use confiança baixa se faltarem dados, sem derivá-la de probabilidades do Whisper ou de picos CTC. Resultados incertos e confiança inferior a 0,50 não entram nos índices. Para classificação, autonomia e regressão o mínimo é 0,70.

### Estimativa CEFR e estabilidade

Para **uma mesma habilidade e uma mesma faixa**, considere as últimas oito tentativas com confiança suficiente. A demonstração exige pelo menos cinco êxitos autônomos nos últimos 42 dias em relação ao último evento, com as duas últimas tarefas bem-sucedidas, pelo menos três sessões, dois dias UTC, dois cenários e dois tipos de tarefa. Registros antigos sem os campos necessários continuam consultáveis e não satisfazem esses critérios. Não há média geral das competências.

Uma estimativa superior exige evidências próprias no nível superior. Uma revisão básica não reduz a classificação. Três erros independentes consecutivos na faixa demonstrada, em três aulas diferentes dentro de 21 dias, acionam reavaliação. O alerta fica registrado até haver novamente demonstração consistente. O programa não atribui automaticamente uma faixa inferior sem evidência dela. A pausa reduz a cobertura recente e preserva o histórico. Após pelo menos 14 dias sem aula, a justificativa recomenda verificar retenção.

### Fórmulas do painel

- **Índice de prática** = 100 × média de `peso do resultado × acertos / total` nas últimas dez tarefas elegíveis. Cada tarefa tem o mesmo peso inicial. Com uma faixa demonstrada, entram somente as tentativas confiáveis daquela faixa. Antes disso, o índice resume as tarefas admissíveis de diferentes dificuldades da mesma competência. O índice não se converte em CEFR. Mudanças na dificuldade podem afetar a comparação.
- **Confiança do perfil** = `média das confianças × min(1, N/8) × min(1, sessões/3) × min(1, cenários/2)` nas tarefas relevantes dos últimos 42 dias. N é o número dessas tarefas. Sem dados recentes a cobertura vale zero. É um indicador de cobertura, sem interpretação de probabilidade estatística. Estável exige estimativa e pelo menos 0,55. Abaixo de 0,50, uma faixa anterior pede reavaliação.
- **Tempo registrado** = soma dos intervalos de 1 a 180 segundos entre abertura, novos turnos, mudanças de pausa e fechamento, excluindo os períodos pausados. A medida pode subestimar respostas longas e incluir espera breve. Horas previstas não preenchem histórico antigo. As datas usam UTC.
- **Vocabulário ativo** = termos distintos cuja última produção confiável, oral ou escrita, nos últimos 90 dias foi correta e autônoma. Cartões apresentados e reconhecimento passivo não bastam.
- **Retenção observada** = revisões com notas de 2 a 4 divididas pelo total de revisões da janela, excluída a primeira avaliação de cada cartão. Sem revisões comparáveis o painel exibe um traço. A meta do agendador FSRS é outra medida.
- **Histórico** mostra o índice ao fim das aulas com evidência nova, em janelas de 7, 30 e 90 dias. O radar usa o perfil atual. O nível de trabalho é a referência de aula registrada pelo professor. As estimativas de competência aparecem separadamente.

## Dificuldades, recuperação e FSRS

O acompanhamento agrupa o mesmo conteúdo na mesma competência. A primeira falha identifica a dificuldade. Prática com ajuda e falhas adicionais indicam aprendizagem. Um acerto autônomo depois de falha inicia recuperação. Acertos em duas sessões consolidam o conteúdo. A sequência consistente o marca como dominado. Um novo erro depois de consolidação ou domínio marca reincidência. A retenção em dias é o intervalo entre primeiro e último êxitos da sequência independente atual. Não equivale a uma previsão de memória.

O mapa usa verde para domínio, amarelo para aprendizagem, vermelho para dificuldade prioritária e cinza para falta de evidência. Frequência, gravidade máxima, acertos posteriores, uso espontâneo e próxima revisão ajudam a escolher o treino. Conteúdo dominado sai da lista de vocabulário novo. A transferência para outro contexto ou uma revisão vencida continuam possíveis.

Somente uma tentativa real de recuperação de cartão vencido recebe `nota_fsrs`. Esquecimento, erro ou ajuda exigem 1. Recuperação difícil, boa ou fácil usa 2, 3 ou 4. A tentativa e o reagendamento são atômicos. O mesmo evento não atualiza duas vezes a memória. Ao usar essa integração, dispense uma segunda chamada a `revisar`.

## Voz e análise acústica

- O Silero incluído no faster-whisper opera a 16 kHz, em blocos de 96 ms. Usa dois blocos consecutivos com atividade, conserva até cinco blocos iniciais e desiste após cerca de oito segundos sem início. O silêncio final esperado é de 8, 12, 18 ou 21 blocos conforme o tipo de captura. Os limites totais são 10, 22, 45 e 60 segundos, substituíveis por chamada.
- O servidor serializa os dispositivos com trava local e entre processos. Aguarda a cauda da reprodução antes de escutar. É uma precaução contra eco. Não há cancelamento acústico ativo nem escuta simultânea. A ferramenta `turno` executa uma troca por chamada. `interromper` ou o cancelamento MCP sinaliza a thread do dispositivo. O processamento de um modelo já em curso pode demorar para devolver o controle.
- A biblioteca em `fonetica.json` contém IPA amplo, variantes e dicas para U/OU, nasais, R, É/È, liaison, enchaînement, finais, schwa, ritmo, entonação e reduções. Os símbolos foram conferidos com o vocabulário do modelo francês. A revisão linguística interna não substitui validação independente com falantes dos cantões.
- O alinhamento CTC só é aceito com hipótese suficientemente próxima da referência (similaridade mínima de 0,80 sem separadores) e pico de pelo menos 0,50 em 80% dos fonemas alinhados. São filtros internos de compatibilidade. Alinhamento sozinho não mede qualidade. A pronúncia exige amostra alinhada e observação adicional do critério pelo professor. Sem essa observação, preserve apenas as métricas. Acento inteligível e variantes suíças legítimas são aceitos.
- Em alinhamentos de pelo menos dois segundos, a velocidade de fala divide a quantidade de fonemas alinhados pela duração do primeiro ao último segmento, incluindo pausas. A velocidade de articulação divide a mesma quantidade pela soma dos segmentos falados. A análise de fonemas é limitada a 12 segundos por trecho. A prosódia usa Praat quando disponível. As comparações exigem mesma frase e versão de protocolo. Ambiente, dispositivo e ritmo ainda podem variar.
- Não se armazena o áudio bruto. O texto sintetizado chega ao Edge em modo online. A transcrição e as informações recuperadas pelo MCP entram na conversa do Codex. O painel local restringe endereço, rota e Host e não carrega recursos remotos. O banco e suas cópias não são criptografados pelo projeto.

## Migração e verificação

A primeira abertura de um banco da versão anterior cria uma cópia consistente antes da alteração aditiva. O sistema acrescenta a coluna opcional de metadados e as tabelas de preferências, atividade e relatórios. Não fabrica duração, autonomia nem estimativa para registros anteriores. Para restaurar, feche Codex e o painel, preserve uma cópia do banco atual e recupere o arquivo escolhido de `data/backups` como `data/romandie.sqlite3`.

| Evidência | Resultado observado |
|---|---|
| Suíte original | 31 testes locais passaram antes das alterações |
| Migração a partir do código original | Em clone descartável, todas as colunas anteriores das oito tabelas foram comparadas com o banco migrado. Integridade SQLite, pergunta, etapa, duração e reserva foram preservadas |
| Simulações | Perfis Pré-A1 a C2 com competências distintas, sessões assistidas, incerteza, autocorreção, regressão, recuperação, FSRS e retorno após oito semanas. Dados fictícios em pastas temporárias |
| Interface | Chromium com e sem aulas, em 390 e 1350 px, oito linhas de competência, seleção de janelas e sem rolagem horizontal da página |
| [Primeira execução integrada](https://github.com/trydavidqix/TeacherFR-/actions/runs/49805261819) | Windows e Linux passaram com 43 testes da versão intermediária e seis de áudio por plataforma. No Windows, Ariane, Fabrice e Francisca geraram áudio decodificável. O cliente Codex 0.178.0 descobriu agente, instruções e MCP sem login em ambos os sistemas |
| Revisão final local | 46 testes da suíte principal, incluindo cancelamento, falta de evidência e cobertura dos indicadores. Os ensaios de áudio usam Piper, Whisper, Silero e o modelo francês em CPU, com conexões de socket bloqueadas |
| [Execuções por commit](https://github.com/trydavidqix/TeacherFR-/actions/workflows/testes.yml) | Confira o SHA do commit e os avisos da sonda Edge. Falhas do provedor externo geram aviso mesmo quando a alternativa local passa |

A configuração do modelo foi verificada sem enviar uma aula à conta de David. A execução real da delegação depende do cliente e da conta. O Whisper automático pode trocar nomes como Lausanne. Confirme dados ambíguos. A máquina Linux da auditoria não tinha PortAudio nem dispositivos físicos acessíveis. Captura, saída, eco, ruído, latência no Nitro, permissões e inteligibilidade com voz humana continuam dependendo de ensaio local autorizado. Consulte os [comandos de instalação, teste e uso](README.md).
