# See where a ticket's results come from

## What Garden knows already

Every recording has the name of its machine, its commit, its branch and its time. A turn in the queue has the agent's name.

## What is missing

- A recording doesn't keep the agent's name.
- Nothing says whether a machine is somebody's own or a cloud agent's. It could be asked once per machine when it signs in, or be told by an environment that says it is a cloud one.

## To design first

Make mockups of the dots and agree on one before building. Colour stays for how a gate stands, so where it ran needs a shape, such as a filled dot for your own Mac and a ring or a small mark for a cloud agent. The dots are 9.6 points wide on an iPhone, which leaves little room. An outline already turns around a dot while an agent works on it.

## Together with

- `f8ka5-old-mcp-deletes-results`: results that disappeared looked like failures.
- `yab54-iphone-ux`: the dots' places in a row on an iPhone.
