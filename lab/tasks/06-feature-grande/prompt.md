Add an account lockout to the accounts package:

- After 3 consecutive failed logins for a user, lock the account for 5 minutes.
- While locked, login must return False even with the correct password.
- A successful login resets the failed-attempt counter.
- `accounts status <user>` must print `locked` when the account is locked (and keep `ok`/`unknown`).
- Update README.md with the lockout rule.
- tests/test_lockout.py describes the expected behavior; make it pass without modifying it.

Run the whole test suite when you are done.
