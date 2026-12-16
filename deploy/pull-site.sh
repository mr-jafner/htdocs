#!/bin/sh
#
# pull-site: copy built sites from GitHub into the web root.
#
# Runs from cron as the _sitedeploy user every few minutes. For each line in
# sites.conf it fetches the branch, and if it changed since the last run it
# copies the files into the target folder. It only ever writes, and deletes,
# files listed in the site's .site-manifest (written by build.py), so anything else in the web root
# (apps, CSVs, images, other sites) is left alone. If it has to replace a file
# that it did not write itself (for example a page uploaded by hand), it first
# saves a copy under $STATE/replaced/, so nothing is lost.
#
#   pull-site        do it
#   pull-site -n     dry run: show what would change, touch nothing
#   pull-site -f     redeploy even if nothing changed on GitHub
#
set -eu
umask 022

CONF=${PULL_SITE_CONF:-/etc/sitedeploy/sites.conf}
STATE=${PULL_SITE_STATE:-/var/sitedeploy}
DRY=0
FORCE=0
case "${1:-}" in
	-n) DRY=1 ;;
	-f) FORCE=1 ;;
	"") ;;
	*) echo "usage: pull-site [-n|-f]" >&2; exit 2 ;;
esac

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }

# One run at a time.
LOCK="$STATE/lock"
mkdir -p "$STATE/repos" "$STATE/stage"
# A lock older than 30 minutes is left over from a run that was killed.
if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +30 2>/dev/null)" ]; then
	rmdir "$LOCK"
fi
if ! mkdir "$LOCK" 2>/dev/null; then
	log "another run is in progress"; exit 0
fi
trap 'rmdir "$LOCK"' EXIT
trap 'exit 1' HUP INT PIPE TERM

deploy_one() {
	name=$1 url=$2 branch=$3 target=$4

	case "$name" in
		*[!a-z0-9_-]*|"") log "$name: bad site name"; return 1 ;;
	esac
	case "$target" in
		/var/www/*) ;;
		*) log "$name: target must be under /var/www"; return 1 ;;
	esac
	[ -d "$target" ] || { log "$name: $target does not exist"; return 1; }

	repo="$STATE/repos/$name"
	if [ ! -d "$repo/.git" ]; then
		git clone -q --depth 1 --branch "$branch" "$url" "$repo" || return 1
	fi
	git -C "$repo" fetch -q --depth 1 origin "$branch" || return 1
	new=$(git -C "$repo" rev-parse FETCH_HEAD) || return 1
	last=$(cat "$STATE/$name.rev" 2>/dev/null || echo none)
	if [ "$new" = "$last" ] && [ "$FORCE" -eq 0 ] && [ "$DRY" -eq 0 ]; then
		return 0
	fi
	short=$(echo "$new" | cut -c1-7)

	stage="$STATE/stage/$name"
	rm -rf -- "${STATE:?}/stage/${name:?}"
	mkdir -p "$stage" || return 1
	git -C "$repo" archive "$new" | tar -xf - -C "$stage" || return 1

	if [ -n "$(find "$stage" -type l | head -1)" ]; then
		log "$name: build contains symlinks, skipping"; return 1
	fi

	manifest="$stage/.site-manifest"
	if [ ! -s "$manifest" ]; then
		log "$name: build has no .site-manifest, skipping"; return 1
	fi
	if grep -Eq '(^/|(^|/)\.\.(/|$))' "$manifest"; then
		log "$name: manifest has unsafe paths, skipping"; return 1
	fi
	sort -o "$manifest" "$manifest" || return 1
	old_manifest="$STATE/$name.manifest"
	[ -f "$old_manifest" ] || : > "$old_manifest"

	[ "$DRY" -eq 1 ] && log "$name: dry run for $short, nothing will be written"
	saved="$STATE/replaced/$name/$(date '+%Y%m%d-%H%M%S')"
	kept=0

	# Copy new and changed files. Each file is written to a temp name and
	# then renamed, so a visitor never sees half a file.
	while read -r f; do
		[ -n "$f" ] || continue
		if [ ! -e "$target/$f" ]; then what=new
		elif cmp -s "$stage/$f" "$target/$f"; then continue
		elif grep -Fxq -- "$f" "$old_manifest"; then what=changed
		else what=replaced
		fi
		if [ "$DRY" -eq 1 ]; then echo "  $what  $f"; continue; fi
		if [ "$what" = replaced ]; then
			# Not ours: keep a copy of what was there.
			mkdir -p "$(dirname "$saved/$f")" || return 1
			cp -p "$target/$f" "$saved/$f" || return 1
			kept=1
		fi
		mkdir -p "$(dirname "$target/$f")" || return 1
		cp "$stage/$f" "$target/$f.pull-site-tmp" || return 1
		mv -f "$target/$f.pull-site-tmp" "$target/$f" || return 1
		log "$name: $what $f"
	done < "$manifest"

	# Remove files an earlier build made that this build no longer has.
	sort "$old_manifest" | comm -23 - "$manifest" | while read -r f; do
		[ -n "$f" ] || continue
		if [ "$DRY" -eq 1 ]; then echo "  remove  $f"; continue; fi
		rm -f -- "$target/$f" && log "$name: removed $f"
	done

	[ "$DRY" -eq 1 ] && return 0
	cp "$manifest" "$old_manifest" || return 1
	echo "$new" > "$STATE/$name.rev" || return 1
	if [ "$kept" -eq 1 ]; then
		log "$name: copies of replaced files are in $saved"
	fi
	log "$name: deployed $short"
}

status=0
sites=$(grep -Ev '^[[:space:]]*(#|$)' "$CONF")
while read -r name url branch target; do
	[ -n "$name" ] || continue
	deploy_one "$name" "$url" "$branch" "$target" || status=1
done <<SITES
$sites
SITES
exit $status
