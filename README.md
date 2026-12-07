# Project Handover Generator

![Project Handover Generator logo](docs/logo.svg)

An offline Python CLI for turning structured delivery notes into consistent software handover reports. Designed for independent developers and small teams that need repeatable technical documentation without uploading project files to a service.

## Features

- Strict, versioned JSON input with a starter template and validation command.
- Executive summary, architecture, deployment, operations, verification, limitations and next steps.
- Markdown, self-contained HTML and normalized JSON output.
- Explicit PASS, PARTIAL, FAIL, PENDING and NOT_APPLICABLE checks. PASS requires author-supplied evidence text; evidence is not independently verified.
- No repository scanning, network calls, AI service or third-party runtime dependencies.
- Deterministic output and no overwriting existing output directories.

## Installation

Python 3.10+ is required. From a source checkout, in a virtual environment:

```sh
python -m pip install .
phg --version
```

## Quick start

```sh
phg validate examples/demo.json
phg generate examples/demo.json --output-dir demo-report
```

The output directory must not already exist and its parent must exist. The generated files are `handover.md`, `handover.html` and `handover.json`. Use `--format html`, `--format markdown` or `--format json` for a single output. `phg template` prints a starter JSON manifest; save it as UTF-8 and customize it. `python -m project_handover_generator` is equivalent to `phg`.

The example manifest contains fictional data, and the [sample output](examples/sample-output/) demonstrates a pending deployment alongside a passing check.

## Input contract

See [manifest reference](docs/manifest.md). Report data is supplied explicitly; this tool does not run tests, verify evidence, discover architecture, infer missing facts or certify a release. Check summary reflects only declared statuses, not project acceptance or security.

## Security and privacy

Only the selected JSON input is read. Output contains the supplied information, so do not include credentials, private client data or secrets. HTML and Markdown escape user-supplied text. Existing output directories are rejected. A write error may leave partial output in the newly created directory; review it before sharing. Run in a trusted workspace; protection against concurrent changes to the filesystem by other processes is not provided.

## Testing and platform support

```sh
python -m unittest discover -s tests -v
```

The CI workflow tests Python 3.10 and 3.13 on Linux, Windows and macOS (Intel).

## Limitations

English report labels, single-line fields, explicit JSON input (1 MiB maximum), no PDF/DOCX export, no automatic extraction from repositories, no evidence verification, and no integration with external services. Reports are not a substitute for independent QA.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
