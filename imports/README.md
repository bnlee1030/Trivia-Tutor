# One-time history import

Drop dataset files here (CSV, TSV, JSON, or .zip/.gz of those), commit them, then run
**Actions → Archive import → Run workflow**. You can also paste download links into that
workflow's form instead of committing files.

The importer works out the columns itself; it needs at least an air date, a category,
the clue and the correct response. Dates already in the archive are skipped, so it's safe
to import several overlapping datasets, newest-coverage first or in any order.

After a successful import you can delete the files here to keep the repo small.
