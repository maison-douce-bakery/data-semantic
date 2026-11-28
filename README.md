# data-semantic

Runtime image of the semantic layer: the upstream [Cube](https://cube.dev) image plus the data model.

- The model has one cube per table of the `bakery` and `marts` schemas. Every column is a dimension and every cube has a `count` measure; there are no joins or business measures yet.
- `model/cubes/` is generated from `columns.csv` by `python scripts/generate_cubes.py`. The query that refreshes `columns.csv` is in the script's docstring; rerun both when columns change.
- Cube is pinned by digest in the `Dockerfile`. To upgrade, change the version and digest together.
- CI builds the image on every PR and pushes it to ECR `mdb/cube` from `main`.
