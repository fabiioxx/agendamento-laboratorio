# Agendamento de Laboratório e Equipamentos

Sistema web para a **EEFTI Sabino Vieira Cavalcante** organizar o uso do laboratório e dos equipamentos da escola (projetores, caixa de som, microfone, quadra).

Os professores reservam pelo celular ou computador, sem precisar de conta. O ADM da escola acompanha o dia, registra retirada e devolução, reprova pedidos, bloqueia aulas para manutenção e controla o estado de cada equipamento.

![Novo agendamento](docs/prints/novo-agendamento.png)

## O problema

O controle era feito no papel e na conversa: dois professores marcavam o mesmo projetor para a mesma aula, ninguém sabia quem tinha levado a caixa de som e o laboratório ficava reservado mesmo quando os computadores estavam em manutenção.

## Funcionalidades

### Para o professor
- Agenda do dia com o que está reservado em cada uma das 7 aulas, e calendário com marcação dos dias ocupados.
- Agendamento de **várias aulas de uma vez** (ex.: 1ª a 4ª) e de vários recursos no mesmo pedido.
- Aulas bloqueadas e recursos já ocupados aparecem indisponíveis antes mesmo de enviar.
- Ao escolher o laboratório, o sistema pede turma, disciplina, tema e objetivo da aula.
- O nome fica salvo no navegador para o próximo agendamento.

### Para o ADM
- Painel do dia com a situação de cada pedido: aguardando retirada, em uso, devolvido.
- Registro de **retirada e devolução**, com observações e quantidade de alunos.
- Na devolução, marcar um equipamento que voltou com problema; ele sai da lista de agendamento.
- **Reprovar** (com motivo visível para o professor), **cancelar** ou **apagar** pedidos, com janela de confirmação.
- **Bloquear** uma ou várias aulas de um dia, com aviso se já existia agendamento.
- Aba **Equipamentos**: cadastrar, editar e mudar o status (disponível, em manutenção, danificado).

| Agenda | Painel do ADM |
|---|---|
| ![Agenda](docs/prints/agenda.png) | ![Painel do ADM](docs/prints/painel-adm.png) |

| Equipamentos | Login do ADM |
|---|---|
| ![Equipamentos](docs/prints/equipamentos.png) | ![Login](docs/prints/login.png) |

<p align="center"><img src="docs/prints/celular.png" alt="Versão para celular" width="560"></p>

## Destaques técnicos

- **Conflitos validados no servidor:** o mesmo recurso não pode ser reservado duas vezes na mesma aula; aulas bloqueadas, datas passadas e fins de semana são recusados.
- **Proteção contra reserva simultânea:** a conferência de conflitos e a gravação acontecem na mesma transação, com `select_for_update` nos recursos (trava de linha no PostgreSQL; no SQLite, modo `IMMEDIATE`). Se dois professores confirmarem o mesmo projetor no mesmo instante, um é confirmado e o outro recebe o aviso de conflito.
- **Modelagem:** um agendamento tem várias aulas e vários recursos (`ManyToManyField`); retirada e devolução ficam em um modelo próprio (`Movimentacao`).
- **Migrations de dados** cadastram as 7 aulas do turno integral e os recursos iniciais.
- **Front-end sem framework JS:** calendário, resumo ao vivo e indisponibilidade dos recursos em JavaScript puro, com CSS próprio sobre o grid do Bootstrap.
- **42 testes automatizados** cobrindo regras de agendamento, painel, login e equipamentos.
- **Pronto para produção:** configuração por variáveis de ambiente, PostgreSQL em produção e SQLite no desenvolvimento, e `manage.py check --deploy` sem alertas.

### Decisões de projeto
- **Professores sem conta:** a escola troca muito de professor e o objetivo era não exigir cadastro. Se houver abuso, o modelo permite migrar para contas depois.
- **Django Admin só como back-office técnico:** toda a operação do dia a dia acontece no painel próprio, com o mesmo visual do site.

## Tecnologias

- Python 3.14 e Django 6.1
- PostgreSQL (Neon) em produção, SQLite no desenvolvimento
- HTML, CSS e JavaScript (Bootstrap 5 para o grid)
- WhiteNoise, python-dotenv, psycopg e dj-database-url
- Hospedagem na Vercel

## Como rodar

```bash
# 1. Clonar e entrar na pasta
git clone <url-do-repositorio>
cd agendamento_lab

# 2. Criar e ativar o ambiente virtual
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/macOS

# 3. Instalar as dependências
pip install -r requirements.txt

# 4. Criar o arquivo de configuração
copy .env.example .env         # Windows
# cp .env.example .env         # Linux/macOS
```

Abra o `.env` e coloque uma chave secreta em `DJANGO_SECRET_KEY`. Para gerar uma:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

```bash
# 5. Criar o banco (já cadastra as aulas e os recursos)
python manage.py migrate

# 6. Criar o usuário do ADM
python manage.py createsuperuser

# 7. Rodar
python manage.py runserver
```

Acesse http://127.0.0.1:8000. O painel do ADM fica em **Área do ADM** (`/entrar/`).

## Testes

```bash
python manage.py test agendamentos
```

## Hospedagem

Publicado na [Vercel](https://vercel.com) com banco PostgreSQL no [Neon](https://neon.tech):

- **Deploy automático:** cada push na branch `main` publica a versão nova; outras branches ganham um endereço de prévia.
- **Configuração zero:** a Vercel detecta o Django pelo `manage.py`, roda o `collectstatic` no build e serve CSS e imagens pela CDN.
- **Dois bancos, mesmo código:** com `DATABASE_URL` definido, o Django usa o PostgreSQL; sem ele, usa o SQLite local. Na Vercel, a ausência de `DATABASE_URL` gera erro em vez de cair num banco que se perderia.
- **Migrations** são aplicadas no Neon a partir da máquina de desenvolvimento:
  `DATABASE_URL=... python manage.py migrate`

## Variáveis de ambiente

| Variável | Para que serve | Padrão |
|---|---|---|
| `DJANGO_SECRET_KEY` | Chave secreta do Django | obrigatória |
| `DJANGO_DEBUG` | Modo de desenvolvimento | `False` |
| `DJANGO_HTTPS` | Cookies seguros, redirecionamento para HTTPS e HSTS | o contrário de `DJANGO_DEBUG` |
| `DJANGO_ALLOWED_HOSTS` | Domínios do site, separados por vírgula | vazio |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Endereços completos do site (`https://...`) | vazio |
| `DATABASE_URL` | Endereço do PostgreSQL. Sem ele, usa SQLite | vazio |
| `DJANGO_DB_PATH` | Caminho do arquivo SQLite | `db.sqlite3` na raiz |

## Estrutura

```
agendamentos/
├── models.py        # Aula, Recurso, Agendamento, Movimentacao, Bloqueio
├── forms.py         # Validações do agendamento, painel e login
├── views.py         # Agenda e novo agendamento (professor)
├── painel.py        # Painel do ADM e equipamentos
├── migrations/      # Estrutura do banco + aulas e recursos iniciais
├── templates/       # Páginas HTML
├── static/          # CSS, JavaScript e imagens
└── tests.py
config/
└── settings.py      # Configurações lidas do .env
```

## Próximos passos

- Professor cancelar o próprio agendamento
- Relatórios de uso com gráficos e exportação
- Impressão da agenda do dia
