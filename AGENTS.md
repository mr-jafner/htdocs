# Notes for AI assistants editing jafner.com

This repo builds Jeff's personal site. Pushes to `main` go live within about five
minutes, so keep changes small and check them.

## Rules

- Edit content files, not built output. `_site/` is generated and ignored.
- Where things live (also in README.md):
  - recipes: `content/recipes/<name>.md` (front matter + `## Equipment`, `## Ingredients`,
    `## Cooking`, `## Notes & Tips`), listed in `content/food.md`
  - toolbox: `content/toolbox.md`
  - books / podcasts / products: `content/shareables.yml`
  - gifts: `content/gifts.yml`
  - nav and footer: `partials/`
  - hand-made pages: `pages/*.html` (keep `<!--NAV-->` and `<!--FOOTER-->` markers)
- Keep Jeff's wording. Don't rewrite text he didn't ask you to change.
- Internal links start with `/` (e.g. `/recipes_folder/banana_bread`). Keep existing
  URLs working; old extension-less URLs are kept through `aliases` in `site.yml`.
- Markdown: nested lists indent two spaces. `### Heading {#some-id}` sets an anchor id.
- In YAML, quote values that contain `:` or start with a quote or `[`.
- Before you commit, run `pip install -r requirements.txt && python build.py --strict`
  and fix anything it reports.
- Do not edit `deploy/` or `.github/` unless Jeff asks for that specifically.
- Unless Jeff says to commit straight to `main`, put changes on a branch and open a
  pull request so he can review it from his phone.
