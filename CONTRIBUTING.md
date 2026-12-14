# Contributing

Start with a reproducible issue: describe the expected behavior, actual behavior, Python version, IANA timezone, contract, and a minimal **synthetic** or lawfully shareable fixture. Do not share private operating records or customer data.

Before submitting a change, run `python -m pip install -e .` and `python -m unittest discover -s tests -v`. Add regression tests for behavior changes, update the data contract/docs, and explain assumptions about time and units. Maintainers should review the implementation and verify tests, including AI-assisted contributions. Only submit material you have the right to license under MIT. Keep each PR focused. Be respectful and specific in review.
