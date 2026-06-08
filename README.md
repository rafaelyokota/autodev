# MCP Support Server & CLI Agent

Este projeto é um agente de CLI focado em operações DevOps e Engenharia de Software, integrado com provedores de IA (como o Google Gemini) e gerenciamento de repositórios Git.

## 📋 Estrutura do Projeto



   bash
   cp .env.example .env
   
2. Abra o arquivo `.env` e configure suas credenciais (como a chave de API do Gemini).

### Executando com Docker (Recomendado)

Para iniciar o ambiente isolado do agente:

bash
# Iniciar os serviços em background
docker-compose up -d

# Acessar os logs do servidor
tail -f logs/mcp_support_server.log


### Executando Localmente

Se preferir rodar sem o Docker:

1. Instale as dependências:
   bash
   pip install -r requirements.txt
   
2. Execute a CLI:
   bash
   python app/cli.py --help
   

## 🛠️ Tecnologias Utilizadas

* **Python**: Linguagem principal do projeto.
* **Google Gemini API**: Utilizado como o motor de inteligência artificial para o agente através do provedor dedicado.
* **Docker & Docker Compose**
Jun 5, 2:25 PM
 Try again without Canvas
