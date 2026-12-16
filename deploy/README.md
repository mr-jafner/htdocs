# Server setup for pull-site

`pull-site.sh` runs on the OpenBSD server every five minutes. It fetches the
`deploy` branch of this repo (public, read-only, no keys) and copies changed files
into `/var/www/htdocs`. It only writes or deletes files listed in the build's
`.site-manifest`, so apps, CSVs, `pub/` and other sites in the web root are untouched.

GitHub never logs in to the server, and no port is opened.

> **Don't upload this repo with FreeFileSync or scp any more.** The repo now holds
> source files (`content/`, `pages/` with `<!--NAV-->` markers), not the finished
> site. Uploading it would put unbuilt pages live. The finished site is on the
> `deploy` branch.

## One-time setup

Run as your normal user on the server. Nothing here needs an editor.

```sh
# 1. git, and a user that owns the deploy (no shell, no password)
doas pkg_add git
doas useradd -m -d /var/sitedeploy -s /sbin/nologin _sitedeploy

# 2. the script and its config, straight from GitHub
ftp -o /tmp/pull-site.sh https://raw.githubusercontent.com/mr-jafner/htdocs/main/deploy/pull-site.sh
ftp -o /tmp/sites.conf https://raw.githubusercontent.com/mr-jafner/htdocs/main/deploy/sites.conf
doas install -o root -g wheel -m 755 /tmp/pull-site.sh /usr/local/bin/pull-site
doas mkdir -p /etc/sitedeploy
doas install -o root -g wheel -m 644 /tmp/sites.conf /etc/sitedeploy/sites.conf

# 3. dry run: lists what it would add or change, writes nothing
doas -u _sitedeploy /usr/local/bin/pull-site -n
```

Read the dry-run list before going further. A "replaced" line is a live file
that the repo version would replace. Before it replaces one, the script saves a
copy under `/var/sitedeploy/replaced/`, so a page edited by hand on the server
is never lost, but ideally the list has no "replaced" lines because the repo
already has the live version.

## Going live

```sh
# 4. let _sitedeploy write the web root and the files the build owns
doas chgrp _sitedeploy /var/www/htdocs
doas chmod g+w /var/www/htdocs
ftp -o /tmp/manifest https://raw.githubusercontent.com/mr-jafner/htdocs/deploy/.site-manifest
cd /var/www/htdocs && doas sh -c 'while read -r f; do [ -e "$f" ] && chown _sitedeploy "$f"; done' < /tmp/manifest
[ -d recipes_folder ] && doas chown _sitedeploy recipes_folder

# 5. first real run, then every five minutes
doas -u _sitedeploy /usr/local/bin/pull-site
echo '*/5 * * * * /usr/local/bin/pull-site >> /var/sitedeploy/pull-site.log 2>&1' | doas crontab -u _sitedeploy -
```

Files stay readable by `www` (mode 644), so httpd needs no change.

## Day to day

- Log: `tail /var/sitedeploy/pull-site.log`
- Deploy now instead of waiting: `doas -u _sitedeploy /usr/local/bin/pull-site`
- Redeploy everything: `doas -u _sitedeploy /usr/local/bin/pull-site -f`
- Stop auto-deploys: `doas crontab -u _sitedeploy -r`

## Adding another site or app

Give the app repo the same kind of Action (build, push the output plus a
`.site-manifest` to a `deploy` branch), then add a line to
`/etc/sitedeploy/sites.conf`:

```
sqltrainer  https://github.com/mr-jafner/SQL_Trainer.git  deploy  /var/www/htdocs/learning_sql/v0
```
