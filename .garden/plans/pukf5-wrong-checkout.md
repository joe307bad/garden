# Use cases keep their results when an agent works in another project's folder

An application that names no project repository took whichever checkout the agent worked in. Its tests were then read from there, and its own were gone: its use cases said "No test yet".

- The repository an application was synced from counts as its project, if it names none. Only owner and name are compared, as the host can be an SSH alias or a cloud agent's proxy.
- A checkout fits if `origin` is that repository. In a fork's checkout it is the remote `upstream`, or one whose repository has the same name; main is then that remote's. A renamed repository fits if its own garden.toml has the application's id.
- Another remote of it means nothing: a project can have a repository it only uses. An address is told without the token in it.
- `start_run`, `add_evidence` and whatever else reads the tests' files refuse another project's checkout. They name the repository to work in and the variable that sets the folder.
- `check_gates` reads no tests there, and doesn't look for the branch there either. It works the gates out from the pull request's newest commit, and says what it didn't read and why.
- Tests that were taken from a wrong folder before go once the application's own folder is read again: its files are then all there is.

An application that was neither synced nor told its repository works as before, as there is nothing to compare with.
