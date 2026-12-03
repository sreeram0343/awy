# AWY Repository Identity & Workflow

AWY belongs exclusively to `sreeram0343/awy`.
The only authorized Git remote is `https://github.com/sreeram0343/awy.git`, and the default branch is `main`.

## Mandatory Development & Git Rules

- Always work within `sreeram0343/awy`.
- Preserve existing project functionality and commit authorship; never force-push or rewrite published history.
- Create meaningful, logically grouped commits after completing development tasks using short, descriptive commit messages (preferably under 50 characters).
- Run relevant backend (`pytest tests -q`, `alembic upgrade head`) and frontend (`npm run lint`, `npx tsc --noEmit`, `npm run build`) checks before pushing.
- Automatically push verified changes to `main` when authorized (`git push origin main`).
- Never commit API keys, bearer credentials, customer PII, or `.env` files.
- Never push to an incorrect repository.
- Verify every push before and after running `git push`.
- Maintain accurate development documentation across `README.md` and `docs/`.

## Pre-Push Verification Checklist

Before every push, inspect the workspace and remote destination:

```sh
git rev-parse --show-toplevel
git remote get-url origin
git remote get-url --push origin
git branch --show-current
git status
```

Enable the tracked destination guard in each clone:

```sh
git config --local core.hooksPath .githooks
```
