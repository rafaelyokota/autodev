# 🚀 AutoDev-CLI v2.0 — Status do Projeto

## 🔒 Premissas Fundamentais

1. **Acesso à IA exclusivamente via navegador** — sem API keys, usa sessão logada do host
2. **Custo zero** — funciona com planos gratuitos de qualquer IA
3. **Backup antes de agir** — snapshot só quando ação destrutiva, restore automático em falha
4. **Git commit só no sucesso** — histórico limpo

---

## ✅ Implementado

### Browser & Conectividade
- [x] Multi-browser (Chromium, Firefox, WebKit)
- [x] Modo visual (janela no host via X11) e headless
- [x] Perfil Chrome local (usa logins existentes)
- [x] Recovery automático (crash/reload)
- [x] Detecção de login com aviso
- [x] Streaming via DOM observation
- [x] Extrator resiliente com fallback chain de seletores
- [x] Polling otimizado (resposta rápida)

### Multi-Modelo (14 IAs)
- [x] Gemini, ChatGPT, Claude, DeepSeek, Copilot
- [x] Perplexity, Phind, Mistral, HuggingChat, You.com, Groq
- [x] Bing Image Creator, Playground AI, Gamma (slides)
- [x] Troca em runtime com busca fuzzy
- [x] Fallback automático para modelo funcional
- [x] Verificação de todos os modelos no boot (--check)
- [x] Quick check ao trocar modelo

### Tool Loop (Agente Real)
- [x] 9 tools locais: file_read, file_write, shell, search, git, mermaid, pandoc, backup
- [x] Formato [ACTION:]...[/ACTION] parseado pelo agent
- [x] Até 15 iterações por tarefa
- [x] Aprovação granular (só shell/file_write/git pedem confirmação)
- [x] Conteúdo multi-linha (|||CONTENT_START/END|||)

### MCP (Model Context Protocol)
- [x] Cliente JSON-RPC via stdio
- [x] 8 presets prontos (github, postgres, filesystem, memory, fetch, etc)
- [x] Install interativo com env vars
- [x] Auto-discovery de tools no boot
- [x] Comando /mcp (list, presets, install, add, remove, reload)

### Conversas & Contexto
- [x] Histórico persistente (DuckDB)
- [x] Múltiplas conversas com título
- [x] Troca entre conversas
- [x] Transferência de contexto ao trocar de IA
- [x] Resumo automático para nova IA

### Agentes Personalizados
- [x] Criar agentes com nome, modelo, prompt, auto-approve
- [x] Ativar/trocar agentes em runtime
- [x] Iniciar pelo CLI com --agent
- [x] Persistência no DuckDB

### UX
- [x] prompt_toolkit com autocomplete (Tab)
- [x] Histórico persistente (setas ↑↓)
- [x] Menu de assistentes por categoria
- [x] Spinner animado durante espera
- [x] Tempo de execução exibido
- [x] Streaming toggle (/streaming)
- [x] Config persistente (modelo, browser, perfil)
- [x] Banner dinâmico com status

### Segurança & Backup
- [x] Snapshot automático antes de ações destrutivas
- [x] Restore automático em falha
- [x] /undo manual
- [x] Git commit só no sucesso
- [x] Cleanup (mantém 10 snapshots)

### Infra & Qualidade
- [x] DuckDB para persistência
- [x] Logging com rotação (3 logs: geral, erros, interações)
- [x] Testes unitários (22+ testes)
- [x] Teste de integração (offline + com IA)
- [x] Teste de providers
- [x] Inspeção de seletores
- [x] Diagnóstico completo (/diagnostico)
- [x] Docker com X11 e volumes persistentes
- [x] Build script (binário ofuscado)
- [x] Install script

---

## 🔜 Próximos Passos (não implementado)

### Contexto Avançado (Prioridade: Alta)
| # | Feature | Impacto |
|---|---------|---------|
| 1 | **Codebase map via AST** — mapa de símbolos (funções, classes) para a IA saber a estrutura | Projetos grandes |
| 2 | **Retrieval seletivo** — enviar só arquivos relevantes à tarefa (não árvore inteira) | Reduz tokens |
| 3 | **Auto-compaction** — resumir conversa quando excede limite do chat | Sessões longas |
| 4 | **Context files (.autodev/rules.md)** — regras globais do projeto injetadas automaticamente | Consistência |

### UX Polish (Prioridade: Média)
| # | Feature | Impacto |
|---|---------|---------|
| 5 | **Diff colorido** — mostrar edições como git diff antes de aplicar | Segurança visual |
| 6 | **Modo --plan** — apenas mostra o que faria, sem executar | Revisão |
| 7 | **Syntax highlight** na resposta (pygments) | Legibilidade |
| 8 | **Progress bar** para tarefas multi-step | Feedback |

### Resiliência (Prioridade: Média)
| # | Feature | Impacto |
|---|---------|---------|
| 9 | **Detecção de rate-limit/captcha** — avisa quando IA bloqueia | Evita loops |
| 10 | **Retry com backoff** — espera progressiva em erros de rede | Estabilidade |
| 11 | **Atualização automática de seletores** — detecta mudanças no DOM | Manutenção zero |

### Extensibilidade (Prioridade: Baixa)
| # | Feature | Impacto |
|---|---------|---------|
| 12 | **Sistema de plugins** — tools customizados por projeto (.autodev/tools/) | Extensão |
| 13 | **Sub-agents** — dividir tarefas complexas entre IAs especializadas | Paralelismo |
| 14 | **Webhooks** — notificar quando tarefa termina (Slack, Discord) | Integração |
| 15 | **TUI com painéis** (rich/textual) — output formatado com borders | Visual |

---

## 📦 Dependências Atuais

```
click==8.1.7
playwright==1.42.0
python-dotenv==1.0.1
prompt_toolkit==3.0.43
nest_asyncio==1.6.0
duckdb==1.1.0
```

---

## 📊 Métricas do Projeto

| Métrica | Valor |
|---------|-------|
| Arquivos Python | 25+ |
| Linhas de código | ~3000 |
| Tools locais | 9 |
| IAs suportadas | 14 |
| MCP presets | 8 |
| Testes | 22+ |
| Comandos internos | 20+ |
