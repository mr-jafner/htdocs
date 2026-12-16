# jafner.com

Source for [jafner.com](https://jafner.com). Edit a file here, and the site updates
itself within about five minutes. No SSH or file uploads needed.

## How a change goes live

1. A change lands on `main` (a commit, or a merged pull request).
2. GitHub runs `build.py` and publishes the finished site to the `deploy` branch.
3. The server checks `deploy` every five minutes and copies in what changed.

If a build fails (for example a link points at a page that doesn't exist), nothing
is published and GitHub shows a red X on the commit. The live site stays as it was.

To undo a change, revert its commit on GitHub. The old version comes back the same way.

## Where things are

| To change | Edit |
|---|---|
| A recipe | `content/recipes/<name>.md` |
| The Food page (list of recipes) | `content/food.md` |
| Toolbox page | `content/toolbox.md` |
| Books, podcasts, products | `content/shareables.yml` |
| Gift ideas | `content/gifts.yml` |
| Nav bar or footer (every page) | `partials/nav.html`, `partials/footer.html` |
| Styles | `static/style.css` |
| Hand-made pages (home, pane, product systems, Python quickstart) | `pages/*.html` |

Anything in `static/` is copied to the site as-is, so images and fonts go there.

### Add a recipe

Copy an existing file in `content/recipes/`, rename it (the file name becomes the
URL: `content/recipes/lentil_soup.md` → `jafner.com/recipes_folder/lentil_soup`),
change the text, and add a line for it in `content/food.md`.

### Add a book

Add an entry under the right category in `content/shareables.yml`:

```yaml
  - title: Book Title
    author: Author Name
    why: One line on why to read it.
    isbn: '9781234567890'   # makes a Bookshop.org link
```

## Editing from your phone

- **GitHub in the browser:** open the file on github.com, tap the pencil, edit, and
  commit to `main` (or "Create a new branch" to review first).
- **Claude or other AI tools with GitHub access:** ask for the change in plain words
  ("add the lentil soup recipe", "move Factfulness to the top"). They follow `AGENTS.md`.

## Building on your computer (optional)

```sh
pip install -r requirements.txt
python build.py          # writes the site to _site/
python build.py --strict # also fails on broken internal links, like GitHub does
```

## What this repo does not manage

The learning apps, `pub/` images, the metal route data and anything else listed under
`external_paths` in `site.yml` live on the server and are never touched by the deploy.
Server setup is in `deploy/README.md`.
