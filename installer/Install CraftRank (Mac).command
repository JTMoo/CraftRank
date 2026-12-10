#!/bin/bash
# CraftRank installer for macOS (also runs on Linux for tests).
#
# Plain script: no network access, no telemetry, no sudo. It finds your World of Warcraft
# folders, lets you pick the client (WoW Forever is preselected), and copies the "CraftRank"
# folder next to this script into <client>/Interface/AddOns/CraftRank. An existing CraftRank
# folder is kept as CraftRank.bak (one step). WTF and saved variables are never touched.
#
# Options (for scripted or test use):
#   --wow-dir PATH   WoW folder (or a client folder) to use instead of searching (env CRAFTRANK_WOW_DIR)
#   --client NAME    client subfolder to use, e.g. _forever_ (env CRAFTRANK_CLIENT)
#   --source PATH    the CraftRank addon folder to copy (default: next to this script)
#   --yes            no questions, no pause at the end (an unclear choice is an error)
#   --no-pause       do not wait for a key at the end
#
# Written for the bash 3.2 that ships with macOS: no associative arrays, no mapfile.

HERE="$(cd "$(dirname "$0")" && pwd)"
WOW_DIR="${CRAFTRANK_WOW_DIR:-}"
CLIENT="${CRAFTRANK_CLIENT:-}"
SOURCE="${CRAFTRANK_SOURCE:-$HERE/CraftRank}"
YES=0
NO_PAUSE="${CRAFTRANK_NO_PAUSE:-0}"

# WoW Forever lives in "_forever_" (its beta used "_classic_beta_"). Best first.
FOREVER_NAMES="_forever_ _classic_beta_"

if [ -t 1 ]; then
    RED=$'\033[31m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'; CYAN=$'\033[36m'; OFF=$'\033[0m'
else
    RED=""; GREEN=""; YELLOW=""; CYAN=""; OFF=""
fi

say() { printf '%s\n' "$*"; }

wait_close() {
    if [ "$YES" = 1 ] || [ "$NO_PAUSE" = 1 ] || [ ! -t 0 ]; then return; fi
    say ""
    read -r -n 1 -s -p "Press any key to close this window..."
    say ""
}

# fail MESSAGE [EXITCODE]
fail() {
    say ""
    say "${RED}$1${OFF}"
    wait_close
    exit "${2:-1}"
}

while [ $# -gt 0 ]; do
    case "$1" in
        --yes|-y) YES=1 ;;
        --no-pause) NO_PAUSE=1 ;;
        --wow-dir) shift; WOW_DIR="${1:-}" ;;
        --client) shift; CLIENT="${1:-}" ;;
        --source) shift; SOURCE="${1:-}" ;;
        *) fail "Unknown option: $1" 1 ;;
    esac
    shift
done

# Clean a pasted or dragged path: quotes, trailing spaces, backslash escapes ("World\ of\ Warcraft"), ~.
clean_path() {
    local p="$1"
    p="$(printf '%s' "$p" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e "s/^['\"]//" -e "s/['\"]\$//" -e 's/\\\(.\)/\1/g')"
    case "$p" in
        \~|\~/*) p="$HOME${p#\~}" ;;
    esac
    [ -f "$p" ] && p="$(dirname "$p")"
    [ -d "$p" ] || return 1
    p="$(cd "$p" && pwd)" || return 1
    # Someone pasted .../Interface/AddOns or .../Interface: go up to the client folder.
    case "$p" in
        */Interface/AddOns) p="$(dirname "$(dirname "$p")")" ;;
        */Interface) p="$(dirname "$p")" ;;
    esac
    printf '%s\n' "$p"
}

# A folder looks like a WoW client when it holds a Wow*.exe, a World of Warcraft*.app, an Interface or a WTF folder.
is_client() {
    local d="$1"
    [ -d "$d/Interface" ] && return 0
    [ -d "$d/WTF" ] && return 0
    compgen -G "$d/Wow*.exe" >/dev/null 2>&1 && return 0
    compgen -G "$d/World of Warcraft*.app" >/dev/null 2>&1 && return 0
    compgen -G "$d/Wow*.app" >/dev/null 2>&1 && return 0
    return 1
}

is_known_name() {
    case "$1" in
        _forever_|_classic_beta_|_retail_|_classic_|_classic_era_|_ptr_|_xptr_) return 0 ;;
    esac
    return 1
}

label_for() {
    case "$(basename "$1")" in
        _forever_) echo "WoW Forever" ;;
        _classic_beta_) echo "WoW Forever beta" ;;
        _retail_) echo "Retail" ;;
        _classic_) echo "Classic" ;;
        _classic_era_) echo "Classic Era" ;;
        _ptr_) echo "Public Test Realm" ;;
        _xptr_) echo "Public Test Realm 2" ;;
        *) echo "other client" ;;
    esac
}

# Print the client folders in (or at) a WoW folder, one per line.
clients_in() {
    local root="$1" d
    is_client "$root" && printf '%s\n' "$root"
    for d in "$root"/*/; do
        [ -d "$d" ] || continue
        d="${d%/}"
        if is_known_name "$(basename "$d")" || is_client "$d"; then printf '%s\n' "$d"; fi
    done
}

# Likely WoW folders on macOS (a client run on Linux finds none of these, which is fine).
default_roots() {
    local r
    for r in "/Applications/World of Warcraft" "$HOME/Applications/World of Warcraft" \
             /Volumes/*/"World of Warcraft" /Volumes/*/Applications/"World of Warcraft" /Volumes/*/Games/"World of Warcraft"; do
        [ -d "$r" ] && printf '%s\n' "$r"
    done
}

get_version() {
    local toc="$1/CraftRank.toc" v
    [ -f "$toc" ] || return 1
    v="$(sed -n 's/^## Version:[[:space:]]*//p' "$toc" | tr -d '\r' | head -n 1)"
    printf '%s\n' "${v:-?}"
}

wow_running() {
    command -v pgrep >/dev/null 2>&1 || return 1
    pgrep -f "World of Warcraft.*\.app/Contents/MacOS" >/dev/null 2>&1
}

# ---------------------------------------------------------------------------------------------

say "${CYAN}CraftRank installer${OFF}"
say "-------------------"

[ -f "$SOURCE/CraftRank.toc" ] || fail "Cannot find the CraftRank addon folder next to this script ($SOURCE).
Unzip the whole download first (double-click the zip), then run the installer again." 1

CLIENTS=()
if [ -n "$WOW_DIR" ]; then
    root="$(clean_path "$WOW_DIR")" || fail "Folder not found: $WOW_DIR" 2
    while IFS= read -r line; do [ -n "$line" ] && CLIENTS+=("$line"); done < <(clients_in "$root")
    [ ${#CLIENTS[@]} -gt 0 ] || fail "No WoW client (Interface, WTF or Wow*.exe / World of Warcraft*.app) found in: $root" 2
else
    while IFS= read -r r; do
        [ -n "$r" ] || continue
        while IFS= read -r line; do [ -n "$line" ] && CLIENTS+=("$line"); done < <(clients_in "$r")
    done < <(default_roots)
    if [ ${#CLIENTS[@]} -eq 0 ]; then
        [ "$YES" = 1 ] && fail "World of Warcraft was not found. Use --wow-dir PATH." 2
        say "${YELLOW}World of Warcraft was not found in the usual places.${OFF}"
        tries=0
        while [ ${#CLIENTS[@]} -eq 0 ] && [ $tries -lt 3 ]; do
            tries=$((tries + 1))
            say ""
            read -r -p 'Drag the "World of Warcraft" folder into this window (or paste its path) and press Enter (empty = cancel): ' answer
            [ -n "$answer" ] || fail "Cancelled." 2
            if root="$(clean_path "$answer")"; then
                while IFS= read -r line; do [ -n "$line" ] && CLIENTS+=("$line"); done < <(clients_in "$root")
                [ ${#CLIENTS[@]} -gt 0 ] || say "${YELLOW}No WoW client (Interface, WTF or World of Warcraft*.app) found in that folder.${OFF}"
            else
                say "${YELLOW}That folder does not exist.${OFF}"
            fi
        done
        [ ${#CLIENTS[@]} -gt 0 ] || fail "World of Warcraft folder not found." 2
    fi
fi

# Choose a client.
CHOSEN=""
if [ -n "$CLIENT" ]; then
    for c in "${CLIENTS[@]}"; do
        [ "$(basename "$c")" = "$CLIENT" ] && CHOSEN="$c"
    done
    [ -n "$CHOSEN" ] || fail "No client folder named '$CLIENT' found." 2
else
    default_idx=0
    is_forever=0
    for n in $FOREVER_NAMES; do
        i=0
        for c in "${CLIENTS[@]}"; do
            if [ "$(basename "$c")" = "$n" ]; then default_idx=$i; is_forever=1; break; fi
            i=$((i + 1))
        done
        [ $is_forever = 1 ] && break
    done
    if [ ${#CLIENTS[@]} -eq 1 ]; then
        CHOSEN="${CLIENTS[0]}"
    elif [ "$YES" = 1 ]; then
        [ $is_forever = 1 ] || fail "Several WoW clients found and none is WoW Forever. Use --client NAME to choose." 2
        CHOSEN="${CLIENTS[$default_idx]}"
    else
        say ""
        say "Several WoW clients found:"
        i=0
        for c in "${CLIENTS[@]}"; do
            i=$((i + 1))
            say "  [$i] $c  ($(label_for "$c"))"
        done
        while [ -z "$CHOSEN" ]; do
            read -r -p "Install into which one? Type a number, or press Enter for [$((default_idx + 1))]: " answer
            if [ -z "$answer" ]; then
                CHOSEN="${CLIENTS[$default_idx]}"
            elif [ "$answer" -ge 1 ] 2>/dev/null && [ "$answer" -le ${#CLIENTS[@]} ]; then
                CHOSEN="${CLIENTS[$((answer - 1))]}"
            else
                say "${YELLOW}Please type one of the numbers above.${OFF}"
            fi
        done
    fi
fi

say ""
say "Client: $CHOSEN  ($(label_for "$CHOSEN"))"

if wow_running; then
    say "${YELLOW}World of Warcraft is running. The files can be replaced now, but you need /reload in game (or a restart) to load them.${OFF}"
fi

ADDONS="$CHOSEN/Interface/AddOns"
TARGET="$ADDONS/CraftRank"
BACKUP="$ADDONS/CraftRank.bak"
STAGING="$ADDONS/CraftRank.new"

if [ ! -d "$ADDONS" ]; then
    say "Creating $ADDONS"
    mkdir -p "$ADDONS" || fail "Permission denied: could not create $ADDONS
Check that you may change files in the World of Warcraft folder, then try again." 1
fi

old_version=""
had_old=0
if [ -d "$TARGET" ]; then
    had_old=1
    old_version="$(get_version "$TARGET")"
fi

# Copy to a staging folder first, so a failed copy never damages the installed addon.
rm -rf "$STAGING" 2>/dev/null
if ! cp -R "$SOURCE" "$STAGING"; then
    rm -rf "$STAGING" 2>/dev/null
    fail "Could not copy CraftRank into $ADDONS
Permission denied? Make sure your user may write to the World of Warcraft folder (Finder: Get Info, Sharing & Permissions), close WoW, and try again." 1
fi
# Files from a downloaded zip carry a quarantine flag. Remove it from the copy (harmless if missing).
command -v xattr >/dev/null 2>&1 && xattr -dr com.apple.quarantine "$STAGING" 2>/dev/null

if [ $had_old = 1 ]; then
    rm -rf "$BACKUP" 2>/dev/null
    if ! mv "$TARGET" "$BACKUP"; then
        rm -rf "$STAGING" 2>/dev/null
        fail "Could not move the old CraftRank folder aside ($TARGET). Close WoW and try again." 1
    fi
fi
if ! mv "$STAGING" "$TARGET"; then
    # Put the old version back.
    [ $had_old = 1 ] && [ ! -e "$TARGET" ] && mv "$BACKUP" "$TARGET"
    rm -rf "$STAGING" 2>/dev/null
    fail "Could not move the new CraftRank folder into place ($TARGET)." 1
fi

version="$(get_version "$TARGET")" || fail "The copy finished but $TARGET/CraftRank.toc is missing." 1

say ""
say "${GREEN}Done.${OFF}"
say "  Installed CraftRank $version"
say "  Location: $TARGET"
if [ $had_old = 1 ]; then
    was=""
    [ -n "$old_version" ] && was=" (version $old_version)"
    say "  The previous CraftRank$was was kept as: $BACKUP"
    say "  (Delete that folder when you no longer need it. Your settings and saved data were not touched.)"
fi
say ""
say "${CYAN}Restart WoW, or type /reload in game if it is already running and you updated CraftRank.${OFF}"
wait_close
exit 0
