# Dependency pinning status

Python dependencies are fully version-pinned in `requirements.txt`. Frontend direct dependencies are exact-version pinned in `frontend/package.json` and npm is configured to save exact versions and create a package lock.

The build environment used to assemble this archive could not reach `registry.npmjs.org` (DNS/network unavailable), so a generated `frontend/package-lock.json` and an npm production build could not be verified here. On a network-enabled Windows machine, run `npm install` in `frontend/`; it will create the lockfile. Commit that lockfile before submission, then use `npm ci` for reproducible installs. Do not claim frontend build success until `npm run build` passes.
