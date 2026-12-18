function __site_registry --description 'Command table for `site` — one source for dispatch, help, and completions'
    # Six tab-separated columns:
    #   name(|alias)  group  runner  usage  description  takes-paths
    #
    # ONE table, three consumers: site.fish dispatches from it, prints its help
    # from it, and completions/site.fish completes from it.
    #
    # It exists because those were three hand-maintained lists and they drifted.
    # The help text advertised `sync-reading`, `newbook` and `finishbook` long
    # after those scripts were removed, so the failure mode was a person typing
    # a command the tool itself had just recommended and getting "No such file
    # or directory" — the worst possible message, since it implicates the user
    # rather than the stale list that suggested it.
    #
    # `runner` is a command line relative to the repo root. site.fish checks
    # that any scripts/ path in it actually exists before running, so if this table
    # goes stale again the error names the table instead of blaming the user.
    #
    # `takes-paths` is `paths` for commands whose arguments are files or
    # directories, `-` for everything else. site.fish rewrites arguments to
    # absolute paths before cd-ing into the repo, and it needs to know which
    # commands that applies to: it used to absolutize any argument that merely
    # matched something in the current directory, so `site newsource book Notes`
    # run beside a folder called Notes silently retitled the source
    # /Users/you/.../Notes. Titles, slugs and citekeys are never paths.
    #
    # The tabs come from the format string: printf cycles it over the argument
    # list, so each group of six below is one row. Escapes are NOT processed
    # inside %s arguments, which is why the separators can't live in the rows.
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
        setup setup "scripts/blog setup" \
        "" "Install pinned Hugo and missing Python requirements locally" - \
        \
        doctor setup "scripts/blog doctor" \
        "[--quiet]" "Check website configuration (dots brew-check for tools)" - \
        \
        new write "scripts/blog new" \
        "<article|review|quote> [--cover-image file] [title]" "Start a draft in Obsidian" - \
        \
        preview write "scripts/blog preview" \
        "[--cite] [draft]" "Live preview of a vault draft on localhost:1313" paths \
        \
        publish write "scripts/blog publish" \
        "[--cite] [--push] [draft]" "Prepare locally and archive the note. Add --push to ship" paths \
        \
        edit write "scripts/blog edit" \
        "[post]" "Copy a published post into Drafts for editing" paths \
        \
        images write "scripts/blog images" \
        "<post-dir> [--cover|--replace-cover] <img...>" "Convert and attach images to a post" paths \
        \
        cite-refs write scripts/cite-refs.sh \
        "--keys|--bibliography <file>" "Pull citation keys or render a Works Cited list" paths \
        \
        "newsource|source" reading "scripts/blog source" \
        "[book|article|zotero] [title|citekey]" "Add a work to the bibliography" - \
        \
        "finish|finishsource" reading "scripts/newsource.sh finish" \
        "[--push] [slug]" "Mark a source read (--push ships it)" - \
        \
        "check|preflight" check "scripts/blog check" \
        "[--strict]" "Run the pre-push checks" - \
        \
        test check "scripts/blog test" \
        "" "Test the publishing workflow with temporary drafts" - \
        \
        serve check "scripts/blog serve" \
        "[hugo flags]" "Serve repository content with the configured Hugo" - \
        \
        maintenance maintain "scripts/blog maintenance" \
        "[--strict]" "Run the publishing tests and preflight" - \
        \
        ship publish scripts/ship.sh \
        "[--yes] [message]" "Check, commit everything, push" - \
        \
        logwriting publish scripts/log-writing.sh \
        "" "End of session: count the vault, publish the writing log" -
end
