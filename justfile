# Decode, onsets, live input over TCP and HTTP, and one headless frame per engine.
test:
    lg -source-paths src:test test/run.lg

# Rewrite the reference frames after an intended visual change.
update-refs:
    PHOSPHENE_UPDATE_REF=1 lg -source-paths src:test test/run.lg

# A native binary at out/phosphene through `lg compile`, which needs Go and an
# lg with the subcommand and -whole-program (let-go main from 2026-12-07 until
# v1.14.0; 1.13.0 has none). -whole-program lowers every namespace main.lg
# requires, so the render kernels lower too, not just the entry.
build lg="lg":
    #!/bin/sh
    set -e
    # lg compile resolves namespaces from the cwd, so it runs in src/; make a
    # path to lg absolute first, so a relative one still works from there.
    case "{{lg}}" in
      */*) lg="$(cd "$(dirname "{{lg}}")" && pwd)/$(basename "{{lg}}")" ;;
      *)   lg="{{lg}}" ;;
    esac
    mkdir -p out
    cd src
    "$lg" compile -whole-program -o ../out/phosphene phosphene/main.lg
