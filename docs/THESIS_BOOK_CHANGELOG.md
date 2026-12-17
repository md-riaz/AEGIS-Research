# Thesis Book Changelog

Record a short entry here whenever the editable thesis and its PDF are updated together. The Word file is the editable source for the review snapshot; the PDF is the reading copy.

## 2026-12-17 · Structure, author voice and print review

- Removed the three appendices. Kept the evaluation procedure in Chapter 3, the worked example in Chapter 4, and observed benchmark outcomes in Chapter 6. Dataset design and comparison criteria remain in Chapter 3.
- Replaced detached references to “the author” with first person for work I performed and evidence-led wording for the findings. The five formal pages were not edited.
- Removed shading from all 13 tables. The seven figures and recorded measurements are unchanged. The new PDF has 33 A4 pages, and the contents and exhibit page references were checked.
- The [review editing workflow](scripts/thesis_review/README.md) documents direct Word edits and optional PDF export. The older generator is unchanged.

| File | SHA-256 |
| --- | --- |
| DOCX | `be35798d8eb55b7d25e2ae3f130f039020bba37193b0f9fc27167cfd6cd233c6` |
| PDF | `86a914b5c6c8113eaaadc4070ebd595c772becc4a5f0c4e879e8404c52be97db` |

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
