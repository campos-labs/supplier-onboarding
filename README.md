# Supplier Onboarding

Portal de cadastro e homologação de fornecedores corporativos identificados por CNPJ. A proposta é centralizar o convite, o preenchimento cadastral, o envio de documentos, a análise de Compliance e a exportação do cadastro aprovado para um webhook que simula o ERP.

O projeto adota **Django Full Stack**, com páginas renderizadas no servidor, templates e formulários nativos. As regras de negócio, os papéis e as decisões de arquitetura estão detalhados no [DESIGN.md](DESIGN.md).

## Estado atual

O repositório está na etapa de estruturação inicial e contém:

- Projeto Django configurado para PostgreSQL, idioma `pt-br` e fuso `America/Sao_Paulo`.
- Administração nativa do Django em `/admin/`.
- Ambiente de desenvolvimento com Docker Compose, persistência do banco e verificação de disponibilidade do PostgreSQL.
- Dependências gerenciadas por `uv`, com ferramentas de desenvolvimento Ruff e Pytest.

As telas e entidades de onboarding, as integrações externas e os workers ainda não estão implementados. O Compose atual executa apenas os serviços `web` e `db`.

## Escopo planejado para a v1.0

1. O **comprador** abre uma solicitação e emite um convite individual com validade de 72 horas.
2. O **fornecedor** informa o CNPJ, utiliza a consulta assistida pela BrasilAPI ou preenche os dados manualmente, salva o rascunho e anexa os documentos em PDF, de até 10 MB por arquivo.
3. A confirmação do envio consome o convite e registra uma submissão com os dados e as versões exatas dos documentos apresentados.
4. O **analista de Compliance** revisa a submissão e aprova, devolve para ajustes ou rejeita. Devoluções e rejeições exigem motivo; um reenvio preserva o histórico das versões anteriores.
5. A aprovação registra um evento de exportação na mesma transação. Um worker entrega o cadastro ao webhook do ERP, com tentativas e chave de idempotência.

A revisão humana dos documentos é obrigatória. A extração assistida por Gemini é opcional, depende de validação com documentos representativos e não bloqueia a homologação quando estiver desabilitada ou indisponível. Gestão financeira e pedidos de compra ficam fora do escopo.

## Tecnologias e arquitetura

| Componente | Finalidade | Situação |
| --- | --- | --- |
| Python 3.14 e Django 6.1 | Páginas, formulários, autenticação e regras de negócio | Base configurada |
| PostgreSQL 18 e Psycopg 3 | Persistência e transações | Configurados |
| uv | Gerenciamento de dependências e arquivo de lock | Configurado |
| Ruff e Pytest | Análise estática, formatação e testes | Testes de inicialização do Django e integração com PostgreSQL |
| BrasilAPI | Preenchimento assistido por CNPJ | Planejado |
| MinIO | Armazenamento privado dos documentos originais | Planejado |
| Taskiq e Redis | Tarefas de extração e entrega ao ERP | Planejado |
| Gemini | Sugestões extraídas dos documentos para conferência humana | Opcional, sujeito à validação |

A assinatura dos convites está planejada com `django.core.signing.TimestampSigner`, condicionada aos testes definidos no design. O estado persistido e as transações do PostgreSQL serão responsáveis pelo consumo único, revogação e controle de concorrência. A exportação ao ERP seguirá o padrão Outbox.

## Como rodar com Docker

### Pré-requisitos

- Docker Engine em execução ou Docker Desktop.
- Docker Compose 2.23.1 ou superior para [`configs.content`](https://docs.docker.com/reference/compose-file/configs/).
- Porta local `8000` disponível.

Execute os comandos abaixo na raiz deste repositório. Python, uv e PostgreSQL são executados nos containers; não é necessário instalá-los na máquina para seguir este fluxo.

### 1. Configurar as variáveis de ambiente

Se ainda não existir um `.env`, copie o arquivo de exemplo:

```bash
cp .env.example .env
```

Substitua as senhas e a chave do Django por valores locais. Mantenha `DB_HOST=db` e usuários distintos para `POSTGRES_USER` e `DB_USER`, como no [arquivo de exemplo](.env.example). A inicialização do PostgreSQL cria o usuário da aplicação.

| Variável | Uso |
| --- | --- |
| `POSTGRES_DB` | Nome do banco criado na inicialização; o Compose o repassa ao Django como `DB_NAME`. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | Credenciais administrativas de inicialização do PostgreSQL. |
| `DB_HOST` / `DB_PORT` | Endereço e porta do PostgreSQL na rede do Compose; use `db` e `5432` na configuração padrão. |
| `DB_USER` / `DB_PASSWORD` | Credenciais do usuário da aplicação, criado como proprietário do banco e com permissão `CREATEDB`. |
| `DJANGO_SECRET_KEY` | Chave secreta obrigatória do Django. |
| `DJANGO_DEBUG` | Ativa o modo de depuração quando definido como `True`; use apenas no desenvolvimento local. |

O Compose lê o `.env` e injeta as variáveis nos containers. O Django recebe essas configurações pelo ambiente, sem carregar o arquivo diretamente. O `.env` está ignorado pelo Git e não deve ser versionado.

### 2. Construir a imagem e iniciar os serviços

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

O serviço `web` aguarda o banco ficar saudável antes de iniciar. A imagem instala as dependências de aplicação e desenvolvimento a partir do `uv.lock` e executa o servidor de desenvolvimento do Django.

### 3. Aplicar as migrações e criar o administrador

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

As migrações não são aplicadas automaticamente ao subir os containers. O segundo comando solicita os dados do administrador de forma interativa.

### 4. Acessar a aplicação

Abra [http://localhost:8000/admin/](http://localhost:8000/admin/) e entre com o superusuário criado.

Atualmente, apenas a rota `/admin/` está configurada. Ainda não há uma página inicial do portal nem telas para comprador, fornecedor ou Compliance.

O servidor fica publicado em `127.0.0.1:8000`. O PostgreSQL é acessível pelos containers na rede interna, sem porta publicada no host. Essa configuração utiliza `runserver` e foi preparada para desenvolvimento local.

## Testes e integração contínua

O [workflow de CI](.github/workflows/ci.yml) executa o job `quality` em PRs para a `main` e a cada push na `main`. Para reproduzir as verificações em um clone limpo, execute na raiz do projeto:

```bash
docker compose -p supplier-tests --env-file .env.example build web
docker compose -p supplier-tests --env-file .env.example run --rm --no-deps web ruff check --no-cache .
docker compose -p supplier-tests --env-file .env.example run --rm --no-deps web ruff format --check --no-cache .
docker compose -p supplier-tests --env-file .env.example run --rm web python manage.py check
docker compose -p supplier-tests --env-file .env.example run --rm web python manage.py makemigrations --check --dry-run
docker compose -p supplier-tests --env-file .env.example run --rm -e COVERAGE_FILE=/tmp/.coverage web pytest --cov -o cache_dir=/tmp/pytest-cache
docker compose -p supplier-tests --env-file .env.example down
```

Reserve o projeto Compose `supplier-tests` para os testes. Ele usa um volume separado e os valores de exemplo, sem precisar de um `.env` pessoal, de um administrador cadastrado ou de serviços externos. O comando `down` preserva o volume para as próximas execuções.

O `pytest-django` usa `config.settings`, cria `test_<POSTGRES_DB>`, aplica as migrações e remove o banco de testes ao final. Reserve esse nome para a suíte. O usuário da aplicação precisa de `CREATEDB`, concedido na inicialização do Compose.

Os testes em `tests/test_smoke.py` verificam o redirecionamento do visitante para o login do admin e a gravação e leitura de um grupo no PostgreSQL. A cobertura é informativa. O relatório aparece no terminal e o arquivo de cobertura fica no container. Para repetir só a suíte com o ambiente de desenvolvimento iniciado, use `docker compose exec -e COVERAGE_FILE=/tmp/.coverage web pytest --cov -o cache_dir=/tmp/pytest-cache`.

## Comandos úteis

| Ação | Comando |
| --- | --- |
| Consultar os serviços | `docker compose ps` |
| Acompanhar os logs | `docker compose logs -f web db` |
| Verificar a configuração do Django | `docker compose exec web python manage.py check` |
| Aplicar novas migrações | `docker compose exec web python manage.py migrate` |
| Abrir o shell do Django | `docker compose exec web python manage.py shell` |
| Executar o lint | `docker compose exec web ruff check --no-cache .` |
| Verificar a formatação | `docker compose exec web ruff format --check --no-cache .` |
| Executar testes | `docker compose exec web pytest` |
| Parar e remover os containers, preservando o banco | `docker compose down` |
| Iniciar novamente | `docker compose up -d` |

O código-fonte é montado em `/app`, permitindo que o servidor de desenvolvimento recarregue alterações. As dependências ficam em `/opt/venv`; após atualizar `pyproject.toml` e `uv.lock`, reconstrua a imagem com `docker compose up --build -d`.

### Persistência e reinicialização do banco

Os dados do PostgreSQL ficam no volume `pgdata`. O script que cria o usuário da aplicação roda somente quando esse volume é inicializado pela primeira vez. Alterar usuários, senhas ou o nome do banco no `.env` não modifica um banco já existente.

Para recriar um ambiente local descartável, o comando abaixo **apaga todos os dados do banco**:

```bash
docker compose down --volumes
docker compose up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

### Problemas comuns

- **Erro de conexão com o banco:** confirme `DB_HOST=db`, a mesma `DB_PORT` nos serviços e o estado de saúde de `db` com `docker compose ps`.
- **Erro de usuário já existente na primeira inicialização:** confira se `POSTGRES_USER` e `DB_USER` são distintos. Se houver um volume parcialmente inicializado, recrie-o apenas se os dados forem descartáveis.
- **Falha de autenticação após editar o `.env`:** as credenciais no volume existente continuam sendo as anteriores; ajuste o usuário no banco ou recrie o volume descartável.
- **Tabelas ausentes ao acessar o admin:** execute `docker compose exec web python manage.py migrate`.
- **Porta 8000 ocupada:** libere a porta ou ajuste a porta do host no mapeamento de `web` em `compose.yml`.

## Estrutura do repositório

```text
.
├── config/          # Configurações, URLs e pontos de entrada ASGI/WSGI
├── tests/           # Testes de inicialização e integração
├── manage.py        # Comandos administrativos do Django
├── compose.yml      # Serviços web e db, volume e inicialização do banco
├── Dockerfile       # Imagem de desenvolvimento com Python e uv
├── .env.example     # Modelo de variáveis de ambiente
├── pyproject.toml   # Dependências e configuração das ferramentas
├── uv.lock          # Versões resolvidas das dependências
├── DESIGN.md        # Escopo, arquitetura e critérios da v1.0
└── README.md        # Apresentação e execução local
```

Consulte o [DESIGN.md](DESIGN.md) para o ciclo de vida das solicitações, o modelo de domínio, as garantias transacionais e os critérios de conclusão da implementação.
