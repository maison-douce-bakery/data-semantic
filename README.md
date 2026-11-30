# data-semantic

Runtime image of the semantic layer: the upstream [Cube](https://cube.dev) image plus the data model.

- The model has one cube per table of the `bakery` and `marts` schemas. Every column is a dimension and every cube has a `count` measure and a primary key (Cube needs it to join and to list rows; its SQL API refuses a row-level query without one). The key of an operational table is its first column; every mart has its grain declared under `[primary_keys]` in `semantics.toml`, and a key of several columns becomes the dimension `row_key`. A table without a key fails the generator.
- `semantics.toml` also adds business measures and many-to-one joins; for now they cover the sales marts (`fct_sales`, `fct_sale_items`, `fct_payments`, `fct_returns`) and the dimensions they join to.
- `model/cubes/` is generated from `columns.csv` and `semantics.toml` by `python scripts/generate_cubes.py`, which also checks every column the semantics name. The query that refreshes `columns.csv` is in the script's docstring; rerun both when columns or semantics change.
- Revenue measures count sold receipts only (`is_sold`), like the `rpt_daily_sales` mart, so the numbers agree with the DBHub reports.
- CI runs the image and `scripts/check_model.py`: every cube and measure must be there, every cube must have a primary key and the join queries must compile, with no database.
- Cube is pinned by digest in the `Dockerfile`. To upgrade, change the version and digest together.
- CI builds the image on every PR and pushes it to ECR `mdb/cube` from `main`.
