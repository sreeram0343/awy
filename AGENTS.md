# AWY repository identity

AWY belongs exclusively to `sreeram0343/awy`. The only authorized Git destination is `https://github.com/sreeram0343/awy.git`. The default branch is `main`.

Before editing or committing, inspect the working directory, branch, repository root, and every resolved fetch and push URL for origin. Before **every** push, repeat these checks:

```sh
git rev-parse --show-toplevel
git remote get-url --all origin
git remote get-url --push --all origin
git status
git diff --stat origin/main...HEAD
```

Both URL lists must contain exactly the authorized HTTPS URL. Abort on any identity mismatch. Never push AWY code to another repository, create a replacement repository, force-push, overwrite existing history, or expose credentials or secrets. Work on a dedicated branch and obtain approval before merging into main.

Enable the tracked destination guard in each new clone with `git config --local core.hooksPath .githooks`. Preserve any existing custom hooks when configuring other worktrees.
