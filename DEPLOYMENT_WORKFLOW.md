# Deployment Workflow

This project is managed through GitHub and deployed through Vercel. The website design, content, styling, and app behavior should be changed only in normal feature work, never as part of deployment housekeeping.

## Current Deployment Settings

- Framework: React + TypeScript frontend built with Vite, plus FastAPI backend services.
- Production branch: `main`.
- Install command: `cd frontend && npm install`.
- Build command: `cd frontend && npm run build`.
- Output directory: `frontend/dist`.
- Vercel project: `truetrader`.

## Future Change Workflow

1. Make changes locally in the project folder.
2. Test locally before committing:
   - Frontend: `cd frontend && npm run build`
   - Backend: `cd backend && .\.venv\Scripts\python.exe -m pytest`
3. Review changed files with `git status` and `git diff`.
4. Commit a focused change with a clear message.
5. Push to GitHub.
6. Let Vercel build and deploy automatically from GitHub.
7. Verify the production site after Vercel reports a successful deployment.

## Branching Workflow

- Use `main` for production-ready code only.
- Use feature branches for future work, for example `feature/add-report-export`.
- Open pull requests for review when the change is more than a small maintenance update.
- Vercel preview deployments should be used to inspect branch changes before merging.

## Rollback Workflow

Use either Git or Vercel rollback depending on what needs to be restored.

### Restore Code With Git

1. Find the last good commit:
   ```powershell
   git log --oneline
   ```
2. Revert the bad commit without rewriting shared history:
   ```powershell
   git revert <commit-sha>
   ```
3. Push the revert:
   ```powershell
   git push origin main
   ```
4. Vercel will automatically deploy the restored code.

### Restore Deployment With Vercel

1. Open the Vercel project dashboard.
2. Go to Deployments.
3. Select the last known-good production deployment.
4. Use Promote or Rollback to restore it.

Vercel keeps previous deployments available, so production can be moved back to a known-good version even before a Git revert is prepared.

## Safety Rules

- Do not commit `.env`, `.env.*`, `.vercel`, virtual environments, dependency folders, build output, local databases, logs, or machine-specific files.
- Keep environment variables in Vercel Project Settings, not in Git.
- Keep commits focused and descriptive.
- Prefer pull requests and preview deployments for meaningful changes.
- Confirm the production site after every deployment.
