# Thesis Book Changelog

Record a short entry here whenever the editable thesis and its PDF are updated together. The Word file is the editable source for the review snapshot; the PDF is the reading copy.

## 2026-12-17 · Supervisor review revision

Related: [issue #54](https://github.com/md-riaz/AEGIS-Research/issues/54).

- Updated the [Word thesis](AEGIS_Thesis_Final_Md_Riaz.docx) and [36-page PDF](AEGIS_Thesis_Final_Md_Riaz.pdf) at their existing paths. Kept the first five formal pages and `CSE 499(B)`.
- Removed the redundant literature-review table and added G-SQL and TriSQL from the defense presentation.
- Explained the 95th percentile and the report-verification criteria in the book. The evaluation description stands on its own and does not require access to the prototype repository or demo. No prototype screenshots were added.
- Kept seven figures. Figures 3.1 and 4.1–4.4 are schematic views of the research workflow and evaluated architecture, not live deployment or screenshot evidence. Figure 4.4 shows plan-based widget reuse, not production refresh scheduling. Figure 6.1 was checked against the [recorded live benchmark](../evaluation_dataset/nopcommerce_500_live_benchmark_results.json): 64 rejected, 11 clarified, none answered. Figure 6.2 was checked against the [Gold SQL audit](../evaluation_dataset/nopcommerce_421_end_to_end_gold_sql_alignment.json): 391 aligned and 30 mismatched among 421 emitted queries, plus four supported prompts with no SQL.
- The repository's [Python/Mermaid generator](scripts/thesis_book_generator/README.md) predates this review snapshot. It remains unchanged and does not reproduce these files or the revised figure set. Do not regenerate the review copies from that older source.

SHA-256 of the reviewed files:

| File | SHA-256 |
| --- | --- |
| DOCX | `48782168ac4cc6cd3660b63c9534f3d1933746aebae3de52e3a15c690907257f` |
| PDF | `c68c19ecbcbd3da8fba1bfe71c66f9047f1ff326d37e1a827c1a5cdde72c357f` |
