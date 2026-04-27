# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

DeerFlow is a LangGraph-based AI "super agent harness" — a full-stack system that orchestrates sub-agents, memory, and sandboxes to execute complex multi-step tasks. The backend provides sandbox execution, persistent memory, subagent delegation, and extensible tool/skill integration, all operating in per-thread isolated environments.

**Architecture**:
- **LangGraph Server** (port 2024): Agent runtime and workflow execution
- **Gateway API** (port 8001): REST API for models, MCP, skills, memory, artifacts, uploads, and thread cleanup
- **Frontend** (port 3000): Next.js 16 + React 19 web interface
- **Nginx** (port 2026): Unified reverse proxy entry point
- **Provisioner** (port 8002, optional): Started only when sandbox uses provisioner/Kubernetes mode

**Runtime Modes**:
- **Standard mode** (`make dev`): LangGraph Server handles agent execution as a separate process (4 processes total)
- **Gateway mode** (`make dev-pro`, experimental): Agent runtime embedded in Gateway via `RunManager` (3 processes total, no LangGraph Server)

## Commands

### Root Directory (Full Application)

```bash
make setup           # Interactive setup wizard (recommended for new users)
make doctor          # Check configuration and system requirements
make check           # Check if all required tools are installed
make install         # Install all dependencies (frontend + backend)
make setup-sandbox   # Pre-pull sandbox container image (recommended for Docker sandbox)
make dev             # Start all services in dev mode (localhost:2026)
make dev-pro         # Gateway mode: agent runtime embedded in Gateway (experimental)
make stop            # Stop all running services
make config          # Generate local config files (first-time setup only)
make config-upgrade  # Merge new fields from config.example.yaml into config.yaml
```

### Backend Directory (`backend/`)

```bash
make install         # Install backend dependencies
make dev             # Run LangGraph server only (port 2024)
make gateway         # Run Gateway API only (port 8001)
make test            # Run all backend tests
make lint            # Lint with ruff
make format          # Format code with ruff

# Run specific test file
PYTHONPATH=. uv run pytest tests/test_<feature>.py -v
```

### Frontend Directory (`frontend/`)

```bash
pnpm dev             # Dev server with Turbopack (localhost:3000)
pnpm build           # Production build (requires BETTER_AUTH_SECRET)
pnpm lint            # ESLint only
pnpm typecheck       # TypeScript type check
pnpm test            # Run unit tests with Vitest

# Build with env (avoid env validation errors)
BETTER_AUTH_SECRET=local-dev-secret pnpm build
```

### Docker Commands

```bash
make docker-init     # Pull sandbox image (one-time)
make docker-start    # Start Docker dev environment (mode-aware from config.yaml)
make docker-stop     # Stop Docker dev environment
make up              # Build and start production Docker services
make down            # Stop and remove production containers
```

## Requirements

- **Node.js**: >=22 (validated with 23.11.0)
- **pnpm**: 10.26.2+ (repo expects pnpm 10 lockfile)
- **Python**: >=3.12
- **uv**: Python package manager (validated with 0.7.20)
- **nginx**: Required for `make dev` unified local endpoint

## Project Structure

```
deer-flow/
├── Makefile                    # Root commands
├── config.yaml                 # Main application configuration (gitignored)
├── config.example.yaml         # Configuration template
├── extensions_config.json      # MCP servers and skills configuration
├── backend/                    # Backend application
│   ├── Makefile               # Backend-only commands
│   ├── langgraph.json         # LangGraph server config
│   ├── pyproject.toml         # Python deps, workspace definition
│   ├── ruff.toml              # Lint/format policy
│   ├── packages/harness/      # deerflow-harness package (import: deerflow.*)
│   │   └── deerflow/
│   │       ├── agents/        # LangGraph agent system
│   │       ├── sandbox/       # Sandbox execution system
│   │       ├── subagents/     # Subagent delegation
│   │       ├── tools/         # Built-in and community tools
│   │       ├── mcp/           # MCP integration
│   │       ├── models/        # Model factory
│   │       ├── skills/        # Skills discovery/loading
│   │       ├── config/        # Configuration system
│   │       └── client.py      # Embedded Python client (DeerFlowClient)
│   ├── app/                   # Application layer (import: app.*)
│   │   ├── gateway/           # FastAPI Gateway API
│   │   └── channels/          # IM platform integrations
│   └── tests/                 # Test suite
├── frontend/                   # Next.js frontend
│   ├── package.json           # Scripts, deps, pnpm version
│   ├── src/
│   │   ├── app/               # Next.js App Router routes
│   │   ├── components/        # React components
│   │   ├── core/              # Business logic (threads, API, artifacts, skills)
│   │   └── env.js             # Environment validation
│   └── tests/unit/            # Vitest unit tests
└── skills/                     # Agent skills directory
    ├── public/                # Public skills (committed)
    └── custom/                # Custom skills (gitignored)
```

## Harness/App Split (Critical Architecture)

The backend is split into two layers with a **strict dependency direction**:

- **Harness** (`packages/harness/deerflow/`): Publishable agent framework package. Import prefix: `deerflow.*`. Contains agent orchestration, tools, sandbox, models, MCP, skills, config.
- **App** (`app/`): Unpublished application code. Import prefix: `app.*`. Contains the FastAPI Gateway API and IM channel integrations.

**Dependency rule**: App imports deerflow, but deerflow **NEVER** imports app. This boundary is enforced by `tests/test_harness_boundary.py` which runs in CI.

```python
# CORRECT: App → Harness (allowed)
from deerflow.agents import make_lead_agent
from deerflow.config import get_app_config

# FORBIDDEN: Harness → App (will fail CI)
# from app.gateway.routers.uploads import ...  # ← caught by boundary test
```

## Key Architecture Components

### Lead Agent (`packages/harness/deerflow/agents/lead_agent/agent.py`)
- Entry point: `make_lead_agent(config: RunnableConfig)` registered in `langgraph.json`
- Dynamic model selection via `create_chat_model()` with thinking/vision support
- Tools loaded via `get_available_tools()` - combines sandbox, built-in, MCP, community, and subagent tools
- System prompt generated with skills, memory, and subagent instructions

### Middleware Chain (18 middlewares in strict order)
1. ThreadDataMiddleware - Creates per-thread directories
2. UploadsMiddleware - Injects uploaded files
3. SandboxMiddleware - Acquires sandbox
4. DanglingToolCallMiddleware - Handles interrupted tool calls
5. LLMErrorHandlingMiddleware - Normalizes provider failures
6. GuardrailMiddleware - Pre-tool-call authorization (optional)
7. SandboxAuditMiddleware - Security logging
8. ToolErrorHandlingMiddleware - Converts tool exceptions
9. SummarizationMiddleware - Context reduction (optional)
10. TodoListMiddleware - Task tracking (plan mode)
11. TokenUsageMiddleware - Token metrics (optional)
12. TitleMiddleware - Auto-generates thread titles
13. MemoryMiddleware - Queues for async memory update
14. ViewImageMiddleware - Vision support
15. DeferredToolFilterMiddleware - Hides deferred tools (optional)
16. SubagentLimitMiddleware - Enforces concurrency limits (optional)
17. LoopDetectionMiddleware - Detects repeated tool-call loops
18. ClarificationMiddleware - Intercepts clarification requests (must be last)

### Sandbox System (`packages/harness/deerflow/sandbox/`)
- **Virtual Path System**: Agent sees `/mnt/user-data/{workspace,uploads,outputs}`, `/mnt/skills`
- **Physical Path**: `backend/.deer-flow/threads/{thread_id}/user-data/...`
- **Providers**: `LocalSandboxProvider` (dev) and `AioSandboxProvider` (Docker-based isolation)

### Subagent System (`packages/harness/deerflow/subagents/`)
- Built-in agents: `general-purpose` and `bash`
- Concurrency: `MAX_CONCURRENT_SUBAGENTS = 3` enforced by middleware
- Timeout: 15 minutes
- Flow: `task()` tool → background execution → SSE events → result

### Memory System (`packages/harness/deerflow/agents/memory/`)
- Persistent user memory across sessions
- Stored in `backend/.deer-flow/memory.json`
- Top 15 facts injected into system prompt
- Debounced updates (30s default)

## Configuration

### Main Config (`config.yaml`)

Copy `config.example.yaml` to `config.yaml` in the **project root**. Config priority:
1. Explicit `config_path` argument
2. `DEER_FLOW_CONFIG_PATH` environment variable
3. `config.yaml` in current directory (backend/)
4. `config.yaml` in parent directory (project root - **recommended**)

Config values starting with `$` are resolved as environment variables (e.g., `$OPENAI_API_KEY`).

**Key sections**:
- `models[]` - LLM configs with `use` class path, `supports_thinking`, `supports_vision`
- `tools[]` - Tool configs with `use` variable path and `group`
- `sandbox.use` - Sandbox provider class path
- `subagents.enabled` - Master switch for subagent delegation
- `memory` - Memory system settings
- `summarization` - Context summarization settings

### Extensions Config (`extensions_config.json`)

MCP servers and skills configured together:
- `mcpServers` - Map of server name → config (enabled, type, command, args, env)
- `skills` - Map of skill name → state (enabled)

Both configs can be modified at runtime via Gateway API.

## Gateway API Endpoints (`app/gateway/`)

| Router | Endpoints |
|--------|-----------|
| Models | `GET /api/models`, `GET /api/models/{name}` |
| MCP | `GET /api/mcp/config`, `PUT /api/mcp/config` |
| Skills | `GET /api/skills`, `PUT /api/skills/{name}`, `POST /api/skills/install` |
| Memory | `GET /api/memory`, `POST /api/memory/reload` |
| Uploads | `POST /api/threads/{id}/uploads`, `GET /api/threads/{id}/uploads/list` |
| Threads | `DELETE /api/threads/{id}` - Local thread data cleanup |
| Artifacts | `GET /api/threads/{id}/artifacts/{path}` |

Nginx routing: `/api/langgraph/*` → LangGraph Server, other `/api/*` → Gateway.

## Code Style

### Backend (Python)
- **ruff** for linting and formatting
- Line length: 240 characters
- Python 3.12+ with type hints
- Double quotes, space indentation
- Import ordering enforced: builtin → external → internal → parent → sibling

### Frontend (TypeScript)
- ESLint + TypeScript strict mode
- Path alias: `@/*` maps to `src/*`
- Components in `ui/` and `ai-elements/` are auto-generated — don't manually edit
- Use `cn()` from `@/lib/utils` for conditional Tailwind classes

## Test-Driven Development

**Every new feature or bug fix MUST be accompanied by unit tests.**

```bash
# Backend: Run all tests
cd backend && make test

# Backend: Run specific test
PYTHONPATH=. uv run pytest tests/test_<feature>.py -v

# Frontend: Run unit tests
cd frontend && pnpm test
```

Tests must pass before a feature is considered complete.

## Pre-Commit Validation

Before submitting changes:
```bash
# Backend
cd backend && make lint && make test

# Frontend (if touched)
cd frontend && pnpm lint && pnpm typecheck

# Frontend build (if env/auth/routing changes)
BETTER_AUTH_SECRET=... pnpm build
```

## Documentation

- `README.md` - User-facing overview and setup
- `backend/CLAUDE.md` - Backend architecture details
- `frontend/CLAUDE.md` - Frontend architecture details
- `backend/docs/ARCHITECTURE.md` - Detailed architecture diagrams
- `backend/docs/CONFIGURATION.md` - Configuration options
- `CONTRIBUTING.md` - Development workflow and guidelines

## Common Gotchas

- **Proxy env vars** can break frontend `pnpm install` — unset proxy vars if network errors occur
- **`BETTER_AUTH_SECRET`** is required for reliable frontend production build
- **`make config`** is non-idempotent — it aborts if `config.yaml` already exists
- **`make dev`** includes process cleanup — may emit shutdown logs if interrupted
- **Windows**: Run local dev from Git Bash; native cmd.exe/PowerShell not supported