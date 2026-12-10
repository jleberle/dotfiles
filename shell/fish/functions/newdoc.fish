function newdoc --description 'Create a new Markdown document pre-filled with Pandoc metadata'
    # usage: newdoc <filename> [title]
    if __help_requested $argv
        echo "usage: newdoc <filename> [title]"
        return 0
    end

    if test (count $argv) -eq 0
        echo "usage: newdoc <filename> [title]" >&2
        return 1
    end

    # The frontmatter written below interpolates both of these. Unset (nvim
    # launched outside fish, or a broken paths.env) used to yield an empty
    # `bibliography:` and a csl: path rooted at /, with exit 0 and the file
    # opened as if nothing were wrong — the breakage only surfaced at export
    # time, months later, as citations rendering "???".
    if not set -q ZOTERO_LIBRARY_JSON; or test -z "$ZOTERO_LIBRARY_JSON"
        echo "newdoc: ZOTERO_LIBRARY_JSON is not set — check paths.env" >&2
        return 1
    end
    if not set -q DOTFILES_DIR; or test -z "$DOTFILES_DIR"
        echo "newdoc: DOTFILES_DIR is not set — check paths.env" >&2
        return 1
    end

    set -l filename $argv[1]
    # Default to Untitled; join any remaining args into the title. (Don't fold
    # this into one `string join … or echo` — string join returns non-zero when
    # there's a single element to join, which would wrongly append "Untitled".)
    set -l title Untitled
    if test (count $argv) -ge 2
        set title (string join " " $argv[2..-1])
    end

    # Append .md if no extension given
    if not string match -q '*.*' $filename
        set filename "$filename.md"
    end

    if test -e "$filename"
        echo "newdoc: file already exists: $filename" >&2
        echo "        pick another name, or open the existing one: nvim $filename" >&2
        return 1
    end

    set -l tmpl "$DOTFILES_DIR/writing/pandoc/metadata.yaml.tmpl"
    __need_path newdoc file "metadata template" "$tmpl"; or return 1

    set -l author (git config user.name)
    test -n "$author"; or set author "Your Name"

    # Same template newmeta renders, so the two cannot drift. Its opening
    # comment block (up to the first blank line) describes metadata.yaml, not
    # a document, so it is dropped; the title is swapped in literally with
    # `string replace`, so quotes or slashes in it need no sed escaping.
    begin
        echo ---
        sed -e "s|__ZOTERO_LIBRARY_JSON__|$ZOTERO_LIBRARY_JSON|g" \
            -e "s|__DOTFILES__|$DOTFILES_DIR|g" \
            -e "s|__AUTHOR__|$author|g" \
            -e "s|__TODAY__|"(date +%Y-%m-%d)"|g" \
            -e '1,/^$/d' "$tmpl" \
            | string replace -- 'title: "Untitled"' "title: \"$title\""
        echo ---
        echo
    end >$filename

    nvim $filename
end
