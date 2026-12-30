# It said "Saved." Did it stick?

You switched your account to dark mode. The preview was supposed to stay light.
The app said **Saved**. Would you close the ticket?

From the folder containing [this example](__main__.py), run:

```sh
python3 -I -B .
```

Python 3.10 or newer. No install, network or real account. The example uses
temporary files and removes them when it finishes.

Both settings start at `light`. The same save command runs in four folders.
Only the routing file changes. Cover the **Preview** column. Which saves look right?

| Route | Exit | Reply | Account | Preview | Change verified? |
| --- | ---: | --- | --- | --- | --- |
| Account | 0 | Saved | dark | light | Yes |
| Preview | 0 | Saved | light | dark | No |
| Both | 0 | Saved | dark | dark | No |
| Neither | 0 | Saved | light | light | No |

**The third row is the trap.** You can reopen the account, see the right
setting and still miss the bug. The preview changed too.

A [command receipt](https://github.com/regsaddler/receipt-run-lite) records what
the process returned. The command and output fingerprints can match even when
the files differ. The table above comes from reopening both files after the
writer exits, not from guessing what the route did.

## Now make the bug disappear

```sh
python3 -I -B . --start-dark
```

Compare **Account** with **Neither**. One writes the requested value. The other
writes nothing. Both finish with a dark account and a light preview. Both say
**Unproven** because the account was already dark. A correct final value
doesn't tell you that this save changed it.

## Try this on your next fix

1. Pick the thing that should change and one nearby thing that must not.
2. Start with a value that would expose a missed write. Take the normal path.
3. Let the writer finish. Reopen both values where they actually live.
4. If you can't read one, name it and leave that part unverified.

A zero exit means this demo finished, not that every save worked. Two reads
can tell you about these two values at that moment, not every side effect.
