# Import a knowledge base

Run when `/developer import <dir> [<into>]` is typed: fold another body of agent records (a
knowledge folder, an older crew's record, notes another tool kept) into this folder's existing
workspace. Without a workspace, run **Set up the workspace** (`flows/setup.md`) instead, with
**Regenerate from a directory** pointed at `<dir>`.

1. Choose where it lands: the workspace's top for a record of this folder, `knowledge` for a folder
   of facts, or `targets/<name>` for another repository's record. Ask with AskUserQuestion when the
   owner did not say, recommending the one the folder's contents fit.
2. Plan dry: `uv run --project <crew> developer workspace migrate <workdir> --from <dir>=<into>`. Show the owner
   the counts and the review list, and ask before rerunning it with `--apply`.
3. Reconcile each `.from-<source>` file, describe each knowledge file the review named, fold what
   matters into `state/state.md`, and append a journal entry naming the source. The source is
   left where it was. Keep the change as `state/workspace.yaml` says.
