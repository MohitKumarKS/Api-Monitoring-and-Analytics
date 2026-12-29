# Contributing

Thanks for contributing to **API Sentinel**!

## Workflow
1. Work in small, focused phases — avoid giant cross-cutting rewrites.
2. Keep frontend/backend API contracts and Pydantic/TypeScript types synchronized.
3. Never commit `.env` files, real credentials, tokens, database dumps, or private keys.
4. Use timezone-aware UTC timestamps (`app.database.utcnow()`).
5. Enforce `get_current_user` and tenant scoping on every protected endpoint.

## Commit Convention
Use [Conventional Commits](https://www.conventionalcommits.org/):
- `feat:` new functionality
- `fix:` bug or security fix
- `chore:` configuration, dependencies, tooling
- `test:` automated tests
- `docs:` documentation updates
- `ci:` pipeline changes

## Verification Before Committing
```bash
# Backend tests (isolated in-memory SQLite)
cd backend
pytest -v

# Check Alembic migration syntax (offline SQL)
alembic upgrade head --sql

# Frontend production build
cd ../frontend
npm run build
```
