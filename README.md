# lab-website
Website of the Laboratory of Ron Weiss at MIT

## Updating publications

Add the record to the [Ron Weiss Publications group](https://www.zotero.org/groups/6271906/ron_weiss_publications/library)
and sync Zotero. The group is public. The GitHub Action **Sync Publications from Zotero**
checks it on Sundays at 07:25 UTC. For an immediate update, run that workflow
on `main`. If GitHub pauses the schedule after 60 days of repository inactivity,
enable the workflow again in Actions.

The sync commits the complete CSL-JSON snapshot to `data/publications.zotero.json`.
The Pages workflow builds the new revision after a successful sync that changed
`main`. For a failed deployment, run **Build and Deploy** on `main` to retry.
Leave the generated snapshot alone when editing citations.

Both publication views use `layouts/partials/publication-items.html`. Journal
articles, conference papers and preprints appear by date. The templates skip NSF
awards and repeated DOIs. A preprint and its final paper each keep their own
entry. A unique normalized title and first author match supplies a **Published
version** link. If the title changed, add a reviewed pair of lowercase DOIs to
`data/preprint_versions.yaml`. Both records must be in the group.

To check the rendering rules locally, put Hugo Extended 0.157.0 on your PATH
and run `python3 -m unittest discover -s tests` from the repository root.
