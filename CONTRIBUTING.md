# Contributing

For a bug, include Python and ezdxf versions, the exact command, expected coordinates and actual JSON. Use a synthetic example similar to examples.py. Avoid customer names, real drawings, site details and credentials.

For a change, add a failing regression case first and run python -m unittest -v. Preserve the nonzero result for unsupported entities. Describe changes to units, tolerance or output format in the pull request. Include a negative case where two shapes share a bounding box but differ internally.

Maintainers should reproduce reports locally, review geometry assumptions, document compatibility changes and test a clean installation before tagging a release. Use private GitHub security reporting when available for sensitive findings.
