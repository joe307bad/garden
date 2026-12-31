# iPhone checks work whichever folder their output goes to

## What happens

`simctl launch --stderr=FILE` has the simulator open FILE, not the shell. For some folders of the Mac it can't, and it says nothing: the launch succeeds and there is no file.

Measured on 2026-12-29 with a new iPhone 17 Pro simulator on iOS 27.3, starting Settings once for each folder and looking 3 seconds later:

| Folder | Launch | Log file |
| --- | --- | --- |
| `/private/tmp/claude-501/.../scratchpad/logs` | succeeds | none |
| `$TMPDIR` (`/var/folders/...`) | succeeds | none |
| the project's checkout, under the home folder | succeeds | written |
| the simulator's own `data/tmp` | succeeds | written |

Why the simulator refuses those folders was not looked into. The fix doesn't depend on it.

## Where

- Plasma, `phone/photograph.sh`: `open_app` logs to `$out/NAME.log`, and the audit waits up to 180 seconds for a line in it. This is the one that looked stuck.
- Garden, `.garden/tests/steps/devices.sh`: `launch` logs to `$out/team-phone.log`, so a failure has no log to show.
- Garden, `.garden/tests/steps/screen.py` already logs to the app's own `tmp` on the simulator. It is the pattern to follow. It still waits 180 seconds if the log never appears.

## How

1. In both shell scripts, log to the app's data container on the simulator (`simctl get_app_container PHONE ID data`, then `tmp/`), and copy the logs to the output folder. Copy on failure too, before the simulator is deleted.
2. In `photograph.sh` and `screen.py`, wait at most 10 seconds for the log file to exist, apart from the wait for the audit to finish. If it doesn't appear, stop with a message that names the file.
3. Prove it with a Robot test that runs the audit with its output in `/private/tmp`, in `$TMPDIR` and in the project. Run the folders at the same time if the machine can take it.

`photograph.sh` is in the Plasma repository, so this takes a pull request there and one here. They don't depend on each other.

## Not part of it

Making the audit itself faster, and moving Garden's scratch folders.
