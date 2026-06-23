# Guia Completo — API REST com FastAPI, SQLAlchemy Async e PostgreSQL

Este guia explica passo a passo como construir uma API CRUD completa do zero, com todas as boas práticas atuais do FastAPI. É voltado para quem vem do Java/Spring e está aprendendo Python.

---

## Visão geral da arquitetura

```
Requisição HTTP
      ↓
   Router          → define as rotas e injeta dependências com Depends()
      ↓
   Controller      → orquestra a chamada ao service, carrega db e service
      ↓
   Service         → contém a lógica de negócio e controla transações
      ↓
   Repository      → faz as queries no banco de dados
      ↓
   PostgreSQL       → banco de dados
```

Comparando com Spring:

| FastAPI                  | Spring                              |
|--------------------------|-------------------------------------|
| `router`                 | `@RequestMapping` (mapeamento HTTP) |
| `controller`             | `@RestController` (orquestração)    |
| `service`                | `@Service`                          |
| `repository`             | `@Repository + JpaRepository`       |
| `model`                  | `@Entity`                           |
| `schema (Pydantic)`      | `DTO`                               |
| `Depends()`              | `@Autowired`                        |
| `Base`                   | herança implícita do `@Entity`      |
| `exception + handler`    | `@ExceptionHandler`                 |
| `middleware`             | `Filter` / `OncePerRequestFilter`   |

---

## Pré-requisitos

- Python 3.11+
- Docker instalado e rodando
- venv criado e ativado

---

## Passo 1 — Estrutura de pastas

Crie a estrutura abaixo na raiz do projeto:

```
project/
├── app/
│   ├── controllers/        # orquestra service + db, mantém rotas limpas
│   ├── exceptions/         # exceções customizadas e handlers globais
│   ├── infra/              # configuração de banco e sessão
│   ├── middlewares/        # código que roda em toda requisição (ex: CORS)
│   ├── models/             # entidades do banco (equivalente ao @Entity)
│   ├── repositories/       # queries no banco
│   ├── routers/            # rotas HTTP + injeção de dependência
│   ├── schemas/            # DTOs de entrada e saída (Pydantic)
│   └── services/           # lógica de negócio
├── alembic/                # migrations (criado pelo alembic init)
├── alembic.ini             # configuração do alembic (criado pelo alembic init)
├── main.py                 # entry point da aplicação
└── requirements.txt
```

Crie os `__init__.py` vazios dentro de cada pasta do `app/` para que o Python reconheça como pacotes.

---

## Passo 2 — Dependências (requirements.txt)

```
fastapi==0.138.0
uvicorn==0.49.0
sqlalchemy==2.0.51
pydantic[email]==2.13.4
alembic==1.18.4
asyncpg==0.31.0
greenlet==3.5.2
python-dotenv==1.2.2
```

- **fastapi** → o framework web
- **uvicorn** → servidor ASGI que roda o FastAPI (equivalente ao Tomcat)
- **sqlalchemy** → ORM para falar com o banco
- **pydantic[email]** → validação de dados (DTOs), o extra `[email]` habilita o tipo `EmailStr`
- **alembic** → migrations de banco de dados
- **asyncpg** → driver async do PostgreSQL
- **greenlet** → dependência interna do SQLAlchemy para suporte async
- **python-dotenv** → lê variáveis de ambiente do arquivo `.env`

> **Por que fixar versões?**
> Sem versões fixadas, um `pip install` feito meses depois pode puxar versões com breaking changes e quebrar o projeto. Use `pip freeze > requirements.txt` após validar que tudo funciona.

Instale com:
```bash
pip install -r requirements.txt
```

---

## Passo 3 — Variáveis de ambiente (.env)

Crie um arquivo `.env` na raiz do projeto com as credenciais:

```
DATABASE_URL=postgresql+asyncpg://gustavo:1234@localhost:5430/register
```

Adicione `.env` no `.gitignore` para nunca subir credenciais para o repositório:

```
# .gitignore
.env
venv/
__pycache__/
```

> **Por que variáveis de ambiente?**
> Colocar senhas diretamente no código é uma vulnerabilidade séria — qualquer pessoa com acesso ao repositório vê as credenciais. Com `.env` você usa valores diferentes por ambiente (dev, staging, produção) sem alterar o código.

---

## Passo 4 — Banco de dados com Docker

Para subir um PostgreSQL isolado para o projeto:

```bash
docker run -d \
  --name postgres-study \
  -e POSTGRES_USER=gustavo \
  -e POSTGRES_PASSWORD=1234 \
  -e POSTGRES_DB=register \
  -p 5430:5432 \
  postgres:16
```

- `-d` → roda em background
- `--name` → nome do container
- `-e POSTGRES_USER` → usuário do banco
- `-e POSTGRES_PASSWORD` → senha
- `-e POSTGRES_DB` → nome do banco criado automaticamente
- `-p 5430:5432` → porta 5430 do Mac mapeia para 5432 do container

---

## Passo 5 — Configuração do banco (app/infra/database.py)

```python
import os
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_async_engine(DATABASE_URL)

SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with SessionLocal() as db:
        yield db
```

### Por que cada linha?

**`load_dotenv()` + `os.getenv("DATABASE_URL")`**
Lê a string de conexão do arquivo `.env`. A URL segue o formato: `driver://usuario:senha@host:porta/banco`.

**`create_async_engine(DATABASE_URL)`**
Motor de conexão com o banco — equivalente ao `DataSource` do Spring.
A versão async permite que a aplicação não trave enquanto espera resposta do banco.

**`async_sessionmaker(engine, expire_on_commit=False)`**
Fábrica de sessões. Cada requisição abre uma sessão, usa, e fecha.
- `expire_on_commit=False` → objetos continuam acessíveis após o commit sem nova query

**`class Base(DeclarativeBase)`**
Forma moderna (SQLAlchemy 2.0+) de declarar a base que todos os models herdam.
Equivalente ao `@Entity` no Spring. O antigo `declarative_base()` foi depreciado na versão 2.0.

**`get_db()`**
Função de dependência injetada pelo FastAPI via `Depends(get_db)`.
O `yield` funciona como `try/finally`:
- Antes do `yield`: abre a sessão
- `yield db`: entrega a sessão para a rota
- Após a requisição: sessão fechada automaticamente pelo `async with`

---

## Passo 6 — Model (app/models/user.py)

```python
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.infra.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
    )
```

### Por que cada linha?

**`class User(Base)`**
Herdar de `Base` é o equivalente ao `@Entity` do Spring.

**`__tablename__ = "users"`**
Nome da tabela no banco. No Spring seria `@Table(name = "users")`.

**`Mapped[int]` e `mapped_column()`**
Sintaxe moderna do SQLAlchemy 2.0. O `Mapped[int]` declara o tipo Python do campo, o que melhora o suporte do type checker e deixa o código mais legível. Antes era `Column(Integer, ...)`.

**`primary_key=True`**
Equivalente ao `@Id`. O banco gera o valor automaticamente (auto increment).

**`nullable=False`**
Equivalente ao `@NotNull`. O banco recusa inserção sem esse campo.

**`unique=True`**
Equivalente ao `@Column(unique = true)`. Garante emails únicos.

**`String(100)` e `String(255)`**
Limita o tamanho do campo no banco. Boa prática para evitar dados muito grandes.

---

## Passo 7 — Schemas / DTOs (app/schemas/user.py)

```python
from pydantic import BaseModel, ConfigDict, EmailStr


class UserCreate(BaseModel):
    name: str
    email: EmailStr


class UserUpdate(BaseModel):
    name: str | None = None
    email: EmailStr | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
```

### Por que cada classe?

**`UserCreate`** → dados que o cliente envia ao criar um usuário. Sem `id` pois é gerado pelo banco.

**`UserUpdate`** → dados para atualização parcial. Os campos são opcionais (`str | None = None`), então o cliente pode atualizar só o `name` sem precisar enviar o `email`.

**`UserResponse`** → o que a API devolve. Inclui o `id`.

### Por que `BaseModel`?
Herdar de `BaseModel` do Pydantic faz validação automática. Se o cliente enviar tipo errado, o FastAPI já retorna erro 422 sem precisar escrever código de validação.

### Por que `EmailStr` em vez de `str`?
O `pydantic[email]` já está instalado — `EmailStr` valida automaticamente se o valor é um email real (`"abc"` é rejeitado, `"abc@email.com"` é aceito). Sem isso qualquer string passa pela validação.

### Por que `model_config = ConfigDict(from_attributes=True)`?
Sem isso o Pydantic só aceita dicionários. Com isso ele lê objetos do SQLAlchemy diretamente — necessário porque o banco retorna objetos Python, não dicionários.

---

## Passo 8 — Repository (app/repositories/user_repositories.py)

```python
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.user import User


class UserRepository:

    async def get_all(self, db: AsyncSession, skip: int = 0, limit: int = 20):
        result = await db.execute(select(User).offset(skip).limit(limit))
        return result.scalars().all()

    async def get_by_id(self, db: AsyncSession, user_id: int):
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalars().first()

    async def get_by_email(self, db: AsyncSession, email: str):
        result = await db.execute(select(User).where(User.email == email))
        return result.scalars().first()

    async def create(self, db: AsyncSession, user: User):
        db.add(user)
        return user

    async def delete(self, db: AsyncSession, user: User):
        await db.delete(user)
```

### Por que cada parte?

**O repository NÃO faz commit**
Quem controla a transação é o **Service**. O repository só executa operações na sessão. Isso é importante porque uma regra de negócio pode envolver várias operações antes de confirmar tudo de uma vez.

**`self`**
Em Python, todo método de instância precisa de `self` — equivalente ao `this` do Java, mas declarado explicitamente.

**`async def` + `await`**
Todos os métodos são assíncronos. `await` pausa o método enquanto espera o banco responder, sem bloquear outras requisições.

**`select(User)`**
Forma moderna do SQLAlchemy 2.0 para queries. Gera `SELECT * FROM users`. O import correto é `from sqlalchemy import select` — o antigo `from sqlalchemy.future import select` foi depreciado.

**`.offset(skip).limit(limit)`**
Paginação. Sem isso um `SELECT *` numa tabela com milhões de registros derruba a API. `skip` pula os primeiros N registros, `limit` define o máximo retornado. O cliente controla via query params: `GET /users?skip=0&limit=20`.

**`result.scalars().all()`**
`db.execute()` retorna resultado bruto. `.scalars()` extrai os objetos `User`, `.all()` converte em lista.

**`db.add(user)`**
Coloca o objeto na sessão mas ainda não salva no banco — equivalente ao `entityManager.persist()`.

---

## Passo 9 — Exceptions (app/exceptions/)

### user_exceptions.py

```python
class UserNotFoundException(Exception):
    def __init__(self, user_id: int):
        self.user_id = user_id
        super().__init__(f"User with id {user_id} not found")


class UserAlreadyExistsException(Exception):
    def __init__(self, email: str):
        self.email = email
        super().__init__(f"User with email {email} already exists")
```

### handlers.py

```python
from fastapi import Request
from fastapi.responses import JSONResponse
from app.exceptions.user_exceptions import UserNotFoundException, UserAlreadyExistsException


async def user_not_found_handler(request: Request, exc: UserNotFoundException):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


async def user_already_exists_handler(request: Request, exc: UserAlreadyExistsException):
    return JSONResponse(status_code=409, content={"detail": str(exc)})
```

### Por que exceções customizadas?

Sem elas, o service precisaria saber de HTTP (`HTTPException`), misturando camadas. Com exceções customizadas:
- O **service** lança `UserNotFoundException` — só conhece regras de negócio
- O **handler** converte para HTTP 404 — só conhece HTTP
- Equivalente ao `@ExceptionHandler` do Spring

---

## Passo 10 — Middleware (app/middlewares/cors.py)

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def setup_cors(app: FastAPI):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
```

### Por que CORS?
Sem isso, um frontend em outro domínio (ex: `localhost:3000`) seria bloqueado pelo browser ao tentar chamar a API. O middleware CORS adiciona os headers corretos em toda resposta.

`allow_origins=["*"]` libera qualquer origem — ok para desenvolvimento, mas em produção você listaria os domínios permitidos.

> **Atenção:** `allow_credentials=True` é **incompatível** com `allow_origins=["*"]`. Os browsers rejeitam essa combinação por segurança. Se precisar de cookies ou autenticação via `credentials`, você deve listar as origens explicitamente:
> ```python
> allow_origins=["http://localhost:3000", "https://meusite.com"],
> allow_credentials=True,
> ```

---

## Passo 11 — Service (app/services/user_service.py)

```python
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.repositories.user_repositories import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from app.exceptions.user_exceptions import UserNotFoundException, UserAlreadyExistsException


class UserService:

    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def get_all(self, db: AsyncSession, skip: int = 0, limit: int = 20):
        return await self.repository.get_all(db, skip=skip, limit=limit)

    async def get_by_id(self, db: AsyncSession, user_id: int):
        user = await self.repository.get_by_id(db, user_id)
        if not user:
            raise UserNotFoundException(user_id)
        return user

    async def create(self, db: AsyncSession, data: UserCreate):
        existing = await self.repository.get_by_email(db, data.email)
        if existing:
            raise UserAlreadyExistsException(data.email)
        user = User(name=data.name, email=data.email)
        await self.repository.create(db, user)
        await db.commit()
        await db.refresh(user)
        return user

    async def update(self, db: AsyncSession, user_id: int, data: UserUpdate):
        user = await self.repository.get_by_id(db, user_id)
        if not user:
            raise UserNotFoundException(user_id)
        if data.name is not None:
            user.name = data.name
        if data.email is not None:
            user.email = data.email
        await db.commit()
        await db.refresh(user)
        return user

    async def delete(self, db: AsyncSession, user_id: int):
        user = await self.repository.get_by_id(db, user_id)
        if not user:
            raise UserNotFoundException(user_id)
        await self.repository.delete(db, user)
        await db.commit()
```

### Por que cada parte?

**`def __init__(self, repository: UserRepository)`**
Construtor obriga receber o repository — sem valor padrão. Isso força injeção de dependência real, facilitando testes (você pode passar um repository falso nos testes).

**Service controla a transação**
O service faz `db.commit()` e `db.refresh()`. Isso permite que uma operação de negócio faça várias mudanças no banco e confirme tudo de uma vez só.

**`raise UserNotFoundException(user_id)`**
O service lança exceção customizada. O handler global captura e converte em HTTP 404.

**`if data.name is not None`**
No update, só altera campos que foram enviados. `UserUpdate` tem campos opcionais, então o cliente pode mandar só o que quer mudar.

---

## Passo 12 — Controller (app/controllers/user_controllers.py)

```python
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.user import UserCreate, UserUpdate
from app.services.user_service import UserService


class UserController:

    def __init__(self, db: AsyncSession, service: UserService):
        self.db = db
        self.service = service

    async def get_all(self, skip: int = 0, limit: int = 20):
        return await self.service.get_all(self.db, skip=skip, limit=limit)

    async def get_by_id(self, user_id: int):
        return await self.service.get_by_id(self.db, user_id)

    async def create(self, data: UserCreate):
        return await self.service.create(self.db, data)

    async def update(self, user_id: int, data: UserUpdate):
        return await self.service.update(self.db, user_id, data)

    async def delete(self, user_id: int):
        await self.service.delete(self.db, user_id)
```

### Por que o controller faz sentido aqui?

O controller recebe `db` e `service` já injetados no construtor. Isso faz com que o router fique completamente limpo — as funções do router só chamam o controller, sem precisar conhecer o `db` ou o `service`.

Comparando com Spring:
- `__init__(self, db, service)` → equivalente ao `@Autowired` por construtor
- Os métodos do controller orquestram o service com o `db` correto

> **Nota sobre a comunidade FastAPI:** No ecossistema FastAPI, a camada de Controller separada não é o padrão mais comum. A maioria dos projetos vai direto de Router → Service → Repository, usando o próprio router como ponto de orquestração. A estrutura com Controller é adotada aqui por facilitar a analogia com Spring e manter o router completamente limpo — ambas as abordagens são válidas.

---

## Passo 13 — Router (app/routers/user_router.py)

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.database import get_db
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.services.user_service import UserService
from app.repositories.user_repositories import UserRepository
from app.controllers.user_controllers import UserController

router = APIRouter(prefix="/users", tags=["Users"])


def get_service() -> UserService:
    return UserService(repository=UserRepository())


def get_controller(
    db: AsyncSession = Depends(get_db),
    service: UserService = Depends(get_service),
) -> UserController:
    return UserController(db=db, service=service)


@router.get("/", response_model=list[UserResponse])
async def get_all(
    skip: int = 0,
    limit: int = 20,
    controller: UserController = Depends(get_controller),
):
    return await controller.get_all(skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_by_id(
    user_id: int,
    controller: UserController = Depends(get_controller),
):
    return await controller.get_by_id(user_id)


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create(
    data: UserCreate,
    controller: UserController = Depends(get_controller),
):
    return await controller.create(data)


@router.patch("/{user_id}", response_model=UserResponse)
async def update(
    user_id: int,
    data: UserUpdate,
    controller: UserController = Depends(get_controller),
):
    return await controller.update(user_id, data)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(
    user_id: int,
    controller: UserController = Depends(get_controller),
):
    await controller.delete(user_id)
```

### Por que cada parte?

**`def get_service() -> UserService`**
Função de dependência que instancia o service com o repository injetado.

**`def get_controller(...) -> UserController`**
Função de dependência que recebe `db` e `service` e monta o controller.
O FastAPI resolve automaticamente a cadeia: `get_db` → `get_service` → `get_controller`.

**A cadeia de injeção completa:**
```
get_controller
    ├── Depends(get_db)       → AsyncSession (sessão do banco)
    └── Depends(get_service)  → UserService(repository=UserRepository())
          ↓
    UserController(db=db, service=service)
```

**`@router.get("/", response_model=list[UserResponse])`**
- `prefix="/users"` já foi definido no `APIRouter`, então essa rota responde a `GET /users/`
- `response_model` → FastAPI serializa a resposta, filtra campos extras e gera a documentação automática

**`skip` e `limit` como query params**
FastAPI detecta automaticamente parâmetros que não estão na rota como query params. O cliente acessa com `GET /users?skip=0&limit=20`.

**`status_code=status.HTTP_201_CREATED`**
POST retorna 201 em vez do 200 padrão — convenção REST.

**`@router.patch` em vez de `@router.put`**
Convenção REST:
- `PUT` → substitui o recurso inteiro (todos os campos obrigatórios)
- `PATCH` → atualização parcial (campos opcionais)

Como `UserUpdate` tem todos os campos opcionais, o verbo correto é `PATCH`.

**`/{user_id}`**
Parâmetro de rota. FastAPI extrai da URL e converte para `int` automaticamente.

---

## Passo 14 — Entry point (main.py)

```python
from fastapi import FastAPI
from app.routers.user_router import router as user_router
from app.middlewares.cors import setup_cors
from app.exceptions.handlers import user_not_found_handler, user_already_exists_handler
from app.exceptions.user_exceptions import UserNotFoundException, UserAlreadyExistsException

app = FastAPI(title="System Python")

setup_cors(app)

app.add_exception_handler(UserNotFoundException, user_not_found_handler)
app.add_exception_handler(UserAlreadyExistsException, user_already_exists_handler)

app.include_router(user_router)
```

### Por que cada linha?

**`setup_cors(app)`** → registra o middleware de CORS na aplicação.

**`app.add_exception_handler(...)`** → registra os handlers globais. Quando qualquer parte do código lançar `UserNotFoundException`, o FastAPI intercepta e chama `user_not_found_handler`, que retorna a resposta 404 formatada.

**`app.include_router(user_router)`** → registra as rotas. Para cada nova entidade, adiciona um novo router aqui.

---

## Passo 15 — Migrations com Alembic

### Inicializar (só na primeira vez)

```bash
alembic init alembic
```

### Configurar alembic.ini

```ini
sqlalchemy.url = %(DATABASE_URL)s
```

Isso faz o Alembic ler a URL do ambiente. Para funcionar, adicione no início do `alembic/env.py`:

```python
import os
from dotenv import load_dotenv

load_dotenv()
config.set_main_option("DATABASE_URL", os.getenv("DATABASE_URL"))
```

### Configurar alembic/env.py

```python
import asyncio
from logging.config import fileConfig

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import pool

from alembic import context

from app.infra.database import Base, DATABASE_URL
import app.models.user  # noqa: F401 — garante que o model é carregado

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = create_async_engine(DATABASE_URL, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

### Por que importar o model?

```python
import app.models.user
```

O Alembic precisa que os models estejam carregados em memória para detectar o que criar ou alterar no banco. Sem isso ele não enxerga a tabela.

### Por que async no env.py?

O SQLAlchemy async não pode rodar em contexto síncrono. O `asyncio.run()` cria um loop async para executar as migrations.

### Comandos

```bash
# Gera o script comparando models com o banco
alembic revision --autogenerate -m "create users table"

# Aplica as migrations pendentes
alembic upgrade head
```

---

## Passo 16 — Rodar a aplicação

```bash
uvicorn main:app --reload --port 8081
```

- `main:app` → arquivo `main.py`, variável `app`
- `--reload` → reinicia ao salvar arquivos (desenvolvimento)
- `--port 8081` → porta da API

Acesse: `http://127.0.0.1:8081/docs`

---

## Fluxo completo de uma requisição POST /users

1. Cliente envia `POST /users` com `{ "name": "Gustavo", "email": "gustavo@email.com" }`
2. FastAPI valida com `UserCreate` — se inválido, retorna 422 automaticamente
3. FastAPI executa `Depends(get_controller)`:
   - Chama `get_db()` → abre sessão com o banco
   - Chama `get_service()` → cria `UserService(repository=UserRepository())`
   - Cria `UserController(db=db, service=service)`
4. A função `create` do router chama `controller.create(data)`
5. O controller chama `service.create(self.db, data)`
6. O service verifica se o email já existe — se sim, lança `UserAlreadyExistsException`
7. O service cria `User(name=..., email=...)` e chama `repository.create(db, user)`
8. O repository faz `db.add(user)` — objeto fica na sessão
9. O service faz `db.commit()` e `db.refresh(user)` — salva e recarrega com o `id`
10. O objeto `User` sobe pelo caminho inverso até o router
11. FastAPI serializa com `UserResponse` e retorna status 201

---

## Como testar a API (pytest + httpx)

### Instalar dependências de teste

```
pytest==8.3.3
httpx==0.27.2
pytest-asyncio==0.24.0
```

### Criar o arquivo de teste (tests/test_users.py)

```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app


@pytest.mark.asyncio
async def test_create_user():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/users/", json={"name": "Gustavo", "email": "gustavo@email.com"})
    assert response.status_code == 201
    assert response.json()["email"] == "gustavo@email.com"


@pytest.mark.asyncio
async def test_create_user_invalid_email():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/users/", json={"name": "Gustavo", "email": "nao-e-email"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_user_not_found():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/users/99999")
    assert response.status_code == 404
```

### Rodar os testes

```bash
pytest tests/ -v
```

### Por que testar?

Testes garantem que as rotas, validações e exceções funcionam como esperado. O `AsyncClient` do `httpx` sobe a aplicação em memória — não precisa de servidor rodando nem de banco real para testar validações e fluxos de erro.

---

## Como adicionar uma nova entidade (ex: Product)

1. Crie `app/models/product.py` com `Mapped` e `mapped_column`
2. Crie `app/schemas/product.py` com `ProductCreate`, `ProductUpdate` e `ProductResponse`
3. Crie `app/repositories/product_repository.py`
4. Crie `app/services/product_service.py`
5. Crie `app/controllers/product_controller.py`
6. Crie `app/routers/product_router.py`
7. Crie `app/exceptions/product_exceptions.py` e adicione handlers em `handlers.py`
8. Registre no `main.py`: router e exception handlers
9. Importe o model no `alembic/env.py`
10. Rode: `alembic revision --autogenerate -m "create products table"`
11. Rode: `alembic upgrade head`
