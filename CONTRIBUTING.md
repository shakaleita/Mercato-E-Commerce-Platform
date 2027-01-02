# Contributing

Bug reports and focused pull requests are welcome.

## Run the checks

```bash
cd backend
pip install -r requirements.txt -c constraints.txt
python -m pytest -q
```

```bash
cd frontend
npm ci
npm run build
```

## Pull requests

- Keep each change to one problem.
- For a bug fix, add a test that fails without it.
- Use synthetic data only. Never commit `.env` files, databases or credentials.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). Report security problems as described in [SECURITY.md](SECURITY.md).
