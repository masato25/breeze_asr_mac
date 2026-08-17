# Contributing to Breeze-ASR-mac

First off, thank you for considering contributing to Breeze-ASR-mac! It's people like you that make Breeze-ASR-mac such a great tool.

## Development Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/breeze_asr_mac.git
   cd breeze_asr_mac
   ```

2. **Run the setup script:**
   ```bash
   ./setup.sh
   ```
   This will install dependencies and download the model.

3. **Install development dependencies:**
   ```bash
   .venv/bin/pip install -e ".[dev]"
   ```

## Running Tests

We use `pytest` for unit testing:
```bash
.venv/bin/pytest tests/
```

## Linting and Formatting

We use `ruff` to lint and format the code:
```bash
.venv/bin/ruff check .
.venv/bin/ruff format .
```
Please ensure your code passes all lint checks before submitting a Pull Request.

## Pull Request Process

1. Fork the repo and create your branch from `main`.
2. If you've added code that should be tested, add tests.
3. If you've changed APIs, update the documentation.
4. Ensure the test suite passes.
5. Make sure your code lints.
6. Issue that pull request!
