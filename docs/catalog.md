# The catalog

    uv run developer catalog build --profile <language> --dir <first lane> --dir <lane> ... \
      --base upstream/main --merge <catalog.json> --out <catalog.json>
    uv run developer catalog find --catalog <catalog.json> <words...>

`build` records every file, function and class with its signature, callers and callees by name, a
body hash, and whether the branch touched it, plus clusters of symbols that share a token window or
an identical body. The first `--dir` is read whole and each further lane in what its branch brings,
and with `--base` clusters form only around touched code. Symbols come from Universal Ctags when it
is installed (not tried here, where only BSD ctags is) and from the profile's patterns otherwise.
The Cartographer writes each symbol's purpose, inputs, outputs and side effects and each cluster's
tag and canonical home; `--merge` carries them forward while the code is unchanged. `find` ranks
symbols by the words of their name, signature and purpose. Measured on darwin: three lanes of one
TypeScript repository against `upstream/main`, 1655 files and 10917 symbols, in about 9 seconds. `knowledge/catalog.md`
says how the lookup and the sweep use it.
