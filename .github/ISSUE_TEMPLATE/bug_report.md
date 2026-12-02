name: Bug Report
description: Report a bug or unexpected attribution result in wasitme
title: "[Bug]: "
labels: ["bug"]
body:
  - type: markdown
    attributes:
      value: |
        Thanks for reporting a bug! Please sanitize any cluster names, hostnames, or tokens before pasting logs.
  - type: textarea
    id: what-happened
    attributes:
      label: What happened?
      description: A clear description of the bug and what you expected to happen.
    validations:
      required: true
  - type: textarea
    id: reproduce
    attributes:
      label: Steps to reproduce
      description: Commands run (e.g. `wasitme snapshot ...`, `wasitme diff ...`)
      placeholder: |
        1. wasitme snapshot -n default
        2. ...
    validations:
      required: true
  - type: input
    id: version
    attributes:
      label: wasitme version & OS
      placeholder: "wasitme 0.1.0, Python 3.12, Ubuntu 24.04"
    validations:
      required: true
