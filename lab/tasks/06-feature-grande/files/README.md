# accounts

Tiny accounts package: a JSON user store, login checks and a CLI.

## Usage

```bash
python -m accounts.cli --store users.json status alice
```

## Behavior

- `login(store, user, password)` returns `True` for the right password.
- `status` prints `ok` for a known user and `unknown` otherwise.
