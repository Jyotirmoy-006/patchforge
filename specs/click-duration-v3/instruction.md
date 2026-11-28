Add a duration parameter type to `click` in the style of the existing built-in types (`click.types` and top-level `click` exports).

Requirements:
1. Define a `ParamType` subclass with `name = "duration"` and expose an instance named `DURATION` at `click.DURATION` (and `click.types.DURATION`).
2. `convert(value, param, ctx)` must return an `int` number of seconds:
   - `"90s"` -> `90`
   - `"5m"` -> `300`
   - `"2h"` -> `7200`
   - `"1h30m"` -> `5400`
   - `"1h2m3s"` -> `3723`
3. Accepted string format: one to three segments of `<digits><unit>` where units are `h`, `m`, `s` (lowercase only), in order `h` then `m` then `s`, each unit appearing at most once, with no spaces. `<digits>` means the ASCII characters 0 to 9 only.
4. If `value` is already an `int` (and not a `bool`), return it unchanged.
5. `repr(click.DURATION)` must equal `"DURATION"`.
6. Any other input (such as `"abc"`, `""`, `"5x"`, `"-5m"`, `"1.5h"`, `"30s5m"`, `"5m5m"`, `"1 h"`, or uppercase units) must fail via `self.fail(...)` with a clear error message. Invalid input must raise `click.BadParameter` through the type's normal failure mechanism and the wording of the message is not specified.
