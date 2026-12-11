BODY-VERSION: 20260823-ade067b34710
# Third-party notices

This file discloses the licenses of this harness's **runtime dependencies** — the Python
packages the shipped code imports. **None of them is vendored or redistributed inside this
repository**: each is a separate, user-installed dependency, installed into the project
`.venv` from the requirements files named below. The harness's own code is first-party.

**Where the pins live, and which file is authoritative.** The dependency sets are declared
per skill, beside the code that imports them:

| Requirements file | Used by |
|---|---|
| `agents/communications/scripts/skills/extract_figures/requirements.txt` | figure location, axis calibration and digitization |
| `agents/communications/scripts/skills/digitization_audit/requirements.txt` | validation and provenance checks over an existing digitization |

Those files, not this one, are the source of truth for versions. This file tracks WHICH
packages are pulled in and under what terms; a version floor that moves there does not move
here.

## PyMuPDF — AGPL-3.0 (read this first)

The figure-extraction path depends on **PyMuPDF**, which is distributed under the
**GNU AGPL-3.0** (a commercial license is available from its publisher). This is the one
dependency whose terms differ in kind from the rest, and it is called out first for that
reason.

The AGPL's network clause attaches to *distribution and network service*, not to local use.
Running this harness on your own machine to read your own PDFs does not trigger it.
**Offering this harness, or a derivative of it, to third parties over a network does** —
and in that case the AGPL's source-availability obligation reaches the combined work. If
that is your intended use, either obtain a commercial PyMuPDF license or replace the PDF
back-end before you deploy.

## The remaining runtime dependencies

| Package | Import name | License family |
|---|---|---|
| NumPy | `numpy` | BSD-3-Clause |
| SciPy | `scipy` | BSD-3-Clause |
| Matplotlib | `matplotlib` | PSF-derived (Matplotlib License) |
| Pillow | `PIL` | MIT-CMU (HPND) |

Each is a permissive license requiring attribution and license text to travel with any
redistribution of the package itself. Because this repository redistributes none of them,
the obligation here is disclosure, which is what this file is.

## Scope note

The harness ships no compiled artifact, no vendored source tree and no bundled model
weights. If a later change vendors any third-party source into this repository, that change
must add the corresponding license text to this file IN THE SAME commit — a vendored
dependency with no notice is the failure this file exists to prevent.
