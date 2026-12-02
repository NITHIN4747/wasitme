name: Feature Request
description: Suggest an improvement or new capability for wasitme
title: "[Feature]: "
labels: ["enhancement"]
body:
  - type: textarea
    id: problem
    attributes:
      label: What problem does this solve?
      description: Describe the deployment attribution scenario you're trying to handle.
    validations:
      required: true
  - type: textarea
    id: proposal
    attributes:
      label: Proposed solution
      description: Note that wasitme stays read-only, client-side, and minimal-dependency (typer + rich).
    validations:
      required: true
